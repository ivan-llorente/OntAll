"""What is seen in the conversations of the last days, together when it is the same thing, and how many of them were solved without a person.
Code counts it once an hour, only if something has happened since. It never says the cause: only what is seen. quality.py shows it, and people decide.
Customers are counted, not messages. The tests do not count, and the invented conversations are counted apart."""
import collections
import datetime
import functools
import hashlib
import json
import threading
import time
import traceback

from assistant import hours, tracing
from assistant.db import as_jsonb
from assistant.guard import OWN

from . import drafts
from .conversations import INVENTED

EVERY = 3600                                   # seconds between counting again
WEEK = datetime.timedelta(7)
SAMPLE = 5                                     # conversations to read each week, of each country and language
# When it is worth showing: a proposal, to be calibrated with real conversations. How many customers, except where it says something else
LEAST = {"unused": 10, "no_answer": 1, "unfair": 1, "promise": 1, "again": 3, "fault": 1, "confused": 3}      # unused: conversations that opened the topic
LITTLE = 20                                    # per cent of those that opened a topic: with fewer that rest on it, it is used little
GROWS = 1.5                                    # what somebody said that is not a problem comes back when there are this many times more
SAME, ALIKE = 2, .5                            # main words that two cases without an answer share, and which part of the shorter one they are
NOT_RULES = ("escalated", "stopped", "not_available", "autonomy", "ownership", *OWN)      # refused, but not by a rule of the content
ALLOWED = ("waiting", "running", "done", "failed", "unknown", "declined", "to_sign")      # the gate let the person do it, however it ended
GENERIC = "customer client user person ask asks asked want wants wanted need needs know like would could can cannot say says said tell question request information help please explain explanation find found get chat assistant answer answers account bank happen happens thing way also one says understand understood reader what when how why whether"


# ---- One conversation

def read(events, topic_of):
    """What happened with each topic and each piece in a conversation, from its events in order. Keys: "topic:<id>" and "<kind>:<id>".
    `again`: they asked about it once more after an answer. `confused`: it was opened, and the reply rested on another one: {first: (the other one, event)}."""
    r = {"opened": {}, "used": set(), "answered": {}, "again": {}, "confused": {}, "actions": set(), "said": False, "replied": False, "handed": False}
    seen, turn, said = {}, [], None
    for e in events:
        kind = e["kind"]
        if kind == "said":
            said, turn, r["said"] = e, [], True
        elif kind == "topic" and e["cards"]:
            seen[e["topic"]] = {*e["cards"], e["topic"]}
            for key in (f"topic:{e['topic']}", *(f"card:{c}" for c in e["cards"])):
                r["opened"].setdefault(key, (e, said))
            if not e["given"]:
                turn.append(e["topic"])
        elif kind == "handover":
            r["handed"] = True
        elif kind in ("decision", "done"):
            r["actions"].add(f"action:{e['action']}")
        elif kind == "reply" and e["answers"]:
            used, ids = e["used"] or [], {u["id"] for u in e["used"] or []}
            own = {t for t in (topic_of(u["kind"], u["id"]) for u in used) if t}
            rests = own or {t for t, cards in seen.items() if ids & cards}
            about = {f"topic:{t}" for t in rests or e["looked"] or []} | {f"card:{i}" for i in ids}
            r["used"] |= {f"topic:{t}" for t in rests} | {f"card:{i}" for i in ids}
            if rests and turn and turn[0] not in rests:
                r["confused"].setdefault(turn[0], (sorted(rests)[0], e, said))
            if e["question"]:
                continue      # it asks for something: it is not an answer yet
            r["replied"] = True
            for key in about:
                if said and key in r["answered"] and said["id"] > r["answered"][key]["id"]:
                    r["again"].setdefault(key, (e, said))
                r["answered"][key] = e
    return r


