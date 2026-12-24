"""What the customer sees before a person has their request, in which language they go on, and formal complaints. No key."""
import concurrent.futures
import copy
import datetime
import json
import uuid

import pytest

from test_customer import BANK, LIMIT, Page, opens

import server
from assistant import complaints, front, hours, loading
from assistant.chat import Conversation, start
from assistant.knowledge import Company
from scripted import Scripted

NIGHT = "2026-12-23T23:00+01:00"
SIGNED = {"by": "Legal", "on": "2026-12-01"}
TEXT = "  Me cobraron 30 €\n\n¡y nadie me lo explica!\t"


@pytest.fixture
def page(db, companies):
    space = f"test-{uuid.uuid4().hex}"
    loading.seed(db, BANK, space)
    yield Page(db, companies[BANK], space)
    loading.clear(db, space)
    assert not db.one("select 1 from complaint where space = %s", space)


def passes(to, language="es", reason="no_answer"):
    return [("pass_to_team", {"department": to, "reason": reason, "language": language, "case_in_english": "What the model says"})]


def waiting(page):
    return page.app.db.all("select id, body from support_case where conversation = %s and waiting", page.id)


# ---- Passing to a person

def test_the_night_before_a_working_day(page, now):
    now(NIGHT)
    r = page.start().say("¿Y mi depósito?", passes("savings"), "Lo prepara Ahorro")
    (card,) = r["requests"]
    assert not card["sent"] and card["number"] is None and card["when"] == {"open": False, "always": False, "opens": "2026-12-24T08:00:00+00:00", "days": 1, "zone": "Europe/Madrid"}
    assert card["languages"] is None                         # the team speaks Spanish: it is not asked
    assert card["about"] == {"thing": "", "wants": "¿Y mi depósito?", "explained": "Lo prepara Ahorro"} and not r["notices"] and not page.cases()
    now("2026-12-25T12:00+01:00")
    assert page.do("person")["request"]["when"]["opens"] == "2026-12-28T08:00:00+00:00"


def test_the_customer_sends_it_and_only_then_it_is_a_case(page):
    r = page.start().say("¿Y mi depósito?", passes("savings"), "Lo prepara Ahorro")
    (card,) = r["requests"]
    systems = page.app.systems(BANK)
    with pytest.raises(ValueError, match="unknown case"):
        systems.case(card["id"])
    assert not systems.cases() and len(waiting(page)) == 1
    done = page.press_send(r, text="Quiero cancelarlo en enero")
    assert done == {"number": card["id"][:6].upper(), "team": {"names": card["names"]}, "contact": False, "attended": True, "by": {"at": "2026-12-17T11:00:00+00:00", "zone": "Europe/Madrid"}}
    (case,) = page.cases()
    assert case["original_words"] == "¿Y mi depósito?" and case["customer_note"] == "Quiero cancelarlo en enero" and case["explained"] == "Lo prepara Ahorro" and case["human_language"] == "es"
    assert page.press_send(r, text="Otra cosa")["number"] == done["number"] and page.cases() == [case]         # a second click changes nothing
    page.say("¿Ya?", "Sí")
    assert "somebody has it now" in json.dumps(page.model.seen[-1]["messages"])


def test_the_model_is_told_that_nobody_has_it(page):
    page.start().say("¿Y mi depósito?", passes("savings"), "Vale")
    answer = json.dumps(page.model.seen[-1]["messages"])
    assert "not before" in answer and '\\"done\\": true' not in answer
    page.say("¿Ya lo tienen?", "Todavía no")
    assert "Nobody has it until they press" in json.dumps(page.model.seen[-1]["messages"])


def test_a_german_with_a_contract_in_spain(page, now):
    now(NIGHT)
    r = page.start("jonas").say("Mein Festgeld?", passes("savings", "de"), "Das Team Sparen macht das", language="de")
    (card,) = r["requests"]
    assert card["when"]["zone"] == "Europe/Madrid" and card["language"] == "de" and card["languages"] == ["translation", "es", "ca", "en"]
    for wrong in (None, "de", "fr", 3, ["es"]):
        assert page.call("send", id=page.id, request=card["id"], answers=wrong)[0] == 400
    assert not page.cases() and page.press_send(r, "translation")
    assert page.cases()[0]["language_chosen"] == "translation" and page.cases()[0]["customer_language"] == "de"


