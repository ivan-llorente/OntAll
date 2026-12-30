"""Testing a draft against what is published: what is asked, how it is read, what is kept and who may do what. No real model is called."""
import json
import re
import threading
import time

import pytest
from scripted import Scripted

import evaluate
import experiments
import wording
from assistant import loading
from assistant.knowledge import Company
from desk import api, drafts, finding, full_check, runs, testing

BANK, SHOP = "banco-de-pruebas", "tienda-marejada"
FEES, FEE, NEW = "account-fees", "avoid-vela-fee", "What an account costs each month and how to pay nothing"


def until(ready):
    end = time.time() + 30
    while not ready():
        assert time.time() < end, "it does not finish"
        time.sleep(0.02)


@pytest.fixture
def desk(db, published, monkeypatch):
    """What the page can ask, as anybody of the staff, with no phrases at the beginning. At the end everything is as it was."""
    for name, value in (("ANTHROPIC_API_KEY", "not-a-key"), ("MODEL_PROVIDER", "anthropic")):
        monkeypatch.setenv(name, value)
    monkeypatch.delenv("MODEL_ID", raising=False)
    monkeypatch.setattr(evaluate, "WAITS", (0,))
    last = {t: db.one(f"select coalesce(max(id), 0) as n from {t}")["n"] for t in ("draft", "phrase", "finding_run")}
    before = db.all("select id, state from phrase where state <> 'removed'")
    db.run("update phrase set state = 'removed'")

    def ask(name, /, who="marta", company=BANK, status=200, **given):
        got, reply = api.answer(db, name, who, json.dumps({"company": company, **given}))
        assert got == status, reply
        return reply
    yield ask
    runs.stop()
    until(lambda: not runs.busy())
    db.run("delete from draft where id > %s", last["draft"])      # with its tests
    db.run("delete from finding_run where id > %s", last["finding_run"])
    db.run("delete from phrase where id > %s", last["phrase"])
    for p in before:
        db.run("update phrase set state = %s where id = %s", p["state"], p["id"])
    db.run("delete from release where origin = 'draft' and draft is null and not active and activated is null")


class Model:
    """The stand-in: `opens(phrase, new)` says which topics it asks for, and `replies(phrase, new)` what the chat answers. `new`: whether it has the draft in front."""

    def __init__(self):
        self.asked, self.lock = [], threading.Lock()
        self.opens, self.replies, self.is_new, self.language, self.on = (lambda p, new: [FEES]), (lambda p, new: "Nothing."), (lambda system, said: NEW in system), "es", None

    def make(self, name=None):
        outer = self

        class One(Scripted):
            async def stream(self, messages, tool_specs=None, system_prompt=None, **named):
                tools, system = [t["name"] for t in tool_specs or []], str(system_prompt)
                said, asked = json.dumps(messages, ensure_ascii=False), next(b["text"] for b in messages[0]["content"] if "text" in b)
                if "Noticed" in tools:
                    self.turns = [[("Noticed", {"signals": [], "language": outer.language, "case_in_english": "x"})]]
                elif "Name the language" in system:
                    self.turns = [outer.language]
                else:
                    new, conversation = outer.is_new(system, said), "toolResult" in said
                    if not conversation:
                        with outer.lock:
                            outer.asked.append((asked, new))
                        if outer.on:
                            outer.on(asked, new)
                    turn = outer.replies(asked, new) if conversation else outer.opens(asked, new)
                    self.turns = [turn if isinstance(turn, (str, Exception)) else [x if isinstance(x, tuple) else ("open_topic", {"topic": x}) for x in turn] or "ok"]
                async for event in super().stream(messages, tool_specs, system_prompt, **named):
                    yield event
        return One()

    def count(self, phrase, new):
        return self.asked.count((phrase, new))


@pytest.fixture
def model(monkeypatch):
    model = Model()
    monkeypatch.setattr(evaluate, "make_model", model.make)
    return model


def add(desk, *lines, topic=FEES, market="ES", language="es", **more):
    return desk("phrase_add", topic=topic, market=market, language=language, text="\n".join(lines), **more)


