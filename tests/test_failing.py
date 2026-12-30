"""Finding where a failure broke: what the page shows, what each check changes, who gets the failure and how it is closed. No real model is called."""
import json
import re
import threading
import time

import pytest
from scripted import Scripted

import evaluate
import experiments
import failures
import items
import server
from assistant import loading
from assistant.db import as_jsonb
from desk import api, failing, people, runs
from desk.errors import Mistake

BANK, SHOP = "banco-de-pruebas", "tienda-marejada"
KEY, CARD, TOPIC = "maturity-renewed-by-mistake-es-gl", "maturity-renewed-by-mistake", "ancla-maturity"
MODEL = "claude-sonnet-5-6"
MISSING = [{"kind": "missing", "what": "14 days"}]


class Model:
    """The stand-in: it opens `opens` unless a topic is already open, and says `replies`, one for each conversation. It writes down each call of the assistant."""

    def __init__(self):
        self.calls, self.lock, self.opens, self.replies, self.before = [], threading.Lock(), TOPIC, lambda n: "Tes 14 días.", None

    def make(self, name=None):
        outer = self

        class One(Scripted):
            async def stream(self, messages, tool_specs=None, system_prompt=None, **named):
                tools, system = [t["name"] for t in tool_specs or []], str(system_prompt)
                if "Noticed" in tools:
                    self.turns = [[("Noticed", {"signals": [], "language": "gl", "case_in_english": "x"})]]
                elif "Name the language" in system:
                    self.turns = ["gl"]
                else:
                    with outer.lock:
                        outer.calls.append(json.loads(json.dumps({"messages": messages, "tools": tool_specs, "system": system})))
                        n = len(outer.calls)
                    if outer.before:
                        outer.before(n)
                    said = outer.replies(n) if "toolResult" in json.dumps(messages) else [("open_topic", {"topic": outer.opens})]
                    self.turns = [said]
                async for event in super().stream(messages, tool_specs, system_prompt, **named):
                    yield event
        return One()


@pytest.fixture
def model(monkeypatch):
    made = Model()
    monkeypatch.setattr(evaluate, "make_model", made.make)
    return made


@pytest.fixture
def desk(db, published, monkeypatch):
    """What the page can ask, as anybody of the staff. At the end there is nothing left of what it did."""
    for name, value in (("ANTHROPIC_API_KEY", "not-a-key"), ("MODEL_PROVIDER", "anthropic"), ("MODEL_ID", MODEL)):
        monkeypatch.setenv(name, value)
    monkeypatch.setattr(evaluate, "WAITS", (0, 0))
    last = {t: db.one(f"select coalesce(max(id), 0) as n from {t}")["n"] for t in ("experiment", "draft", "permission")}
    before = db.all("select * from test_item")

    def ask(name, /, who="lena", company=BANK, status=200, **given):
        if name not in ("failure_get", "failure_stop") and "was" not in given:
            given["was"] = api.answer(db, "failure_get", who, json.dumps({"company": company, **given}))[1].get("updated")
        got, reply = api.answer(db, name, who, json.dumps({"company": company, **given}))
        assert got == status, reply
        return reply
    yield ask
    runs.stop()
    end = time.time() + 20
    while runs.busy() and time.time() < end:
        time.sleep(0.02)
    for t, n in last.items():
        db.run(f"delete from {t} where id > %s", n)      # with the failures of the experiments
    db.run("update person set active = true")
    with db.tx() as c, c.cursor() as cur:
        cur.execute("delete from test_item")
        cur.executemany(f"insert into test_item ({', '.join(before[0])}) values ({', '.join(['%s'] * len(before[0]))})", [[as_jsonb(v) if k in ("body", "examples") else v for k, v in r.items()] for r in before])