EVENTS = """select e.id, e.conversation, e.at, e.body->>'kind' as kind, e.body->>'topic' as topic, e.body->'cards' as cards, coalesce(e.body->>'given', '') = 'true' as given, e.body->'used' as used, e.body->'looked' as looked,
                   e.body->>'question' as question, e.body->>'action' as action, coalesce(e.body->>'reply', '') <> '' or jsonb_path_exists(e.body, '$.results[*]') as answers
            from event e join conversation c on c.id = e.conversation where {where} and e.body->>'kind' in ('said', 'topic', 'reply', 'handover', 'decision', 'done') order by e.conversation, e.id"""


def talks(c, where, *values):
    """The conversations of `where` with their events, one at a time: there may be too many to have them all in memory."""
    with c.cursor(name="talks") as cur:
        cur.itersize = 5000
        cur.execute(EVENTS.format(where=where), values)
        key, mine = None, []
        for e in cur:
            if e["conversation"] != key:
                if mine:
                    yield key, mine
                key, mine = e["conversation"], []
            mine.append(e)
        if mine:
            yield key, mine


def of_cards(cards):
    """The topic of a piece, or nothing if it is in several."""
    def topic_of(kind, id):
        if kind == "topic":
            return id
        card = cards["article"].get(id) if kind == "article" else None
        return drafts._topic_of(card) if card else None
    return topic_of


# ---- What is seen in all of them

class Found:
    """What makes one row: the same kind, country and piece. Each conversation once."""

    def __init__(self, kind, market, department, mark, pieces=(), **facts):
        self.kind, self.market, self.department, self.mark, self.pieces, self.facts, self.all = kind, market or "", department or "", mark, list(pieces), facts, {}
        self.counts = collections.defaultdict(list)      # name: [(when, who)], for the other figures

    def add(self, talk, said, at, **more):
        self.all[talk["number"]] = {"number": talk["number"], "who": talk["who"], "language": talk["language"], "said": said or 0, "at": at, **more}


    def after(self, since):
        """Only what came later than that, or nothing if it is not enough."""
        if not since:
            return self
        f = Found(self.kind, self.market, self.department, self.mark, self.pieces, **self.facts)
        f.all = {n: x for n, x in self.all.items() if x["at"] > since}
        f.counts.update({k: [x for x in v if x[0] > since] for k, v in self.counts.items()})
        f.all = f.all if enough(f) else {}
        return f


def enough(f):
    """What is less than this is not a signal."""
    if f.kind == "unused":
        opened = len(f.counts["opened"])
        return opened >= LEAST["unused"] and len(f.counts["used"]) * 100 <= LITTLE * opened
    return len({x["who"] for x in f.all.values()}) >= LEAST[f.kind]