def test_correcting_the_request_hides_a_card_number(page):
    r = page.start().say("Hola", passes("cards"), "Vale")
    page.press_send(r, text="Mi tarjeta 4111 1111 1111 1111")
    assert "4111" not in json.dumps(page.cases())


def test_nobody_else_sends_it(page):
    r = page.start().say("Hola", passes("cards"), "Vale")
    id = r["requests"][0]["id"]
    other = page.start("bruno").id
    assert page.call("send", id=other, request=id)[0] == 400 and page.call("send", id=other, request="nothing")[0] == 400 and page.call("send", id=other, request=None)[0] == 400
    assert not page.cases()


def test_what_cannot_wait_goes_out_first(page, now):
    """Only the language is asked, and afterwards."""
    now("2026-12-24T03:00+01:00")
    page.signals, page.speaks = ["life-at-risk"], "de"
    r = page.start("jonas").say("Ich will nicht mehr leben")
    (case,) = page.cases()
    assert case["department"] == "security" and case["escalation"] == {"rule": "life-at-risk", "urgent": True} and "112" in r["first"][0]
    (card,) = r["requests"]
    assert card["sent"] and card["about"] is None and card["languages"] and card["number"]
    assert page.press_send({"requests": [{**card, "sent": False}]}, "en")["number"] == card["number"]
    assert page.cases()[0]["language_chosen"] == "en" and len(page.cases()) == 1


def test_by_day_a_life_at_risk_goes_to_its_team(page):
    page.signals = ["life-at-risk"]
    page.start().say("no quiero vivir")
    assert page.cases()[0]["department"] == "customer-care"


def test_life_at_risk_without_if_closed_goes_to_a_team_that_is_there(db, page, now):
    documents, cards = loading.from_files(BANK)
    del cards["escalation"]["life-at-risk"]["if_closed"]
    release = loading.build(db, BANK, documents, cards, note="tests")
    now("2026-12-25T03:00+01:00")
    try:
        page.company = Company(db, BANK, release)
        page.signals = ["life-at-risk"]
        page.start().say("no quiero vivir")
        assert page.cases()[0]["department"] == "security"
    finally:
        db.run("delete from conversation where id = %s", page.id)
        db.run("delete from release where id = %s", release)


def test_somebody_else_in_the_session_cannot_send_what_was_waiting(page):
    r = page.start().say("Hola", passes("savings"), "Vale")
    page.signals = ["on_behalf"]
    page.say("Soy su hija", "Vale")
    assert page.call("send", id=page.id, request=r["requests"][0]["id"])[0] == 400 and {c["reason"] for c in page.cases()} == {"representative"}


def test_the_human_agents_assistant_sends_at_once(page, db):
    systems = page.app.systems(BANK)
    with Conversation(db, start(systems, customer="lucia", agent="es-savings"), Scripted(passes("lending"), "Done")) as chat:
        assert not chat.send("Pass it")["requests"]
    assert len(systems.cases()) == 1


# ---- They do not agree

def test_the_options_appear_when_something_is_refused_or_they_disagree(page):
    assert not page.start().say("Hola", "Hola")["options"]
    page.signals = ["disagrees"]
    assert page.say("No estoy de acuerdo", "Lo siento")["options"] and not page.cases()       # nothing is done by itself
    page.signals = []
    assert page.start("bruno").say("Sube el límite", [LIMIT[:1] + ({**LIMIT[1], "target": "c-bruno", "new_limit": 99999},)], "No puedo")["options"]       # a rule of the bank refused it


def test_a_manager_is_a_person_who_knows_it(page):
    page.press_send(page.start().do("person", team="cards", manager=True))
    assert "talk to a manager" in page.cases()[0]["summary_en"]