@pytest.fixture
def ran(db, desk, published):
    """An experiment that already ended, with what `outcomes` says of each test: the reply and the problems of each attempt."""
    def go(*tests, company=BANK, release=0, model=MODEL, repeat=5):
        known = {x["id"]: (kind, x) for kind, x in items.current(db, company)}
        id = experiments.begin(db, company, "anthropic", model, published[company] if release == 0 else release, len(tests), {}, repeat=repeat)
        for n, (key, attempts, *more) in enumerate(tests):
            kind, x = known[key]
            card = items.card_of(kind, x)
            found = db.one("select body from source_card where release = %s and kind = 'article' and id = %s", published[company], card)
            for a, (reply, problems) in enumerate(attempts, 1):
                experiments.add(db, id, n, {"kind": kind, "language": x["language"], "about": items.about(x), "asked": items.asked(x), "item": key, "item_version": x["version"], "attempt": a, "reply": reply, "problems": problems, "seconds": 1.0,
                                            "market": x.get("market") or items.markets(company)[x["customer"]], "card": card, "expected_topic": found and not x.get("not_offered") and found["body"].get("topic") or None,
                                            "trace": more[0] if more else [{"kind": "topic", "topic": TOPIC, "cards": [CARD]}]}, {"calls": 1}, 0.1)
        experiments.finish(db, id)
        failures.follow(db, id)
        return id
    return go


FAILS, PASSES = ("Tes un prazo.", MISSING), ("Tes 14 días.", [])


def wait(desk, **at):
    end = time.time() + 30
    while runs.busy():
        assert time.time() < end, "it does not finish"
        time.sleep(0.02)
    return desk("failure_get", **at)


def rows(db, key=KEY):
    return db.all("select * from failure where item = %s order by id", key)


def spoil(db, key, **changes):
    """The test, corrected."""
    x = next(x for _, x in items.current(db, BANK) if x["id"] == key)
    return items.change(db, BANK, key, {k: v for k, v in {**x, **changes}.items() if k not in ("id", "version")}, "somebody")


# ---- What opens and what the page shows

def test_a_failure_is_one_whatever_the_runs(db, ran, desk):
    first = ran((KEY, [FAILS, FAILS, PASSES]))
    second = ran((KEY, [FAILS]))
    (f,) = rows(db)
    assert (f["first_experiment"], f["state"], f["cause"]) == (first, "new", None)
    failures.follow(db, second)
    assert len(rows(db)) == 1 and desk("failure_get", experiment=second, item=KEY)["runs"] == [first, second]


def test_what_did_not_happen_again_is_watched_until_it_fails_once_more(db, ran):
    ran((KEY, [FAILS, *[PASSES] * 5]))
    assert rows(db)[0]["state"] == "watching"
    ran((KEY, [FAILS, *[PASSES] * 5]))
    assert [f["state"] for f in rows(db)] == ["new"]


def test_a_real_run_opens_its_failures(db, desk, monkeypatch):
    monkeypatch.setattr(evaluate, "everything", lambda db, company: [("questions", x, lambda *_: ([], "", MISSING)) for _, x in items.current(db, BANK) if x["id"] == KEY])
    e = evaluate.Evaluation(db, BANK, repeat=False)
    e.run()
    assert [f["first_experiment"] for f in rows(db)] == [e.id]


def test_the_page_shows_what_can_be_checked(db, ran, desk):
    at = {"experiment": ran((KEY, [FAILS, PASSES, FAILS]), ("tax-on-interest-es-es", [("x", MISSING)])), "item": KEY}
    d = desk("failure_get", **at)
    assert (d["pass"], d["of"], d["passing"], d["place"], d["failed"], d["next"]) == (1, 2, 2, 1, 2, "tax-on-interest-es-es")
    assert (d["market"], d["language"], d["facts"]["right"], d["facts"]["delivered"], d["facts"]["looks"]) == ("Spain", "Galician", True, True, [["It has to say", ["14 days"]]])
    assert d["facts"]["card"]["id"] == CARD and "14 days" in d["facts"]["card"]["text"] and d["state"] == "new" and d["can"]
    for bad, says in (({"item": "nothing"}, "no such question"), ({"experiment": 0}, "no such experiment"), ({"item": 3}, "did not understand")):
        assert says in desk("failure_get", status=400, **{**at, **bad})["error"]
    desk("failure_get", company=SHOP, status=403, **at)      # Lena does not work there
    with pytest.raises(Mistake, match="no such experiment"):
        failing._failure(db, SHOP, people.person(db, SHOP, "bea"), at)      # nor is it an experiment of theirs
    passed = ran((KEY, [PASSES]))
    assert "did not fail" in desk("failure_get", status=400, experiment=passed, item=KEY)["error"]