class Seen:
    """The signals of a company, before looking at what somebody decided about them."""

    def __init__(self, db, company, invented=False):
        self.db, self.company, self.space, self.now = db, company, company + (INVENTED if invented else ""), hours.clock()
        self.since, self.release = self.now - WEEK, drafts.active(db, company)
        self.documents, self.cards = drafts._cards(db, self.release)
        self.found, self.talks, self.read = {}, {}, {}
        for r in db.all("""select id, number, started, last_at, session->>'customer' as customer, session->>'market' as market, session->>'language' as language from conversation
                           where space = %s and not test and session->>'agent' is null and last_at >= %s""", self.space, self.now - 2 * WEEK):
            self.talks[r["id"]] = {**r, "who": r["customer"] or f"#{r['number']}"}      # nobody knows whether two visitors are the same person
        self.of_topics()
        self.unfair()
        self.promises()
        self.faults()
        self.no_answer = self.without_answer()
        self.found = {k: f for k, f in self.found.items() if enough(f)}

    def dep(self, kind, id):
        card = self.cards.get(kind, {}).get(id) or (self.cards["concept"].get(id) if kind == "topic" else None)
        return card["_dep"] if card else ""

    def one(self, kind, market, mark, department, pieces, **facts):
        return self.found.setdefault((kind, market or "", mark), Found(kind, market, department, mark, pieces, **facts))

    def of_topics(self):
        """What the replies rest on: topics that are opened and not used, that are opened by mistake, and about which they ask again."""
        topic_of = of_cards(self.cards)
        with self.db.tx() as c:
            for key, events in talks(c, "c.space = %s and not c.test and c.session->>'agent' is null and c.last_at >= %s", self.space, self.now - 2 * WEEK):
                t = self.talks.get(key)
                if not t:      # it has just begun
                    continue
                got = read(events, topic_of)
                for name, (e, said) in got["opened"].items():
                    if name.startswith("topic:") and e["at"] >= self.since and got["replied"] and name[6:] not in got["confused"]:
                        topic = name[6:]
                        f = self.one("unused", t["market"], name, self.dep("topic", topic), [{"kind": "topic", "id": topic}])
                        f.counts["opened"].append((e["at"], t["who"]))
                        if name in got["used"]:
                            f.counts["used"].append((e["at"], t["who"]))
                        else:
                            f.add(t, said and said["id"], e["at"])
                for name, e in got["answered"].items():
                    if name.startswith("topic:") and e["at"] >= self.since:
                        topic = name[6:]
                        f = self.one("again", t["market"], name, self.dep("topic", topic), [{"kind": "topic", "id": topic}])
                        f.counts["answered"].append((e["at"], t["who"]))
                        if name in got["again"] and got["again"][name][0]["at"] >= self.since:
                            f.add(t, got["again"][name][1]["id"], got["again"][name][0]["at"])
                for topic, (other, e, said) in got["confused"].items():
                    if e["at"] >= self.since:
                        self.one("confused", t["market"], f"topic:{topic}", self.dep("topic", topic), [{"kind": "topic", "id": topic}]).add(t, said and said["id"], e["at"], other=other)
                self.read[key] = {k: got[k] for k in ("said", "replied", "handed", "actions")} | {"topics": {k for k in got["opened"] if k.startswith("topic:")}}

    BEFORE = "(select max(s.id) from event s where s.conversation = c.id and s.body->>'kind' = 'said' and s.id < {id})"
    TALK = "c.number, c.session->>'market' as market, c.session->>'language' as language, coalesce(c.session->>'customer', '#' || c.number) as who"
    REAL = "c.space = %s and not c.test and c.session->>'agent' is null"

    def unfair(self):
        """What a rule refused and the gate then let a person do."""
        for r in self.db.all(f"""select distinct on (c.id, a.action) {self.TALK}, a.action, a.at, e.body->>'rule' as rule, {self.BEFORE.format(id='e.id')} as said
                                 from case_action a join support_case s on s.id = a.case_id join conversation c on c.id = s.conversation join event e on e.conversation = c.id
                                 where {self.REAL} and a.at >= %s and a.state = any(%s) and e.at <= a.at and e.body->>'kind' = 'decision' and e.body->>'result' = 'denied' and e.body->>'by' is null
                                   and e.body->>'action' = a.action and not e.body->>'rule' = any(%s) order by c.id, a.action, e.id desc""", self.space, self.since, list(ALLOWED), list(NOT_RULES)):
            pieces = [{"kind": "policy", "id": r["rule"]}] if r["rule"] in self.cards["policy"] else []
            self.one("unfair", r["market"], f"action:{r['action']} {r['rule']}", self.dep("action", r["action"]), [*pieces, {"kind": "action", "id": r["action"]}], rule=r["rule"]).add(r, r["said"], r["at"])

    def promises(self):
        tracing.check_promises(self.db, self.now, self.space)
        for r in self.db.all(f"""select {self.TALK}, e.at, p.team, {self.BEFORE.format(id='e.id')} as said from promise_check p join event e on e.id = p.event join conversation c on c.id = e.conversation
                                 where {self.REAL} and not p.arrived and e.at >= %s order by e.id""", self.space, self.since):
            self.one("promise", r["market"], f"team:{r['team']}", r["team"], [{"kind": "department", "id": r["team"]}]).add(r, r["said"], r["at"])

    def faults(self):
        """The reports of the customers and of the human agents that nobody has decided on, by piece. The inbox has them by fault too."""
        for r in self.db.all(f"""select {self.TALK}, f.at, f.kind as fault, coalesce(x->>'kind', '') as piece, coalesce(x->>'id', '') as card, {self.BEFORE.format(id='coalesce(f.message, 9223372036854775807)')} as said
                                 from fault_report f join conversation c on c.id = f.conversation left join lateral jsonb_array_elements(f.cards) x on true
                                 where {self.REAL} and f.company = %s and f.state = 'open' and f.at >= %s
                                   and not exists (select 1 from fault_decision where report = f.id and kind = coalesce(x->>'kind', '') and card = coalesce(x->>'id', '')) order by f.id""", self.space, self.space, self.since):
            f = self.one("fault", r["market"], f"{r['piece']}:{r['card']}", self.dep(r["piece"], r["card"]), [{"kind": r["piece"], "id": r["card"]}] if r["card"] else [])
            f.add(r, r["said"], r["at"])
            f.counts[f"fault:{r['fault']}"].append((r["at"], r["who"]))

    def without_answer(self):
        """The cases that somebody got because there was no answer, with their main words. Without its details, which are deleted after some time, nothing can be said of one."""
        rows = self.db.all(f"""select distinct on (c.id) {self.TALK}, s.at, s.body->>'department' as department, s.body->>'summary_en' as summary,
                               (select max(e.id) from event e where e.conversation = c.id and e.body->>'kind' = 'said' and e.at <= s.at) as said
                               from support_case s join conversation c on c.id = s.conversation
                               where {self.REAL} and s.space = %s and s.at >= %s and s.body->>'reason' = 'no_answer' and c.forgotten is null order by c.id, s.at desc""", self.space, self.space, self.since)
        generic, *words = drafts._words(self.db, [GENERIC, *(r["summary"] or "" for r in rows)])
        return [{**r, "said": r["said"] or 0, "words": {w for w in found - generic if not w.isdigit()}} for r, found in sorted(zip(rows, words, strict=True), key=lambda x: x[0]["at"])]

    # ---- Solved without a person

    def figures(self):
        """By country and language. It is only known when seven days have passed without the customer coming back about the same thing."""
        markets, rows = self.documents["company"]["markets"], {}
        reported = {r["conversation"] for r in self.db.all("select distinct conversation from fault_report where company = %s", self.space)}
        later = collections.defaultdict(list)
        for key, t in self.talks.items():
            if t["customer"]:
                later[t["customer"]].append((t["started"], key))
        visitors, good = 0, collections.defaultdict(list)
        for key, t in self.talks.items():
            got = self.read.get(key)
            if not got or not got["said"] or not t["market"] or not tracing.ended(t["last_at"], self.now):
                continue
            if not t["customer"]:
                visitors += t["last_at"] < self.since
                continue
            row = rows.setdefault((t["market"], t["language"]), {"n": 0, "solved": 0, "soon": 0})
            if t["last_at"] > self.since:
                row["soon"] += 1
                continue
            about = got["topics"] | got["actions"]
            back = any(t["last_at"] < at <= t["last_at"] + WEEK and about & (self.read[k]["topics"] | self.read[k]["actions"]) for at, k in later[t["customer"]] if k != key and k in self.read)
            row["n"] += 1
            if got["replied"] and not got["handed"] and key not in reported and not back:
                row["solved"] += 1
                good[t["market"], t["language"]].append(t["number"])
        last = {(r["market"], r["language"]): r["at"] for r in self.db.all("""select session->>'market' as market, session->>'language' as language, max(last_at) as at from conversation
                 where space = %s and not test and session->>'agent' is null group by 1, 2""", self.space)}
        done = {r["conversation"] for r in self.db.all("select conversation from reading r join conversation c on c.number = r.conversation where r.what = 'solved' and c.space = %s", self.space)}
        wanted = [(m, x) for m, info in markets.items() for x in info["languages"]]
        return {"solved": [{"market": m, "language": x, "n": 0, "solved": 0, "soon": 0, **rows.get((m, x), {}), "last": last[m, x].isoformat() if (m, x) in last else None,
                            "sample": self.some([n for n in good[m, x] if n not in done])} for m, x in [*wanted, *sorted(k for k in rows if k not in wanted and k[0] in markets)]],
                "visitors": visitors, "said": self.replies()}

    def some(self, numbers):
        """Five by chance, the same ones all the week."""
        return pick(numbers, self.now)

    def replies(self):
        """Conversations of these days with replies that the model wrote, for whoever reads each language: {language: {market: [numbers]}}."""
        read_ = {r["conversation"] for r in self.db.all("select conversation from reading r join conversation c on c.number = r.conversation where r.what = 'said' and c.space = %s", self.space)}
        found = collections.defaultdict(lambda: collections.defaultdict(list))
        for key, t in self.talks.items():
            if t["last_at"] >= self.since and t["market"] and t["number"] not in read_ and self.read.get(key, {}).get("replied"):
                found[t["language"]][t["market"]].append(t["number"])
        return {x: {m: self.some(all_) for m, all_ in by.items()} for x, by in found.items()}


