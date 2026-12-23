"""The full check, before a draft is signed: all the tests are asked several times with it and with what is published, to know that nothing gets worse anywhere.
A result belongs to a text: it counts while the draft says exactly what was checked. Passing it publishes nothing."""
import collections
import concurrent.futures
import hashlib
import json
import re

import evaluate
import experiments
import items
from assistant import loading
from assistant.db import as_jsonb
from assistant.settings import setting

from . import drafts, finding, people, reserved, risk, runs, testing
from .content import number, one_of, release_of, text
from .errors import Changed, Mistake, NotAllowed

# How a result is read. A proposal until there are real runs to measure it with
MOST = 10                     # times that a question is asked on each side when it does not come out the same
WORSE = 3                     # fewer passes out of 10 that count as getting worse, and more that count as improving
LOST = 0.05                   # with more than this share of answers that did not come, or could not be checked, there is no verdict

SIDES = ("before", "after")
LONGEST = 2000                # letters of a reason or a hint
COPIED = 4                    # words in a row of the question that a hint should not have
ODD = "The server did not understand what the page sent."
RULED = ("topic", "article", "concept", "product", "department")      # the kinds of piece whose topics are known. A change of any other may touch everything


# ---- Reading the results: lists of outcomes, in the order in which they were asked

def _share(outcomes):
    known = [x for x in outcomes if x in ("pass", "fail")]
    return known.count("pass") / len(known) if known else None


def _changes(before, after, repeat):
    """Whether a question comes out different in its first `repeat` times, so that it has to be asked more."""
    a, b = _share(before[:repeat]), _share(after[:repeat])
    return a is not None and b is not None and a != b


def lacks(before, after, there, repeat):
    """How many times it has to be asked now on each side. `there`: on which sides it can be asked. When this gives nothing, it is done."""
    first = [max(0, repeat - len(x)) if can else 0 for x, can in zip((before, after), there, strict=True)]
    return first if any(first) or not _changes(before, after, repeat) else [max(0, MOST - len(x)) for x in (before, after)]


def read(before, after, repeat):
    """worse, better, unclear or same. none: one of the sides gave nothing to compare."""
    if not _changes(before, after, repeat):
        return "none" if None in (_share(before[:repeat]), _share(after[:repeat])) else "same"
    tenths = round((_share(after[:MOST]) - _share(before[:MOST])) * 10, 6)
    return "worse" if tenths <= -WORSE else "better" if tenths >= WORSE else "unclear" if tenths else "same"


def _counted(outcomes):
    return {"pass": outcomes.count("pass"), "of": outcomes.count("pass") + outcomes.count("fail"), "lost": outcomes.count("error"), "there": "not_checked" not in outcomes}


# ---- What there is to check

def content_of(db, draft, edits):
    """A fingerprint of what the draft changes, also of which tests change article with it."""
    steps = items.steps(db, draft["id"])
    return testing.fingerprint(edits) + (f"-{hashlib.sha256(json.dumps(steps, sort_keys=True).encode()).hexdigest()[:8]}" if steps else "")


def _tests(db, company):
    return evaluate.everything(db, company) if company in loading.companies() else []


def _critical(marks):
    """Those that count: what the files propose does not, until an owner has reviewed it."""
    return {k: m["critical"] for k, m in marks.items() if m["critical"] and m["agreed_by"]}


def _level(db, draft, edits):
    last = testing._last(db, draft["id"], testing.fingerprint(edits)) if edits else None
    return risk.of_draft(db, draft, edits, testing.report(db, last["id"])["losses"] if last else 0)["risk"]


def _readings(db, draft, edits):
    """What is published and the draft, as the customer's assistant would get them."""
    documents, cards = drafts._cards(db, drafts.active(db, draft["company"]))
    return testing._published(db, drafts.active(db, draft["company"])), testing.Reading(drafts._papers(documents, edits), drafts._with(cards, edits))


def needed(db, draft, edits, level):
    """With medium and high risk, always. With low risk, only if it changes how things are found."""
    if not edits or level in ("medium", "high"):
        return bool(edits)
    old, new = _readings(db, draft, edits)
    return any(old.to_choose(m) != new.to_choose(m) for m in old.info["markets"])


def _can(reading, kind, item):
    """Whether those cards have the one that the test needs."""
    card = evaluate.needs(reading.model, kind, item)
    return not card or any(card[0] in reading.cards.get(k, {}) for k in card[1])


# ---- What is known already, to not ask it twice

def _of(db, experiment):
    """The answers of one side that can be used again, {(test, version): rows}. Each check begins with those that there were, so the last one has them all."""
    found = collections.defaultdict(list)
    for r in db.all("""select x.experiment, x.position, x.attempt, x.item, x.item_version, x.outcome from experiment_result x join experiment o on o.id = coalesce(x.from_experiment, x.experiment)
                       where x.experiment = %s and x.outcome in ('pass', 'fail') and o.started > now() - %s::interval order by x.position, x.attempt""", experiment, testing.KEPT) if experiment else []:
        found[r["item"], r["item_version"]].append(r)
    return found