def test_each_sort_of_test_and_the_small_shop_open(db, ran, desk):
    other = {"kind": "wrong_action", "field": "action", "got": None, "what": "x"}
    keys = [x["id"] for kind, x in items.current(db, BANK) if "agent" not in x]
    e = ran(*[(k, [("x", [other])], []) for k in keys])
    for k in keys:
        d = desk("failure_get", experiment=e, item=k)
        desk("failure_answer", experiment=e, item=k, correct="no")
        assert desk("failure_get", experiment=e, item=k)["causes"] and d["facts"]["looks"] is not None
    keys = [x["id"] for _, x in items.current(db, SHOP)]
    e = ran(*[(k, [("x", [other])], []) for k in keys], company=SHOP)
    for k in keys:
        d = desk("failure_get", who=None, company=SHOP, status=403, experiment=e, item=k)
        f = failing._failure(db, SHOP, people.person(db, SHOP, "bea"), {"experiment": e, "item": k})
        assert failing._why_not(f, "topic") and failing._why_not(f, "text") is None and failing._takes(f, [], None, "card")[1]


# ---- 1 and 5. The answer first, and then the cause

def test_the_causes_come_only_after_saying_that_it_is_not_correct(db, ran, desk):
    at = {"experiment": ran((KEY, [FAILS])), "item": KEY}
    assert "causes" not in desk("failure_get", **at)
    assert "Say first" in desk("failure_cause", status=400, cause="card", **at)["error"]
    for correct in ("yes", "unknown"):
        assert "causes" not in desk("failure_answer", correct=correct, **at)
        desk("failure_cause", status=400, cause="card", **at)
    d = desk("failure_answer", correct="no", **at)
    assert [c["id"] for c in d["causes"]] == ["missing", "topic", "card", "country", "links", "rule", "assistant", "unknown"] and d["cause"] is None and d["has"]["name"] == "Quality"
    desk("failure_cause", cause="card", **at)
    d = desk("failure_answer", correct="yes", **at)       # it takes the cause back
    assert "causes" not in d and rows(db)[0]["cause"] is None and rows(db)[0]["assigned"] is None


def test_a_cause_that_the_facts_do_not_support_needs_a_reason(db, ran, desk):
    at = {"experiment": ran((KEY, [FAILS]), ("tax-on-interest-es-es", [("x", [{"kind": "wrong_topic", "what": "x", "got": []}])])), "item": KEY}
    d = desk("failure_answer", correct="no", **at)
    assert {c["id"]: c["against"] for c in d["causes"] if c["against"]}["topic"] == "The facts do not support it: it opened the expected topic"
    e = desk("failure_cause", status=400, cause="topic", why="  ", **at)
    assert e["field"] == "why" and rows(db)[0]["cause"] is None
    d = desk("failure_cause", cause="topic", why="It opened two, and mixed them", **at)
    assert d["cause"]["why"] == "It opened two, and mixed them" == rows(db)[0]["cause_why"]
    other = {**at, "item": "tax-on-interest-es-es"}
    against = {c["id"]: c["against"] for c in desk("failure_answer", correct="no", **other)["causes"]}
    assert against["topic"] is None and against["country"] is None      # Spain has its own answer there
    assert desk("failure_cause", cause="topic", **other)["cause"]["id"] == "topic"


def test_a_country_without_an_answer_of_its_own(ran, desk):
    at = {"experiment": ran((KEY, [FAILS])), "item": KEY}
    says = {c["id"]: c["against"] for c in desk("failure_answer", correct="no", **at)["causes"]}["country"]
    assert says == "Spain has no answer of its own in this card"


# ---- 2. The saved text again

def test_checking_the_saved_text_uses_the_test_as_it_is_now(db, ran, desk, monkeypatch):
    at = {"experiment": ran((KEY, [("Tes dúas semanas.", MISSING), PASSES, ("Ten days.", [{"kind": "language", "what": "gl", "got": "en"}, *MISSING])])), "item": KEY}
    monkeypatch.setattr(evaluate, "make_model", lambda *_: pytest.fail("a model was made"))
    d = desk("failure_probe", kind="text", **at)
    p = d["checks"]["text"]["last"]
    assert (p["pass"], p["of"]) == (1, 3) and "The test is the one that ran" in p["says"] and not runs.busy()
    spoil(db, KEY, must=["semanas|14 days"])
    p = desk("failure_probe", kind="text", **at)["checks"]["text"]["last"]
    assert [r["outcome"] for r in p["replies"]] == ["pass", "pass", "fail"] and [r["was"] for r in p["replies"]] == ["fail", "pass", "fail"]
    assert {"kind": "language", "what": "gl", "got": "en"} in p["replies"][2]["problems"] and "2 of 3" in p["says"] and "has changed" in p["says"]
    assert [r["outcome"] for r in experiments.report(db, at["experiment"])["results"]] == ["fail", "pass", "fail"]      # the results stay as they were


