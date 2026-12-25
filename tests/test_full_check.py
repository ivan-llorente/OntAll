"""The full check before signing: what is asked and how many times, how it is read, what it stops, and that nobody finds a reserved question. No real model is called."""
import json
import subprocess
import sys

import pytest
import yaml
from test_testing import BANK, FEES, NEW, SHOP, Draft, Model, until

import evaluate
import experiments
import items
import server
from assistant import loading
from desk import api, drafts, finding, full_check, people, reserved, runs, testing

TAX, CASH, LOAN, HOTEL = "tax-on-interest-es-es", "cash-free-es-es", "marea-amount-es-es", "hotel-hold-es-es"
GOOD = {TAX: "Un 19 %.", CASH: "Cuesta 1 €.", LOAN: "Hasta 30,000 €.", HOTEL: "En 30 days."}
FAIL = "No lo sé."


class Chat(Model):
    """`fails`: {(test, whether it has the draft): in which of its times it does not pass, or "all"}. An exception is a model that fails."""

    def __init__(self, tests):
        super().__init__()
        self.tests, self.fails, self.times = tests, {}, {}
        self.asks = {items.asked(x): k for k, x in tests.items()}
        self.opens = lambda asked, new: [tests[self.asks[asked]]["topic"]]
        self.replies = self.say

    def say(self, asked, new):
        key = (self.asks[asked], new)
        with self.lock:
            n = self.times[key] = self.times.get(key, 0) + 1
        wrong = self.fails.get(key, ())
        return wrong if isinstance(wrong, Exception) else FAIL if wrong == "all" or wrong != "all" and n in wrong else GOOD.get(key[0], "Un 19 %.")


@pytest.fixture
def desk(db, published, monkeypatch):
    """What the page can ask, as anybody of the staff, with four questions and drafts whose own test is done. At the end everything is as it was."""
    for name, value in (("ANTHROPIC_API_KEY", "not-a-key"), ("MODEL_PROVIDER", "anthropic")):
        monkeypatch.setenv(name, value)
    monkeypatch.delenv("MODEL_ID", raising=False)
    monkeypatch.setattr(evaluate, "WAITS", ())
    monkeypatch.setattr(testing, "ready", lambda db, draft: {"ok": True, "state": "tested", "reasons": []})
    last = {t: db.one(f"select coalesce(max(id), 0) as n from {t}")["n"] for t in ("draft", "experiment", "phrase")}
    marks, phrases, tests = db.all("select * from test_mark"), db.all("select id, state from phrase"), {(r["company"], r["id"], r["version"]) for r in db.all("select company, id, version from test_item")}
    every = evaluate.everything
    monkeypatch.setattr(evaluate, "everything", lambda db, company: [t for t in every(db, company) if company != BANK or t[1]["id"] in GOOD or t[1]["id"].startswith("mine-")])

    def ask(name, /, who="marta", company=BANK, status=200, **given):
        got, reply = api.answer(db, name, who, json.dumps({"company": company, **given}))
        assert got == status, reply
        return reply
    yield ask
    runs.stop()
    until(lambda: not runs.busy())
    db.run("update release set active = false where draft > %s", last["draft"])
    db.run("delete from release where draft > %s", last["draft"])
    for t in ("draft", "experiment"):
        db.run(f"delete from {t} where id > %s", last[t])
    db.run("delete from phrase where id > %s", last["phrase"])
    for p in phrases:
        db.run("update phrase set state = %s where id = %s and state <> %s", p["state"], p["id"], p["state"])
    db.run("delete from test_mark")
    for m in marks:
        db.run(f"insert into test_mark ({', '.join(m)}) values ({', '.join(['%s'] * len(m))})", *m.values())
    for r in db.all("select company, id, version from test_item"):
        if (r["company"], r["id"], r["version"]) not in tests:
            db.run("delete from test_item where company = %s and id = %s and version = %s", *r.values())


@pytest.fixture
def chat(db, desk, monkeypatch):
    topics = {r["id"]: r["topic"] for r in db.all("select s.id, s.topic from source_card s join release r on r.id = s.release and r.active and r.company = %s where s.kind = 'article'", BANK)}
    chat = Chat({x["id"]: {**x, "topic": topics[x["card"]]} for _, x in items.current(db, BANK) if x["id"] in GOOD})
    monkeypatch.setattr(evaluate, "make_model", chat.make)
    return chat


