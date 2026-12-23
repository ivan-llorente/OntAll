"""Whether a draft improves what customers get: the same is asked with the draft and with what is published, and code counts.
Three answers: whether its topics are found, whether the others are still found, and what the chat says where the text changes.
A result belongs to a text: it counts while the draft says exactly what was tested."""
import collections
import concurrent.futures
import datetime
import functools
import hashlib
import json
import time
import uuid

import evaluate
import experiments
import items
import wording
from assistant import knowledge, loading, stops, texts
from assistant.agents import provider
from assistant.chat import Conversation, start
from assistant.db import as_jsonb
from assistant.knowledge import Company
from assistant.settings import setting
from assistant.systems import Systems

from . import drafts, finding, people, reserved, runs
from .content import READER, number, one_of, release_of, text, title
from .errors import Changed, Mistake

NEAR = 3                      # neighbouring topics for each one that changes
FEW = 6                       # with fewer phrases than these, a topic's figures say little
KEPT = "7 days"               # how long a result is used again instead of asking the same
CLEAR = 0.4                   # with more difference than this between two shares, a repeated phrase has changed. It is two of five
LONGEST = 2000                # letters of a note or an explanation
ODD = "The server did not understand what the page sent."
SAME = "Same as before: the description has not changed."


# ---- What the assistant would have in front

class Reading(Company):
    """Some cards as the customer's assistant would get them, made by the functions that build a release, but without saving it."""

    def __init__(self, documents, cards):
        self.model, self.info, self.languages = (documents[k] for k in ("model", "company", "languages"))
        self.cards = {kind: cards.get(kind, {}) for kind in [*self.model["types"], "escalation"]}
        self.rows, self.topic_of, self.words, self.places = {}, {}, {}, texts.places(self.languages)
        for m in self.info["markets"]:
            groups, self.topic_of[m], self.words[m] = collections.defaultdict(dict), {}, {}
            for _, _, kind, id, dep, topic, concepts, body, *words in sorted(loading.seen(self.model, cards, m, READER), key=lambda r: r[3]):
                groups[kind][id] = {**body.obj, "_dep": dep, "_concepts": concepts}
                if kind == "article":
                    self.topic_of[m][id] = topic
                if kind == "topic":
                    self.words[m][id] = " ".join(words)
            self.rows[m] = groups

    def group(self, market, assistant, kind):
        return self.rows[market][kind]

    def has_index(self, market, assistant):
        return len(self.rows[market]["topic"]) <= knowledge.INDEX_LIMIT

    def not_offered(self, market, assistant):
        return {kind: [x for _, x in sorted(self.cards[kind].items()) if market not in x.get("markets", [market]) and x.get("only", assistant) == assistant] for kind in ("product", "action")}

    def to_choose(self, market):
        """All that decides which topic it opens: the map and, if the topics are not in it, the words that find them."""
        return self.map(market, READER), None if self.has_index(market, READER) else self.words[market]

    def expected(self, phrase):
        """The topic that a phrase should open, or None if it cannot be asked with these cards."""
        m, topics = phrase["market"], self.rows.get(phrase["market"], {}).get("topic", {})
        topic = self.topic_of.get(m, {}).get(phrase["article"]) if phrase["article"] else phrase["topic"]
        return topic if topic in topics else None

    def topic_card(self, id):
        """A topic in the first country that has it."""
        return next((g["topic"][id] for g in self.rows.values() if id in g["topic"]), None)


@functools.lru_cache(maxsize=2)
def _published(db, release):
    return Reading(*drafts._cards(db, release))


def fingerprint(edits):
    """Of what a draft changes. Undoing an edit gives back the one that there was."""
    return hashlib.sha256(json.dumps(sorted([kind, id, e["op"], e["body"]] for (kind, id), e in edits.items()), sort_keys=True).encode()).hexdigest()[:16]


def versions(db, draft):
    """What there is to test: the draft or, while there are two wordings of a topic, version A and B. The last one is always the draft as it is."""
    documents, published = drafts._cards(db, drafts.active(db, draft["company"]))
    edits, a = drafts._edits(db, draft["id"]), drafts.alternative(db, draft["id"])
    all_ = [("A", drafts.with_alternative(edits, a), a), ("B", edits, None)] if a else [("", edits, None)]
    found = [{"name": name, "edits": e, "a": row, "content": fingerprint(e), "documents": drafts._papers(documents, e), "cards": drafts._with(published, e)} for name, e, row in all_]
    return found[1:] if a and found[0]["content"] == found[1]["content"] else found      # nobody has written B yet


# ---- What is asked

def _touched(old, new, edits):
    """The topics that an edit may change: itself, that of an article, or those tied to a concept, to the words for it, to a product or a department."""
    topics = {id: t for r in (old, *new) for g in r.rows.values() for id, t in g["topic"].items()}
    found = {}
    for (kind, id), e in edits.items():
        if kind == "topic":
            found[id] = True
        elif kind == "article":
            found |= {t: True for r in (old, *new) for m in r.topic_of.values() if (t := m.get(id))}
        elif kind == "department":
            found |= {k: True for k, t in topics.items() if t["_dep"] == id}
        elif kind in ("concept", "product", texts.KIND):
            concepts = {id} if kind == "concept" else {keys[1] for a in e["body"] if (keys := old.places.get(a)) and keys[0] == "words"} if kind == texts.KIND else {x["concept"] for x in (e["body"], e["before"]) if x}
            found |= {k: True for k, t in topics.items() if concepts & set(t["_concepts"])}
    return [t for t in found if t in topics]