def _between(db, company, was, now):
    """What changed between two releases, as the edits of a draft. None if it may touch everything."""
    if not db.one("select 1 from release where id = %s", was):
        return None
    (papers, old), (documents, new) = drafts._cards(db, was), drafts._cards(db, now)
    if papers != documents:
        return None
    edits = {(kind, id): {"op": "put" if id in new[kind] else "remove", "body": new[kind].get(id), "before": old[kind].get(id)}
             for kind in new for id in dict.fromkeys([*old[kind], *new[kind]]) if old[kind].get(id) != new[kind].get(id)}
    return edits


def _untouched(db, draft, edits, was, base, old, new):
    """Says whether a question keeps its results after something else was published: nothing that touches its topic has changed, neither there nor in the draft."""
    between = _between(db, draft["company"], was, base)
    if between is None or {kind for kind, _ in (*between, *edits)} - set(RULED):
        return lambda kind, item: False
    earlier = testing._published(db, was)
    touched = {*testing._touched(earlier, [old], between), *testing._touched(old, [new], edits)}

    def keeps(kind, item):
        topics = {t for r in (earlier, old, new) for m in r.topic_of.values() if kind == "questions" and (t := m.get(item.get("card")))}
        return bool(topics) and not topics & touched
    return keeps


def _known(db, draft, edits, content, base, old, new, engine):
    """For each test, the rows of each side that hold: ({(test, version): rows}, {...})."""
    def last(where, *values):
        return db.one(f"select c.* from full_check c join draft d on d.id = c.draft where d.company = %s and c.model = %s and c.code = %s and {where} order by c.id desc limit 1", draft["company"], engine["model"], engine["code"], *values)
    published, mine = last("c.against = %s", base), last("c.against = %s and c.content = %s", base, content)
    found = [_of(db, published and published["before_experiment"]), _of(db, mine and mine["after_experiment"])]
    earlier = None if mine else last("c.draft = %s and c.content = %s", draft["id"], content)
    if earlier:
        keeps, critical = _untouched(db, draft, edits, earlier["against"], base, old, new), _critical(items.marks(db, draft["company"]))
        tests = [(kind, x) for kind, x, _ in _tests(db, draft["company"]) if x["id"] not in critical and keeps(kind, x)]
        for side, experiment in zip(found, (earlier["before_experiment"], earlier["after_experiment"]), strict=True):
            rows = _of(db, experiment)
            for _, x in tests:
                side[x["id"], x["version"]] = side.get((x["id"], x["version"])) or rows.get((x["id"], x["version"]), [])
    return found


def _plan(db, draft, edits):
    """Each test with what is known of it and what has to be asked: how many conversations at least, and how many at most."""
    company, engine, repeat = draft["company"], testing._engine(), setting(db, draft["company"], "tests.repeat_check")
    base, (old, new), steps = drafts.active(db, company), _readings(db, draft, edits), items.steps(db, draft["id"])
    content = content_of(db, draft, edits)
    known, rows, least, most = _known(db, draft, edits, content, base, old, new, engine), [], 0, 0
    for kind, item, check in _tests(db, company):
        after = {**item, "card": items.followed(steps, "items", item["id"], item["card"])} if steps and "card" in item else item
        there = [_can(old, kind, item), _can(new, kind, after)]
        have = [side.get((item["id"], item["version"]), [])[:MOST] if can else [] for side, can in zip(known, there, strict=True)]
        said = [[r["outcome"] for r in x] for x in have]
        now = lacks(*said, there, repeat)
        least += sum(now)
        most += sum(now) if not all(there) or not sum(now) or min(map(len, said)) >= repeat else sum(MOST - len(x) for x in said)
        rows.append({"jobs": [(kind, item, check), (kind, after, check)], "there": there, "have": have})
    return {"engine": engine, "repeat": repeat, "base": base, "content": content, "tests": rows, "least": least, "most": most}


# ---- A run