class Checked(Draft):
    def __init__(self, desk, **more):
        super().__init__(desk, **more)
        if self.page == {"kind": "topic", "card": FEES}:
            self.put(covers=NEW)

    def start(self, status=200, wait=True, who=None):
        reply = self.desk("check_start", who or self.who, status=status, id=self.id, revision=self.revision)
        if wait and status == 200:
            until(lambda: not runs.busy())
        return reply

    def page_of(self, who=None, **given):
        return self.desk("check_get", who or self.who, id=self.id, **given)

    def left(self):
        return self.desk("draft_risk", self.who, id=self.id)["left"]


def critical(desk, db):
    """An owner reviews what the files propose."""
    desk("critical_agree", "luis", ids=[k for k, m in items.marks(db, BANK).items() if m["critical"] and not m["agreed_by"]])


def reserve(desk, *tests):
    for x in tests:
        desk("item_mark", "lena", id=x, reserved=True)


def row(page, item):
    return next(r for r in page["rows"] if r["item"] == item)


# ---- How it is read

@pytest.mark.parametrize("before, after, reads", [
    ("ppp", "ppp", "same"), ("fff", "fff", "same"), ("ppf", "fpp", "same"), ("p" * 10, "ppfpfffppp", "worse"), ("p" * 10, "pfpppppfpf", "worse"), ("p" * 10, "fppppppppf", "unclear"), ("fppppppppp", "p" * 10, "unclear"),
    ("f" * 10, "ffpffffppf", "better"), ("eee", "ppp", "none"), ("n", "n", "none"), ("n", "ppp", "none"), ("epp", "ppp", "same"), ("pfpppppppp", "ppfppppppp", "same")])
def test_how_a_result_is_read(before, after, reads):
    names = {"p": "pass", "f": "fail", "e": "error", "n": "not_checked"}
    assert full_check.read([names[x] for x in before], [names[x] for x in after], 3) == reads


def test_what_is_asked_again():
    p, f = ["pass"], ["fail"]
    assert full_check.lacks([], [], [True, True], 3) == [3, 3] and full_check.lacks([], [], [False, True], 3) == [0, 3]
    assert full_check.lacks(p * 3, p * 3, [True, True], 3) == [0, 0]
    assert full_check.lacks(p * 3, p * 2 + f, [True, True], 3) == [7, 7] and full_check.lacks(p * 10, p * 2 + f, [True, True], 3) == [0, 7]
    assert full_check.lacks(p * 3, ["error"] * 3, [True, True], 3) == [0, 0], "there is nothing to compare, so it is not paid for again"


# ---- What it stops

def test_a_critical_one_that_gets_worse_blocks_and_no_reason_is_enough(db, desk, chat):
    critical(desk, db)
    chat.fails[TAX, True] = "all"
    draft = Checked(desk)
    assert draft.left() == ["The full check has not been done."]
    assert draft.page_of()["plan"]["least"] == 24 and draft.page_of()["plan"]["most"] == 80 and draft.page_of()["plan"]["costs"] is None
    draft.start()
    page = draft.page_of()
    assert page["heading"] == "It cannot be sent to be signed yet: 1 question gets worse" and page["state"] == "blocked"
    r = row(page, TAX)
    assert (r["critical"], r["reads"], r["does"], r["before"]["pass"], r["after"]["pass"], r["before"]["of"], r["after"]["of"]) == ("Taxes", "worse", "block", 10, 0, 10, 10)
    assert len(page["rows"]) == 1 and page["figures"]["same"] == 3
    assert chat.times[CASH, True] == chat.times[CASH, False] == 3, "what does not change is asked three times"
    assert "no reason is enough" in desk("check_reason", status=400, id=draft.id, item=TAX, reason="We accept it")["error"]
    assert "critical question gets worse" in draft.left()[0]
    assert "It cannot be sent yet" in desk("draft_ask", status=400, id=draft.id, revision=draft.revision, reason="Clearer")["error"]


def test_a_critical_one_that_is_not_clear_blocks_too(db, desk, chat):
    critical(desk, db)
    chat.fails[TAX, True] = (1,)
    draft = Checked(desk)
    draft.start()
    page = draft.page_of()
    assert row(page, TAX)["reads"] == "unclear" and row(page, TAX)["does"] == "block" and page["heading"].endswith("1 critical question is not clear or gets worse")