class Draft:
    def __init__(self, desk, kind="topic", card=FEES, who="marta", company=BANK):
        self.desk, self.who, self.company, self.page = desk, who, company, {"kind": kind, "card": card}
        self.id = desk("draft_open", who, company, **self.page)["id"]
        self.now = desk("draft_get", who, company, id=self.id)

    @property
    def revision(self):
        return self.desk("draft_get", self.who, self.company, id=self.id)["draft"]["revision"]

    def put(self, kind=None, card=None, **changes):
        page = {"kind": kind, "card": card} if kind else self.page
        body = self.desk("draft_get", self.who, self.company, id=self.id, page=page)["piece"]["body"]
        self.desk("draft_put", self.who, self.company, id=self.id, revision=self.revision, **page, body={**body, **changes})

    def get(self, **given):
        return self.desk("draft_test_get", self.who, self.company, id=self.id, **given)

    def test(self, status=200, wait=True, **given):
        reply = self.desk("draft_test", self.who, self.company, status, **{"id": self.id, "revision": self.revision, **given})
        if wait and status == 200:
            until(lambda: not runs.busy())
        return reply

    def two(self, status=200, **given):
        return self.desk("draft_alternative", self.who, self.company, status, **{"id": self.id, "revision": self.revision, **given})


def own(draft, answer, market="IT"):
    """The countries of the article, with another answer in one of them."""
    body = draft.desk("draft_get", id=draft.id)["piece"]["body"]
    return {**body.get("by_market", {}), market: {"answer": answer}}


def result(page, n=-1):
    return page["versions"][n]["result"]


def read(part, how):
    return {p["text"] for p in part["phrases"] if p["reads"] == how}


# ---- 1: what it wins and what the neighbours lose

def test_eight_won_and_one_lost_by_a_neighbour(db, desk, model):
    draft = Draft(desk)
    draft.put(covers=NEW)
    near = draft.get()["plan"]["near"][0]["id"]
    won, steady = [f"won {x}" for x in "abcdefgh"], ["always one", "never one"]
    add(desk, *won, *steady)
    add(desk, "lost", "kept", topic=near)

    def opens(phrase, new):
        if phrase in ("lost", "kept"):
            return [FEES] if new and phrase == "lost" else [near]
        return [FEES] if phrase == "always one" or new and phrase in won else [near]
    model.opens = opens
    plan = draft.get()["plan"]
    assert (plan["n"], plan["cost"], plan["phrases"], plan["others"], plan["answers"]) == (24, None, 10, 2, 0) and plan["few"] == []
    draft.test()
    r = result(draft.get())
    assert read(r["found"], "better") == set(won) and (r["found"]["before"], r["found"]["after"]) == ({"right": 1, "n": 10}, {"right": 9, "n": 10})
    assert (r["others"]["worse"], r["losses"], r["missing"], r["repeat"], r["ended"]) == (1, 1, 0, 0, True)
    lost, = (p for p in r["others"]["phrases"] if p["reads"] == "worse")
    assert lost["text"] == "lost" and (lost["before"], lost["after"]) == ({"right": 5, "n": 5, "opened": [{"id": near, "name": lost["expected"]["name"]}]}, {"right": 0, "n": 5, "opened": [{"id": FEES, "name": "Account fees and prices"}]})
    # 5: only those that change are repeated, on both sides
    assert all(model.count(p, new) == 5 for p in [*won, "lost"] for new in (True, False)) and all(model.count(p, new) == 1 for p in [*steady, "kept"] for new in (True, False))
    # 6: what it was made with
    assert r["model"] == "claude-sonnet-5-6" and r["base_label"].startswith("Published, release ") and r["release_label"].startswith("Draft: ") and len(r["found"]["phrases"] + r["others"]["phrases"]) == 12
    assert {p["text"] for p in r["found"]["phrases"]} == {*won, *steady} and all(p["language"] == "Spanish" or p["language"] for p in r["found"]["phrases"])
    # 8: the estimate was what ran, without the repetitions
    assert len({x for x in model.asked}) == plan["n"]
    kept = db.one("select summary, revision from draft_test where draft = %s", draft.id)
    assert kept["summary"]["found"]["better"] == 8 and kept["summary"]["others"]["worse"] == 1 and kept["revision"] == 1


