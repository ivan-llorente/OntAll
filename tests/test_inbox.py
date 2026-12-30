"""The inbox and the review of a proposal: the order and its reasons, whose each thing is, when it is due, what proves each sentence, and what customers report. No key."""
import datetime
import json

import pytest
from test_drafts import BANK, FEE, PRICE, SHOP, TOPIC, Draft, own
from test_signing import dated, choose, decide, send, sent, state

from assistant import loading
from assistant.db import as_jsonb
from assistant.knowledge import Company
from assistant.chat import start
from assistant.systems import Systems
from desk import api, drafts, evidence, full_check, inbox, publishing, testing

ANSWER = {"answer": "You need 900 € a month. Ask us in the app.", "source": "Price list 2027"}


@pytest.fixture
def desk(db, published, monkeypatch):
    """As in test_signing.py, but with the question about the proof and without anybody else's proposals."""
    monkeypatch.setattr(testing, "ready", lambda db, draft: {"ok": True, "state": "tested", "reasons": []})
    monkeypatch.setattr(full_check, "ready", lambda *_: {"ok": True, "state": "ok", "reasons": []})
    last = {t: db.one(f"select coalesce(max(id), 0) as n from {t}")["n"] for t in ("draft", "setting_request", "permission", "fault_report")}
    waiting = [r["id"] for r in db.all("update draft set state = 'open' where state = 'in_review' returning id")]
    dates = db.all("select id, until_date, from_date from permission")

    def ask(name, /, who="marta", company=BANK, status=200, **given):
        got, reply = api.answer(db, name if name.startswith(("review", "inbox")) else f"draft_{name}", who, json.dumps({"company": company, **dated(db, name, given)}))
        assert got == status, reply
        return reply
    yield ask
    db.run("update draft set state = 'in_review' where id = any(%s)", waiting)
    db.run("delete from fault_report where id > %s", last["fault_report"])
    db.run("delete from permission where id > %s", last["permission"])
    for p in dates:
        db.run("update permission set until_date = %s, from_date = %s where id = %s", p["until_date"], p["from_date"], p["id"])
    db.run("update person set active = true")
    db.run("delete from setting_request where id > %s", last["setting_request"])
    db.run("update release set active = false where draft > %s", last["draft"])
    db.run("delete from release where draft > %s", last["draft"])
    db.run("delete from draft where id > %s", last["draft"])


def allow(db, person, key, departments=(), markets=(), covers=None, until=None):
    db.run("insert into permission (company, person, key, departments, markets, deputy_of, until_date, given_by) values (%s, %s, %s, %s, %s, %s, %s, 'tests')", BANK, person, key, list(departments), list(markets), covers, until)


def sent_days_ago(db, draft, working):
    """As if it had been sent that many working days ago."""
    day = db.one("select current_date as d")["d"]
    while working:
        day -= datetime.timedelta(1)
        working -= day.weekday() < 5
    db.run("update signature_request set at = %s::date + time '12:00' where draft = %s", day, draft.id)


def mine(desk, who, tab="sign", **filters):
    return [r["id"] for r in desk("inbox_list", who, **filters)[tab]]


# ---- 1. The order, and what decided it

def row(id, risk="medium", overdue=False, due="2026-12-24", asked_about=0, at="1"):
    return {"id": id, "risk": risk, "overdue": overdue, "due": due, "asked_about": asked_about, "at": at, "why": "it changes the answer", "due_says": f"{'Overdue since' if overdue else 'Due'} {due}"}


def test_the_order_and_what_put_each_one_there():
    rows = inbox.ordered([row(7), row(6, at="0"), row(5, asked_about=3), row(4, due="2026-12-23", asked_about=1), row(3, "high", due="2026-12-28"), row(2, "low", True, "2026-12-01"), row(1, "high", True, "2026-12-22")])
    assert [r["id"] for r in rows] == [1, 2, 3, 4, 5, 6, 7]
    assert [r["here"] for r in rows] == ["High risk: it changes the answer", "Overdue since 2026-12-01", "High risk: it changes the answer", "Due 2026-12-23", "3 test questions and phrases about it", "It was sent before", "Medium risk: it changes the answer"]
    assert inbox.ordered([row(1, overdue=True)])[0]["here"].startswith("Overdue") and inbox.ordered([]) == []