def test_what_the_files_propose_counts_once_an_owner_has_reviewed_it(db, desk, chat):
    chat.fails[TAX, True] = (1,)
    draft = Checked(desk)
    draft.start()
    assert draft.page_of()["state"] == "ok"
    waiting = [k for k, m in items.marks(db, BANK).items() if m["critical"]]
    desk("critical_agree", "lena", status=403, ids=waiting)
    desk("critical_agree", "luis", status=409, ids=waiting[1:])
    critical(desk, db)
    assert draft.page_of()["state"] == "blocked"
    desk("item_mark", "marta", status=403, id=TAX, critical=None)
    desk("item_mark", "lena", id=TAX, critical=None)
    assert draft.page_of()["state"] == "ok"
    desk("item_mark", "lena", status=400, id=TAX, critical="nice")
    desk("item_mark", "andres", id=TAX, critical="money")
    assert row(draft.page_of(), TAX)["critical"] == "Money"
    items.seed(db, BANK)
    assert items.marks(db, BANK)[TAX]["critical"] == "money", "the files do not change what somebody has marked"


def test_with_the_other_setting_a_critical_one_asks_for_a_reason(db, desk, chat, monkeypatch):
    critical(desk, db)
    real = full_check.setting
    monkeypatch.setattr(full_check, "setting", lambda db, company, key, *more: False if key == "tests.critical_blocks" else real(db, company, key, *more))
    chat.fails[TAX, True] = "all"
    draft = Checked(desk)
    draft.start()
    assert draft.page_of()["state"] == "reason"
    assert desk("check_reason", id=draft.id, item=TAX, reason="It is right")["state"] == "ok"


def test_a_normal_one_that_gets_worse_needs_a_reason_that_whoever_signs_reads(db, desk, chat):
    chat.fails[CASH, True] = "all"
    draft = Checked(desk)
    draft.start()
    page = draft.page_of()
    assert page["heading"] == "It needs a reason: 1 question gets worse" and row(page, CASH)["does"] == "reason"
    assert "Say why you accept it" in draft.left()[0]
    desk("check_reason", "luis", status=403, id=draft.id, item=CASH, reason="Fine")
    desk("check_reason", status=400, id=draft.id, item=CASH, reason="  ")
    desk("check_reason", status=400, id=draft.id, item=HOTEL, reason="Fine")
    page = desk("check_reason", id=draft.id, item=CASH, reason="The new text says less on purpose")
    assert page["ok"] and page["heading"] == "It can be sent to be signed: what gets worse has its reason" and draft.left() == []
    desk("draft_ask", id=draft.id, revision=draft.revision, reason="Clearer")
    seen = desk("review_get", "luis", draft=draft.id)["check"]
    assert seen["figures"]["worse"] == 1 and [(r["item"], r["reason"]["text"], r["reason"]["by"]) for r in seen["rows"]] == [(CASH, "The new text says less on purpose", "Marta Vidal")] or seen["rows"][0]["reason"]["text"] == "The new text says less on purpose"
    desk("check_start", status=400, id=draft.id, revision=draft.revision)


def test_nothing_gets_worse_and_publishing_is_still_for_somebody_else(db, desk, chat):
    draft = Checked(desk)
    draft.start()
    assert draft.page_of()["heading"] == "It can be sent to be signed: nothing gets worse" and draft.page_of()["rows"] == []
    assert db.one("select active from release where draft = %s", draft.id)["active"] is False
    assert "asked already" in draft.start(400)["error"]
    assert "Only somebody who has written" in draft.start(403, who="luis")["error"]


def test_a_question_that_changes_is_asked_ten_times_on_both_sides(desk, chat):
    chat.fails[LOAN, True] = (2,)
    draft = Checked(desk)
    draft.start()
    assert chat.times[LOAN, True] == chat.times[LOAN, False] == 10 and chat.times[HOTEL, True] == chat.times[HOTEL, False] == 3
    assert row(draft.page_of(), LOAN)["reads"] == "unclear" and draft.page_of()["ok"]


def test_with_too_many_errors_there_is_no_verdict_and_only_those_are_repeated(desk, chat):
    chat.fails[LOAN, True] = RuntimeError("busy")
    draft = Checked(desk)
    draft.start()
    page = draft.page_of()
    assert page["state"] == "invalid" and not page["ok"] and page["figures"]["lost"] == 3 and "more than 5%" in page["reason"]
    assert page["heading"] == "It cannot be sent to be signed yet" and page["plan"]["least"] == 3
    chat.fails.clear()
    before = dict(chat.times)
    draft.start()
    assert draft.page_of()["ok"] and {k for k in chat.times if chat.times[k] != before[k]} == {(LOAN, True)}


