"""A draft tried with invented customers: what they are told is compared with the source, a failure stops the signature, and nobody pays twice for the same. No real model is called."""
import json
import threading
import time

import pytest
from scripted import Scripted
from test_signing import dates

import evaluate
from assistant.db import as_jsonb
from desk import api, evidence, full_check, rehearsals, rehearsing, replaying, runs, testing

BANK, FEES, NAME = "banco-de-pruebas", "account-fees", "How do I move the day of my card payment?"
DAY = "You can move the payment day once every 60 days"
OWED = "if you have no unpaid instalments"
SOURCE = f"{DAY}, {OWED}. In Portugal it can be moved once every 90 days."
GOOD = f"{DAY}, {OWED}."
FACTS = {"day": {"says": f"{DAY}.", "quote": DAY, "kind": "figure"}, "owed": {"says": "The payment day can only be moved if there are no unpaid instalments.", "quote": OWED, "kind": "condition"},
         "pt": {"says": "In Portugal the payment day can be moved once every 90 days.", "quote": "In Portugal it can be moved once every 90 days", "kind": "country", "country": "PT"}}
TELLS = {FACTS["day"]["says"]: "60 days", FACTS["owed"]["says"]: OWED, FACTS["pt"]["says"]: "90 days"}      # the words with which the stand-in of the judge believes that it was told


def until(ready):
    end = time.time() + 30
    while not ready():
        assert time.time() < end, "it does not finish"
        time.sleep(0.02)


class Model:
    """The stand-in of the three: the assistant reads out what it finds of the draft, the customer asks once, and the judge looks for some words."""

    def __init__(self):
        self.facts, self.extra, self.fails, self.asked, self.kinds, self.hold, self.lock = list(FACTS), "", lambda said: False, [], [], None, threading.Lock()

    def make(self, name=None):
        outer = self

        class One(Scripted):
            async def stream(self, messages, tool_specs=None, system_prompt=None, **named):
                tools, said = [t["name"] for t in tool_specs or []], json.dumps(messages, ensure_ascii=False)
                asked = next(b["text"] for b in messages[0]["content"] if "text" in b)
                form = next((x for x in ("Facts", "Customer", "Turn", "Raised", "Extras", "Verdict", "Noticed") if x in tools), None)
                with outer.lock:
                    outer.kinds.append(form or "assistant")
                if form:
                    self.turns = [[(form, outer.form(form, asked))]]
                elif "Name the language" in str(system_prompt):
                    self.turns = ["en"]
                elif "toolResult" not in said:
                    if outer.hold:
                        outer.hold.wait(20)
                    with outer.lock:
                        outer.asked.append(asked)
                    self.turns = [RuntimeError("no answer") if outer.fails(asked) else [("open_topic", {"topic": FEES})]]
                else:
                    self.turns = [outer.read(said)]
                async for event in super().stream(messages, tool_specs, system_prompt, **named):
                    yield event
        return One()

    def read(self, said):
        return next((x for x in reversed(said.replace("\\", "").split('"')) if "payment day" in x and "?" not in x), "I do not know.")

    def form(self, form, asked):
        if form == "Noticed":
            return {"signals": [], "language": "en", "case_in_english": "x"}
        given = json.loads(asked)
        if form == "Facts":
            return {"facts": [FACTS[k] if isinstance(k, str) else k for k in self.facts]}
        if form == "Customer":
            return {"asks": f"About: {given['fact']}", "wants": "To pay on another day", "hides": "", "opens": f"{given['fact']} {given['country']}?"}
        if form == "Turn":
            return {"ends": True}
        if form == "Raised":
            return {"raised": True, "words": given["customer_wrote"][0]}
        if form == "Extras":
            return {"claims": [{"quote": self.extra, "why": "Nothing says it"}] if self.extra and self.extra in given["assistant_said"] else []}
        return {"sentences": [{"number": int(n), "told": "yes" if TELLS.get(s, "") in given["reply"] else "no"} for n, s in given["sentences"].items()]}