def week_of(now):
    return "-".join(map(str, now.isocalendar()[:2]))


def pick(numbers, now):
    return sorted(numbers, key=lambda n: hashlib.md5(f"{n} {week_of(now)}".encode()).hexdigest())[:SAMPLE]


# ---- What there was before, and what somebody decided

def _facts(f, all_):
    """The other figures of a group."""
    facts = {**f.facts, **{k: len(v) for k, v in f.counts.items()}}
    if f.kind == "confused" and all_:
        other, n = collections.Counter(x["other"] for x in all_).most_common(1)[0]
        facts |= {"instead": other, "times": n}
    return facts


def _in_order(all_, first):
    """The last one first, but the one that gave the group its name goes on giving it."""
    return sorted(all_, key=lambda x: (x["number"] != first, not x["said"], -x["at"].timestamp()))


def _put(c, group, company, invented, f, all_, words=()):
    """Writes a group: what is seen changes, and what somebody decided stays, unless there are many more or its change is published."""
    all_ = _in_order(all_, group and next(iter(group["conversations"]), None))
    affected = len({x["who"] for x in all_})
    values = (f.department, as_jsonb(f.pieces), sorted({x["language"] for x in all_ if x["language"]}), [x["number"] for x in all_], [x["said"] for x in all_], affected, as_jsonb(_facts(f, all_)), sorted(words))
    if not group:
        if all_:
            c.execute("""insert into signal_group (department, pieces, languages, conversations, events, affected, facts, words, company, invented, kind, market, mark, updated)
                         values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""", (*values, company, invented, f.kind, f.market, f.mark, hours.clock()))
        return
    back = group["state"] == "not_problem" and affected >= GROWS * max(1, group["affected_then"])
    c.execute("""update signal_group set department = %s, pieces = %s, languages = %s, conversations = %s, events = %s, affected = %s, facts = %s, words = %s, updated = %s, state = %s, back = back or %s,
                 revision = revision + %s where id = %s""", (*values, hours.clock(), "open" if back else group["state"], back, int(back), group["id"]))