def test_an_edit_cancels_it_and_undoing_it_gives_it_back(desk, chat):
    draft = Checked(desk)
    draft.start()
    draft.put(covers=f"{NEW}, today")
    assert draft.page_of()["state"] == "old" and draft.left() == ["You have changed the text after the full check. Do it again."]
    draft.put(covers=NEW)
    assert draft.page_of()["ok"]


def test_a_stopped_one_goes_on_where_it_was(desk, chat):
    draft = Checked(desk)

    def stop(asked, new):
        if len(chat.asked) == 6:
            desk("check_stop", id=draft.id)
    chat.on = stop
    draft.start()
    page, n = draft.page_of(), len(chat.asked)
    assert page["state"] == "partial" and draft.left() == ["The full check is not complete."] and page["plan"]["least"] == 24 - n > 0
    chat.on = None
    draft.start()
    assert draft.page_of()["ok"] and len(chat.asked) == 24


def test_a_low_risk_change_that_moves_nothing_needs_none(db, desk, chat):
    draft = Checked(desk, kind="article", card="avoid-vela-fee")
    body = desk("draft_get", id=draft.id)["piece"]["body"]
    draft.put(questions=[*body["questions"], "Is there a way out of the fee?"])
    level = desk("draft_risk", id=draft.id)["risk"]
    assert (draft.page_of()["state"] == "not_needed") == (level == "low")
    if level == "low":
        assert draft.left() == [] and draft.page_of()["heading"] == "This change does not need the full check"


def test_a_company_without_tests_needs_none(db, desk, monkeypatch):
    monkeypatch.setattr(evaluate, "everything", lambda *_: [])
    draft = Checked(desk)
    assert draft.page_of()["state"] == "nothing" and draft.left() == []


def test_after_another_publication_only_what_it_touches_and_the_critical_ones_are_repeated(db, desk, chat):
    critical(desk, db)
    draft = Checked(desk)
    draft.start()
    documents, cards = drafts._cards(db, drafts.active(db, BANK))
    loan = next(x["card"] for _, x in items.current(db, BANK) if x["id"] == LOAN)
    topic = cards["article"][loan]["topic"]
    changed = {**cards, "topic": {**cards["topic"], topic: {**cards["topic"][topic], "covers": f"{cards['topic'][topic]['covers']}. And more"}}}
    with db.tx() as c:
        release = loading.insert_release(c, BANK, documents, changed, "another", "draft", drafts.active(db, BANK))
        db_draft = draft.id
        c.execute("update release set draft = %s where id = %s", (db_draft, release))
        c.execute("update release set active = false where company = %s and active", (BANK,))
        c.execute("update release set active = true, activated = now() where id = %s", (release,))
    try:
        page = draft.page_of()
        assert page["state"] == "outdated" and "published after the full check" in draft.left()[0]
        assert page["plan"]["least"] == 12, "three times on both sides: the critical one and that of the topic"
        before = dict(chat.times)
        draft.start()
        assert draft.page_of()["ok"] and {k for k in chat.times if chat.times[k] != before.get(k)} == {(k, side) for k in (TAX, LOAN) for side in (True, False)}
    finally:
        with db.tx() as c:
            c.execute("update release set active = false where company = %s and active", (BANK,))
            c.execute("update release set active = true where id = (select against from full_check where draft = %s order by id limit 1)", (draft.id,))


def test_a_test_that_changes_afterwards_is_asked(db, desk, chat):
    draft = Checked(desk)
    draft.start()
    body = next(x for _, x in items.current(db, BANK) if x["id"] == HOTEL)
    items.change(db, BANK, HOTEL, {**{k: v for k, v in body.items() if k not in ("id", "version")}, "must": ["30"]}, "lena", was=body["version"])
    try:
        page = draft.page_of()
        assert page["state"] == "tests" and page["plan"]["least"] == 6
        draft.start()
        assert draft.page_of()["ok"]
    finally:
        db.run("delete from test_item where company = %s and id = %s and version > %s", BANK, HOTEL, body["version"])
        db.run("update test_item set current = true where company = %s and id = %s and version = %s", BANK, HOTEL, body["version"])