def test_the_order_with_real_proposals(db, desk):
    low, high, late = sent(desk, TOPIC, covers="What an account costs"), sent(desk, FEE, **ANSWER), sent(desk, PRICE, questions=["What does Vela cost?"])
    sent_days_ago(db, late, 6)
    got = desk("inbox_list", "luis")
    assert [r["id"] for r in got["sign"]] == [late.id, high.id, low.id] and got["risks"] == {"high": 1, "medium": 0, "low": 2} and got["totals"]["sign"] == 3
    assert got["sign"][0]["here"].startswith("Overdue since") and got["sign"][1]["here"] == f"High risk: {got['sign'][1]['why']}" and got["sign"][1]["signers"][0]["who"] == ["You"]
    assert mine(desk, "luis", risk="low") == [late.id, low.id] and mine(desk, "luis", kind="topic") == [low.id] and mine(desk, "luis", market="PT", kind="article") == [late.id]      # Portugal has its own answer to the other one
    desk("inbox_list", "luis", status=400, market="XX")


def test_the_figures_that_order_by_questions_are_counted(db, desk):
    phrases = db.one("select count(*) as n from phrase where company = %s and state = 'kept' and article = 'vela-price'", BANK)["n"]
    items = db.one("select count(*) as n from test_item where company = %s and current and state = 'active' and body->>'card' = 'vela-price'", BANK)["n"]
    assert inbox._asked_about(db, BANK, {("article", "vela-price"): {}}) == phrases + items and inbox._asked_about(db, BANK, {}) == 0


def test_working_days():
    friday = datetime.date(2026, 12, 18)
    assert inbox.later(friday, 1) == datetime.date(2026, 12, 21) and inbox.later(friday, 5) == datetime.date(2026, 12, 25) and inbox.later(datetime.date(2026, 12, 19), 1) == datetime.date(2026, 12, 21)
    assert [inbox.in_words(friday + datetime.timedelta(n), friday) for n in (0, 1, 3, 20)] == ["today", "tomorrow", "21 December", "7 January 2027"]


def test_the_days_come_from_the_settings_that_there_were_when_it_was_sent(db, desk):
    draft = sent(desk, FEE, **ANSWER)
    choose(db, "due", {"high": 2, "medium": 5, "low": 10})
    other = sent(desk, PRICE, "marta", answer="It costs 9 € a month. Ask us in the app.", source="Price list 2027")
    today = db.one("select current_date as d")["d"]
    due = {r["id"]: r["due"] for r in desk("inbox_list", "luis")["sign"]}
    assert due == {draft.id: str(inbox.later(today, 1)), other.id: str(inbox.later(today, 2))}


# ---- 2, 5 and 6. Whose each one is

def test_the_author_finds_it_in_sent_by_me(db, desk):
    draft = sent(desk)
    assert mine(desk, "marta") == [] and mine(desk, "marta", "sent") == [draft.id] and mine(desk, "luis") == [draft.id] and mine(desk, "luis", "sent") == []


def test_when_one_decides_it_leaves_the_others(db, desk):
    allow(db, "alba", "owner", ["accounts"])
    draft = sent(desk, FEE, **ANSWER)
    assert mine(desk, "luis") == mine(desk, "alba") == [draft.id]
    decide(desk, draft, "luis", evidence=0)
    assert mine(desk, "alba") == [] and decide(desk, draft, "alba", status=409, evidence=0)["error"] == "Luis Otero has already decided: it is published."


def test_a_deputy_gets_it_only_when_it_is_overdue_or_while_the_cover_lasts(db, desk):
    draft = sent(desk, FEE, "lena", **ANSWER)      # Marta can sign this one, and Luis covers her
    assert mine(desk, "marta") == [draft.id] and mine(desk, "luis") == [] and desk("inbox_list", "marta")["sign"][0]["signers"][0]["who"] == ["You", "Luis Otero"]
    assert desk("inbox_list", "marta")["away"] == ["Luis Otero"]
    sent_days_ago(db, draft, 1)
    assert mine(desk, "luis") == []      # due today
    sent_days_ago(db, draft, 2)
    assert mine(desk, "luis") == mine(desk, "marta") == [draft.id]
    sent_days_ago(db, draft, 0)
    db.run("update permission set until_date = current_date where person = 'luis' and deputy_of = 'marta'")
    assert mine(desk, "luis") == [draft.id]
    db.run("update permission set until_date = null where person = 'luis' and deputy_of = 'marta'")
    db.run("update person set active = false where company = %s and id = 'marta'", BANK)      # she cannot, so somebody has to
    assert mine(desk, "luis") == [draft.id]