def _drafts_ended(c, company, invented):
    """What was being fixed: if it is published, only what comes later counts, and if it is not going to be, it is to be looked at again."""
    for g in c.execute("""select g.id, g.draft, d.state, d.card, (select max(at) from publication where draft = d.id) as at from signal_group g left join draft d on d.id = g.draft
                          where g.company = %s and g.invented = %s and g.state = 'fixing' and (d.id is null or d.state in ('published', 'rejected', 'discarded')) for update of g""", (company, invented)).fetchall():
        published = g["state"] == "published"
        c.execute("update signal_group set state = 'open', revision = revision + 1, since = case when %s then coalesce(%s, now()) else since end, draft = case when %s then draft end where id = %s", (published, g["at"], published, g["id"]))
        if not published and g["draft"]:      # the phrases were for an article that will not be
            c.execute("""update phrase set state = 'removed' where company = %s and article = %s and state <> 'removed' and not exists (select 1 from piece_version where company = %s and kind = 'article' and card = %s)
                         and exists (select 1 from draft where id = %s and origin = 'signal')""", (company, g["card"], company, g["card"], g["draft"]))


def merge(c, company, invented, seen):
    """Puts what is seen now in the groups that there are."""
    _drafts_ended(c, company, invented)
    there = collections.defaultdict(list)
    for g in c.execute("select * from signal_group where company = %s and invented = %s order by divided desc, id for update", (company, invented)).fetchall():
        there[(g["kind"], g["market"], g["department"]) if g["kind"] == "no_answer" else (g["kind"], g["market"], g["mark"])].append(g)
    for key in {**seen.found, **{k: 0 for k in there if k[0] != "no_answer"}}:
        f, groups = seen.found.get(key), there.get(key, [])
        left = dict(f.all) if f else {}
        for g in groups:
            now = (f or Found(g["kind"], g["market"], g["department"], g["mark"], g["pieces"])).after(g["since"])
            mine = [left.pop(n) for n in g["conversations"] if n in left] if g["divided"] else list(left.values())      # what somebody took apart stays apart
            _put(c, g, company, invented, now, [x for x in mine if x["number"] in now.all])
            left = left if g["divided"] else {}
        if left and not any(not g["divided"] for g in groups):
            _put(c, None, company, invented, f, list(left.values()))
    _merge_words(c, company, invented, seen.no_answer, {k: v for k, v in there.items() if k[0] == "no_answer"})
    c.execute("delete from signal_group where company = %s and invented = %s and affected = 0 and state = 'open' and assigned is null and since is null", (company, invented))