def _neighbours(db, company, old, new, targets, markets):
    """The topics that could lose with the change, and why: those most like each one, and those that have opened by mistake."""
    everywhere = {m: {**old.rows[m]["topic"], **new[-1].rows[m]["topic"]} for m in markets}
    says, cards = {}, {}
    for m in markets:
        for id, t in everywhere[m].items():
            cards.setdefault(id, t)
            says.setdefault(id, f"{t['name']}. {t['covers']}. {(new[-1].words[m].get(id) or old.words[m].get(id))}")
    words = dict(zip(says, drafts._words(db, list(says.values())), strict=True))
    common, found = collections.Counter(w for all_ in words.values() for w in all_), {}
    for t in (t for t in targets if t in cards):
        there = {k for m in markets if t in everywhere[m] for k in everywhere[m]} - set(targets)
        like = {k: (len(set(cards[t]["_concepts"]) & set(cards[k]["_concepts"])), sum(1 / common[w] for w in words[t] & words[k])) for k in there}
        for k in sorted((k for k in there if any(like[k])), key=lambda k: (-like[k][0], -like[k][1], k))[:NEAR]:
            found.setdefault(k, "concepts" if like[k][0] else "words")
    for r in db.all("""select t, count(*) as n from finding_result r join finding_run f on f.id = r.run, unnest(r.opened) t
                       where f.company = %s and r.expected = any(%s) and r.error is null and not r.expected = any(r.opened) and cardinality(r.opened) < %s and r.from_run is null
                       group by t order by n desc, t""", company, targets, finding.TOO_MANY):
        if r["t"] in cards and r["t"] not in targets:
            found[r["t"]] = "mistake"
    return found


def _answers(old, new, edits, phrases, customers, now):
    """One question for each changed article and each country where what it says changes. The one that a customer would ask, or its own.
    `now`: the article of each phrase with the draft. One that goes keeps those that it had."""
    found, left = [], {id for g in new.rows.values() for id in g["article"]}
    for id in [id for kind, id in edits if kind == "article"]:
        for m, info in old.info["markets"].items():
            a, b = (r.rows[m]["article"].get(id) for r in (old, new))
            if m not in customers or [x and (x["answer"], x["questions"]) for x in (a, b)] in ([None, None], [a and (a["answer"], a["questions"])] * 2):
                continue
            own = [p for p in phrases if (now[p["id"]] if id in left else p["article"]) == id and p["market"] == m and p["language"] == info["main"]]
            asked = min(own, key=lambda p: (p["origin"] != "person", p["id"]), default=None)
            english = "en" if "en" in old.languages["languages"] else info["main"]       # the articles are written in English
            found.append({"article": id, "market": m, "department": (b or a)["_dep"], "asked": asked["text"] if asked else (b or a)["questions"][0], "language": asked["language"] if asked else english})
    return found


def to_ask(db, draft, all_, extra=()):
    """What a test of these versions needs, without asking anything: topics, phrases for each content and answers."""
    company, old = draft["company"], _published(db, drafts.active(db, draft["company"]))
    new, customers = [Reading(v["documents"], v["cards"]) for v in all_], finding.customers(draft["company"])
    edits = {k: e for v in all_ for k, e in v["edits"].items()}
    kept = [p for p in db.all("select * from phrase where company = %s and state = 'kept' order by id", company) if p["market"] in customers]
    markets = [m for m in old.info["markets"] if any(old.to_choose(m) != r.to_choose(m) for r in new)]
    steps = items.steps(db, draft["id"])
    now = {p["id"]: items.followed(steps, "phrases", p["id"], p["article"]) for p in kept}
    places = {p["id"]: [old.expected(p), *(r.expected({**p, "article": now[p["id"]]}) for r in new)] for p in kept}
    targets = _touched(old, new, edits)
    changes = {p["id"] for p in kept if p["market"] in markets or len(set(places[p["id"]])) > 1}      # where nothing changes in what it has to choose with, it would choose the same
    plan = {"old": old, "new": new, "targets": [], "near": {}, "found": [], "others": [], "places": places, "answers": _answers(old, new[-1], edits, kept, customers, now), "markets": markets}
    if markets or any(set(places[id]) & set(targets) for id in changes):
        near = _neighbours(db, company, old, new, targets, markets)
        near |= {t: "added" for t in extra if t not in targets and t not in near}
        found = [p for p in kept if p["id"] in changes and set(places[p["id"]]) & set(targets)]
        there = {p["id"] for p in found}
        plan |= {"targets": targets, "near": near, "found": found, "others": [p for p in kept if p["id"] in changes and p["id"] not in there and set(places[p["id"]]) & set(near)]}
    return plan


# ---- What is known already, to not ask it twice

def _known_phrases(db, ids, where, value, engine, most):
    """The valid results of each phrase, the newest first."""
    found = collections.defaultdict(list)
    for r in db.all(f"""select r.* from finding_result r join finding_run f on f.id = r.run join phrase p on p.id = r.phrase and p.text = r.text
                        where {where} and f.model = %s and f.code = %s and r.phrase = any(%s) and r.error is null and r.from_run is null and r.at > now() - %s::interval
                        order by r.at desc, r.run desc, r.attempt desc""", *value, engine["model"], engine["code"], ids, KEPT):
        if len(found[r["phrase"]]) < most:
            found[r["phrase"]].append(r)
    return found


def _known_answers(db, side, where, value, engine, stops):
    rows = db.all(f"""select a.*, t.content, t.base_release from draft_answer a join draft_test t on t.id = a.test where {where} and t.model = %s and t.code = %s and coalesce((t.scope->>'stops')::boolean, false) = %s
                      and a.{side} is not null and not a.{side} ? 'error' and (a.{side}->>'at')::timestamptz > now() - %s::interval order by a.test""", *value, engine["model"], engine["code"], stops, KEPT)
    return {(r["article"], r["market"], r["language"], r["asked"]): r for r in rows}