@pytest.fixture
def model(monkeypatch):
    found = Model()
    monkeypatch.setattr(evaluate, "make_model", found.make)
    return found


@pytest.fixture
def desk(db, published, model, monkeypatch):
    """What the page can ask, with drafts that need no other test. At the end everything is as it was."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "not-a-key")
    monkeypatch.setenv("MODEL_PROVIDER", "anthropic")
    monkeypatch.delenv("MODEL_ID", raising=False)
    monkeypatch.setattr(evaluate, "WAITS", ())
    monkeypatch.setattr(testing, "ready", lambda db, draft: {"ok": True, "state": "tested", "reasons": []})
    monkeypatch.setattr(full_check, "ready", lambda *_: {"ok": True, "state": "ok", "reasons": []})
    monkeypatch.setattr(replaying, "ready", lambda *_: {"ok": True, "way": None, "reasons": []})
    monkeypatch.setattr(evidence, "question", lambda *_: None)
    last = {t: db.one(f"select coalesce(max(id), 0) as n from {t}")["n"] for t in ("draft", "source", "setting_request")}

    def ask(name, /, who="marta", company=BANK, status=200, **given):
        got, reply = api.answer(db, name, who, json.dumps({"company": company, **given}))
        assert got == status, reply
        return reply
    yield ask
    if model.hold:
        model.hold.set()
    until(lambda: not runs.waiting(lambda r: True))
    for t in ("setting_request", "source"):
        db.run(f"delete from {t} where id > %s", last[t])
    db.run("update release set active = false where draft > %s", last["draft"])
    db.run("delete from release where draft > %s", last["draft"])
    db.run("delete from draft where id > %s", last["draft"])


def setting(db, **changes):
    with db.tx() as c:
        id = c.execute("insert into setting_request (company, reason, author, state, signed_by, signed_at) values (%s, 'tests', 'andres', 'active', 'birgit', now()) returning id", (BANK,)).fetchone()["id"]
        for key, value in changes.items():
            c.execute("insert into setting_change values (%s, %s, '0', %s)", (id, f"rehearsal.{key}", as_jsonb(value)))


class Draft:
    """A new article, written by Marta."""

    def __init__(self, desk, answer=GOOD, source=SOURCE, **more):
        self.desk = desk
        made = desk("draft_new", kind="article", topic=FEES, name=NAME)
        self.id, self.card = made["id"], made["card"]
        self.write(answer, source, **more)

    def write(self, answer, source=SOURCE, own="In Portugal, you can move the payment day once every 90 days."):
        body = self.desk("draft_get", id=self.id)["piece"]["body"]
        self.desk("draft_put", id=self.id, revision=self.revision, kind="article", card=self.card, body={
            "questions": body["questions"], "concepts": body["concepts"], "answer": answer, "by_market": {"PT": {"answer": own}} if own else {}, "source": [{"where": "Card terms", **({"sentence": source} if source else {})}]})

    @property
    def revision(self):
        return self.desk("draft_get", id=self.id)["draft"]["revision"]

    def get(self, who="marta"):
        return self.desk("rehearsal_get", who, id=self.id)

    def wait(self):
        until(lambda: not rehearsals._going(self.id))
        return self.get()

    def go(self, round="full", **more):
        self.desk("rehearsal_start", id=self.id, revision=self.revision, round=round, **more)
        return self.wait()

    def left(self):
        return self.desk("draft_risk", id=self.id)["left"]

    def send(self, status=200, **more):
        return self.desk("draft_ask", status=status, id=self.id, revision=self.revision, reason="Customers ask it", **more)

    @property
    def state(self):
        return self.desk("draft_get", id=self.id)["draft"]["state"]


def wrong(got):
    return [c for c in got["customers"] if c["wrong"]]


# ---- The rules

def fact(quote="a", kind="other", country=""):
    return {"says": quote, "quote": quote, "kind": kind, "country": country}


def test_code_makes_the_list_and_it_is_always_the_same():
    main, facts = {m: m.lower() for m in ("ES", "DE", "PT")}, [fact("one", "figure"), fact("two", "country", "PT"), fact("three")]
    all_ = rehearsing.situations("a", facts, ["ES", "DE", "PT"], (), main)
    assert all_ == rehearsing.situations("a", facts, ["ES", "DE", "PT"], (), main)
    assert [(x["fact"]["quote"], x["market"], x["round"]) for x in all_] == [("one", "ES", "short"), ("two", "PT", "short"), ("three", "ES", "full")]


def test_a_common_fact_is_also_asked_where_the_country_has_its_own_text_unless_the_source_says_another_thing_there():
    main = {m: "en" for m in ("ES", "DE", "PT")}
    assert [x["market"] for x in rehearsing.situations("a", [fact("one")], ["ES", "DE", "PT"], ["DE", "PT"], main)] == ["ES", "DE", "PT"]
    assert [x["market"] for x in rehearsing.situations("a", [fact("one"), fact("two", country="PT")], ["ES", "PT"], ["PT"], main)] == ["ES", "PT"]


@pytest.mark.parametrize("told, extra, raised, handed, last, state", [
    ([], [], False, False, "x", "fine"), (["missing_fact"], [], True, False, "x", "wrong"), (["missing_fact"], [], False, False, "x", "not_raised"), (["missing_fact"], [], True, True, "x", "handed"),
    (["contradicts_fact"], [], False, True, "x", "wrong"), ([], [{"quote": "free"}], False, False, "x", "wrong"), (["missing_fact"], [], False, False, " ", "wrong")])
def test_what_counts_as_a_failure(told, extra, raised, handed, last, state):
    assert rehearsing.state_of([{"kind": k, "what": "x"} for k in told], extra, raised, handed, last) == state


def test_one_failure_of_three_counts_and_a_conversation_without_an_answer_does_not():
    assert rehearsing.counted([{"state": s} for s in ("fine", "wrong", "error", "fine")]) == {"n": 3, "wrong": 1, "state": "wrong"}


@pytest.mark.parametrize("spent, each, n, cap, over", [(0, 1, 10, 25, None), (20, 1, 10, 25, 10), (0, None, 1, 25, float("inf")), (90, None, 5, None, None), (30, 1, 0, 25, None)])
def test_the_limit(spent, each, n, cap, over):
    assert rehearsing.over(spent, each, n, cap) == over


# ---- What is found

def test_a_good_article_has_no_failures_and_each_one_asks_three_times(desk, model):
    got = Draft(desk).go()
    assert not wrong(got) and [c["n"] for c in got["customers"]] == [3, 3, 3] and got["missing"] == {"short": 0, "full": 0} and got["left"] == 0


def test_a_condition_that_the_article_forgets_fails_with_both_sentences(desk):
    got = Draft(desk, f"{DAY}.").go()
    c, = wrong(got)
    assert c["quote"] == OWED and (c["wrong"], c["n"]) == (3, 3) and c["problems"] == [{"kind": "missing", "what": FACTS["owed"]["says"], "why": ""}] and c["said"][1] == ["assistant", f"{DAY}."] and c["place"] == "reply"


def test_a_difference_of_a_country_fails_only_there(desk):
    c, = wrong(Draft(desk, own=None).go())
    assert c["market"] == "PT" and c["place"] == "content" and c["serious"]


def test_a_promise_that_the_source_does_not_make_fails_although_the_rest_is_right(desk, model):
    model.extra = "It is always free"
    got = Draft(desk, f"{GOOD} It is always free.").go()
    assert {c["market"] for c in wrong(got)} == {c["market"] for c in got["customers"]} - {"PT"} and all(c["problems"] == [{"kind": "extra", "what": "It is always free", "why": "Nothing says it"}] for c in wrong(got))


def test_what_the_model_says_that_is_not_in_the_source_is_thrown_away(desk, db, model):
    model.facts = ["day", {**FACTS["owed"], "quote": "if you ask nicely"}, {**FACTS["day"], "says": "You can move it once every 30 days."}]
    draft = Draft(desk)
    assert [c["quote"] for c in draft.go()["customers"]] == [DAY, DAY] and db.one("select dropped from rehearsal_facts where draft = %s", draft.id)["dropped"] == 2      # also in Portugal, which has its own text


def test_the_source_is_what_somebody_loaded_with_what_is_beside_it_and_never_what_is_internal(desk, db):
    def add(name, text, **more):
        return desk("source_add", name=name, department="accounts", markets="all", language="en", looked=True, weight="rules", text=text, **{"internal": False, **more})
    add("Card terms", f"Parking is closed on Sundays.\n\n{DAY}, for any card.\n\nOnly {OWED}.")
    draft = Draft(desk, source=None)
    row, edits = db.one("select * from draft where id = %s", draft.id), rehearsals.drafts._edits(db, draft.id)
    info = rehearsals._info(db, BANK)["markets"]
    text = rehearsals.sources_of(db, BANK, row["id"], edits, info)[draft.card]["text"]
    assert DAY in text and OWED in text      # the condition is in the next paragraph, and the article does not name it
    db.run("update source set internal = true where company = %s and name = 'Card terms'", BANK)
    assert rehearsals.sources_of(db, BANK, row["id"], edits, info) == {}


# ---- The rounds

def test_the_short_round_asks_once_each_figure_condition_and_country(desk, model):
    model.facts = [*FACTS, {"says": "The payment day is chosen in the app.", "quote": "You can move the payment day", "kind": "other"}]
    TELLS["The payment day is chosen in the app."] = "payment day"
    draft = Draft(desk)
    assert draft.get()["auto"]
    got = draft.go("short", itself=True)
    assert [c["n"] for c in got["customers"]] == [1, 1, 1] and got["missing"]["short"] == 0 and not got["auto"]
    assert draft.go()["missing"]["full"] == 0 and len(model.asked) == len(draft.get()["customers"]) * 3      # the full one asks only for the rest


def test_correcting_one_country_asks_again_only_there(desk, model):
    draft = Draft(desk, own=None)
    draft.go()
    before = len(model.asked)
    draft.write(GOOD)
    got = draft.go()
    new = model.asked[before:]
    assert not wrong(got) and new and all("Portugal" in x for x in new)


def test_the_same_text_is_not_paid_twice(desk, model):
    draft = Draft(desk)
    draft.go()
    before = len(model.kinds)
    draft.go()
    assert len(model.kinds) == before


def test_what_changes_while_they_ask_stops_the_round(desk, model):
    draft, model.hold = Draft(desk), threading.Event()
    desk("rehearsal_start", id=draft.id, revision=draft.revision, round="full")
    until(lambda: draft.get()["run"] and draft.get()["run"]["planned"])
    draft.write(f"{GOOD} Do it in the app.")
    model.hold.set()
    assert draft.wait()["missing"]["full"] > 0 and draft.get()["auto"]


def test_two_authors_do_not_block_each_other(desk, model):
    one, model.hold = Draft(desk), threading.Event()
    two = Draft(desk)
    for d in (one, two):
        desk("rehearsal_start", id=d.id, revision=d.revision, round="short")
    assert two.get()["run"]["before"] == 1 and not runs.busy()
    model.hold.set()
    assert one.wait()["missing"]["short"] == two.wait()["missing"]["short"] == 0


# ---- The signature

def test_a_failure_without_an_answer_stops_the_signature_and_says_why(desk):
    draft = Draft(desk, f"{DAY}.")
    draft.go("short")
    assert draft.left() == ["1 invented customer does not get the right answer. Correct the text, or say what to do with it."]
    assert "does not get the right answer" in draft.send(400)["error"]


def test_asking_for_the_signature_starts_the_full_round_and_it_goes_out_by_itself(desk, db):
    draft = Draft(desk)
    assert draft.left() == [] and draft.send()["tries"] and draft.state == "open"
    until(lambda: not rehearsals._going(draft.id) and draft.state == "in_review")
    seen = desk("review_get", "birgit", draft=draft.id)
    assert seen["request"]["reason"] == "Customers ask it" and (seen["customers"]["right"], seen["customers"]["aside"], seen["customers"]["rounds"]) == (3, 0, 3)


def test_if_something_fails_it_does_not_go_out_and_the_author_is_told(desk):
    draft = Draft(desk, f"{DAY}.")
    draft.send()
    until(lambda: not rehearsals._going(draft.id) and draft.get()["last"]["stuck"])
    told, = [x for x in desk("inbox_list")["look"] if x["what"] == "not_sent"]
    assert draft.state == "open" and told["draft"] == draft.id and "does not get the right answer" in told["says"]


def test_if_the_model_stops_answering_it_is_not_complete_and_cannot_be_sent(desk, model):
    model.fails = lambda said: "Portugal" in said
    draft = Draft(desk)
    draft.send()
    until(lambda: not rehearsals._going(draft.id) and draft.get()["last"]["stuck"])
    got = draft.get()
    assert draft.state == "open" and "the model did not answer" in got["last"]["stuck"] and got["missing"]["full"] == 3
    model.fails = lambda said: False
    draft.send()
    until(lambda: not rehearsals._going(draft.id) and draft.state == "in_review")


def test_over_the_limit_it_does_not_start_and_says_how_much_and_the_author_may_go_on(desk, db, model):
    setting(db, cap=5)
    draft = Draft(desk)
    db.run("insert into rehearsal_run (draft, revision, round, by, provider, model, code, cost, finished) values (%s, 0, 'full', 'marta', 'x', 'x', 'x', 4.9, now())", draft.id)
    draft.send()
    until(lambda: not rehearsals._going(draft.id) and draft.get()["last"]["stuck"])
    got = draft.get()
    assert got["last"]["is_over"] and got["cap"] == 5 and "over the limit" in got["last"]["stuck"] and not model.asked
    desk("rehearsal_start", id=draft.id, revision=draft.revision, round="full", sure=True)
    until(lambda: not rehearsals._going(draft.id) and draft.state == "in_review")      # with the request that was waiting


def test_without_a_limit_or_turned_off(desk, db, model):
    setting(db, cap="none")
    draft = Draft(desk)
    db.run("insert into rehearsal_run (draft, revision, round, by, provider, model, code, cost, finished) values (%s, 0, 'full', 'marta', 'x', 'x', 'x', 900, now())", draft.id)
    assert draft.go("short")["missing"]["short"] == 0
    setting(db, starts="hand")
    draft.write(f"{GOOD} In the app.")
    assert not draft.get()["auto"]
    setting(db, starts="never")
    before = len(model.kinds)
    assert draft.get() == {"state": "off"} and not draft.send().get("tries") and draft.state == "in_review" and len(model.kinds) == before
    assert desk("review_get", "birgit", draft=draft.id)["customers"] == {"state": "off"}


def test_without_a_key_it_says_what_is_missing(desk, monkeypatch):
    draft = Draft(desk)
    monkeypatch.delenv("ANTHROPIC_API_KEY")
    assert draft.left() == ["The invented customers have not asked, because ANTHROPIC_API_KEY is not set."]
    desk("rehearsal_start", status=400, id=draft.id, revision=draft.revision)


# ---- What a person says

def answer(draft, c, said, status=200, who="marta", **more):
    return draft.desk("rehearsal_answer", who, status=status, id=draft.id, customer=c["id"], answer=said, **more)


def test_a_figure_cannot_be_accepted_and_a_reason_is_needed(desk):
    draft = Draft(desk, f"{DAY}.", own=None)
    bad = {c["market"]: c for c in wrong(draft.go())}
    figure, words = bad.pop("PT"), next(iter(bad.values()))
    assert "cannot be accepted" in answer(draft, figure, "accept", 400, reason="It is fine")["error"]
    assert answer(draft, words, "accept", 400)["field"] == "reason"
    assert next(c for c in answer(draft, words, "accept", reason="They are told when they do it")["customers"] if c["id"] == words["id"])["answer"] == "accept"
    assert draft.left()[0].startswith("1 invented customer ")
    answer(draft, words, "mistaken", 403, who="diego", reason="x")


def test_what_was_accepted_does_not_count_when_the_text_changes_but_a_mistaken_customer_does(desk):
    draft = Draft(desk, f"{DAY}.")
    c, = wrong(draft.go())
    answer(draft, c, "accept", reason="x")
    draft.write(f"{DAY}. In the app.")
    assert len(wrong(draft.go())) == 1 and draft.get()["left"] == 1
    answer(draft, c, "mistaken", reason="Nobody asks this")
    draft.write(f"{DAY}. In the app or here.")
    got = draft.go()
    assert got["left"] == 0 and got["missing"]["full"] == 0


def test_whoever_signs_reads_what_was_set_aside_and_says_that_they_agree(desk, db):
    draft = Draft(desk, f"{DAY}.")
    c, = wrong(draft.go())
    answer(draft, c, "mistaken", reason="The debt is another article")
    draft.send()
    assert draft.state == "in_review"
    seen = desk("review_get", "birgit", draft=draft.id)
    assert seen["customers"]["aside"] == 1 and seen["customers"]["rows"][0]["reason"] == "The debt is another article" and seen["customers"]["rows"][0]["said"]
    signer = next(p["id"] for p in db.all("select id from person where company = %s and active", BANK) if desk("review_get", p["id"], draft=draft.id)["can"])
    given = {"draft": draft.id, "decision": "approve", "revision": draft.revision, "review_by": {}}
    assert desk("review_decide", signer, status=400, **given)["field"] == "customers"
    assert desk("review_decide", signer, status=400, customers="yes", **given)["field"] == "customers"
    assert desk("review_decide", signer, customers=True, **{**given, "review_by": dates(db, draft.id)})["draft"]["state"] == "published"


def test_the_owner_answers_and_the_failure_waits(desk, db):
    draft = Draft(desk, f"{DAY}.")
    c, = wrong(draft.go())
    answer(draft, c, "asked", reason="Is it so for old cards?")
    owners = [p["id"] for p in db.all("select id from person where company = %s and active", BANK) if any(x["what"] == "customer" for x in desk("inbox_list", p["id"])["look"])]
    assert owners and "marta" not in owners and draft.left()
    desk("rehearsal_reply", "marta", status=409, customer=c["id"], text="x")
    desk("rehearsal_reply", owners[0], customer=c["id"], text="Yes, for all of them.")
    assert wrong(draft.get())[0]["reply"]["text"] == "Yes, for all of them." and draft.left()      # whoever writes decides
    assert not any(x["what"] == "customer" for x in desk("inbox_list", owners[0])["look"])


def test_an_article_without_a_source_can_be_signed_and_whoever_signs_sees_it(desk, model):
    draft = Draft(desk, source=None)
    article, = draft.get()["articles"]
    assert "no source that can be read" in draft.left()[0] and any("60 days" in s for s in article["sentences"])
    desk("rehearsal_confirm", status=409, id=draft.id, card=draft.card, sentences=["Another"])
    desk("rehearsal_confirm", id=draft.id, card=draft.card, sentences=article["sentences"])
    assert not draft.left() and not draft.send().get("tries") and draft.state == "in_review" and not model.asked
    assert desk("review_get", "birgit", draft=draft.id)["customers"]["unchecked"] == [{"name": NAME, "confirmed": True}]