def test_a_phrase_that_is_not_steady_is_not_clear(desk, model):
    draft, turn = Draft(desk), {"n": 0}
    draft.put(covers=NEW)
    add(desk, "odd", "flat")

    def opens(phrase, new):
        if phrase == "flat" or not new:
            return [FEES]
        turn["n"] += 1
        return [] if turn["n"] in (1, 3) else [FEES]       # three of five
    model.opens = opens
    draft.test()
    r = result(draft.get())
    odd = next(p for p in r["found"]["phrases"] if p["text"] == "odd")
    assert (odd["before"]["right"], odd["after"]["right"], odd["after"]["n"], odd["reads"]) == (5, 3, 5, "unclear") and r["losses"] == 0


@pytest.mark.parametrize("before, after, says", [((5, 5), (0, 5), "worse"), ((0, 5), (5, 5), "better"), ((5, 5), (3, 5), "unclear"), ((5, 5), (2, 5), "worse"), ((4, 5), (5, 5), "unclear"), ((1, 1), (0, 1), "unclear"),
                                                 ((1, 1), (1, 1), "same"), ((0, 1), (0, 5), "same"), ((2, 5), (2, 5), "unclear"), ((3, 3), (0, 3), "worse"), ((3, 3), (2, 3), "unclear"), ((10, 10), (6, 10), "unclear")])
def test_how_two_counts_are_read(before, after, says):
    assert testing._reading(*({"right": k, "n": n} for k, n in (before, after))) == says


# ---- 2: a result belongs to a text

def test_editing_after_the_test_makes_it_old(db, desk, model):
    draft = Draft(desk)
    assert draft.get()["changed"] is False and "Nothing has been changed" in draft.test(status=400)["error"]
    draft.put(covers=NEW)
    add(desk, "one")
    assert testing.ready(db, draft.id)["state"] == "untested"
    draft.test()
    assert testing.ready(db, draft.id) == {"ok": True, "state": "tested", "reasons": []} and draft.get()["plan"]["n"] == 0
    assert "asked already" in draft.test(status=400)["error"]
    id = result(draft.get())["id"]
    draft.put(covers=f"{NEW}. More")
    page = draft.get()
    assert page["versions"] == [] and page["earlier"]["id"] == id and page["earlier"]["current"] is False
    ready = testing.ready(db, draft.id)
    assert not ready["ok"] and ready["state"] == "old" and "after testing" in ready["reasons"][0]
    assert page["plan"]["n"] == 1      # what is published does not have to be asked again
    draft.put(covers=NEW)              # the same text as was tested
    assert result(draft.get())["id"] == id and testing.ready(db, draft.id)["ok"]


def test_a_draft_that_somebody_else_changed_is_not_tested(desk, model):
    draft = Draft(desk)
    draft.put(covers=NEW)
    add(desk, "one")
    assert draft.test(status=409, revision=0)["now"] == {"revision": 1}
    draft.put(covers="")
    page = draft.get()
    assert page["problems"] == ["Description is empty."] and page["plan"] is None
    assert "Description is empty" in draft.test(status=400)["error"] and model.asked == []


def test_publishing_meanwhile_keeps_the_result_and_says_so(db, desk, model):
    draft = Draft(desk)
    draft.put(covers=NEW)
    add(desk, "one")
    draft.test()
    loading.load(db, BANK, "tests", replace=True)
    r = result(draft.get())
    assert r["outdated"] and r["found"]["after"]["n"] == 1 and draft.get()["plan"]["n"] == 2
    assert testing.ready(db, draft.id)["state"] == "outdated"


# ---- 3: only what can change is asked

def test_changing_only_an_answer_asks_no_phrase(db, desk, model):
    draft = Draft(desk, "article", FEE)
    add(desk, "one", "two")
    add(desk, "¿cómo no pago?", article=FEE)
    draft.put(answer="Ask us. It costs 7 €.")
    plan = draft.get()["plan"]
    card = db.one("select body from source_card where kind = 'article' and id = %s and release = %s", FEE, drafts.active(db, BANK))["body"]
    markets = [m for m in card["markets"] if m not in card["by_market"]]      # the others have an answer of their own
    assert (plan["phrases"], plan["others"], plan["near"], plan["why"]) == (0, 0, [], testing.SAME) and plan["answers"] == len(markets) and plan["n"] == 2 * len(markets)
    model.is_new = lambda system, said: "Ask us." in said
    model.replies = lambda p, new: "Cuesta 7 €." if new else "Cuesta 5 €."
    draft.test()
    r = result(draft.get())
    assert db.one("select count(*) as n from finding_run where draft = %s or scope ? 'draft_test'", draft.id)["n"] == 0
    assert r["found"]["phrases"] == [] and {a["market"] for a in r["answers"]} == set(markets)
    es = next(a for a in r["answers"] if a["market"] == "ES")
    assert (es["asked"], es["before"]["text"], es["after"]["text"]) == ("¿cómo no pago?", "Cuesta 5 €.", "Cuesta 7 €.") and es["before"]["opened"] == [FEES]
    assert es["facts"] == ["The new answer no longer says 5 €", "The new answer says 7 €, and the published one did not"]
    other = next(a for a in r["answers"] if a["market"] != "ES")      # it has no phrase of its own: the article's question, in English
    assert other["language"] == "English" and "Answers in another language: Spanish" in other["facts"]