def _engine():
    return {**provider(), "code": experiments.code_version()}


def lacks(db, plan, all_, base, engine, wanted, stops=False):
    """For what is published and for each version, what is known and which phrases and answers have to be asked."""
    phrases, sides = plan["found"] + plan["others"], []
    for n, v in enumerate([None, *all_]):
        mine = [{**p, "expected": e} for p in phrases if (e := plan["places"][p["id"]][n])]
        test, value = "t.content = %s and t.base_release = %s", (v and v["content"], base)
        where = ("f.release = %s", (base,)) if not v else ("f.id in (select t.after_run from draft_test t where " + test + ")", value)
        have = _known_phrases(db, [p["id"] for p in mine], *where, engine, wanted) if mine else {}
        said = _known_answers(db, *(("after", test, value) if v else ("before", "t.base_release = %s", (base,))), engine, stops) if plan["answers"] else {}
        said = {(a["article"], a["market"]): r for a in plan["answers"] if (r := said.get((a["article"], a["market"], a["language"], a["asked"])))}
        sides.append({"phrases": mine, "have": have, "said": said, "ask": [p for p in mine if not have.get(p["id"])], "say": [a for a in plan["answers"] if (a["article"], a["market"]) not in said]})
    return sides


def _doubtful(results):
    """Whether the valid results of a phrase, in both contents, do not all say the same."""
    return all(results) and len({finding.verdict(r) == "right" for side in results for r in side}) > 1


def _to_repeat(sides, n, wanted):
    """The phrases that change with the version `n`, or that change by themselves, and lack results."""
    old, new = sides[0]["have"], sides[n]["have"]
    return [p for p in sides[n]["phrases"] if _doubtful(both := [old.get(p["id"], []), new.get(p["id"], [])]) and min(map(len, both)) < wanted]


# ---- A run

def ask(company, market, words, model, heeds=False):
    """What the chat answers, from the beginning, with clean data of its own. What is stopped counts only if it is asked for: a draft is often the correction of something stopped."""
    space, now = f"draft-test-{uuid.uuid4().hex}", datetime.datetime.now(datetime.UTC).isoformat()
    try:
        loading.seed(company.db, company.folder, space)
        systems = Systems(company.db, company, space)
        key = start(systems, finding.customers(company.folder)[market])
        with Conversation(company.db, key, model(), companies=lambda *_: company, stopped=heeds) as chat:
            r = chat.send(words)
        if error := next((e["error"] for e in r["trace"] if e["kind"] == "error"), None):
            return {"error": str(error)[:500], "at": now}
        to = next((company.cards["department"][e["to"]]["name"] for e in r["trace"] if e["kind"] == "handover"), None)
        said = "\n\n".join(x for x in [*r["first"], *(x["text"] for x in r["results"]), r["reply"], *r["notices"], (r["question"] or {}).get("text")] if x)
        return {"text": said, "opened": experiments.opened(r["trace"]), "to": to, "asks": bool(r["question"]), "at": now,
                "language": evaluate.language_of(said, company.languages["languages"], model) if said else None}
    except Exception as failure:
        return {"error": f"{type(failure).__name__}: {failure}"[:500], "at": now}
    finally:
        loading.clear(company.db, space)


def facts(before, after, language):
    """What code sees in the new answer without judging whether it is better."""
    if not before or not after or "error" in before or "error" in after:
        return []
    gone, come = wording.lost(before["text"], after["text"]), wording.lost(after["text"], before["text"])
    return ([{"kind": "gone", "what": x} for x in gone] + [{"kind": "new", "what": x} for x in come]
            + ([{"kind": "language", "what": after["language"]}] if after["language"] and after["language"] != language else [])
            + ([{"kind": "to_person", "what": after["to"]}] if after["to"] and not before["to"] else [{"kind": "both_to_person"}] if after["to"] else [{"kind": "not_to_person"}] if before["to"] else [])
            + ([{"kind": "asks"}] if after["asks"] and not before["asks"] else []))