def test_whoever_is_responsible_is_named_two_working_days_later(db, desk):
    draft = sent(desk, FEE, "lena", **ANSWER)      # high: one day
    sent_days_ago(db, draft, 2)
    assert desk("inbox_list", "marta")["sign"][0]["tell"] == []
    sent_days_ago(db, draft, 3)
    assert desk("inbox_list", "marta")["sign"][0]["tell"] == ["Management, Everyday Banking"] == desk("inbox_list", "lena")["sent"][0]["tell"]


def test_time_never_publishes(db, desk, published):
    draft = sent(desk, FEE, **ANSWER)
    sent_days_ago(db, draft, 60)
    for who in ("marta", "luis", "elena"):
        desk("inbox_list", who)
        desk("review_get", who, draft=draft.id)
    assert state(db, draft) == "in_review" and drafts.active(db, BANK) == published[BANK] and not db.all("select 1 from signature s join signature_request q on q.id = s.request where q.draft = %s", draft.id)


def test_what_is_sent_back_goes_to_whoever_wrote_it(db, desk):
    draft = sent(desk, FEE, **ANSWER)
    decide(desk, draft, "luis", "send_back", reason="The source is old", evidence="nothing")
    back = desk("inbox_list", "marta")["back"]
    assert [(r["id"], r["state"], r["by"], r["reason"]) for r in back if r["id"] == draft.id] == [(draft.id, "returned", "Luis Otero", "The source is old")] and draft.id not in mine(desk, "luis", "back")


# ---- 3 and 4. What proves it

def test_high_risk_asks_for_the_proof_also_by_hand(db, desk, published):
    draft = sent(desk, FEE, **ANSWER)
    asked = desk("review_get", "luis", draft=draft.id)["question"]
    assert (asked["n"], asked["text"], asked["where"], asked["sources"]) == (1, "You need 900 € a month.", "sentence 1", [{"where": "Price list 2027"}])
    for wrong in ({}, {"evidence": None}, {"evidence": 1}, {"evidence": -1}, {"evidence": True}, {"evidence": "0"}, {"evidence": "yes"}):
        assert decide(desk, draft, "luis", status=400, **wrong)["field"] == "evidence"
    decide(desk, draft, "luis", "reject", status=400, reason="No")
    assert decide(desk, draft, "luis", status=400, evidence="nothing")["error"] == "You have said that nothing proves sentence 1. Send it back or edit it."
    assert drafts.active(db, BANK) == published[BANK] and state(db, draft) == "in_review"
    assert decide(desk, draft, "luis", evidence=0)["release"]
    kept = db.one("select s.evidence, s.opened, s.at from signature s join signature_request q on q.id = s.request where q.draft = %s", draft.id)
    assert kept["evidence"]["answer"] == {"where": "Price list 2027"} and kept["evidence"]["text"] == asked["text"] and kept["opened"] < kept["at"]
    assert desk("review_get", "marta", draft=draft.id)["decided"][0]["evidence"]["answer"]["where"] == "Price list 2027"


def test_without_a_source_it_cannot_be_approved_and_the_author_knows_before(db, desk):
    draft = Draft(desk, **FEE)
    draft.put(FEE, answer="You need 900 € a month.")
    assert desk("risk", id=draft.id)["unproved"] == {"where": "sentence 1", "text": "You need 900 € a month."}
    send(draft)
    assert desk("review_get", "luis", draft=draft.id)["question"]["sources"] == []
    decide(desk, draft, "luis", status=400, evidence=0)
    decide(desk, draft, "luis", status=400, evidence="nothing")
    decide(desk, draft, "luis", "send_back", reason="It has no source", evidence="nothing")
    draft.put(FEE, source="Price list 2027")
    assert desk("risk", id=draft.id)["unproved"] is None