def test_the_questions_of_an_article_only_count_with_many_topics(db, desk, model, monkeypatch):
    draft = Draft(desk, "article", FEE)
    add(desk, "one")
    draft.put(questions=["How do I pay nothing?"])
    plan = draft.get()["plan"]
    assert plan["phrases"] == 0 and plan["answers"] > 0
    monkeypatch.setattr("assistant.knowledge.INDEX_LIMIT", 10)
    assert draft.get()["plan"]["phrases"] == 1


def test_one_country_changes_and_only_its_answer_is_asked(desk, model):
    draft = Draft(desk, "article", FEE)
    draft.put(by_market=own(draft, "In Italy it is another."))
    assert draft.get()["plan"]["answers"] == 1


def test_a_change_with_nothing_to_test_does_not_need_it(db, desk, model):
    service = db.one("select id from source_card where kind = 'service' and release = %s and department = 'customer-care' limit 1", drafts.active(db, BANK))["id"]
    draft = Draft(desk, "service", service, who="alba")
    draft.put(name="Another name")
    page = draft.get()
    assert (page["plan"]["n"], page["versions"]) == (0, []) and testing.ready(db, draft.id) == {"ok": True, "state": "nothing", "reasons": []}
    assert "nothing to test" in draft.test(status=400)["error"]


def test_the_reading_without_a_release_is_that_of_the_release(db, desk, published):
    """The estimate is made without building a release: it must have in front the same that the assistant would."""
    draft = Draft(desk)
    draft.put(covers=NEW)
    row = db.one("select * from draft where id = %s", draft.id)
    v, = testing.versions(db, row)
    for company, release, reading in ((BANK, drafts.release_for(db, draft.id), testing.Reading(v["documents"], v["cards"])), (BANK, published[BANK], testing._published(db, published[BANK])),
                                      (SHOP, published[SHOP], testing._published(db, published[SHOP]))):
        real = Company(db, company, release)
        for m in real.info["markets"]:
            assert reading.map(m, "customer") == real.map(m, "customer"), (company, m)


# ---- 4: what code points out

@pytest.mark.parametrize("was, now, gone", [
    ("Up to 100,000 € are covered", "Se cubre todo", ["100,000 €"]), ("1.000 €", "1,000 €", []), ("1 000 euros", "1.000 €", []), ("€1,000", "1000 EUR", []), ("14 days", "14 months", ["14 days"]),
    ("catorce días", "14 Tage", []), ("catorce días", "pronto", ["14 days"]), ("in 14 working days", "soon", ["14 working days"]), ("in 14 days or so", "soon", ["14 days"]), ("3 cards", "cards", ["3"]),
    ("un mes", "nada", []), ("5 € and 5 €", "", ["5 €"]), ("2.50 €", "2,50 €", []), ("de 7 a 14 días", "7 días", ["14 días"])])
def test_the_figures_that_are_lost(was, now, gone):
    assert wording.lost(was, now) == gone


def test_a_test_that_counts_the_stops_is_not_enough_to_sign(db, desk, model):
    """And what it answered is not taken for what the chat says without them."""
    stop = desk("stop_now", kind="article", card="vela-price")["stop"]
    try:
        draft = Draft(desk, "article", "vela-price")
        draft.put(by_market=own(draft, "Costa ora 10 €."))
        draft.test(stops=True)
        assert draft.get()["versions"][0]["result"]["stops"] and testing.ready(db, draft.id)["state"] == "stopped"
        asked = len(model.asked)
        plan = draft.get()["plan"]
        assert plan["again"] and plan["n"] == 2, "the answers with the stops are not used again"
        draft.test()
        assert len(model.asked) == asked + 2 and testing.ready(db, draft.id)["state"] != "stopped" and not draft.get()["versions"][0]["result"]["stops"]
        assert draft.get(stops=True)["plan"]["n"] == 0
        draft.test(stops=True)
        draft.test()      # there is nothing to ask, and it counts again
        assert testing.ready(db, draft.id)["state"] != "stopped"
    finally:
        db.run("delete from stop where id = %s", stop)