class Testing:
    """One test. What is done is kept, also if it is stopped, and the next test of the same text asks only for the rest."""

    def __init__(self, db, draft, all_, plan, sides, engine, base, releases, wanted, extra, stops=False, parallel=4):
        """sides: of `lacks`, first what is published and then each version. releases: those of the versions. stops: whether what is stopped counts."""
        self.stops = stops
        self.db, self.company, self.draft, self.wanted, self.parallel, self.engine, self.sides = db, draft["company"], draft["id"], wanted, parallel, engine, sides
        self.stopped, self.finished, self.done, self.repeats, self.again = False, False, 0, 0, set()
        self.planned = sum(len(s["ask"]) + len(s["say"]) for s in sides)
        labels = [f"Published, release {base}", *(f"Draft: {draft['title']}{f', version {v['name']}' if v['name'] else ''}" for v in all_)]
        for n, s in enumerate(sides):
            s |= {"company": release_of(db, self.company, [base, *releases][n]), "model": evaluate.Counted(engine), "talks": 0, "run": None, "got": {k: list(x) for k, x in s["have"].items()}}
            if s["phrases"]:
                s["run"] = finding.Finding(db, s["company"], s["phrases"], {"draft_test": True}, labels[n], draft["id"] if n else None, draft["revision"] if n else None)
        scope = {"targets": plan["targets"], "near": list(plan["near"].items()), "extra": list(extra), "found": [p["id"] for p in plan["found"]], "others": [p["id"] for p in plan["others"]],
                 "before": [p["id"] for p in sides[0]["phrases"]], "wanted": wanted, "stops": stops}
        with db.tx() as c:
            self.tests = [c.execute("""insert into draft_test (draft, revision, content, release, base_release, release_label, base_label, before_run, after_run, provider, model, code, scope)
                                       values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) returning id""",
                                    (draft["id"], draft["revision"], v["content"], release, base, label, labels[0], sides[0]["run"] and sides[0]["run"].id, s["run"] and s["run"].id,
                                     engine["provider"], engine["model"], engine["code"], as_jsonb({**scope, "after": [p["id"] for p in s["phrases"]]}))).fetchone()["id"]
                          for v, s, release, label in zip(all_, sides[1:], releases, labels[1:], strict=True)]
            for id, s in zip(self.tests, sides[1:], strict=True):
                for a in plan["answers"]:
                    self.copy_answer(c, id, a, *(x["said"].get((a["article"], a["market"])) for x in (sides[0], s)))
            for id, v, s in zip(self.tests, all_, sides[1:], strict=True):
                if not any(x["ask"] or x["say"] for x in (sides[0], s)):      # nothing is new in this version, so what was accepted still holds
                    c.execute("""update draft_test t set accepted_loss = o.accepted_loss, accepted_by = o.accepted_by, accepted_at = o.accepted_at from draft_test o
                                 where t.id = %s and o.id = (select max(id) from draft_test where draft = t.draft and content = %s and base_release = %s and id < t.id
                                 and coalesce((scope->>'stops')::boolean, false) = %s)""", (id, v["content"], base, stops))
            for s in sides:
                for earlier in s["have"].values():
                    for n, r in enumerate(earlier):
                        c.execute("insert into finding_result (run, phrase, attempt, text, expected, opened, calls, at, from_run) values (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
                                  (s["run"].id, r["phrase"], n + 1, r["text"], r["expected"], r["opened"], r["calls"], r["at"], r["run"]))

    @staticmethod
    def copy_answer(c, test, a, was, now):
        """The place of an answer in the test, with what is already known: `was`, a row with the published one, and `now`, one with that of the draft."""
        before, after = was and was["before"], now and now["after"]
        same = now if before and after and now["before"] == before else {"verdict": None, "note": "", "by": None, "at": None}      # what a person thought of these two answers still holds
        c.execute("""insert into draft_answer (test, article, market, language, asked, department, before, after, facts, verdict, note, by, at)
                     values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                  (test, a["article"], a["market"], a["language"], a["asked"], a["department"], before and as_jsonb(before), after and as_jsonb(after),
                   as_jsonb(facts(before, after, a["language"])), *(same[k] for k in ("verdict", "note", "by", "at"))))

    def patient(self, work):
        """Tries again if no answer came. Nothing if the run was stopped before."""
        for wait in (*evaluate.WAITS, None):
            if self.stopped:
                return None
            r = work()
            if not r.get("error") or wait is None:
                return r
            time.sleep(wait)

    def all(self, pool, jobs):
        going = {pool.submit(self.patient, work): keep for work, keep in jobs}
        for done in concurrent.futures.as_completed(going):
            if r := done.result():
                going[done](r)
                self.done += 1

    def phrase(self, s, p, attempt=1):
        def keep(r):
            s["run"].save(p, r, attempt)
            if not r["error"]:
                s["got"].setdefault(p["id"], []).append({**r, "expected": p["expected"]})
        return lambda: s["run"].one(p), keep

    def answer(self, n, a):
        s, side = self.sides[n], "after" if n else "before"

        def keep(r):
            s["talks"] += 1
            with self.db.tx() as c:
                for id in [self.tests[n - 1]] if n else self.tests:      # what is published is the same for every version
                    row = c.execute(f"update draft_answer set {side} = %s where test = %s and article = %s and market = %s returning before, after", (as_jsonb(r), id, a["article"], a["market"])).fetchone()
                    c.execute("update draft_answer set facts = %s where test = %s and article = %s and market = %s", (as_jsonb(facts(row["before"], row["after"], a["language"])), id, a["article"], a["market"]))
                self.count(c, n or len(self.tests))
        return lambda: ask(s["company"], a["market"], a["asked"], s["model"], self.stops), keep

    def count(self, c, n):
        """What the answers of a version have used. Those of what is published go with the last one, which is the draft as it is."""
        mine = [self.sides[n], *([self.sides[0]] if n == len(self.tests) else [])]
        used = sum((collections.Counter(s["model"].total()) for s in mine), collections.Counter())
        c.execute("update draft_test set used = %s, cost = %s where id = %s", (as_jsonb({**used, "talks": sum(s["talks"] for s in mine)}), evaluate.cost(self.engine["model"], used), self.tests[n - 1]))

    def run(self):
        found = [s for s in self.sides if s["run"]]
        try:
            for s in found:
                s["run"].begin()
            with concurrent.futures.ThreadPoolExecutor(self.parallel) as pool:
                self.all(pool, [self.phrase(s, p) for s in found for p in s["ask"]] + [self.answer(n, a) for n, s in enumerate(self.sides) for a in s["say"]])
                while jobs := self.repeated():      # repeating what is published for one version may show that it is not steady for the other
                    self.repeats += len(jobs)
                    self.all(pool, jobs)
            for id in self.tests:
                self.db.run("update draft_test set summary = %s, finished = now() where id = %s", as_jsonb(figures(report(self.db, id))), id)
            for s in found:
                self.db.run("update finding_run set finished = now() where id = %s", s["run"].id)
        finally:
            for s in found:
                s["run"].end()
            self.finished = True

    def repeated(self):
        """What to ask again: the phrases that do not say the same in both contents, until there are enough results of each one. Each one once, also if it fails."""
        if self.stopped:
            return []
        now, lack = [{**s, "have": s["got"]} for s in self.sides], set()
        for n in range(1, len(now)):
            for p in _to_repeat(now, n, self.wanted):
                lack |= {(n, p["id"]), (0, p["id"])}
        lack, jobs = lack - self.again, []
        self.again |= lack
        for n, s in enumerate(self.sides):
            for p in (p for p in s["phrases"] if (n, p["id"]) in lack):
                have = len(s["got"][p["id"]])
                jobs += [self.phrase(s, p, k + 1) for k in range(have, self.wanted)]
        return jobs


# ---- What came out

def _shown(results):
    """How many of the results of a phrase are right, and what it opens most often."""
    if not results:
        return None
    opened = collections.Counter(tuple(r["opened"]) for r in results).most_common(1)[0][0]
    return {"right": sum(finding.verdict(r) == "right" for r in results), "n": len(results), "opened": list(opened)}


def _reading(before, after):
    """better, worse, same or unclear. A single result that changes, or a small difference among several, says little."""
    if before["right"] / before["n"] == after["right"] / after["n"] in (0, 1):
        return "same"
    difference = after["right"] / after["n"] - before["right"] / before["n"]
    return "unclear" if min(before["n"], after["n"]) < 3 or abs(difference) <= CLEAR + 1e-9 else "better" if difference > 0 else "worse"


def _reserved(db, test):
    return reserved.texts(db, db.one("select d.company from draft_test t join draft d on d.id = t.draft where t.id = %s", test)["company"])


def report(db, id):
    """Everything about a test, with ids where the page needs names."""
    t = db.one("select *, coalesce((select cost from finding_run where id = after_run), 0) as phrases_cost from draft_test where id = %s", id)
    scope, got, reused = t["scope"], {"before": collections.defaultdict(list), "after": collections.defaultdict(list)}, []
    for r in db.all("select * from finding_result where run = any(%s) and error is null order by attempt", [x for x in (t["before_run"], t["after_run"]) if x]):
        side = "before" if r["run"] == t["before_run"] else "after"
        got[side][r["phrase"]].append(r)
        if side == "before":
            reused.append(r["at"] if r["from_run"] else None)
    phrases, missing, repeat, apart = {"found": [], "others": []}, 0, 0, _reserved(db, id)
    rows = {p["id"]: p for p in db.all("select id, text, language, market from phrase where id = any(%s)", scope["found"] + scope["others"])}
    for part, all_ in phrases.items():
        for k in scope[part]:
            before, after = (_shown(got[s][k]) for s in ("before", "after"))
            missing += (k in scope["before"] and not before) + (k in scope["after"] and not after)
            repeat += _doubtful([got["before"][k], got["after"][k]]) and min(before["n"], after["n"]) < scope["wanted"]
            one = next(iter(got["after"][k] + got["before"][k]), None)
            all_.append({**rows[k], **({"text": one["text"], "expected": one["expected"]} if one else {"expected": None}), "before": before, "after": after, "reads": _reading(before, after) if before and after else None})
            if (all_[-1]["market"], all_[-1]["language"], all_[-1]["text"].lower()) in apart:      # it was reserved after it was asked
                all_[-1] |= {"text": reserved.NAME, "expected": None, **{s: x and {**x, "opened": []} for s, x in (("before", before), ("after", after))}}
    answers = db.all("select * from draft_answer where test = %s order by article, market", id)
    for a in answers:
        if (a["market"], a["language"], a["asked"].lower()) in apart:
            a["asked"] = reserved.NAME
        missing += sum(not a[s] or "error" in a[s] for s in ("before", "after"))
        if a["before"]:
            at = datetime.datetime.fromisoformat(a["before"]["at"])
            reused.append(at if at < t["started"] else None)

    def well(all_, side):
        has = [p[side] for p in all_ if p[side]]
        return {"right": sum(x["right"] * 2 > x["n"] for x in has), "n": len(has)}
    parts = {k: {"before": well(all_, "before"), "after": well(all_, "after"), "phrases": all_, **{r: sum(p["reads"] == r for p in all_) for r in ("better", "worse", "unclear")}} for k, all_ in phrases.items()}
    return {**{k: t[k] for k in ("id", "revision", "content", "base_release", "base_label", "release_label", "model", "code", "accepted_loss", "accepted_by")}, **parts, "answers": answers, "missing": missing, "repeat": repeat,
            "at": t["started"].isoformat(), "ended": bool(t["finished"]), "targets": scope["targets"], "near": scope["near"], "extra": scope["extra"], "wanted": scope["wanted"], "stops": scope.get("stops", False),
            "published_at": min(reused).isoformat() if reused and all(reused) else None, "cost": None if t["cost"] is None and t["used"] else t["phrases_cost"] + (t["cost"] or 0),
            "losses": parts["found"]["worse"] + parts["others"]["worse"] + sum(a["verdict"] == "worse" for a in answers)}


def figures(r):
    """What is kept of a report, for whoever only needs the figures."""
    return {**{k: {x: v for x, v in r[k].items() if x != "phrases"} for k in ("found", "others")}, "answers": len(r["answers"]), "missing": r["missing"]}


def _last(db, draft, content=None):
    return db.one("select * from draft_test where draft = %s and (%s::text is null or content = %s) order by id desc limit 1", draft, content, content)


def _going(draft):
    now = runs.current(Testing)
    return now if now and now.draft == draft else None


def ready(db, draft):
    """Whether the test of a draft lets it be signed, and why not. A draft where there is nothing to test needs none."""
    row = db.one("select * from draft where id = %s", draft)
    all_ = versions(db, row)
    live = all_[-1]
    last, earlier = _last(db, draft, live["content"]), _last(db, draft)

    def no(state, reason):
        return {"ok": False, "state": state, "reasons": [reason]}
    if _going(draft):
        return no("running", "The draft is being tested now.")
    if not live["edits"]:
        return {"ok": True, "state": "unchanged", "reasons": []}
    if not last:
        plan = to_ask(db, row, all_)
        if not plan["found"] and not plan["others"] and not plan["answers"]:
            return {"ok": True, "state": "nothing", "reasons": []}
        return no("old", "You have changed the text after testing it. Test it again.") if earlier else no("untested", "The draft has not been tested.")
    r = report(db, last["id"])
    if r["base_release"] != drafts.active(db, row["company"]):
        return no("outdated", "The draft was compared with an earlier version. Test it again.")
    if r["stops"]:
        return no("stopped", "The last test counted what is stopped, so it does not say how the draft answers. Test it again without the stops.")
    if r["missing"] or r["repeat"] or not r["ended"]:
        return no("partial", "The test of the draft is not complete.")
    if r["losses"] and not r["accepted_loss"]:
        return no("worse", "Something gets worse. Try another wording, or explain why you accept the loss.")
    return {"ok": True, "state": "tested", "reasons": []}


# ---- What the page sends

def _draft(db, company, given, name="id"):
    id = given.get(name)
    row = db.one("select * from draft where company = %s and id = %s", company, id) if isinstance(id, int) and not isinstance(id, bool) else None
    if not row:
        raise Mistake("There is no such draft.", name)
    return row


def _open(draft):
    if draft["state"] in drafts.CLOSED:
        raise Mistake(drafts.CLOSED[draft["state"]])


def _extra(given, last):
    extra = given.get("extra_topics", last["scope"]["extra"] if last else [])
    if not isinstance(extra, list) or len(extra) > 50 or not all(isinstance(x, str) for x in extra):
        raise Mistake(ODD, "extra_topics")
    return list(dict.fromkeys(extra))


def _each(db, company, model):
    """About what a phrase and a whole conversation cost, by the last test with that model. None if it is not known."""
    row = db.one("""select t.cost / (t.used->>'talks')::int as each from draft_test t join draft d on d.id = t.draft
                    where d.company = %s and t.model = %s and t.cost > 0 and (t.used->>'talks')::int > 0 order by t.id desc limit 1""", company, model)
    talk = row and row["each"]
    if talk is None:
        first = evaluate.choices(experiments.history(db, company))[0]
        talk = None if first["guess"] else first["each"]
    return finding._price(db, company, model), talk


def _price(db, company, model, sides):
    phrase, talk = _each(db, company, model)
    n, m = (sum(len(s[k]) for s in sides) for k in ("ask", "say"))
    return None if n and phrase is None or m and talk is None else n * (phrase or 0) + m * (talk or 0)


def get(db, company, who, given):
    """What the panel "Does it improve?" shows. It never calls the model."""
    people.need(who, "read")
    draft = _draft(db, company, given)
    going, all_, last = _going(draft["id"]), versions(db, draft), _last(db, draft["id"])
    live, a, base = all_[-1], drafts.alternative(db, draft["id"]), drafts.active(db, company)
    info, engine, wanted = live["documents"]["company"], _engine(), setting(db, company, "tests.repeat_failure")
    found = drafts._problems(live["documents"], live["cards"], live["edits"], company) if live["edits"] else []
    can = finding._may(who, info) and draft["state"] not in drafts.CLOSED
    published = drafts._cards(db, base)[1]
    names = {id: t["name"] for r in (_published(db, base), Reading(live["documents"], live["cards"])) for g in r.rows.values() for id, t in g["topic"].items()}
    result = {"id": draft["id"], "revision": draft["revision"], "can": can, "engine": {k: engine[k] for k in ("model", "key", "ready")}, "busy": runs.busy(), "changed": bool(live["edits"]), "wanted": wanted,
              "problems": list(dict.fromkeys(p["text"] for p in found)), "plan": None, "versions": [], "earlier": None, "two": None, "try": [], "stopped": len(stops.active(db.all, company)),
              "run": {"planned": going.planned, "done": going.done, "repeats": going.repeats, "stopping": going.stopped} if going else None}

    def named(t):
        return {"id": t, "name": names.get(t, t)}

    def shown(row):
        r, languages = report(db, row["id"]), live["documents"]["languages"]["languages"]
        for part in ("found", "others"):
            for p in r[part]["phrases"]:
                p |= {"expected": p["expected"] and named(p["expected"]), "language": languages.get(p["language"], p["language"]), "market": info["markets"].get(p["market"], {}).get("name", p["market"])}
                for s in ("before", "after"):
                    if p[s]:
                        p[s]["opened"] = [named(t) for t in p[s]["opened"]]
        everybody = drafts._names(db, company)

        def card(id):
            return live["cards"]["article"].get(id) or published["article"].get(id)
        answers = [{"article": x["article"], "name": title("article", card(x["article"])) if card(x["article"]) else x["article"], "market": x["market"], "country": info["markets"][x["market"]]["name"],
                    "language": languages.get(x["language"], x["language"]), "asked": x["asked"], "before": x["before"], "after": x["after"], "facts": _said(x["facts"], languages),
                    "verdict": x["verdict"], "note": x["note"], "by": everybody.get(x["by"], x["by"]), "mark": can and people.may(who, "propose", x["department"], x["market"], "article")} for x in r["answers"]]
        return {**r, "answers": answers, "accepted_by": everybody.get(r["accepted_by"], r["accepted_by"]), "targets": [named(t) for t in r["targets"]], "near": [{**named(t), "why": why} for t, why in r["near"]],
                "outdated": r["base_release"] != base, "current": any(r["content"] == v["content"] for v in all_)}

    if a:
        result["two"] = {"card": a["card"], "name": a["body"]["name"], "a": f"{a['body']['name']}. {a['body']['covers']}", "written": len(all_) > 1,
                         "b": f"{b['name']}. {b['covers']}" if (b := live["cards"]["topic"].get(a["card"])) else None, "can": can and draft["state"] in drafts.OPEN and people.may(who, "propose", a["body"]["_dep"], kind="topic")}
    elif draft["state"] in drafts.OPEN and can:
        result["try"] = [{"id": id, "name": e["body"]["name"]} for (kind, id), e in live["edits"].items() if kind == "topic" and e["op"] == "put" and people.may(who, "propose", e["body"]["_dep"], kind="topic")]
    if going:
        return result
    result["versions"] = [{"name": v["name"] or ("B" if a and len(all_) > 1 else ""), "result": shown(row)} for v in all_ if (row := _last(db, draft["id"], v["content"]))] if live["edits"] or a else []
    if last and not result["versions"]:
        result["earlier"] = shown(last)
    if live["edits"] and not found:
        heeds = given.get("stops") is True
        plan = to_ask(db, draft, all_, extra := _extra(given, last))
        sides = lacks(db, plan, all_, base, engine, wanted, heeds)
        every = [p for p in db.all("select * from phrase where company = %s and state = 'kept'", company)]
        count = collections.Counter(plan["new"][-1].expected(p) or plan["old"].expected(p) for p in every)
        result["plan"] = {"stops": heeds, "again": bool(last) and last["scope"].get("stops", False) != heeds, "n": sum(len(s["ask"]) + len(s["say"]) for s in sides), "cost": _price(db, company, engine["model"], sides), "phrases": len(plan["found"]), "others": len(plan["others"]), "answers": len(plan["answers"]),
                          "repeat": len({p["id"] for n in range(1, len(sides)) for p in _to_repeat(sides, n, wanted)}), "why": None if plan["found"] or plan["others"] or plan["targets"] else SAME,
                          "targets": [named(t) for t in plan["targets"]], "near": [{**named(t), "why": why} for t, why in plan["near"].items()], "extra": extra,
                          "few": [{**named(t), "n": count[t]} for t in plan["targets"] if count[t] < FEW],
                          "more": sorted(({"id": t, "name": n} for t, n in names.items() if t not in plan["targets"] and t not in plan["near"]), key=lambda x: x["name"]) if plan["targets"] else []}
    return result


def _said(all_, languages):
    """The facts, in words."""
    return [{"gone": f"The new answer no longer says {f.get('what')}", "new": f"The new answer says {f.get('what')}, and the published one did not", "language": f"Answers in another language: {languages.get(f.get('what'), f.get('what'))}",
             "to_person": f"Passes the case to a person: {f.get('what')}", "both_to_person": "Both pass the case to a person", "not_to_person": "It no longer passes the case to a person", "asks": "Proposes to do something, and asks for confirmation"}[f["kind"]] for f in all_]


def run(db, company, who, given):
    """Asks the real model for what is not known yet, with the draft and with what is published."""
    draft = _draft(db, company, given)
    documents = drafts._cards(db, drafts.active(db, company))[0]
    finding._need(who, documents["company"])
    _open(draft)
    if number(given, "revision") != draft["revision"]:
        raise Changed("Somebody has changed this draft meanwhile. Look at it before you test it.", {"revision": draft["revision"]})
    if not (engine := _engine())["ready"]:
        raise Mistake(f"{engine['key']} is not set, so the model cannot be called.")
    if runs.busy():
        raise Mistake("Some tests are already running. Wait until they finish, or stop them.")
    all_, last, wanted, heeds = versions(db, draft), _last(db, draft["id"]), setting(db, company, "tests.repeat_failure"), given.get("stops") is True
    extra, other = _extra(given, last), bool(last) and last["scope"].get("stops", False) != heeds      # the last one did not count the same
    if not all_[-1]["edits"]:
        raise Mistake("Nothing has been changed yet, so there is nothing to test.")
    built = drafts.release_for(db, draft["id"])      # it says what is wrong if it cannot be tested
    base = db.one("select parent from release where id = %s", built)["parent"]
    releases = [drafts.release_for(db, draft["id"], v["a"]) if v["a"] else built for v in all_]
    plan = to_ask(db, draft, all_, extra)
    sides = lacks(db, plan, all_, base, engine, wanted, heeds)
    if base != drafts.active(db, company) or db.one("select revision from draft where id = %s", draft["id"])["revision"] != draft["revision"]:
        raise Changed("The content has just changed. Look at it and test it again.")
    if not any(s["ask"] or s["say"] for s in sides) and not any(_to_repeat(sides, n, wanted) for n in range(1, len(sides))) and not (other and any(s["phrases"] or s["said"] for s in sides)):
        raise Mistake("Everything has been asked already." if any(s["phrases"] or s["said"] for s in sides) else "There is nothing to test: what the draft changes does not move which topic opens or what an article says.")
    going = runs.begin(lambda: Testing(db, draft, all_, plan, sides, engine, base, releases, wanted, extra, heeds))
    with db.tx() as c:
        people.note(c, company, who, "tested a draft", "draft", draft["id"], {"tests": going.tests, "revision": draft["revision"], "conversations": going.planned})
    return {"ids": going.tests}


def stop(db, company, who, given):
    draft = _draft(db, company, given)
    finding._need(who, drafts._cards(db, drafts.active(db, company))[0]["company"])
    if going := _going(draft["id"]):
        going.stopped = True      # what is already asking finishes
    return {}


def _test(db, company, given):
    """The test that the page speaks about, if it is still of what the draft says."""
    id = given.get("test")
    row = db.one("select t.*, d.company from draft_test t join draft d on d.id = t.draft where d.company = %s and t.id = %s", company, id) if isinstance(id, int) and not isinstance(id, bool) else None
    if not row:
        raise Mistake("There is no such test.", "test")
    draft = _draft(db, company, {"id": row["draft"]})
    _open(draft)
    if _going(draft["id"]):
        raise Mistake("The draft is being tested now. Wait until it finishes.")
    if row["content"] not in [v["content"] for v in versions(db, draft)] or _last(db, draft["id"], row["content"])["id"] != row["id"]:
        raise Changed("The draft has changed. That result no longer counts.")
    return draft, row


def _note(given, name="note"):
    value = given.get(name) or ""
    if not isinstance(value, str) or len(value) > LONGEST:
        raise Mistake(f"That text is too long: {LONGEST:,} letters at most." if isinstance(value, str) else ODD, name)
    return drafts.clean(value, one_line=False)


def verdict(db, company, who, given):
    """What a person thinks of a new answer. Code only points things out."""
    draft, test = _test(db, company, given)
    article, market = text(given, "article"), text(given, "market")
    says, note = one_of(given, "verdict", ("better", "same", "worse"), ODD), _note(given)
    row = db.one("select * from draft_answer where test = %s and article = %s and market = %s", test["id"], article, market)
    if not row:
        raise Mistake("There is no such answer.", "article")
    people.need(who, "propose", row["department"], market, "article")
    if not says:
        raise Mistake("Say whether it is better, the same or worse.", "verdict")
    if not row["before"] or not row["after"] or "error" in row["before"] or "error" in row["after"]:
        raise Mistake("One of the two answers is missing. Repeat it first.")
    with db.tx() as c:
        c.execute("update draft_answer set verdict = %s, note = %s, by = %s, at = now() where test = %s and article = %s and market = %s", (says, note, who.id, test["id"], article, market))
        people.note(c, company, who, "compared an answer", "draft", draft["id"], {"test": test["id"], "article": article, "market": market, "verdict": says, "note": note})
    return get(db, company, who, {"id": draft["id"]})


def accept(db, company, who, given):
    """Why it goes on although something gets worse. Whoever signs sees it."""
    draft, test = _test(db, company, given)
    finding._need(who, drafts._cards(db, drafts.active(db, company))[0]["company"])
    why = _note(given, "text")
    if not why:
        raise Mistake("Explain why you accept it.", "text")
    if not report(db, test["id"])["losses"]:
        raise Mistake("Nothing gets worse in this test, so there is nothing to accept.")
    with db.tx() as c:
        c.execute("update draft_test set accepted_loss = %s, accepted_by = %s, accepted_at = now() where id = %s", (why, who.id, test["id"]))
        people.note(c, company, who, "accepted that something gets worse", "draft", draft["id"], {"test": test["id"], "why": why})
    return get(db, company, who, {"id": draft["id"]})


def two(db, company, who, given):
    """`do` try: keeps the wording of a topic as version A, and what is written from now on is B. `do` use: leaves only the one of `keep`, A or B."""
    do, keep = one_of(given, "do", ("try", "use"), ODD), one_of(given, "keep", ("A", "B"), ODD)
    with drafts._editing(db, company, given) as (c, draft):
        if draft["state"] in drafts.WAITING:
            raise Mistake("This draft is waiting for a signature. Withdraw the request first.")
        a, edits = drafts.alternative(db, draft["id"]), drafts._edits(db, draft["id"])
        card = text(given, "card") if do == "try" else a and a["card"]
        now, markets = edits.get(("topic", card)), drafts._cards(db, drafts.active(db, company))[0]["company"]["markets"]
        if do == "try":
            if a:
                raise Mistake("There are two wordings already. Choose one of them first.")
            if not now or now["op"] != "put":
                raise Mistake("Change the topic first. Then you can try another wording of it.", "card")
            people.need(who, "propose", now["body"]["_dep"], kind="topic")
            c.execute("insert into draft_alternative (draft, card, body, before, by) values (%s, %s, %s, %s, %s)", (draft["id"], card, as_jsonb(now["body"]), now["before"] and as_jsonb(now["before"]), who.id))
            people.note(c, company, who, "tried another wording", "draft", draft["id"], {"card": card})
        elif do == "use" and a and keep:
            people.need(who, "propose", a["body"]["_dep"], kind="topic")
            if keep == "A" and (not now or drafts.differing(now["body"], a["body"], markets)):
                drafts._save(c, who, draft, "topic", card, "put", a["body"], a["before"])
            c.execute("delete from draft_alternative where draft = %s", (draft["id"],))
            people.note(c, company, who, "chose a wording", "draft", draft["id"], {"card": card, "kept": keep, "the other": (now and now["body"]) if keep == "A" else a["body"]})
        else:
            raise Mistake("There are no two wordings to choose from." if do == "use" else ODD)
    return drafts.get(db, company, who, {"id": draft["id"], **({"page": given["page"]} if given.get("page") else {})})


CALLS = {"draft_test": run, "draft_test_stop": stop, "draft_test_get": get, "draft_verdict": verdict, "draft_accept_loss": accept, "draft_alternative": two}