class Checking:
    """One check, with an experiment for each side. What is done is kept, also if it is stopped, and the next check of the same text asks only for the rest."""

    def __init__(self, db, draft, plan, release, parallel=4):
        self.db, self.draft, self.plan, self.parallel, self.finished, self.done = db, draft["id"], plan, parallel, False, 0
        engine, self.repeat, tests = plan["engine"], plan["repeat"], plan["tests"]
        self.asking = [evaluate.Asking(db, release_of(db, draft["company"], r)) for r in (plan["base"], release)]
        self.planned, self.got = plan["least"], [[[r["outcome"] for r in side] for side in t["have"]] for t in tests]
        note = f"Full check of draft {draft['id']}: {draft['title']}"[:200]
        self.experiments = [experiments.begin(db, draft["company"], engine["provider"], engine["model"], a.company.release, len(tests), {}, note, self.repeat - 1, "check") for a in self.asking]
        last = db.one("select id from full_check where draft = %s and content = %s order by id desc limit 1", draft["id"], plan["content"])
        with db.tx() as c:
            self.id = c.execute("""insert into full_check (draft, revision, content, release, against, before_experiment, after_experiment, provider, model, code, repeat, items)
                                   values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) returning id""",
                                (draft["id"], draft["revision"], plan["content"], release, plan["base"], *self.experiments, engine["provider"], engine["model"], engine["code"], self.repeat,
                                 as_jsonb([[kind, x["id"], x["version"]] for t in tests for kind, x, _ in t["jobs"][:1]]))).fetchone()["id"]
            for n, t in enumerate(tests):
                for key, side in zip(self.experiments, t["have"], strict=True):
                    for attempt, r in enumerate(side, 1):
                        experiments.copy(c, key, n, attempt, r)
            # What a person said of a question still holds if nothing new is going to be asked about it
            same = [t["jobs"][0][1]["id"] for t in tests if not any(lacks(*([r["outcome"] for r in x] for x in t["have"]), t["there"], self.repeat))]
            for table, column in (("check_reason", "reason"), ("hint", "text")) if last else ():
                c.execute(f'insert into {table} ("check", item, {column}, by, at) select %s, item, {column}, by, at from {table} where "check" = %s and item = any(%s)', (self.id, last["id"], same))

    @property
    def stopped(self):
        return self.asking[0].stopped

    @stopped.setter
    def stopped(self, value):
        for a in self.asking:
            a.stopped = value

    def run(self):
        try:
            tests = list(enumerate(self.plan["tests"]))
            with concurrent.futures.ThreadPoolExecutor(self.parallel) as pool:
                self.ask(pool, [(n, side, 1) for n, t in tests for side in (0, 1) if not t["there"][side]] + self.left())
                more = self.left()      # what did not come out the same, up to ten times on both sides
                self.planned += len(more)
                self.ask(pool, more)
            for key in self.experiments:
                experiments.finish(self.db, key)
            check = self.db.one("select * from full_check where id = %s", self.id)
            rows = rows_of(self.db, check)
            found = verdict_of(self.db, check, rows)
            self.db.run("update full_check set finished = now(), verdict = %s, summary = %s where id = %s", {"partial": "incomplete"}.get(found["state"], found["state"]), as_jsonb(found["figures"]), self.id)
        finally:
            self.finished = True

    def left(self):
        """What has to be asked now, each question on both sides before the next time, so that a stopped check has about as much of each one."""
        jobs = [(n, side, len(self.got[n][side]) + k + 1) for n, t in enumerate(self.plan["tests"]) for side, many in enumerate(lacks(*self.got[n], t["there"], self.repeat)) for k in range(many)]
        return sorted(jobs, key=lambda x: x[2])

    def ask(self, pool, jobs):
        going = {pool.submit(self.asking[side].one, self.plan["tests"][n]["jobs"][side], attempt): (n, side) for n, side, attempt in jobs}
        for done in concurrent.futures.as_completed(going):
            if not (r := done.result()):
                continue
            n, side = going[done]
            asking = self.asking[side]
            experiments.add(self.db, self.experiments[side], n, r, asking.used(), asking.spent())
            if r["outcome"] == "not_checked":
                continue
            self.got[n][side].append(r["outcome"])
            self.done += 1
            used, costs = sum((collections.Counter({k: v for k, v in a.used().items() if k != "judge"}) for a in self.asking), collections.Counter()), [a.spent() for a in self.asking]
            self.db.run("update full_check set used = %s, cost = %s where id = %s", as_jsonb({**used, "talks": self.done}), None if None in costs else sum(costs), self.id)


# ---- What came out

def rows_of(db, check):
    """Each question of a check with what came out on each side and how it is read, with the marks that it has now."""
    company = db.one("select company from draft where id = %s", check["draft"])["company"]
    got, marks = {side: collections.defaultdict(list) for side in SIDES}, items.marks(db, company)
    for side in SIDES:
        for r in db.all("select position, outcome from experiment_result where experiment = %s order by position, attempt", check[f"{side}_experiment"]):
            got[side][r["position"]].append(r["outcome"])
    asked = {(r["id"], r["version"]): r for r in db.all("select id, version, kind, body from test_item where company = %s and id = any(%s)", company, [x[1] for x in check["items"]])}
    reasons, hints = ({r["item"]: r for r in db.all(f'select * from {table} where "check" = %s', check["id"])} for table in ("check_reason", "hint"))
    critical, found = _critical(marks), []
    for n, (kind, item, version) in enumerate(check["items"]):
        sides = [got[side][n] for side in SIDES]
        there = ["not_checked" not in x for x in sides]
        found.append({"position": n, "kind": kind, "item": item, "version": version, "body": (asked.get((item, version)) or {}).get("body"), "before": _counted(sides[0]), "after": _counted(sides[1]), "reads": read(*sides, check["repeat"]),
                      "left": sum(lacks(*sides, there, check["repeat"])), "asked": sum(MOST if _changes(*sides, check["repeat"]) else check["repeat"] for _ in SIDES),
                      "lost": sum(x.count("error") if can else check["repeat"] for x, can in zip(sides, there, strict=True)), "critical": critical.get(item), "reserved": bool(item in marks and marks[item]["reserved"]), "reason": reasons.get(item), "hint": hints.get(item)})
    return found