def test_the_saved_check_agrees_with_the_one_that_ran(db, companies, desk):
    """Whatever kind of test it is, with nothing changed, the same problems come out."""
    bank, by = companies[BANK], {x["id"]: (kind, x) for kind, x in items.current(db, BANK)}
    decided = {"kind": "decision", "action": "change-limit", "target": "c-lucia", "result": "denied", "to": None, "parameters": {"new_limit": 500}, "rule": "x"}
    for key, trace, problems in (("change-limit-es-es", [decided], {"wrong_action"}), ("change-limit-es-es", [], {"wrong_action"}), ("upset-es-es", [], {"escalation"}), ("upset-es-es", [{"kind": "escalation", "how": "offer", "rule": "upset"}], set()),
                                 ("no-answer-es-es", [], {"no_admission"})):
        kind, item = by[key]
        assert {p["kind"] for p in evaluate.checked_again(bank, kind, item, {"reply": "x", "trace": trace, "problems": [], "language": item["language"]})} == problems, key
    kind, item = by[KEY]
    again = lambda was: evaluate.checked_again(bank, kind, item, {"reply": "Tes 14 días.", "trace": [{"kind": "topic", "topic": TOPIC}], "problems": was, "language": "gl"})  # noqa: E731
    assert again([]) == [] and again([{"kind": "unexpected_action", "what": "close-account"}]) == [{"kind": "unexpected_action", "what": "close-account"}]
    assert again(["answers in en"]) == [{"kind": "language", "what": "gl", "got": "en"}]      # as the earliest runs wrote it


# ---- 3 and 4. Asking again in other conditions

def test_opening_the_right_topic_gives_it_before_the_first_call(db, ran, desk, model):
    at = {"experiment": ran((KEY, [FAILS], [{"kind": "topic", "topic": "account-fees", "cards": []}])), "item": KEY}
    desk("failure_probe", kind="topic", **at)
    d = wait(desk, **at)
    p = d["checks"]["topic"]["last"]
    assert (p["pass"], p["of"], p["times"], p["running"]) == (5, 5, 5, False) and p["says"] == "It passes with the right topic open. The problem is how the topic is chosen." and len(model.calls) == 5
    first = model.calls[0]["messages"]
    assert [m["role"] for m in first] == ["user", "assistant", "user"] and first[0]["content"][0]["text"] == d["asked"]
    use, result = first[1]["content"][0]["toolUse"], first[2]["content"][0]["toolResult"]
    assert (use["name"], use["input"], result["toolUseId"]) == ("open_topic", {"topic": TOPIC}, use["toolUseId"])
    given = model.calls[0]
    model.calls.clear()
    evaluate.Asking(db, failing._failure(db, BANK, people.person(db, BANK, "lena"), at).c, MODEL).ask(next(x for _, x in items.current(db, BANK) if x["id"] == KEY), evaluate.question)      # as it is always asked
    alone, after = model.calls
    assert len(alone["messages"]) == 1 and alone["tools"] == given["tools"] and alone["system"] == given["system"]
    assert after["messages"][2]["content"][0]["toolResult"]["content"] == result["content"]      # the model gets what it would have got by opening it
    assert any(e["kind"] == "topic" and e.get("given") for e in p["replies"][0]["trace"])
    assert not db.all("select 1 from conversation where space like 'evaluation-%%'")


def test_the_topic_is_not_blamed_when_it_was_the_right_one(ran, desk, model):
    at = {"experiment": ran((KEY, [FAILS])), "item": KEY}
    desk("failure_probe", kind="topic", **at)
    assert "does not say that the topic is the problem" in wait(desk, **at)["checks"]["topic"]["last"]["says"]


def test_with_this_card_only_the_neighbours_are_out_and_the_rules_stay(ran, desk, model):
    key = "avoid-vela-fee-pt-pt"
    model.opens, model.replies = "account-fees", lambda n: "x"
    at = {"experiment": ran((key, [("x", MISSING)])), "item": key}
    desk("failure_probe", kind="card", **at)
    p = wait(desk, **at)["checks"]["card"]["last"]
    assert (p["pass"], p["of"]) == (0, 5) and p["says"].startswith("It does not pass with this card only either.")
    got = json.loads(next(m for c in model.calls for m in c["messages"] if "toolResult" in m["content"][0])["content"][0]["toolResult"]["content"][0]["text"])
    assert list(got["articles"]) == ["avoid-vela-fee"] and set(got) <= set(failing.ALONE) and got["concepts"]
    assert len(model.calls[0]["messages"]) == 1      # here the assistant chooses the topic