def test_what_else_code_points_out(desk, model):
    a, b = {"text": "x", "to": None, "language": "es", "asks": False}, {"text": "y", "to": "Cards", "language": "de", "asks": True}
    assert testing._said(testing.facts(a, b, "es"), {"de": "German"}) == ["Answers in another language: German", "Passes the case to a person: Cards", "Proposes to do something, and asks for confirmation"]
    assert testing._said(testing.facts(b, a, "es"), {}) == ["It no longer passes the case to a person"]
    assert testing.facts(b, b, "de") == [{"kind": "both_to_person"}] and testing.facts(a, {"error": "x"}, "es") == testing.facts(None, a, "es") == []


def test_passing_to_a_person_is_seen_in_a_real_conversation(desk, model):
    draft = Draft(desk, "article", FEE)
    draft.put(by_market=own(draft, "Ask us."))
    model.is_new, model.language = (lambda system, said: "Ask us." in said), "en"
    turns = iter([[("pass_to_team", {"department": "accounts", "reason": "no_answer", "language": "en", "case_in_english": "x"})]])
    model.replies = lambda p, new: next(turns, "Somebody will write.") if new else "It costs 5 €."
    draft.test()
    a, = result(draft.get())["answers"]
    assert any(f.startswith("Passes the case to a person") for f in a["facts"]) and "Somebody will write." in a["after"]["text"]


# ---- 7: apart from the Experiments, and without leaving traces

def test_the_test_does_not_touch_the_experiments_nor_what_customers_get(db, desk, model):
    draft = Draft(desk)
    draft.put(covers=NEW)
    draft.put("article", FEE, answer="Ask us.")
    add(desk, "one")
    tables = ("experiment", "experiment_result", "conversation", "support_case", "action_done", "thing", "event", "human_agent")
    count = lambda: {t: db.one(f"select count(*) as n from {t}")["n"] for t in tables}  # noqa: E731
    history, before, active = experiments.history(db, BANK), count(), drafts.active(db, BANK)
    draft.test()
    assert count() == before and experiments.history(db, BANK) == history and drafts.active(db, BANK) == active and result(draft.get())["ended"]
    assert desk("finding_table")["run"] is None      # nor does it look like a run of the page of topics


# ---- Errors, stopping and using what is known

def test_an_error_is_not_a_result_and_only_that_is_repeated(db, desk, model):
    draft, broken = Draft(desk), {"on": True}
    draft.put(covers=NEW)
    add(desk, "good", "bad")
    model.opens = lambda p, new: RuntimeError("overloaded") if p == "bad" and new and broken["on"] else [FEES]
    draft.test()
    page = draft.get()
    r = result(page)
    assert (r["missing"], r["found"]["after"], page["plan"]["n"], r["losses"]) == (1, {"right": 1, "n": 1}, 1, 0) and testing.ready(db, draft.id)["state"] == "partial"
    broken["on"], model.asked[:] = False, []
    draft.test()
    assert set(model.asked) == {("bad", True)} and result(draft.get())["missing"] == 0 and testing.ready(db, draft.id)["ok"]
    rows = db.all("select from_run from finding_result where run = (select after_run from draft_test where draft = %s order by id desc limit 1)", draft.id)
    assert sorted(r["from_run"] is None for r in rows) == [False, True]