def common(all_):
    """The words that say what a group is about: those of half of its cases."""
    n = collections.Counter(w for x in all_ for w in x["words"])
    return {w for w, k in n.items() if k * 2 >= len(all_)}


def _alike(words, group):
    both = len(words & group)
    return both / min(len(words), len(group)) if both >= min(SAME, len(words), len(group)) and both else 0


def _merge_words(c, company, invented, cases, there):
    """What nobody could answer has no piece: the cases of the same department and country go together if their summaries share their main words. A case stays in the group where it was."""
    places = collections.defaultdict(list)
    for x in cases:
        places["no_answer", x["market"] or "", x["department"] or ""].append(x)
    for key in {**places, **there}:
        groups = [{"row": g, "words": set(g["words"]), "all": []} for g in there.get(key, [])]
        was = {n: g for g in groups for n in g["row"]["conversations"]}
        rest = []
        for x in places.get(key, []):
            was[x["number"]]["all"].append(x) if x["number"] in was else rest.append(x)
        for g in groups:
            g["words"] = common(g["all"]) or g["words"]
        for x in rest:
            best = max(groups, key=lambda g: _alike(x["words"], g["words"]), default=None)
            if not best or _alike(x["words"], best["words"]) < ALIKE:
                best = {"row": None, "words": set(), "all": []}
                groups.append(best)
            best["all"].append(x)
            best["words"] = common(best["all"]) if len(best["all"]) < 50 or not len(best["all"]) % 50 else best["words"]
        for g in groups:
            f, row = Found("no_answer", key[1], key[2], ""), g["row"]
            _put(c, row, company, invented, f, [x for x in g["all"] if not row or not row["since"] or x["at"] > row["since"]], g["words"])


# ---- When

def mark(db, company, invented):
    """What there is now, in short. If it has not changed, there is nothing to count: nobody has written, nobody has decided and it is still the same day."""
    space = company + (INVENTED if invented else "")
    now = db.one("""select (select row(max(last_at), max(number)) from conversation where space = %s)::text as a, (select row(max(id), max(message)) from fault_report where company = %s)::text as b,
                    (select max(at) from fault_decision)::text as c, (select row(max(x.at), count(*)) from promise_check x join event e on e.id = x.event where e.space = %s and not x.arrived)::text as d,
                    (select row(max(at), max(ended), count(*)) from case_action)::text as e, (select row(max(at), count(*)) from support_case where space = %s)::text as f,
                    (select string_agg(d.id || d.state, ' ' order by d.id) from signal_group g join draft d on d.id = g.draft where g.company = %s) as g, (select max(id) from reading)::text as h,
                    (select count(*) from signal_group where company = %s and state = 'fixing' and draft is null) as i""", space, space, space, space, company, company)
    return hashlib.sha256(json.dumps([now, drafts.active(db, company), hours.clock().date().isoformat()], default=str).encode()).hexdigest()