def test_a_topic_with_one_card_keeps_the_rules_of_its_actions(companies):
    bank = companies[BANK]
    whole = bank.topic("ES", "customer", "card-limits")
    card = next(iter(whole["articles"]))
    alone = failing.Alone(bank, "card-limits", card)
    left = alone.topic("ES", "customer", "card-limits")
    assert list(left["articles"]) == [card] and len(whole["articles"]) > 1 and left["policies"] == whole["policies"] and left["actions"] == whole["actions"] and left["concepts"] == whole["concepts"]
    assert alone.topic("ES", "customer", TOPIC) == bank.topic("ES", "customer", TOPIC) and bank.topic("ES", "customer", "card-limits") == whole


def test_a_check_that_is_stopped_or_gets_no_answer_says_so(ran, desk, model):
    at = {"experiment": ran((KEY, [FAILS])), "item": KEY}
    model.before = lambda n: desk("failure_stop", **at)
    desk("failure_probe", kind="topic", **at)
    p = wait(desk, **at)["checks"]["topic"]["last"]
    assert 0 < len(p["replies"]) < 5 and p["says"] is None
    model.before, model.replies = None, lambda n: RuntimeError("down")
    desk("failure_probe", kind="topic", **at)
    p = wait(desk, **at)["checks"]["topic"]["last"]
    assert (p["of"], p["lost"]) == (0, 5) and "did not come" in p["says"]


def test_a_check_needs_the_key_a_free_server_and_a_topic(ran, desk, model, monkeypatch):
    e = ran((KEY, [FAILS]), ("upset-es-es", [("x", [{"kind": "escalation", "got": "nothing", "what": "offer upset"}])]))
    assert "does not say which topic" in desk("failure_probe", status=400, kind="topic", experiment=e, item="upset-es-es")["error"]
    at = {"experiment": e, "item": KEY}
    desk("failure_probe", status=400, kind="other", **at)
    held = threading.Event()
    model.before = lambda n: held.wait(20)
    desk("failure_probe", kind="topic", **at)
    try:
        assert "already running" in desk("failure_probe", status=400, kind="card", **at)["error"]
        assert desk("failure_get", **at)["checks"]["topic"]["last"]["running"]
    finally:
        held.set()
    wait(desk, **at)
    monkeypatch.delenv("ANTHROPIC_API_KEY")
    assert "ANTHROPIC_API_KEY is not set" in desk("failure_probe", status=400, kind="topic", **at)["error"]


# ---- 6. Who gets it

def test_it_goes_to_whoever_can_correct_it(db, ran, desk):
    at = {"experiment": ran((KEY, [FAILS])), "item": KEY}
    desk("failure_answer", correct="no", **at)
    for cause, who in (("missing", {"luis", "nuria"}), ("card", {"luis", "nuria"}), ("topic", {"luis", "nuria"}), ("country", {"elena"}), ("assistant", {"iker"}), ("unknown", {"lena"})):
        d = desk("failure_cause", cause=cause, why="Because", **at)
        assert rows(db)[0]["assigned"] in who and rows(db)[0]["state"] == ("looking" if cause == "unknown" else "assigned") and d["cause"]["notice"] is None, cause


def test_the_owner_goes_before_the_deputy(db, ran, desk):
    at = {"experiment": ran(("avoid-vela-fee-pt-pt", [("x", MISSING)])), "item": "avoid-vela-fee-pt-pt"}
    desk("failure_answer", correct="no", **at)
    assert desk("failure_cause", cause="card", **at)["has"]["name"] == "Marta Ríos"
    db.run("update person set active = false where id = 'marta'")
    assert desk("failure_cause", cause="card", **at)["has"]["name"] == "Luis Otero"