def _bad(r, blocks):
    """What a question does to the signature: it blocks it, it needs a reason, or nothing."""
    if r["critical"] and (r["reads"] in ("worse", "unclear") or r["reads"] == "none" and (r["before"]["there"] or r["after"]["there"])):
        return "block" if blocks else "reason"
    return "reason" if r["reads"] == "worse" else None


def verdict_of(db, check, rows):
    """{state, figures, needs}: whether the check lets the draft be signed, with the marks, the reasons and the settings of now."""
    company = db.one("select company from draft where id = %s", check["draft"])["company"]
    blocks = setting(db, company, "tests.critical_blocks")
    for r in rows:
        r["does"] = _bad(r, blocks)
    lost, asked = sum(r["lost"] for r in rows), sum(r["asked"] for r in rows)
    count = collections.Counter(r["reads"] for r in rows)
    figures = {**{k: count[k] for k in ("better", "same", "unclear", "worse", "none")}, "questions": len(rows), "lost": lost, "asked": asked, "reserved": sum(r["reserved"] and bool(r["does"]) for r in rows)}
    stops, asks = [r for r in rows if r["does"] == "block"], [r for r in rows if r["does"] == "reason" and not r["reason"]]
    state = "partial" if any(r["left"] for r in rows) or not all(check[f"{side}_experiment"] for side in SIDES) else "invalid" if lost > LOST * asked else "blocked" if stops else "reason" if asks else "ok"
    return {"state": state, "figures": figures, "blocks": len(stops), "asks": len(asks)}


def _last(db, draft, content=None):
    return db.one("select * from full_check where draft = %s and (%s::text is null or content = %s) order by id desc limit 1", draft, content, content)


def _going(draft):
    now = runs.current(Checking)
    return now if now and now.draft == draft else None


def _many(n, one, many=None):
    return f"{n} {one if n == 1 else many or one + 's'}"


def state_of(db, draft, edits, level):
    """How the check of a draft is now: {state, ok, reason, check, rows, ...}."""
    def said(state, reason="", ok=False, **more):
        return {"state": state, "ok": ok, "reason": reason, "check": None, "rows": [], "figures": None, "blocks": 0, "asks": 0, **more}
    if _going(draft["id"]):
        return said("running", "The full check is running now.")
    if not edits:
        return said("unchanged", ok=True)
    tests = _tests(db, draft["company"])
    if not tests:
        return said("nothing", ok=True)
    check = _last(db, draft["id"], content_of(db, draft, edits))
    if not check:
        earlier = _last(db, draft["id"])
        if not needed(db, draft, edits, level):
            return said("not_needed", ok=True)
        return said("old", "You have changed the text after the full check. Do it again.") if earlier else said("untested", "The full check has not been done.")
    now = {(kind, x["id"], x["version"]) for kind, x, _ in tests}
    rows = rows_of(db, check)
    if now <= {tuple(x) for x in check["items"]}:      # one that was withdrawn since says nothing any more
        rows = [r for r in rows if (r["kind"], r["item"], r["version"]) in now]
    found = {**verdict_of(db, check, rows), "check": check, "rows": rows}
    if check["against"] != drafts.active(db, draft["company"]):
        found["state"] = "outdated"
    elif not now <= {tuple(x) for x in check["items"]}:
        found["state"] = "tests"
    if found["state"] not in ("ok", "blocked", "reason") and not needed(db, draft, edits, level):
        return {**said("not_needed", ok=True), **{k: found[k] for k in ("check", "rows", "figures")}}
    reason = {"ok": "", "outdated": "Something else was published after the full check. Do it again: it only asks about what either change touches, and the critical questions.",
              "tests": "The test questions have changed after the full check. Do it again: it only asks for the new ones.", "partial": "The full check is not complete.",
              "invalid": f"The full check is not valid: more than {LOST:.0%} of its answers did not come or could not be checked. Repeat what has no result.",
              "blocked": f"{_many(found['blocks'], 'critical question gets', 'critical questions get')} worse in the full check, or {'is' if found['blocks'] == 1 else 'are'} not clear. No reason is enough: try another wording.",
              "reason": f"{_many(found['asks'], 'question gets', 'questions get')} worse in the full check. Say why you accept it, or try another wording."}[found["state"]]
    return said(found["state"], reason, found["state"] == "ok", **{k: found[k] for k in ("check", "rows", "figures", "blocks", "asks")})