def test_less_than_high_does_not_ask(db, desk):
    draft = sent(desk, TOPIC, covers="What an account costs")
    shown = desk("review_get", "luis", draft=draft.id)
    assert shown["question"] is None and shown["pieces"][0]["proof"] == [] and decide(desk, draft, "luis")["release"]


def edit(before, body, kind="article"):
    def whole(card):
        return card and {"id": "x", "_dep": "accounts", **({"questions": ["How?"], "concepts": []} if kind == "article" else {}), **card}
    return {(kind, "x"): {"before": whole(before), "body": whole(body)}}


@pytest.fixture(scope="module")
def bank(db):
    return loading.from_files(BANK)


@pytest.mark.parametrize("before, body, wanted", [
    ({"answer": "Hello. It costs 5 €."}, {"answer": "Hello there. It costs 6 €."}, (2, "none")),      # a greeting states nothing
    ({"answer": "It costs 5 €. You must call."}, {"answer": "It costs 6 €. You must write.", "source": [{"where": "A", "proves": "It costs 6 €"}]}, (2, "none")),      # the weakest
    ({"answer": "You must call. It costs 5 €."}, {"answer": "You must write. It costs 6 €.", "source": "A"}, (2, "piece")),      # as weak, and its figure changes
    ({"answer": "It costs 5 €."}, {"answer": "It costs 5 €.", "markets": ["ES"]}, None),      # nobody gets anything new
    ({"answer": "It costs 5 €.", "markets": ["ES"]}, {"answer": "It costs 5 €."}, (1, "none")),      # new in the other countries
    ({"answer": "It costs 5 €."}, None, None)])
def test_which_sentence_is_asked_about(bank, before, body, wanted):
    asked = evidence.question(*bank, edit(before, body))
    assert (asked and (asked["n"], asked["proof"])) == wanted


def test_a_country_needs_its_own_source(bank):
    was = {"answer": "It costs 5 €.", "source": "A"}
    asked = evidence.question(*bank, edit(was, {**was, "by_market": {"PT": {"questions": ["Quanto?"], "answer": "It is new. It costs 7 €."}}}))
    assert (asked["n"], asked["where"], asked["text"], asked["sources"]) == (3, "sentence 3 of Portugal", "It costs 7 €.", [])      # its questions are numbered too, as they are read
    lines = evidence.lines(drafts._two(*bank, "article", "by_market.PT", None, edit(None, {**was, "by_market": {"PT": {"questions": ["Quanto?"], "answer": "It is new. It costs 7 €."}}})["article", "x"]["body"])[1])
    assert "".join(lines[2]["parts"]) == asked["text"]


def test_a_rule_is_asked_about_although_its_text_is_the_same(bank):
    rule = {"rule": "Up to 500 €", "if_fails": "Sorry.", "checks": [["a.b", "=", 1]]}
    assert evidence.question(*bank, edit(rule, {**rule, "checks": []}, "policy"))["text"] == "Up to 500 €"


def test_a_text_is_cut_in_sentences_with_its_marks():
    assert evidence.lines(["One. T", "wo", ". Three."]) == [{"parts": ["One.", "", ""], "changed": False}, {"parts": ["T", "wo", "."], "changed": True}, {"parts": ["", "", "Three."], "changed": False}] and evidence.lines([""]) == []


# ---- What the review says

def test_what_the_review_shows(db, desk):
    before = Draft(desk, **PRICE).body(**PRICE)
    draft = sent(desk, PRICE, answer="It costs 7 € a month.", source="Price list 2027")
    shown = desk("review_get", "luis", draft=draft.id)
    where = {c["id"]: c for c in shown["pieces"][0]["countries"]}
    assert "PT" in before["by_market"] and where["PT"]["state"] == "same" and "1,000 €" in where["PT"]["own"]["figures"] and where["PT"]["own"]["who"] == ["Joana Pires", "Paula Reis"]
    assert where["ES"]["state"] == "changes" and where["IE"]["state"] == "none"
    assert {"name": "Elena Sarti", "of": "Spain, France and Italy"} in shown["will_tell"] and all(p["name"] not in ("Marta Ríos", "Luis Otero") for p in shown["will_tell"]) and shown["if_edited"] == []
    assert sorted(p["name"] for p in shown["will_tell"]) == decide(desk, draft, "luis", evidence=0)["told"]