def test_stopping_keeps_what_was_done_and_the_rest_can_be_asked(db, desk, model):
    draft, go = Draft(desk), threading.Event()
    draft.put(covers=NEW)
    add(desk, *(f"phrase {x}" for x in "abcdefghij"))
    model.on = lambda *_: go.wait(10)
    draft.test(wait=False)
    page = draft.get()
    assert page["run"] == {"planned": 20, "done": 0, "repeats": 0, "stopping": False} and page["plan"] is None and page["busy"] and testing.ready(db, draft.id)["state"] == "running"
    assert "already running" in draft.test(status=400)["error"] and "already running" in desk("finding_run", status=400, scope={"topic": FEES})["error"]
    draft.put(covers=f"{NEW}. More")      # somebody goes on writing: the test ends with its own text
    draft.put(covers=NEW)
    desk("draft_test_stop", id=draft.id)
    assert draft.get()["run"]["stopping"]
    go.set()
    until(lambda: not runs.busy())
    page = draft.get()
    done = 20 - result(page)["missing"]
    assert 0 < done < 20 and page["plan"]["n"] == 20 - done
    draft.test()
    assert result(draft.get())["missing"] == 0 and len(model.asked) == 20


def test_published_results_are_used_again_for_seven_days(db, desk, model):
    add(desk, "one", "two")
    desk("finding_run", scope={"topic": FEES})
    until(lambda: not runs.busy())
    model.asked.clear()
    draft = Draft(desk)
    draft.put(covers=NEW)
    assert draft.get()["plan"]["n"] == 2
    draft.test()
    assert set(model.asked) == {("one", True), ("two", True)} and result(draft.get())["published_at"]
    db.run("update finding_result set at = now() - interval '8 days'")
    db.run("update phrase set text = 'three' where text = 'two'")
    draft.put(covers=f"{NEW}. More")
    assert draft.get()["plan"]["n"] == 4


def test_the_price(db, desk, model):
    draft = Draft(desk)
    draft.put(covers=NEW)
    add(desk, "one")
    assert draft.get()["plan"]["cost"] is None
    draft.test()
    each = (2 + 10) / 1e6
    assert result(draft.get())["cost"] == pytest.approx(each)      # of what the draft asked
    add(desk, "two", "three")
    assert draft.get()["plan"]["cost"] == pytest.approx(4 * each)
    draft.put("article", FEE, answer="Ask us.")
    assert draft.get()["plan"]["cost"] is None or db.one("select 1 from experiment limit 1")
    draft.test()
    plan_of = db.one("select used, cost from draft_test where draft = %s order by id desc limit 1", draft.id)
    assert plan_of["used"]["talks"] == 2 * len(result(draft.get())["answers"]) and plan_of["cost"] > 0
    draft.put("article", FEE, answer="Ask us now.")
    assert draft.get()["plan"]["cost"] > 0


# ---- The neighbours

def test_the_neighbours_and_those_that_a_person_adds(db, desk, model):
    draft = Draft(desk)
    draft.put(covers=NEW)
    plan = draft.get()["plan"]
    assert [t["id"] for t in plan["targets"]] == [FEES] and len(plan["near"]) == 3 and plan["near"][0]["why"] == "concepts" and plan["few"][0]["n"] == 0
    assert FEES not in [t["id"] for t in plan["more"]]
    far = plan["more"][-1]["id"]
    add(desk, "one")
    model.opens = lambda p, new: [far]
    desk("finding_run", scope={"topic": FEES})
    until(lambda: not runs.busy())
    assert {"id": far, "why": "mistake"}.items() <= next(t for t in draft.get()["plan"]["near"] if t["id"] == far).items()
    other = next(t["id"] for t in draft.get()["plan"]["more"] if t["id"] != far)
    add(desk, "far away", topic=other)
    page = draft.get(extra_topics=[other, "nothing"])
    assert (page["plan"]["others"], page["plan"]["near"][-1]["why"]) == (1, "added")
    draft.test(extra_topics=[other])
    assert draft.get()["plan"]["extra"] == [other] and result(draft.get())["others"]["after"]["n"] == 1
    for wrong in ("x", [1], ["x"] * 51):
        desk("draft_test_get", status=400, id=draft.id, extra_topics=wrong)


# ---- What a person says