def ready(db, draft, edits, level):
    """What signing asks for: whether it can be sent, and why not."""
    now = state_of(db, draft, edits, level)
    return {"ok": now["ok"], "state": now["state"], "reasons": [now["reason"]] if now["reason"] else []}


# ---- What each person gets

def _key(r):
    """How a reserved question is named to whoever may not read it. Its id would say what it is about."""
    return f"reserved-{r['position']}"


def _shown(r, masked, names, info, languages):
    said = {"before": r["before"], "after": r["after"], "reads": r["reads"], "does": r["does"], "reserved": r["reserved"], **{k: r[k] and {"text": r[k]["reason" if k == "reason" else "text"], "by": names.get(r[k]["by"], r[k]["by"])} for k in ("reason", "hint")}}
    if masked:
        return {**said, "item": _key(r), "hidden": True, "asked": None, "critical": "" if r["critical"] else None, "where": None}
    body = r["body"] or {}
    market = info["markets"].get(body.get("market") or names["customers"].get(body.get("customer")), {}).get("name")
    return {**said, "item": r["item"], "hidden": False, "asked": items.asked(body) if body else r["item"], "critical": items.CRITICAL.get(r["critical"]), "where": ", ".join(x for x in (market, languages.get(body.get("language"))) if x)}


ORDER = {"block": 0, "reason": 1, None: 2}
READS = ("worse", "unclear", "none", "better")


def _table(db, company, rows, hide):
    """The questions that do not come out the same, first what stops the signature."""
    documents = drafts._cards(db, drafts.active(db, company))[0]
    names = {**drafts._names(db, company), "customers": items.markets(company) if company in loading.companies() else {}}
    some = sorted((r for r in rows if r["reads"] != "same"), key=lambda r: (ORDER[r["does"]], READS.index(r["reads"]), r["position"]))
    return [_shown(r, r["reserved"] and hide, names, documents["company"], documents["languages"]["languages"]) for r in some]


def _heading(now, figures):
    if now["state"] == "ok":
        return f"It can be sent to be signed: {'nothing gets worse' if not figures['worse'] else 'what gets worse has its reason'}"
    if now["state"] == "blocked":
        worse = [r for r in now["rows"] if r["does"] == "block"]
        apart = "critical " if figures["worse"] > len(worse) else ""      # others get worse too, and those do not block
        return f"It cannot be sent to be signed yet: {_many(len(worse), f'{apart}question gets', f'{apart}questions get')} worse" if all(r["reads"] == "worse" for r in worse) else f"It cannot be sent to be signed yet: {_many(len(worse), 'critical question is', 'critical questions are')} not clear or {'gets' if len(worse) == 1 else 'get'} worse"
    if now["state"] == "reason":
        return f"It needs a reason: {_many(now['asks'], 'question gets', 'questions get')} worse"
    return {"not_needed": "This change does not need the full check", "nothing": "There are no tests to check it with", "unchanged": "Nothing has been changed yet", "running": "The full check is running"}.get(now["state"], "It cannot be sent to be signed yet")


def _price(db, company, model):
    """About what a conversation costs with that model, by its last run. None if it is not known."""
    found = next((m for m in evaluate.choices(experiments.history(db, company)) if m["model"] == model), None)
    return found["each"] if found and not found["guess"] else None


def _writes_hints(who, staff):
    """Quality. If a company has nobody with that permission, Risk."""
    return people.somewhere(who, "sign_test") or not any(people.somewhere(p, "sign_test") for p in staff) and people.somewhere(who, "sign_as_risk")