def test_a_decision_that_arrives_late_says_what_changed(db, desk):
    allow(db, "alba", "owner", ["accounts"])
    draft = sent(desk, FEE, **ANSWER)
    desk("review_get", "luis", draft=draft.id)
    revision = draft.now["draft"]["revision"]
    draft.put(FEE, answer="You need 900 € a month. Write to us.")
    send(draft)
    late = decide(desk, draft, "luis", status=409, revision=revision, evidence=0)
    assert late["error"] == f"Your decision was not saved. Revision {revision + 1} changed sentence 2 while you were deciding. Your notes are still here."
    assert decide(desk, draft, "luis", evidence=0)["release"]


def test_the_same_text_comes_with_the_reasons_of_when_it_was_rejected(db, desk):
    first = sent(desk, FEE, **ANSWER)
    decide(desk, first, "luis", "reject", reason="We do not say it like that", evidence=0)
    second = Draft(desk, **FEE)
    second.put(FEE, **ANSWER)
    assert [r["reason"] for r in desk("risk", id=second.id)["again"]] == ["We do not say it like that"]
    send(second)
    assert desk("review_get", "luis", draft=second.id)["again"][0]["draft"] == first.id and desk("inbox_list", "luis")["sign"][0]["again"] == 1
    second.put(FEE, **{**ANSWER, "source": "A new contract"})
    assert desk("risk", id=second.id)["again"] == []


def test_code_knows_what_the_ai_should_not_propose_again(db, desk):
    draft = sent(desk, FEE, **ANSWER)
    decide(desk, draft, "luis", "send_back", reason="No", evidence="nothing")
    documents, cards = drafts._cards(db, drafts.active(db, BANK))
    body = {**drafts.plain(cards["article"]["avoid-vela-fee"]), "answer": "It is new. You need 900 € a month.", "source": "Price list 2027"}

    def refused(body):
        return evidence.already_refused(db, BANK, documents, cards, "article", "avoid-vela-fee", body)
    assert refused(body) == ["You need 900 € a month."] and refused({**body, "source": "Another"}) == [] and refused({**body, "answer": "It is new."}) == []


# ---- To look at

@pytest.fixture
def reported(db, desk):
    """Reports as the customer's page saves them."""
    talks = []

    def report(*cards, market="ES", kind="not_true", note=""):
        talks.append(start(Systems(db, Company(db, BANK)), "lucia"))
        return db.one("""insert into fault_report (company, conversation, message, from_kind, kind, note, cards, market, language) values (%s, %s, 1, 'customer', %s, %s, %s, %s, 'es') returning id""",
                      BANK, talks[-1], kind, note, as_jsonb([{"kind": k, "id": id} for k, id in cards]), market)["id"]
    yield report
    db.run("delete from conversation where id = any(%s)", talks)


def reports(desk, who):
    return [r for r in desk("inbox_list", who)["look"] if r["what"] == "report"]


def test_reports_are_grouped_and_go_to_whoever_they_belong_to(db, desk, reported):
    price = ("article", "vela-price")
    ids = [reported(price, note="My number is 600 000 000"), reported(price), reported(price, market="PT")]
    got = {r["market"]: r for r in reports(desk, "marta")}
    assert got["ES"]["reports"] == ids[:2] and got["ES"]["n"] == 2 and got["PT"]["n"] == 1 and got["ES"]["can_draft"]
    assert got["ES"]["notes"] == [] and got["ES"]["hidden"] == 1 and "600 000 000" not in json.dumps(desk("inbox_list", "marta"))      # an owner may not read conversations
    assert [r["market"] for r in reports(desk, "joana")] == ["PT"] and [r["market"] for r in reports(desk, "elena")] == ["ES"] and reports(desk, "nuria") == reports(desk, "claire") == []