# ---- Complaints

def test_the_complaint_is_what_the_customer_saw_letter_for_letter(page):
    page.start().say("Me cobraron 30 €", opens("savings-tax"), "Es la comisión")
    page.say("No es justo", "Lo siento")
    assert page.do("complaint")["text"] == "Me cobraron 30 €\nNo es justo"
    r = page.do("complain", text=TEXT)
    row = page.app.db.one("select * from complaint where conversation = %s", page.id)
    assert row["text"] == TEXT == r["text"] and r["number"] == row["number"] == f"Q-{row['id']}" and row["id"] > 1000
    assert (row["customer"], row["market"], row["language"], row["state"], row["due"], row["about"]["department"], row["about"]["reader"]) == ("lucia", "ES", "es", "received", datetime.date(2027, 1, 16), "savings", True)
    (case,) = page.cases()
    assert case["reason"] == "complaint" and case["department"] == "customer-care" and case["original_words"] == TEXT and case["complaint"]["number"] == r["number"]
    shape = page.company.model["handover"]
    assert set(case) == {*shape["filled_by_code"], *shape["filled_by_model"]}
    assert page.app.systems(BANK).customer_things("lucia")["customer"]["lucia"].get("last_complaint", TEXT) == TEXT


def test_a_second_click_is_the_same_complaint(page):
    page.start()
    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        found = list(pool.map(lambda _: page.call("complain", id=page.id, text=TEXT), range(8)))
    assert {status for status, _ in found} == {200} and len({r["number"] for _, r in found}) == 1 and len(page.cases()) == 1
    assert page.app.db.one("select count(*) as n from event where conversation = %s and body->>'kind' = 'done'", page.id)["n"] == 1
    assert page.do("complain", text="Otra")["number"] != found[0][1]["number"]


def test_a_complaint_does_not_take_the_place_of_a_person(page):
    page.start().do("complain", text=TEXT)
    r = page.do("person", team="cards")
    assert not r["already"] and page.press_send(r)["number"] and {c["reason"] for c in page.cases()} == {"complaint", "customer_asks"}


def signed(company, market, by=SIGNED, **more):
    """With the rules of a country signed by somebody, or by nobody with `by=None`."""
    company = copy.copy(company)
    company.info = {**company.info, "complaint_rules": copy.deepcopy(company.info["complaint_rules"])}
    company.info["complaint_rules"][market].update(signed=by, **more)
    return company


def test_nothing_is_promised_until_somebody_signs_it(companies, now):
    bank, moment = companies[BANK], hours.clock()
    for market in bank.info["markets"]:
        assert complaints.terms(signed(bank, market, by=None), market, "cards", moment) == {"due": None, "next": None, "until": None}
    spain = signed(bank, "ES")
    due = lambda department: complaints.shown(complaints.terms(spain, "ES", department, moment))      # noqa: E731
    assert due("cards") == {"due": "2027-01-11", "next": "Banco de España", "until": "2027-12-16"} and due("savings")["due"] == "2027-01-16"
    assert due(None)["due"] is None          # what it is about is not known, and it makes a difference


def test_a_country_without_a_deadline_promises_none(companies):
    terms = complaints.terms(signed(companies[BANK], "DE", answer=[]), "DE", "cards", hours.clock())
    assert terms == {"due": None, "next": "Ombudsmann der privaten Banken", "until": None}      # even when it is signed


def test_every_country_of_the_bank_has_a_deadline_and_somewhere_to_go(companies):
    bank = companies[BANK]
    for market in bank.info["markets"]:
        for department in ("cards", "savings"):
            terms = complaints.terms(bank, market, department, hours.clock())
            assert terms["due"] and terms["next"], (market, department)


def test_in_germany_it_depends_on_what_it_is_about(page, companies):
    due = lambda department: complaints.shown(complaints.terms(companies[BANK], "DE", department, hours.clock()))["due"]      # noqa: E731
    assert due("cards") == "2027-01-08" and due("savings") == "2027-01-16"
    page.start("greta")
    assert page.do("complain", text="So nicht", language="de")["due"] is None      # the chat does not know what it is about