def test_the_mark_of_a_person_and_accepting_a_loss(db, desk, model):
    draft = Draft(desk, "article", FEE)
    draft.put(by_market=own(draft, "Ask us."))
    model.is_new = lambda system, said: "Ask us." in said
    model.replies = lambda p, new: "no" if new else "yes"
    draft.test()
    r = result(draft.get())
    mark = {"test": r["id"], "article": FEE, "market": "IT"}
    assert r["answers"][0]["mark"] and "Nothing gets worse" in desk("draft_accept_loss", status=400, test=r["id"], text="fine")["error"]
    desk("draft_verdict", status=400, **mark)
    desk("draft_verdict", status=400, **mark, verdict="great")
    desk("draft_verdict", status=400, **{**mark, "market": "ES"}, verdict="same")
    desk("draft_verdict", status=403, who="joana", **mark, verdict="same")
    page = desk("draft_verdict", **mark, verdict="worse", note="It says less")
    a, = result(page)["answers"]
    assert (a["verdict"], a["note"], a["by"], result(page)["losses"]) == ("worse", "It says less", "Marta Ríos", 1) and testing.ready(db, draft.id)["state"] == "worse"
    assert desk("draft_accept_loss", status=400, test=r["id"], text="  ")["field"] == "text"
    page = desk("draft_accept_loss", test=r["id"], text="The old one was wrong")
    assert (result(page)["accepted_loss"], result(page)["accepted_by"]) == ("The old one was wrong", "Marta Ríos") and testing.ready(db, draft.id)["ok"]
    said = [x["what"] for x in db.all("select what from record where about_kind = 'draft' and about_id = %s order by id desc limit 3", str(draft.id))]
    assert said == ["accepted that something gets worse", "compared an answer", "tested a draft"]
    draft.put(by_market=own(draft, "Ask us later."))
    desk("draft_verdict", status=409, **mark, verdict="same")
    desk("draft_accept_loss", status=409, test=r["id"], text="x")


# ---- Two wordings

def test_two_wordings_are_tested_together_and_one_stays(db, desk, model):
    draft = Draft(desk)
    draft.two(status=400, do="try", card=FEES)
    draft.put(covers=NEW)
    add(desk, "one", "two")
    assert draft.get()["try"] == [{"id": FEES, "name": "Account fees and prices"}]
    draft.test()
    first = result(draft.get())["id"]
    db.run("update draft_test set accepted_loss = 'fine' where id = %s", first)
    draft.two(do="try", card=FEES)
    draft.two(status=400, do="try", card=FEES)
    page = draft.get()
    assert page["two"]["written"] is False and len(page["versions"]) == 1 and result(page)["id"] == first and page["try"] == []
    assert any("two wordings" in x for x in drafts.signable(db, draft.id)["reasons"])
    draft.put(covers="Second try")
    model.asked.clear()
    model.is_new, model.opens = (lambda system, said: "B" if "Second try" in system else NEW in system), lambda p, new: [] if new == "B" and p == "two" else [FEES]
    page = draft.get()
    assert page["two"]["written"] and page["plan"]["n"] == 2 and [v["name"] for v in page["versions"]] == ["A"]      # A was tested already
    draft.test()
    assert {x for x in model.asked if x[1] is True} == set()
    page = draft.get()
    assert [v["name"] for v in page["versions"]] == ["A", "B"] and [v["result"]["found"]["after"]["right"] for v in page["versions"]] == [2, 1] and result(page)["losses"] == 1
    assert [v["result"]["accepted_loss"] for v in page["versions"]] == ["fine", None]      # that of A goes on with it
    revision = draft.revision
    draft.two(do="use", keep="A")
    page = draft.get()
    assert draft.revision == revision + 1 and page["two"] is None and result(page)["found"]["after"]["right"] == 2 and testing.ready(db, draft.id)["ok"]
    assert desk("draft_get", id=draft.id)["piece"]["body"]["covers"] == NEW
    draft.two(status=400, do="use", keep="A")


def test_both_wordings_are_asked_if_none_was(db, desk, model):
    draft = Draft(desk)
    draft.put(covers=NEW)
    add(desk, "one")
    draft.two(do="try", card=FEES)
    draft.put(covers="Second try")
    assert draft.get()["plan"]["n"] == 3
    draft.test()
    assert model.asked.count(("one", True)) == 1 and len(model.asked) == 3 and len(draft.get()["versions"]) == 2
    revision = draft.revision
    draft.two(do="use", keep="B")
    page = draft.get()
    assert draft.revision == revision and result(page)["found"]["after"]["n"] == 1 and desk("draft_get", id=draft.id)["piece"]["body"]["covers"] == "Second try"


# ---- Who may, and other companies