def test_the_experiments_say_that_they_are_of_a_check(db, desk, chat):
    draft = Checked(desk)
    draft.start()
    app = server.App(db)
    two = draft.page_of()["experiments"]
    said = [r for r in app.tests({"company": BANK})["runs"] if r["id"] in two]
    assert len(said) == 2 and all(r["purpose"] == "check" and r["planned"] == 4 and r["good"] == 4 for r in said)
    assert not db.all("select 1 from failure where first_experiment = any(%s)", two), "a check opens no failures"


# ---- The reserved ones

def secret(db):
    return items.asked(next(x for _, x in items.current(db, BANK) if x["id"] == CASH)), db.one("select body from test_item where id = %s and current", CASH)["body"]["card"]


def test_the_author_finds_a_reserved_question_in_no_reply(db, desk, chat):
    asked, card = secret(db)
    finding.questions(db, BANK)
    assert db.one("select 1 from phrase where company = %s and text = %s and state = 'kept'", BANK, asked)
    db.run("update phrase set by = 'marta' where company = %s and text = %s", BANK, asked)
    old = experiments.begin(db, BANK, "anthropic", "m", drafts.active(db, BANK), 1, {})
    kind, x = next((k, x) for k, x in items.current(db, BANK) if x["id"] == CASH)
    unknown = {"kind": kind, "language": "es", "about": "ES", "asked": asked, "reply": "Private reply", "problems": [{"kind": "missing", "what": "1 €"}], "trace": [], "seconds": 1.0, "attempt": 1}
    experiments.add(db, old, 0, {**unknown, "item": CASH, "item_version": x["version"], "market": "ES", "card": card, "expected_topic": "cash"}, {}, None)
    experiments.add(db, old, 1, unknown, {}, None)      # from before the tests had an id
    db.run("insert into failure (company, item, first_experiment, state) values (%s, %s, %s, 'new')", BANK, CASH, old)
    reserve(desk, CASH)
    chat.fails[CASH, True] = "all"
    draft = Checked(desk)
    draft.start()
    phrase = db.one("select id, state, topic, text from phrase where company = %s and text = %s", BANK, asked)
    assert phrase["state"] == "removed"
    page = draft.page_of()
    hidden = page["rows"][0]
    assert hidden["hidden"] and hidden["asked"] is None and hidden["item"].startswith("reserved-") and hidden["reads"] == "worse" and page["reserved"] == {"hidden": True, "own": False, "shown": False}

    app, before, after = server.App(db), *page["experiments"]
    given = {
        "check_get": {"id": draft.id, "show": True}, "draft_get": {"id": draft.id}, "draft_risk": {"id": draft.id}, "draft_test_get": {"id": draft.id}, "draft_list": {}, "test_list": {}, "inbox_list": {}, "history_list": {}, "finding_get": {}, "finding_topic": {"topic": phrase["topic"]},
        "home": {}, "test_get": {"item": CASH}, "failure_get": {"experiment": old, "item": CASH}, "phrase_set": {"id": phrase["id"], "state": "kept"}, "review_get": {"draft": draft.id}, "content_tree": {}, "content_card": {"kind": "article", "id": card}}
    given |= {name: {"id": draft.id, "draft": draft.id, "item": CASH, "experiment": old, "topic": phrase["topic"], "kind": "article", "card": card} for name in api.CALLS if name not in given and not name.startswith(("critical", "reset"))}
    replies = {name: api.answer(db, name, "marta", json.dumps({"company": BANK, **more}))[1] for name, more in given.items()}
    replies |= {f"report {n}": app.test_report({"id": n}, "marta") for n in (old, before, after)}
    replies |= {f"nobody {n}": app.test_report({"id": n}) for n in (old, before, after)}
    replies |= {"tests": app.tests({"company": BANK}), "info": app.info({})}
    for name, reply in replies.items():
        if name in given and reply.get("missing") in given[name].values():
            del reply["missing"]      # it only repeats what was asked for
        text = json.dumps(reply, ensure_ascii=False, default=str)
        assert asked not in text and "Private reply" not in text, name
        assert CASH not in text, name
    assert all(r["reserved"] and r["asked"] == "Reserved question" and r["outcome"] == "fail" and not r["trace"] for r in replies[f"report {old}"]["results"])

    # Whoever may read them gets everything
    assert all(asked in json.dumps(app.test_report({"id": old}, who), ensure_ascii=False, default=str) for who in ("lena", "claire"))
    assert row(draft.page_of("lena"), CASH)["asked"] == asked and row(draft.page_of("andres"), CASH)["asked"] == asked
    desk("test_get", "lena", item=CASH)
    assert not draft.page_of("luis")["rows"][0]["asked"]