def get(db, company, who, given):
    """The page of the check. It never calls the model. `show`: a person who writes and may also read the reserved questions asks to see them, and it is noted."""
    people.need(who, "read")
    draft = testing._draft(db, company, given)
    edits, authors, staff, names = drafts._edits(db, draft["id"]), drafts.authors(db, draft["id"]), people.staff(db, company), drafts._names(db, company)
    now, open_, going, engine = state_of(db, draft, edits, _level(db, draft, edits)), draft["state"] in drafts.OPEN, _going(draft["id"]), testing._engine()
    mine, reads, hides = who.id in authors, reserved.sees(db, company, who), setting(db, company, "tests.hide_reserved")
    show = mine and reads and hides and given.get("show") is True
    hide, check, asks = hides and (not reads or mine and not show), now["check"], drafts.may_ask(who, draft, authors) and open_
    if show and check and any(r["reserved"] for r in now["rows"]) and not db.one("select 1 from record where person = %s and what = %s and about_id = %s and (body->>'check')::bigint = %s and company = %s", who.id, LOOKED, str(draft["id"]), check["id"], company):
        with db.tx() as c:
            people.note(c, company, who, LOOKED, "draft", draft["id"], {"check": check["id"]})
    problems = drafts._problems(*_papers(db, draft, edits), edits, company) if edits and open_ else []
    plan = _plan(db, draft, edits) if edits and open_ and not going and not problems and now["state"] not in ("nothing", "ok", "blocked", "reason") else None
    each = plan and _price(db, company, engine["model"])
    base = drafts.active(db, company)
    return {"id": draft["id"], "title": draft["title"], "revision": draft["revision"], "draft_state": draft["state"], "authors": [names.get(a, a) for a in sorted(authors)], "heading": _heading(now, now["figures"]), "state": now["state"], "ok": now["ok"], "reason": now["reason"],
            "release": check and check["release"], "against": check["against"] if check else base, "figures": now["figures"], "repeat": check["repeat"] if check else setting(db, company, "tests.repeat_check"), "questions": len(check["items"]) if check else len(_tests(db, company)), "most": MOST,
            "rows": _table(db, company, now["rows"], hide), "can": asks, "hints": _writes_hints(who, staff) and not mine and open_, "reserved": {"hidden": hide and any(r["reserved"] for r in now["rows"]), "own": mine and reads and hides, "shown": show},
            "experiments": check and [check["before_experiment"], check["after_experiment"]], "at": check and check["started"].isoformat(), "model": check and check["model"], "cost": check and check["cost"], "problems": list(dict.fromkeys(p["text"] for p in problems)),
            "plan": plan and {"least": plan["least"], "most": plan["most"], "costs": None if each is None else [plan["least"] * each, plan["most"] * each], "known": sum(len(x) for t in plan["tests"] for x in t["have"])},
            "engine": {k: engine[k] for k in ("model", "key", "ready")}, "busy": runs.busy(), "run": {"planned": going.planned, "done": going.done, "stopping": going.stopped} if going else None}


LOOKED = "looked at the reserved questions of a draft of their own"


def _papers(db, draft, edits):
    documents, cards = drafts._cards(db, drafts.active(db, draft["company"]))
    return drafts._papers(documents, edits), drafts._with(cards, edits)


def for_whoever_signs(db, draft, who, edits, authors):
    """The figures, what gets worse and why it is accepted. Nothing if the draft was not checked."""
    check = _last(db, draft["id"], content_of(db, draft, edits)) if edits else None
    if not check or not check["finished"]:
        return None
    rows = rows_of(db, check)
    found, company = verdict_of(db, check, rows), draft["company"]
    hide = setting(db, company, "tests.hide_reserved") and (not reserved.sees(db, company, who) or who.id in authors)
    return {"figures": found["figures"], "state": found["state"], "repeat": check["repeat"], "rows": [r for r in _table(db, company, rows, hide) if r["does"]], "at": check["started"].isoformat(), "model": check["model"], "against": check["against"], "experiments": [check["before_experiment"], check["after_experiment"]]}


# ---- What the page sends

def start(db, company, who, given):
    """Asks the real model all the tests, with the draft and with what is published."""
    draft = testing._draft(db, company, given)
    if not drafts.may_ask(who, draft, drafts.authors(db, draft["id"])):
        raise NotAllowed("Only somebody who has written this draft can check it.")
    testing._open(draft)
    if draft["state"] in drafts.WAITING:
        raise Mistake("This draft is waiting for a signature. Withdraw the request first.")
    if number(given, "revision") != draft["revision"]:
        raise Changed("Somebody has changed this draft meanwhile. Look at it before you check it.", {"revision": draft["revision"]})
    if not (engine := testing._engine())["ready"]:
        raise Mistake(f"{engine['key']} is not set, so the model cannot be called.")
    if runs.busy():
        raise Mistake("Some tests are already running. Wait until they finish, or stop them.")
    edits = drafts._edits(db, draft["id"])
    if not edits:
        raise Mistake("Nothing has been changed yet, so there is nothing to check.")
    if not _tests(db, company):
        raise Mistake("This company has no tests, so there is nothing to check it with.")
    if state_of(db, draft, edits, "high")["state"] in ("ok", "blocked", "reason"):
        raise Mistake("Everything has been asked already. The result only changes if the text or the tests do.")
    release = drafts.release_for(db, draft["id"])      # it says what is wrong if it cannot be tested
    plan = _plan(db, draft, edits)
    if db.one("select parent from release where id = %s", release)["parent"] != plan["base"] or db.one("select revision from draft where id = %s", draft["id"])["revision"] != draft["revision"]:
        raise Changed("The content has just changed. Look at it and check it again.")
    going = runs.begin(lambda: Checking(db, draft, plan, release))
    with db.tx() as c:
        people.note(c, company, who, "began the full check of a draft", "draft", draft["id"], {"check": going.id, "revision": draft["revision"], "conversations": [plan["least"], plan["most"]]})
    return {"id": going.id}