def test_a_report_becomes_a_draft_or_nothing(db, desk, reported):
    price, group = ("article", "vela-price"), {"what": "report", "kind": "article", "card": "vela-price", "market": "ES", "fault": "not_true"}
    one, both = reported(price), reported(price, ("article", "avoid-vela-fee"))
    desk("inbox_nothing", status=400, **group, reason=" ")
    desk("inbox_nothing", "nuria", status=400, **group, reason="It is fine")
    draft = desk("inbox_draft", **group)
    assert db.one("select origin, author, card from draft where id = %s", draft["id"]) == {"origin": "report", "author": "marta", "card": "vela-price"}
    assert "already decided" in desk("inbox_nothing", "elena", status=409, **group, reason="It is fine")["error"]
    assert [db.one("select state from fault_report where id = %s", id)["state"] for id in (one, both)] == ["closed", "open"]      # the other piece still waits
    desk("inbox_nothing", **{**group, "card": "avoid-vela-fee"}, reason="It is right")
    assert db.one("select state from fault_report where id = %s", both)["state"] == "closed" and reports(desk, "marta") == []
    assert db.one("select reason, by from fault_decision where report = %s and card = 'avoid-vela-fee'", both) == {"reason": "It is right", "by": "marta"}


def test_a_report_without_a_piece_goes_to_the_country(db, desk, reported):
    id = reported(kind="no_answer")
    assert [r["reports"] for r in reports(desk, "elena")] == [[id]] and reports(desk, "joana") == []
    group = {"what": "report", "kind": "", "card": "", "market": "ES", "fault": "no_answer"}
    desk("inbox_nothing", "elena", **group, reason="Nobody sells that")
    assert reports(desk, "elena") == [] and db.one("select state from fault_report where id = %s", id)["state"] == "closed"


def test_a_report_of_a_visitor_without_a_country(db, desk, reported):
    piece, none = reported(("article", "vela-price"), market=None), reported(market=None)
    assert [r["reports"] for r in reports(desk, "marta")] == [[piece]] and [r["reports"] for r in reports(desk, "joana")] == [[piece], [none]] and reports(desk, "joana")[0]["country"] is None
    desk("inbox_nothing", what="report", kind="article", card="vela-price", market="", fault="not_true", reason="It is right")
    desk("inbox_nothing", "joana", what="report", kind="", card="", market="", fault="not_true", reason="Nobody sells that")
    assert reports(desk, "joana") == []


def test_a_published_change_can_be_answered_with_another_draft(db, desk):
    for who, name, more in (("elena", "inbox_nothing", {"reason": "It is right"}), ("julien", "inbox_draft", {})):
        draft = sent(desk, FEE, answer=f"You need 900 € a month, {who}.", source="Price list 2027")
        decide(desk, draft, "luis", evidence=0)
        assert draft.id in [r.get("draft") for r in desk("inbox_list", who)["look"]]
        given = {"what": "change", "draft": draft.id, **more}
        got = desk(name, who, **given)
        assert draft.id not in [r.get("draft") for r in desk("inbox_list", who)["look"]] and ("id" in got) == (who == "julien")
        desk(name, who, status=400, **given)


# ---- Whoever pretends, and other companies

def test_nothing_of_another_company(db, desk, reported):
    draft = sent(desk, FEE, **ANSWER)
    reported(("article", "vela-price"))
    got = desk("inbox_list", "olga", SHOP)
    assert not any(got[tab] for tab in ("sign", "sent", "back")) and not [r for r in got["look"] if r["what"] != "version"]      # that is of a service of the shop
    desk("inbox_nothing", "olga", SHOP, 400, what="report", kind="article", card="vela-price", market="ES", fault="not_true", reason="x")
    desk("inbox_draft", "olga", SHOP, 400, what="change", draft=draft.id)
    for odd in ({}, {"what": "x"}, {"what": "report"}, {"what": "change"}, {"what": "change", "draft": "1"}):
        desk("inbox_draft", status=400, **odd)


def test_opening_it_without_being_able_to_sign_leaves_no_trace(db, desk):
    draft = sent(desk, FEE, **ANSWER)
    for who in ("marta", "claire", "luis", "luis"):
        desk("review_get", who, draft=draft.id)
    assert [r["person"] for r in db.all("select person from review_opened o join signature_request q on q.id = o.request where q.draft = %s", draft.id)] == ["luis"]