def test_nobody_who_may_not_read_them_is_given_its_failure(db, desk, chat):
    old = experiments.begin(db, BANK, "anthropic", "m", drafts.active(db, BANK), 1, {})
    kind, x = next((k, x) for k, x in items.current(db, BANK) if x["id"] == CASH)
    experiments.add(db, old, 0, {"kind": kind, "language": "es", "about": "ES", "asked": items.asked(x), "reply": "No", "problems": [{"kind": "missing", "what": "1 €"}], "trace": [], "seconds": 1.0, "attempt": 1, "item": CASH, "item_version": x["version"], "market": "ES", "card": x["card"], "expected_topic": "cash"}, {}, None)
    reserve(desk, CASH)
    page = desk("failure_answer", "lena", experiment=old, item=CASH, correct="no")
    page = desk("failure_cause", "lena", experiment=old, item=CASH, cause="card", was=page["updated"])
    assert page["has"]["name"] == "Quality" and "reserved question" in page["cause"]["notice"]
    assert not [r for r in desk("inbox_list", "marta")["look"] if r.get("item") == CASH] and [r for r in desk("inbox_list", "lena")["look"] if r.get("item") == CASH]
    db.run("delete from failure where item = %s", CASH)


def test_the_hint_goes_to_the_author_and_warns_if_it_copies_the_question(db, desk, chat):
    asked, _ = secret(db)
    reserve(desk, CASH)
    chat.fails[CASH, True] = "all"
    draft = Checked(desk)
    draft.start()
    look = next(r for r in desk("inbox_list", "lena")["look"] if r["what"] == "check")
    assert look["draft"] == draft.id and look["n"] == 1 and not [r for r in desk("inbox_list", "luis")["look"] if r["what"] == "check"]
    desk("hint_save", status=403, id=draft.id, item=draft.page_of()["rows"][0]["item"], text="x")
    copied = desk("hint_save", "lena", id=draft.id, item=CASH, text="They ask: puedo sacar dinero del cajero, and it does not say")
    assert copied == {"copies": "puedo sacar dinero del"} and db.one("select state from draft where id = %s", draft.id)["state"] == "open"
    reserve(desk, LOAN)
    for sure in ({}, {"sure": True}):
        assert "copies another reserved question" in desk("hint_save", "lena", status=400, id=draft.id, item=CASH, text="As in: ¿hasta cuánto me podéis prestar?", **sure)["error"]
    said = "Taking out cash is confused with the monthly fee."
    desk("hint_save", "lena", id=draft.id, item=CASH, text=said)
    assert db.one("select state from draft where id = %s", draft.id)["state"] == "returned"
    back = desk("inbox_list")["back"]
    assert [(r["id"], r["reason"], r["by"]) for r in back if r["what"] == "hint"] == [(draft.id, said, next(p.name for p in people.staff(db, BANK) if p.id == "lena"))]
    assert not [r for r in desk("inbox_list", "lena")["look"] if r["what"] == "check"]
    r = draft.page_of()["rows"][0]
    assert r["hint"]["text"] == said and r["asked"] is None and desk("draft_risk", id=draft.id)["hint"]["text"] == said
    # Shown with everybody's knowledge, it stops being reserved
    desk("hint_save", "lena", id=draft.id, item=CASH, text=asked, sure=True)
    assert not items.marks(db, BANK)[CASH]["reserved"] and row(draft.page_of(), CASH)["asked"] == asked


def test_the_author_gives_a_reason_for_a_reserved_one_without_reading_it(desk, chat):
    reserve(desk, CASH)
    chat.fails[CASH, True] = "all"
    draft = Checked(desk)
    draft.start()
    key = draft.page_of()["rows"][0]["item"]
    assert "no such question" in desk("check_reason", status=400, id=draft.id, item=CASH, reason="Fine")["error"]
    assert desk("check_reason", id=draft.id, item=key, reason="It is meant to")["ok"]
    desk("draft_ask", id=draft.id, revision=draft.revision, reason="Clearer")
    seen = desk("review_get", "luis", draft=draft.id)["check"]["rows"][0]
    assert seen["hidden"] and seen["asked"] is None and seen["reason"]["text"] == "It is meant to"