def compute(db, company, invented=False, again=False):
    """Counts, if something has happened since the last time. Returns whether it did."""
    began, now = time.perf_counter(), hours.clock()
    tracing.check_promises(db, now, company + (INVENTED if invented else ""))
    what = mark(db, company, invented)
    last = db.one("select mark from signal_run where company = %s and invented = %s", company, invented)
    if last and last["mark"] == what and not again:
        db.run("update signal_run set at = %s where company = %s and invented = %s", now, company, invented)
        return False
    seen = Seen(db, company, invented)
    figures = seen.figures()
    with db.tx() as c:
        c.execute("select pg_advisory_xact_lock(7271, hashtext(%s))", (company,))      # two servers at once would write them twice
        merge(c, company, invented, seen)
    db.run("""insert into signal_run (company, invented, at, seconds, mark, figures) values (%s, %s, %s, %s, %s, %s)
              on conflict (company, invented) do update set (at, seconds, mark, figures) = (excluded.at, excluded.seconds, excluded.mark, excluded.figures)""", company, invented, now, time.perf_counter() - began, what, as_jsonb(figures))
    return True


_turn, _working, _failed = threading.Lock(), set(), set()      # by database, company and whether they are the invented ones


def later(db, company, invented=False):
    """In the background, if nobody is at it."""
    key = (db.url, company, invented)
    with _turn:
        if key in _working:
            return
        _working.add(key)
        _failed.discard(key)

    def go():
        try:
            compute(db, company, invented)
        except Exception:
            traceback.print_exc()
            _failed.add(key)
        finally:
            _working.discard(key)
    threading.Thread(target=go, daemon=True, name="signals").start()


def state(db, company, invented):
    """working or failed, or nothing."""
    key = (db.url, company, invented)
    return "working" if key in _working else "failed" if key in _failed else None


def any_invented(db, company):
    return bool(db.one("select 1 from conversation where space = %s limit 1", company + INVENTED))


def begin(db, stop=None):
    """In the background, while the server is open: at once and then every hour."""
    stop = stop or threading.Event()

    def go():
        while True:
            try:
                for r in db.all("select company from release where active and company not like '%%~check' order by company"):
                    for invented in (False, True):
                        if not invented or any_invented(db, r["company"]):
                            later(db, r["company"], invented)
            except Exception:       # the database may be down for a moment
                traceback.print_exc()
            if stop.wait(EVERY):
                return
    threading.Thread(target=go, daemon=True, name="quality").start()
    return stop


# ---- Before and after a change

AROUND = datetime.timedelta(14)


def around(db, company, kind, id, at):
    """What happened with a piece in the 14 days before and after a moment: [{days, opened, again, handed}], in customers. A conversation goes with the side where it opened the piece first."""
    key, now = f"topic:{id}" if kind == "topic" else f"card:{id}", hours.clock()
    ends = min(at + AROUND, now)
    _, cards = drafts._cards(db, drafts.active(db, company))
    where = """c.space = %s and not c.test and c.session->>'agent' is null and c.id in (select conversation from event where space = %s and at >= %s and at < %s and body->>'kind' = 'topic' and (body->>'topic' = %s or body->'cards' ? %s))"""
    sides = [{"opened": set(), "again": set(), "handed": set()} for _ in range(2)]
    who = functools.partial(db.one, "select coalesce(session->>'customer', '#' || number) as who from conversation where id = %s")
    with db.tx() as c:
        for conversation, events in talks(c, where, company, company, at - AROUND, ends, id, id):
            got = read(events, of_cards(cards))
            if key not in got["opened"]:
                continue
            first, person = got["opened"][key][0]["at"], who(conversation)["who"]
            if at - AROUND <= first < ends:
                side = sides[first >= at]
                side["opened"].add(person)
                if key in got["again"]:
                    side["again"].add(person)
                if got["handed"]:
                    side["handed"].add(person)
    return [{"days": days, **{k: len(v) for k, v in side.items()}} for side, days in zip(sides, (AROUND.days, max(0, (ends - at).days)), strict=True)]