def test_without_anybody_it_stays_with_quality_and_says_so(db, ran, desk, monkeypatch):
    at = {"experiment": ran((KEY, [FAILS])), "item": KEY}
    db.run("update person set active = false where id in ('luis', 'nuria')")
    desk("failure_answer", correct="no", **at)
    d = desk("failure_cause", cause="card", **at)
    assert d["has"] == {"name": "Quality", "mine": False} and d["cause"]["notice"] == "Nobody is the owner of Savings. It stays with Quality."
    monkeypatch.setattr(loading, "maintainer", lambda company: None)
    d = desk("failure_cause", cause="assistant", **at)
    assert d["has"]["name"] == "Quality" and "do not name anybody" in d["cause"]["notice"]
    assert [r["item"] for r in desk("inbox_list")["look"] if r["what"] == "failure"] == [KEY] and not [r for r in desk("inbox_list", "marta")["look"] if r["what"] == "failure"]


def test_it_can_be_returned_with_a_reason(ran, desk):
    at = {"experiment": ran((KEY, [FAILS])), "item": KEY}
    desk("failure_answer", correct="no", **at)
    desk("failure_cause", cause="country", why="x", **at)
    mine = lambda who: [r for r in desk("inbox_list", who)["look"] if r["what"] == "failure"]  # noqa: E731
    assert mine("elena")[0]["cause"] == "The country is not theirs" and not mine("lena")
    desk("failure_return", status=403, why="x", **at)      # it is not Lena's to return
    assert desk("failure_return", "elena", status=400, **at)["field"] == "why"
    d = desk("failure_return", "elena", why="The common text is right for Spain", **at)
    assert d["has"]["name"] == "Quality" and "Elena Sarti says that it is not theirs" in d["cause"]["notice"]
    assert mine("lena")[0]["back"] == {"by": "Elena Sarti", "why": "The common text is right for Spain"} and not mine("elena")


def test_asking_somebody_who_reads_the_language(db, ran, desk):
    at = {"experiment": ran((KEY, [FAILS]), ("tax-on-interest-fr-fr", [("x", MISSING)])), "item": KEY}
    assert desk("failure_answer", correct="unknown", **at)["has"] == {"name": "Lena Weber", "mine": True}
    desk("failure_answer", "uxia", status=403, correct="no", **at)      # nobody has asked them yet
    d = desk("failure_answer", correct="unknown", ask=True, **at)
    assert d["reader"] == "Uxía Castro" and [r["reading"] for r in desk("inbox_list", "uxia")["look"] if r["what"] == "failure"] == [True]
    assert api.opens(api.people.person(db, BANK, "uxia"), "inbox")
    desk("failure_close", "uxia", status=403, why="x", **at)
    d = desk("failure_answer", "uxia", correct="no", **at)
    assert not d["can"] and not d["reads"] and d["correct"] == "no" and rows(db)[0]["assigned"] == "lena" and not [r for r in desk("inbox_list", "uxia")["look"] if r["what"] == "failure"]
    assert "French" in desk("failure_answer", status=400, correct="unknown", ask=True, **{**at, "item": "tax-on-interest-fr-fr"})["error"]


def test_who_may_and_what_somebody_changed_meanwhile(ran, desk):
    at = {"experiment": ran((KEY, [FAILS])), "item": KEY}
    for who in ("claire", "marta", "birgit", "oscar"):
        assert not desk("failure_get", who, **at)["can"]
        for name, more in (("answer", {"correct": "no"}), ("cause", {"cause": "card"}), ("probe", {"kind": "text"}), ("close", {"why": "x"}), ("stop", {}), ("draft", {})):
            desk(f"failure_{name}", who, status=403, **more, **at)
    old = desk("failure_answer", "nuria", correct="no", **at)["updated"]      # an owner of the piece
    desk("failure_cause", "nuria", cause="card", **at)
    desk("failure_cause", status=409, was=old, cause="assistant", **at)
    desk("failure_answer", status=409, was=None, correct="yes", **at)


# ---- How it ends