def test_without_a_reader_it_is_marked(page):
    page.start("jonas").do("complain", text="So nicht", language="de")
    assert page.cases()[0]["complaint"]["somebody_reads_its_language"] is False


def test_a_card_number_is_seen_hidden_before_sending(page):
    page.start()
    r = page.do("complain", text="Mi tarjeta 4111 1111 1111 1111 falla")
    assert set(r) == {"hidden"} and "4111 1111" not in r["hidden"] and not page.cases()
    assert page.do("complain", text=r["hidden"])["text"] == r["hidden"]


@pytest.mark.parametrize("text", ["", "  \n", None, 3, "x" * 4001, "a\0b", "\ud800"])
def test_a_text_that_is_not_one_is_refused(page, text):
    assert page.start().call("complain", id=page.id, text=text)[0] == 400 and not page.cases()


def test_only_the_customer_complains(page):
    page.id = page.call("start", company=BANK, **{"as": "visitor", "speaks": "es"})[1]["id"]
    assert page.call("complaint", id=page.id)[0] == 400 and page.call("complain", id=page.id, text="x")[0] == 400


def test_the_assistant_can_open_it_too_with_the_confirmed_words(page):
    asks = [("open_complaint", {"target": "lucia", "subject": "No es justo", "language": "es", "case_in_english": "A complaint", "in_customer_words": "poner una queja"})]
    r = page.start().say("Quiero poner una queja: no es justo", asks)
    assert r["question"] and not page.cases()
    r = page.do("answer", "Hecho", yes=True)
    row = page.app.db.one("select * from complaint where conversation = %s", page.id)
    assert row["text"] == "No es justo" and row["number"] in r["results"][0]["text"] and len(page.cases()) == 1


def test_a_shop_without_the_action_still_registers_it(db, companies):
    space = f"test-{uuid.uuid4().hex}"
    loading.seed(db, "tienda-marejada", space)
    try:
        shop = Page(db, companies["tienda-marejada"], space)
        status, r = shop.call("start", company="tienda-marejada", customer="elsa")
        shop.id = r["id"]
        assert status == 200 and shop.do("complain", text="La silla llegó rota")["number"].startswith("Q-")
        assert [c["department"] for c in shop.app.systems("tienda-marejada").cases().values()] == ["returns"]
    finally:
        loading.clear(db, space)


@pytest.mark.parametrize("wrong", [{"signed": True}, {"answer": [{"subject": "All", "within": {"number": 0, "unit": "days"}}]}, {"answer": [{"subject": "All", "within": {"number": 2, "unit": "weeks"}}]},
                                   {"answer": [{"subject": "A", "within": {"number": 2, "unit": "days"}}, {"subject": "B", "within": {"number": 3, "unit": "days"}}]}, {"next": {"until": {"number": 1, "unit": "years"}}},
                                   {"answer": [{"subject": "A", "departments": ["nobody"], "within": {"number": 2, "unit": "days"}}]}])
def test_wrong_rules_are_not_loaded(wrong):
    documents, cards = loading.from_files(BANK)
    documents["company"]["complaint_rules"]["ES"].update(wrong)
    assert any(e.startswith("complaint rules ES") for e in loading.check_all(documents, cards))


def test_a_release_from_before_says_what_to_do(db):
    documents, cards = loading.from_files(BANK)
    for name in ("send_request", "by_person"):
        del documents["languages"]["interface_texts"][name], documents["model"]["interface_texts"][name]
    release = loading.build(db, BANK, documents, cards, note="tests")
    try:
        app = server.App(db)
        app.company = lambda folder, release_=None: Company(db, BANK, release)
        assert "load.py" in front.answer(app, "open", json.dumps({"company": BANK, "customer": "lucia"}))[1]["missing"]
    finally:
        db.run("delete from release where id = %s", release)