def stop(db, company, who, given):
    draft = testing._draft(db, company, given)
    if not drafts.may_ask(who, draft, drafts.authors(db, draft["id"])):
        raise NotAllowed(people.NO)
    if going := _going(draft["id"]):
        going.stopped = True      # what is already asking finishes
    return {}


def _question(db, company, who, given):
    """The draft, how its check is now and the question that the page speaks about, which has to be one that stops the signature."""
    draft = testing._draft(db, company, given)
    testing._open(draft)
    edits = drafts._edits(db, draft["id"])
    now, key, authors = state_of(db, draft, edits, "high"), text(given, "item"), drafts.authors(db, draft["id"])
    if now["state"] not in ("ok", "blocked", "reason"):
        raise Changed(now["reason"] or "That result no longer counts. Look at it again.")
    row = next((r for r in now["rows"] if key == _key(r) and r["reserved"] or key == r["item"] and not (r["reserved"] and item_hidden(db, company, who))), None)
    if not row:
        raise Mistake("There is no such question in this check.", "item")
    return draft, now, row, authors


def item_hidden(db, company, who):
    return not reserved.sees(db, company, who)


def _written(given, name, needed):
    value = given.get(name) or ""
    if not isinstance(value, str) or len(value) > LONGEST:
        raise Mistake(f"That is too long: {LONGEST:,} letters at most." if isinstance(value, str) else ODD, name)
    value = drafts.clean(value, one_line=False)
    if not value:
        raise Mistake(needed, name)
    return value


def reason(db, company, who, given):
    """Why a question that gets worse is accepted. Whoever signs reads it. For one that blocks, there is no reason that is enough."""
    draft, now, row, authors = _question(db, company, who, given)
    if not drafts.may_ask(who, draft, authors):
        raise NotAllowed("Only somebody who has written this draft can say why it is accepted.")
    if draft["state"] in drafts.WAITING:
        raise Mistake("This draft is waiting for a signature. Withdraw the request first.")
    if row["does"] == "block":
        raise Mistake("This question is critical: no reason is enough. Try another wording.", "item")
    if row["does"] != "reason":
        raise Mistake("This question does not get worse, so there is nothing to accept.", "item")
    why = _written(given, "reason", "Say why you accept it.")
    with db.tx() as c:
        c.execute("""insert into check_reason ("check", item, reason, by) values (%s, %s, %s, %s) on conflict ("check", item) do update set reason = excluded.reason, by = excluded.by, at = now()""", (now["check"]["id"], row["item"], why, who.id))
        people.note(c, company, who, "accepted that a question gets worse", "draft", draft["id"], {"check": now["check"]["id"], "question": _key(row) if row["reserved"] else row["item"], "why": why})
    return get(db, company, who, {"id": draft["id"], "show": given.get("show")})


def copied(hint, question):
    """The words in a row that a hint shares with the question, if they are enough to recognise it."""
    a, b = (re.findall(r"\w+", x.lower()) for x in (hint, question))
    there = {tuple(b[n:n + COPIED]) for n in range(len(b) - COPIED + 1)}
    return next((" ".join(a[n:n + COPIED]) for n in range(len(a) - COPIED + 1) if tuple(a[n:n + COPIED]) in there), None)


def hint(db, company, who, given):
    """What whoever writes gets of a reserved question, in words of Quality. It leaves the draft sent back. If the hint copies the question it warns; with `sure` it is sent, and the question stops being reserved."""
    draft, now, row, authors = _question(db, company, who, given)
    if not _writes_hints(who, people.staff(db, company)):
        raise NotAllowed("Only Quality can write a hint about a reserved question.")
    if who.id in authors:
        raise NotAllowed("You have written in this draft, so somebody else writes the hint.")
    if not row["reserved"] or not row["does"]:
        raise Mistake("A hint is for a reserved question that gets worse.", "item")
    if draft["state"] in drafts.WAITING:
        raise Mistake("This draft is waiting for a signature. Whoever signs it can send it back.")
    said = _written(given, "text", "Describe the problem without copying the question.")
    shared = copied(said, items.asked(row["body"]))
    other = next((words for _, _, asks in sorted(reserved.texts(db, company)) if (words := copied(said, asks)) and not copied(words, items.asked(row["body"]))), None)
    if other:      # sending it would give away one that is still reserved
        raise Mistake(f"Your hint copies another reserved question: “{other}”. Write it in another way.", "text")
    if shared and given.get("sure") is not True:
        return {"copies": shared}
    with db.tx() as c:
        c.execute("""insert into hint ("check", item, text, by) values (%s, %s, %s, %s) on conflict ("check", item) do update set text = excluded.text, by = excluded.by, at = now()""", (now["check"]["id"], row["item"], said, who.id))
        if not c.execute("update draft set state = 'returned', updated = now() where id = %s and state = any(%s) and revision = %s", (draft["id"], list(drafts.OPEN), draft["revision"])).rowcount:
            raise Changed("Somebody has changed this draft meanwhile. Look at it again.")
        if shared:
            items.mark(c, company, row["item"], who.id, reserved=False)
        people.note(c, company, who, "sent back a change with a hint", "draft", draft["id"], {"check": now["check"]["id"], "why": said})
        if shared:
            people.note(c, company, who, "stopped reserving a question", "test", row["item"], {})
    if shared:
        finding.questions(db, company)
    return get(db, company, who, {"id": draft["id"]})