def test_it_closes_by_itself_when_it_passes_and_is_confirmed(db, ran, desk, model, published):
    first = ran((KEY, [FAILS]))
    at = {"experiment": first, "item": KEY}
    assert "not passed yet" in desk("failure_probe", status=400, kind="confirm", **at)["error"]
    ran((KEY, [PASSES]), model="claude-haiku-4-5")      # another model proves nothing about this one
    ran((KEY, [PASSES]), release=None)                  # nor content that nobody knows
    assert desk("failure_get", **at)["passed"] is None
    later = ran((KEY, [PASSES]))
    assert desk("failure_get", **at)["passed"] == later and rows(db)[0]["closed"] is None      # passing once is not enough
    bad = iter(["Non o sei."])
    model.replies = lambda n: next(bad, "Tes 14 días.")
    desk("failure_probe", kind="confirm", **at)
    d = wait(desk, **at)
    assert d["checks"]["confirm"]["last"]["pass"] == 4 and not d["closed"] and "not solved" in d["checks"]["confirm"]["last"]["says"]
    model.replies = lambda n: "Tes 14 días."
    desk("failure_probe", kind="confirm", **at)
    d = wait(desk, **at)
    assert d["state"] == "solved" and d["closed"]["experiment"] == later and not d["can"]
    desk("failure_answer", status=400, correct="no", **at)
    again = ran((KEY, [FAILS]))      # another failure, and the earlier one stays closed
    assert [f["state"] for f in rows(db)] == ["solved", "new"] and desk("failure_get", **at)["state"] == "solved" and desk("failure_get", experiment=again, item=KEY)["state"] == "new"


def test_if_it_fails_again_there_is_nothing_to_confirm(ran, desk):
    first = ran((KEY, [FAILS]))
    ran((KEY, [PASSES]))
    ran((KEY, [FAILS]))
    assert desk("failure_get", experiment=first, item=KEY)["passed"] is None


def test_it_is_closed_by_hand_with_a_reason(db, ran, desk):
    at = {"experiment": ran((KEY, [FAILS])), "item": KEY}
    assert desk("failure_close", status=400, **at)["field"] == "why"
    d = desk("failure_close", why="Nobody asks this", **at)
    assert (d["state"], d["closed"]["why"], d["done"][0]["what"]) == ("accepted", "Nobody asks this", "closed a failure by hand")
    assert not [r for r in desk("inbox_list")["look"] if r["what"] == "failure"]


def test_a_draft_begins_from_the_failure(db, ran, desk):
    at = {"experiment": ran((KEY, [FAILS])), "item": KEY}
    desk("failure_answer", correct="no", **at)
    desk("failure_draft", status=403, **at)      # without a cause there is nothing to change
    desk("failure_cause", cause="card", **at)
    d = desk("failure_draft", "nuria", **at)
    row = db.one("select * from draft where id = %s", d["id"])
    assert (d["kind"], d["card"], row["origin"], row["author"]) == ("article", CARD, "failure", "nuria") and desk("failure_get", **at)["opened_draft"]["id"] == d["id"]
    desk("failure_cause", cause="topic", why="x", **at)
    assert desk("failure_draft", "nuria", **at)["kind"] == "topic"


def test_a_run_from_before_opens_its_failure_when_somebody_looks_into_it(db, ran, desk):
    at = {"experiment": ran((KEY, [FAILS])), "item": KEY}
    db.run("delete from failure where item = %s", KEY)
    d = desk("failure_get", **at)
    assert (d["state"], d["updated"], d["runs"]) == ("new", None, [at["experiment"]]) and not rows(db)
    assert desk("failure_answer", correct="no", **at)["correct"] == "no" and rows(db)[0]["first_experiment"] == at["experiment"]


def test_a_release_that_is_gone_shows_what_customers_get(ran, desk):
    d = desk("failure_get", experiment=ran((KEY, [FAILS]), release=None), item=KEY)
    assert d["facts"]["published"] and d["facts"]["card"]["id"] == CARD


def test_the_experiment_says_the_cause_and_who_has_it(db, ran, desk):
    e = ran((KEY, [FAILS]), ("tax-on-interest-es-es", [PASSES]))
    desk("failure_answer", correct="no", experiment=e, item=KEY)
    desk("failure_cause", cause="assistant", experiment=e, item=KEY)
    assert server.App(db).test_report({"id": e})["failures"] == {KEY: {"state": "assigned", "correct": "no", "cause": "assistant", "who": "Iker Sola"}}


# ---- 8. Nothing sounds like a guess of the machine

def test_no_text_gives_a_probability_or_a_belief():
    page = [f.read_text(encoding="utf-8") for f in (server.HERE / "web/app/(staff)/experiments/[experiment]/[question]").glob("*.tsx")]      # what it says is between its tags too
    said = " ".join([*page, *(a or b for a, b in re.findall(r'"([^"\n]*)"|`([^`\n]*)`', (server.HERE / "desk/failing.py").read_text(encoding="utf-8")))])
    assert not re.search(r"probab|likely|believes?\b|suggests that|confiden(?!ce about the cause)|\d ?%", said, re.IGNORECASE)
    assert "gives no percentage of confidence about the cause" in said