def test_everybody_reads_and_only_whoever_proposes_tests(db, desk, model):
    draft = Draft(desk)
    draft.put(covers=NEW)
    add(desk, "one")
    draft.test()
    for who in ("claire", "carmen", "iker", "andres"):
        page = desk("draft_test_get", who=who, id=draft.id)
        assert not page["can"] and result(page)["ended"]
        for name, given in (("draft_test", {"revision": 1}), ("draft_test_stop", {}), ("draft_accept_loss", {"test": result(page)["id"], "text": "x"})):
            desk(name, who=who, status=403, id=draft.id, **given)
    joana = desk("draft_test_get", who="joana", id=draft.id)
    assert joana["can"] and joana["try"] == []
    desk("draft_alternative", who="joana", status=403, id=draft.id, revision=1, do="try", card=FEES)
    shop = db.one("select person from permission where company = %s and key = 'owner' limit 1", SHOP)["person"]
    desk("draft_test_get", who=shop, company=SHOP, status=400, id=draft.id)
    desk("draft_accept_loss", who=shop, company=SHOP, status=400, test=result(joana)["id"], text="x")
    desk("draft_discard", id=draft.id)
    assert not draft.get()["can"] and "discarded" in desk("draft_test", status=400, id=draft.id, revision=1)["error"]


def test_a_small_company_without_topics(db, desk, model):
    who = db.one("select person from permission where company = %s and key = 'owner' limit 1", SHOP)["person"]
    article = db.one("select id, body from source_card where release = %s and kind = 'article' limit 1", drafts.active(db, SHOP))
    draft = Draft(desk, "article", article["id"], who=who, company=SHOP)
    assert draft.get()["plan"] is None
    concept = article["body"]["concepts"][0]
    add(lambda name, **given: desk(name, who=who, company=SHOP, **given), "x", topic=concept)
    draft.put(questions=["Something else entirely"])      # there the description of a topic is its questions
    page = draft.get()
    assert [t["id"] for t in page["plan"]["targets"]] == [concept] and page["plan"]["phrases"] == 1
    model.opens, model.is_new = (lambda p, new: [concept]), lambda system, said: "Something else entirely" in system
    draft.test()
    assert result(draft.get())["found"]["after"] == {"right": 1, "n": 1} and result(draft.get())["answers"]


def test_without_a_key_nothing_is_asked(desk, model, monkeypatch):
    draft = Draft(desk)
    draft.put(covers=NEW)
    add(desk, "one")
    monkeypatch.delenv("ANTHROPIC_API_KEY")
    assert "ANTHROPIC_API_KEY is not set" in draft.test(status=400)["error"] and not draft.get()["engine"]["ready"] and model.asked == []


def test_the_table_of_topics_does_not_count_what_was_copied(db, desk, model):
    add(desk, "one")
    draft = Draft(desk)
    draft.put(covers=NEW)
    draft.test()
    each = finding._price(db, BANK, "claude-sonnet-5-6")
    draft.put(covers=f"{NEW}. More")
    draft.test()
    assert finding._price(db, BANK, "claude-sonnet-5-6") == pytest.approx(each) and re.match(r"Published", desk("finding_table")["label"])


def test_whoever_signs_sees_what_the_chat_would_answer(db, desk, model, monkeypatch):
    monkeypatch.setattr(full_check, "ready", lambda *_: {"ok": True, "state": "ok", "reasons": []})
    draft = Draft(desk, "article", FEE)
    draft.put(answer="Ask us in the app.", source="Price list 2027")
    model.is_new, model.replies = (lambda system, said: "Ask us in the app." in said), (lambda p, new: "Now it is this." if new else "It was that.")
    draft.test()
    r = result(draft.get())
    for a in r["answers"]:
        desk("draft_verdict", test=r["id"], article=a["article"], market=a["market"], verdict="worse" if a["market"] == "ES" else "same", note="")
    desk("draft_accept_loss", test=r["id"], text="It is shorter")
    desk("draft_ask", id=draft.id, revision=draft.revision, reason="Shorter")
    test = desk("review_get", "luis", draft=draft.id)["test"]
    said = test["said"]
    assert (said["n"], said["better"], said["worse"], said["phrases"]) == (len(r["answers"]), 0, 1, []) and test["accepted_loss"] == "It is shorter"
    one = next(a for a in said["answers"] if a["verdict"] == "worse")
    assert one["country"] == "Spain" and one["before"] == {"text": "It was that."} and one["after"] == {"text": "Now it is this."} and one["article"] and one["language"]