def test_who_writes_and_may_also_read_them_asks_to_see_them_and_it_is_noted(db, desk, chat):
    asked, _ = secret(db)
    reserve(desk, CASH)
    chat.fails[CASH, True] = "all"
    draft = Checked(desk, who="lena")
    draft.start()
    page = draft.page_of()
    assert page["reserved"] == {"hidden": True, "own": True, "shown": False} and page["rows"][0]["asked"] is None
    for _ in range(2):
        page = draft.page_of(show=True)
        assert page["rows"][0]["asked"] == asked and page["reserved"]["shown"]
    assert db.one("select count(*) as n from record where person = 'lena' and what = %s and about_id = %s", full_check.LOOKED, str(draft.id))["n"] == 1


def test_a_reserved_question_is_written_from_the_page_and_accepted_by_who_may_read_it(db, desk, chat):
    new = {"asks": "¿Me cobráis si paso dinero a mi otra cuenta?", "market": "ES", "language": "es", "card": "vela-price", "body": {"must": ["6 €"], "must_not": []},
           "examples": [{"text": "Cuesta 6 €.", "good": True}, {"text": "Cuesta 7 €.", "good": False}, {"text": "Nada.", "good": False}]}
    got = desk("test_new", "lena", reserved=True, **new)
    key = got["item"]
    assert set(got["waits"]["who"]) <= {p.name for p in people.staff(db, BANK) if reserved.sees(db, BANK, p)} and got["waits"]["who"]
    assert key not in json.dumps(desk("inbox_list", "marta")) and "no such test" in desk("test_get", "marta", status=400, item=key)["error"]
    signer = next(p.id for p in people.staff(db, BANK) if p.name in got["waits"]["who"])
    desk("test_sign", signer, item=key, version=1, decision="accept")
    assert not db.one("select 1 from phrase where company = %s and text = %s", BANK, new["asks"])
    listed = desk("test_list", "marta")
    assert listed["hidden"] == 1 and listed["reserved"] is None and key not in json.dumps(listed)
    mine = desk("test_list", "lena")
    assert mine["reserved"]["n"] == 1 and mine["reserved"]["aim"] == 2 and mine["mark"] and next(t for t in mine["tests"] if t["item"] == key)["reserved"]


def test_reserved_ones_come_from_a_file_that_is_not_in_the_repository(db, desk, tmp_path):
    file = tmp_path / "mine.yaml"
    file.write_text(yaml.safe_dump([{"id": "mine-1", "market": "ES", "language": "es", "asks": "¿Y si no pago la cuota?", "card": "vela-price", "must": ["6 €"], "critical": "money"}], allow_unicode=True), encoding="utf-8")

    def load(path):
        return subprocess.run([sys.executable, "load.py", BANK, "--reserved", str(path)], capture_output=True, text=True, cwd=loading.FOLDER.parent)
    done = load(file)
    assert done.returncode == 0 and "1 reserved question" in done.stdout and "cuota" not in done.stdout, done.stderr
    m = items.marks(db, BANK)["mine-1"]
    assert m["reserved"] and m["critical"] == "money" and dict((x["id"], x) for _, x in items.current(db, BANK))["mine-1"]["reserved"]
    assert "0 reserved" in load(file).stdout
    refused = load(loading.FOLDER / BANK / "questions.yaml")
    assert refused.returncode and "cannot be inside this folder" in refused.stderr
    file.write_text(yaml.safe_dump([{"id": TAX, "market": "ES", "language": "es", "asks": "x"}]), encoding="utf-8")
    assert load(file).returncode and items.marks(db, BANK)[TAX]["reserved"] is False
    items.seed(db, BANK)
    assert "mine-1" in {x["id"] for _, x in items.current(db, BANK)}, "loading the files does not take them away"


def test_the_critical_ones_of_the_files_exist(db):
    for company in loading.companies():
        known = items.from_files(company)
        assert not set(loading.read(company, "critical", {})) - known.keys() and set(loading.read(company, "critical", {}).values()) <= items.CRITICAL.keys()


def test_a_small_company_where_everybody_does_everything(desk):
    assert desk("test_list", "olga", SHOP)["hidden"] == 0