def mark(db, company, who, given):
    """Marks a test as critical, with its reason, or as reserved."""
    key = text(given, "id")
    if not reserved.may_mark(who):
        raise NotAllowed("Only Quality and Risk can say which questions are critical or reserved.")
    if not db.one("select 1 from test_item where company = %s and id = %s", company, key):
        raise Mistake("There is no such test in this company.", "id")
    values = {}
    if "critical" in given:
        values["critical"] = one_of(given, "critical", items.CRITICAL, "There is no such reason.")
    if "reserved" in given:
        if not isinstance(given["reserved"], bool):
            raise Mistake(ODD, "reserved")
        values["reserved"] = given["reserved"]
    if not values:
        raise Mistake(ODD)
    with db.tx() as c:
        items.mark(c, company, key, who.id, **values)
        people.note(c, company, who, "marked a test", "test", key, values)
    if "reserved" in values:
        finding.questions(db, company)      # its phrase goes with it, or comes back
    return {"critical": values.get("critical"), "reserved": values.get("reserved")}


def agree(db, company, who, given):
    """An owner has reviewed the critical questions that the files propose. `ids`: those that they had in front."""
    asked = given.get("ids")
    if not isinstance(asked, list) or not all(isinstance(x, str) for x in asked):
        raise Mistake(ODD, "ids")
    if not people.somewhere(who, "sign_as_owner"):
        raise NotAllowed("Only an owner of a department can review the critical questions.")
    waiting = {k for k, m in items.marks(db, company).items() if m["critical"] and not m["agreed_by"]} - reserved.hidden(db, company, who)
    if not waiting or waiting != set(asked):
        raise Changed("The list has changed meanwhile. Look at it again.")
    with db.tx() as c:
        c.execute("update test_mark set agreed_by = %s, agreed_at = now() where company = %s and item = any(%s) and critical is not null and agreed_by is null", (who.id, company, sorted(waiting)))
        people.note(c, company, who, "reviewed the critical questions", "test", "critical", {"tests": sorted(waiting)})
    return {}


# ---- The list of each person

def last_hint(db, draft):
    """The hint with which a draft was sent back, unless somebody has sent it back later for something else."""
    return db.one("""select h.text, coalesce(p.name, h.by) as by, h.at::text as at from hint h join full_check c on c.id = h."check" join draft d on d.id = c.draft left join person p on p.company = d.company and p.id = h.by
                     where c.draft = %s and h.at > coalesce((select max(ended_at) from signature_request where draft = c.draft), '-infinity') order by h.at desc limit 1""", draft)


def returned(db, company, who):
    """The drafts of this person that were sent back with a hint."""
    for d in db.all("""select d.* from draft d where d.company = %s and d.state = 'returned' and (d.author = %s or exists (select 1 from draft_author where draft = d.id and person = %s)) order by d.id""", company, who.id, who.id):
        if said := last_hint(db, d["id"]):
            yield {"what": "hint", "id": d["id"], "title": d["title"], "risk": d["risk"], "state": "returned", "by": said["by"], "reason": said["text"], "at": said["at"], "kinds": sorted({k for k, _ in drafts._edits(db, d["id"])}), "markets": []}


def waiting(db, company, who):
    """The drafts where a reserved question gets worse and nobody has written a hint."""
    if not _writes_hints(who, people.staff(db, company)):
        return
    names = drafts._names(db, company)
    for d in db.all("select * from draft d where company = %s and state = any(%s) and exists (select 1 from full_check where draft = d.id and verdict in ('blocked', 'reason')) order by id", company, list(drafts.OPEN)):
        authors, edits = drafts.authors(db, d["id"]), drafts._edits(db, d["id"])
        now = state_of(db, d, edits, "high") if who.id not in authors else None
        n = now and sum(r["reserved"] and bool(r["does"]) and not r["hint"] for r in now["rows"])
        if n and now["state"] in ("ok", "blocked", "reason"):
            yield {"what": "check", "draft": d["id"], "title": d["title"], "n": n, "by": people.listed([names.get(a, a) for a in sorted(authors)] or ["the AI"]), "at": now["check"]["finished"].isoformat(), "kinds": sorted({k for k, _ in edits}), "markets": []}


CALLS = {"check_start": start, "check_stop": stop, "check_get": get, "check_reason": reason, "hint_save": hint, "item_mark": mark, "critical_agree": agree}
