"""The complaints desk: who can review a complaint, by when, what they decide and what the customer gets. No key."""
import copy
import json
import re

import pytest
import yaml
from test_cases import DEFER, drafted, model, news, page, passed, prepared, sentence, translated  # noqa: F401
from test_customer import BANK
from test_requests import SIGNED, passes
from test_shift import GIVE, amount, ask, staffed  # noqa: F401

from assistant import complaints, hours, loading
from assistant.knowledge import Company
from desk import api, cases, replying

TEXT = "  Me cobraron 30 €\n\n¡y nadie me lo explica!\t"
WHY = "The fee was not told to them before"
NEXT = "Si no estás de acuerdo con la respuesta, puedes acudir a: Banco de España. Puedes hacerlo hasta el 16/12/2027."


@pytest.fixture
def signed(page):      # noqa: F811
    """Somebody responsible has signed the rules of a country. `more`: what else they say."""
    def put(market="ES", **more):
        company = copy.copy(page.app.systems(BANK).company)
        company.info = {**company.info, "complaint_rules": copy.deepcopy(company.info["complaint_rules"])}
        company.info["complaint_rules"][market].update({"signed": SIGNED, **more})
        page.company = company
        page.app.systems = lambda folder: cases.Systems(page.app.db, company, page.space)
        return company
    return put


def complain(page, customer="lucia", language="es", text=TEXT, attended=False, **given):      # noqa: F811
    """A customer complains. With `attended`, somebody of the team had a case of the same conversation. Returns the number."""
    page.speaks = language
    page.start(customer)
    if attended:
        r = page.say("Llevo dos días sin tarjeta", passes("customer-care", language), "Lo pasa a una persona")
        page.press_send(r)
        id = page.app.db.one("select id from support_case where conversation = %s", page.id)["id"]
        attended(id)
    return page.do("complain", text=text, language=language, **given)["number"]


@pytest.fixture
def attended(ask):      # noqa: F811
    return lambda id: ask("case_take", "ines-p", case=id)


def case_of(page, number):      # noqa: F811
    return page.app.db.one("select s.* from support_case s join complaint q on q.case_id = s.id where q.number = %s", number)


def row(page, number):      # noqa: F811
    return page.app.db.one("select * from complaint where number = %s", number)


@pytest.fixture
def taken(page, ask, signed):      # noqa: F811
    signed()
    number = complain(page)
    ask("complaint_take", "ines-p", number=number)
    return number


def decided(ask, number, who="ines-p", **given):      # noqa: F811
    return ask("complaint_decide", who, number=number, **{"outcome": "in_part", "why": WHY, "done": "explain", **given})


def answers(ask, number, who="ines-p", status=200, text="Te devolvemos los 30 €.", next=NEXT, last=0, **given):      # noqa: F811
    return ask("complaint_answer", who, status, number=number, text=text, next=next, last=last, **given)


def queue(ask, who="uxia", **given):      # noqa: F811
    return ask("complaint_list", who, **given)


# ---- 1. Who took part

def test_whoever_attended_the_case_cannot_take_it_nor_answer_it(page, ask, signed, attended):      # noqa: F811
    signed()
    number = complain(page, attended=attended)
    id = case_of(page, number)["id"]
    (seen,) = queue(ask, "ines-p")["complaints"]
    assert not seen["can_take"] and seen["why_not"].startswith("You attended this case on ") and queue(ask)["complaints"][0]["can_take"]
    assert "You attended this case on" in ask("complaint_take", "ines-p", 403, number=number)
    ask("case_take", "ines-p", 403, case=id)      # nor through the page of the cases
    page.app.db.run("update support_case set assigned = 'ines-p' where id = %s", id)      # nor if they had it already
    for name, given in (("complaint_decide", {"outcome": "right", "why": "x", "done": "nothing"}), ("complaint_see", {"text": "x"}), ("complaint_answer", {"text": "x", "next": NEXT, "last": 0}), ("complaint_note", {"text": "x"}), ("complaint_ask_reading", {"text": "x"}), ("complaint_close", {})):
        assert "did not take part" in ask(name, "ines-p", 403, number=number, **given)
    for name, given in (("case_send", {"text": "x", "last": 0}), ("case_close", {"how": "solved", "sentence": "x"}), ("case_prepare", {**GIVE, **amount(5)}), ("case_draft", {})):
        ask(name, "ines-p", 403, case=id, **given)
    assert row(page, number)["answer"] is None


def test_whoever_took_part_does_not_see_what_is_thought_of_it(page, ask, signed, attended):      # noqa: F811
    signed()
    number = complain(page, attended=attended)
    ask("complaint_take", "uxia", number=number)
    ask("complaint_note", "uxia", number=number, text="Inés did not say the fee")
    decided(ask, number, "uxia")
    got = ask("complaint_get", "ines-p", number=number)
    assert got["decision"] is None and got["notes"] == [] and got["apart"] and "Inés did not say" not in json.dumps(got) and WHY not in json.dumps(got)
    assert ask("complaint_get", "uxia", number=number)["notes"][0]["text"] == "Inés did not say the fee"


def test_whoever_authorised_something_in_it_cannot_review_it(page, ask, signed, attended):      # noqa: F811
    signed()
    number = complain(page, attended=attended)
    id = page.app.db.one("select id from support_case where conversation = %s and kind = 'request'", page.id)["id"]
    asked = ask("exception_ask", "ines-p", case=id, **GIVE, **amount(50), reason="She has lost two days")["exceptions"][-1]["id"]
    ask("exception_decide", "carmen", id=asked, how="refuse")
    assert "You authorised or refused something in this case" in ask("complaint_take", "carmen", 403, number=number)
    assert {p["id"] for p in ask("shift_people", "carmen", case=case_of(page, number)["id"])["people"]} == {"uxia"}


def test_only_the_team_and_country_of_the_complaint(page, ask, signed):      # noqa: F811
    signed()
    number = complain(page)
    for who in ("hugo", "oscar"):
        got = queue(ask, who)
        assert got["complaints"] == [] and got["elsewhere"] == 1
        ask("complaint_get", who, 403, number=number)
        ask("complaint_take", who, 403, number=number)
    ask("complaint_get", "marta", 403, number=number)
    ask("complaint_get", "uxia", 400, number="Q-1")
    ask("complaint_decide", "uxia", 403, number=number, outcome="right", why="x", done="nothing")      # without taking it


def test_two_people_cannot_take_the_same_one(ask, taken):      # noqa: F811
    assert "Inés Prado has already taken it" in ask("complaint_take", "uxia", 409, number=taken)


# ---- 2. The deadline

@pytest.mark.parametrize("market, customer, department, due", [
    ("ES", "lucia", "cards", "2027-01-11"),          # 15 working days, without weekends, 25 December, 1 and 6 January
    ("ES", "lucia", "savings", "2027-01-16"),        # a month
    ("FR", "camille", "cards", "2026-12-31"),        # 15 days of the calendar
    ("PT", "ines", "cards", "2027-01-08"),
    ("ES", "lucia", None, "2027-01-11")])            # it is not known what it is about: the shortest one, which is right in any case
def test_the_deadline_is_counted_as_the_country_says(page, signed, market, customer, department, due):      # noqa: F811
    company = signed(market)
    assert str(complaints.terms(company, market, department, hours.clock(), shortest=True)["due"]) == due


def test_a_deadline_that_is_signed_later_counts_from_the_day_of_the_complaint(page, ask, signed, now):      # noqa: F811
    signed(signed=None)
    number = complain(page)
    (seen,) = queue(ask)["complaints"]
    assert seen["due"]["says"] == "Deadline not known. Ask Risk" and seen["due"]["unknown"]
    signed()
    now("2026-12-21T12:00+01:00")
    (seen,) = queue(ask)["complaints"]
    assert seen["due"]["says"] == "Answer before 11 January 2027" and str(row(page, number)["due"]) == "2027-01-11" == str(case_of(page, number)["due"])
    assert page.call("open", company=BANK, customer="lucia")[1]["complaints"][0]["due"] == "2027-01-11"
    now("2027-01-12T12:00+01:00")
    assert page.call("open", company=BANK, customer="lucia")[1]["complaints"][0]["late"]      # the page does not promise a day that has passed


def test_the_order_of_the_queue(page, ask, signed, now, monkeypatch):      # noqa: F811
    signed()
    first = complain(page)
    now("2026-12-30T12:00+01:00")
    second = complain(page, "bruno")
    queue(ask)      # their deadlines are worked out
    monkeypatch.setattr(complaints, "settle", lambda *a, **k: None)
    page.app.db.run("update complaint set due = null where number = %s", unknown := complain(page, "ane"))      # as in a country without data
    page.app.db.run("update support_case set due = null, answer_by = null where conversation = %s", page.id)
    order = lambda: [c["number"] for c in queue(ask)["complaints"]]      # noqa: E731
    assert order() == [unknown, first, second]
    now("2027-01-12T12:00+01:00")
    got = queue(ask)["complaints"]
    assert [c["number"] for c in got][:2] == [first, unknown] and got[0]["due"]["late"] and got[0]["due"]["says"].endswith("late")
    now("2027-03-12T12:00+01:00")      # time never closes it, and it is written down that it was late
    assert order()[0] == first and row(page, first)["state"] == "received" and case_of(page, first)["late"] is not None
    assert "late" in ask("shift_get", "carmen")["heading"]


def test_asking_the_customer_does_not_stop_the_deadline(page, ask, taken, now):      # noqa: F811
    before = case_of(page, taken)
    ask("case_send", "ines-p", case=before["id"], text="¿Qué día te lo cobraron?", last=0)
    after = case_of(page, taken)
    assert row(page, taken)["state"] == "waiting_customer" and after["answer_by"] == before["answer_by"] and after["state"] == "for_customer"
    now("2026-12-21T12:00+01:00")
    page.do("complaint_reply", number=taken, text="El lunes")
    assert row(page, taken)["state"] == "looking" and str(row(page, taken)["due"]) == "2027-01-11" and case_of(page, taken)["state"] == "open"


def test_it_stops_if_the_country_says_so(page, ask, signed, now):      # noqa: F811
    signed(waiting_stops=True)
    number = complain(page)
    ask("complaint_take", "ines-p", number=number)
    ask("case_send", "ines-p", case=case_of(page, number)["id"], text="¿Qué día te lo cobraron?", last=0)
    assert case_of(page, number)["answer_by"] is None and queue(ask)["complaints"][0]["due"]["says"] == "Stopped while the customer answers"
    now("2026-12-21T12:00+01:00")      # from a Wednesday to a Monday: three working days
    page.do("complaint_reply", number=number, text="El lunes")
    assert str(row(page, number)["due"]) == "2027-01-14" and case_of(page, number)["answer_by"].astimezone(hours.zone(BANK, "ES")).isoformat() == "2027-01-15T00:00:00+01:00"


@pytest.mark.parametrize("wrong", ["yes", 1, None])
def test_whether_it_stops_is_yes_or_no(wrong):
    documents, cards = loading.from_files(BANK)
    documents["company"]["complaint_rules"]["ES"]["waiting_stops"] = wrong
    assert any("waiting_stops" in e for e in loading.check_all(documents, cards))


def test_the_example_of_how_to_sign_works():
    text = (loading.FOLDER / BANK / "company.yaml").read_text(encoding="utf-8")
    documents, cards = loading.from_files(BANK)
    documents["company"]["complaint_rules"]["ES"]["signed"] = yaml.safe_load(re.search(r"To sign: signed: (\{.*?\})", text)[1])
    assert not loading.check_all(documents, cards)


# ---- 3, 4 and 6. The words of the customer, the answer and where it is read

def test_from_the_complaint_to_the_answer(page, ask, taken):      # noqa: F811
    assert "Decide first" in answers(ask, taken, status=400)
    got = decided(ask, taken)
    assert got["decision"] == {"outcome": "in_part", "why": WHY, "done": "explain", "by": "Inés Prado"} and got["next"] == NEXT
    seen = ask("complaint_see", "ines-p", number=taken, text="Te devolvemos los 30 €.")
    assert (seen["text"], seen["next"], seen["can_send"], seen["original"]) == ("Te devolvemos los 30 €.", NEXT, True, None) and row(page, taken)["answer"] is None
    got = answers(ask, taken)
    assert got["state"] == "answered" and got["answer"]["text"] == f"Te devolvemos los 30 €.\n\n{NEXT}"
    assert [n["message"]["text"] for n in news(page)["news"]] == [got["answer"]["text"]]
    assert row(page, taken)["text"] == TEXT == got["text"] == got["case"]["said"][0]["text"]
    page.start("lucia")      # another day, another conversation
    (mine,) = page.call("open", company=BANK, customer="lucia")[1]["complaints"]
    assert mine["state"] == "answered" and mine["answer"]["text"] == got["answer"]["text"] and mine["text"] == TEXT
    assert WHY not in json.dumps(mine) and page.call("open", company=BANK, customer="bruno")[1]["complaints"] == []
    assert "already answered" in answers(ask, taken, status=409, last=got["case"]["last"])
    ask("complaint_decide", "ines-p", 409, number=taken, outcome="right", why="x", done="nothing")
    assert queue(ask)["complaints"] == [] and queue(ask, show="answered")["totals"]["answered"] == 1 and not ask("shift_get", "carmen")["cases"]
    assert ask("complaint_close", "ines-p", number=taken)["state"] == "closed" and case_of(page, taken)["state"] == "solved"
    what = [r["what"] for r in page.app.db.all("select what from record where about_kind = 'complaint' and about_id = %s order by id", taken)]
    assert what == ["decided a complaint", "answered a complaint", "closed a complaint"]


def test_the_paragraph_cannot_be_left_out(page, ask, taken):      # noqa: F811
    decided(ask, taken)
    for other in (None, "", "Nothing else"):
        assert "has changed" in answers(ask, taken, status=409, next=other)
    assert row(page, taken)["answer"] is None


@pytest.mark.parametrize("rules, says", [({"signed": None}, "nobody has signed the complaint rules of Spain"), ({"next": None}, "do not say where the customer can go next")])
def test_without_the_data_of_its_country_it_is_not_sent(page, ask, signed, taken, rules, says):      # noqa: F811
    decided(ask, taken)
    signed(**rules)
    assert says in ask("complaint_get", "ines-p", number=taken)["missing"]
    assert says in answers(ask, taken, status=400) and says in ask("complaint_see", "ines-p", 400, number=taken, text="x") and row(page, taken)["answer"] is None


def test_a_complaint_does_not_end_as_a_case(page, ask, taken):      # noqa: F811
    id = case_of(page, taken)["id"]
    for how in ("solved", "passed", "for_customer"):
        assert "ends with its answer" in ask("case_close", "ines-p", 400, case=id, how=how, sentence="x", to="cards")
    assert "Answer it before" in ask("complaint_close", "ines-p", 400, number=taken)


def test_an_internal_sentence_does_not_go_in_the_answer(page, ask, taken):      # noqa: F811
    decided(ask, taken)
    assert "internal sentence" in answers(ask, taken, status=400, text="Read the handover and do not ask again what they already told")


def test_two_presses_are_one_answer(page, ask, taken):      # noqa: F811
    decided(ask, taken)
    answers(ask, taken)
    answers(ask, taken, status=409)
    assert page.app.db.one("select count(*) as n from case_message where case_id = %s", case_of(page, taken)["id"])["n"] == 1


# ---- What the customer is asked, and who may answer

def test_the_customer_answers_from_another_conversation(page, ask, taken):      # noqa: F811
    ask("case_send", "ines-p", case=case_of(page, taken)["id"], text="¿Qué día te lo cobraron?", last=0)
    (mine,) = page.call("open", company=BANK, customer="lucia")[1]["complaints"]
    assert mine["state"] == "waiting_customer" and mine["question"]["text"] == "¿Qué día te lo cobraron?"
    for other in (page.start("bruno"), ):
        assert other.call("complaint_reply", id=other.id, number=taken, text="Yo digo que nada")[0] == 400
    page.id = page.call("start", company=BANK, **{"as": "representative", "speaks": "es"})[1]["id"]
    assert page.call("complaint_reply", id=page.id, number=taken, text="x")[0] == 400 and page.do("news")["complaints"] == []
    page.start("lucia")
    for wrong in ({"number": "Q-1"}, {"number": None}, {"text": " "}):
        assert page.call("complaint_reply", **{"id": page.id, "number": taken, "text": "x", **wrong})[0] == 400
    r = page.do("complaint_reply", number=taken, text="El lunes, con la 4111 1111 1111 1111")
    assert r["complaints"][0]["state"] == "looking"
    said = ask("complaint_get", "ines-p", number=taken)["case"]["messages"][-1]["text"]
    assert said.startswith("El lunes") and "4111 1111" not in said
    assert page.call("complaint_reply", id=page.id, number=taken, text="Otra vez")[0] == 400


def test_writing_in_the_same_chat_is_also_an_answer(page, ask, taken):      # noqa: F811
    ask("case_send", "ines-p", case=case_of(page, taken)["id"], text="¿Qué día te lo cobraron?", last=0)
    page.say("El lunes", "Lo leerá la persona")
    assert row(page, taken)["state"] == "looking" and row(page, taken)["waiting_since"] is None


# ---- 5. What applied that day

def test_what_applied_that_day_is_shown_although_it_has_changed(page, ask, db):      # noqa: F811
    page.speaks = "es"
    page.start("lucia").say("Aplázame otra cuota", [(DEFER[0], {**DEFER[1], "language": "es"})], "No puedo.")
    number = page.do("complain", text=TEXT)["number"]
    documents, cards = loading.from_files(BANK)
    rule = next(c for c in cards["policy"].values() if "per calendar year" in c["rule"])
    was = rule["rule"]
    rule["rule"] = "Two instalments per calendar year"
    release = loading.build(db, BANK, documents, cards, note="tests")
    try:
        page.company = Company(db, BANK, release)
        page.app.systems = lambda folder: cases.Systems(db, page.company, page.space)
        found = {b["name"]: b for b in ask("complaint_get", "uxia", number=number)["case"]["basis"]}
        piece = next(b for b in found.values() if b["kind"] == "policy" and b["text"] == was)
        assert piece["since"] == "Two instalments per calendar year"
        same = next(b for b in found.values() if b["kind"] == "action")
        assert "since" not in same
    finally:
        db.run("delete from release where id = %s", release)


# ---- 8. Nobody

def test_the_supervisor_sees_that_nobody_can_review_it(page, ask, signed, attended):      # noqa: F811
    signed()
    number = complain(page, attended=attended)
    turn = lambda: next(c for c in ask("shift_get", "carmen")["cases"] if c["complaint"] == number)      # noqa: E731
    assert turn()["turn"] == "Not assigned"
    first = page.app.db.one("select id from support_case where conversation = %s and kind = 'request'", page.id)["id"]
    ask("shift_assign", "carmen", case=first, to="uxia", had="ines-p")
    ask("shift_assign", "carmen", case=first, to="carmen", had="uxia")
    assert turn()["turn"] == "Nobody can review this complaint" and turn()["blocked"] and queue(ask, "carmen")["complaints"][0]["nobody"]


def test_whoever_has_it_and_took_part_afterwards_has_to_leave_it(page, ask, signed, attended):      # noqa: F811
    signed()
    number = complain(page, attended=attended)
    ask("complaint_take", "uxia", number=number)
    first = page.app.db.one("select id from support_case where conversation = %s and kind = 'request'", page.id)["id"]
    ask("shift_assign", "carmen", case=first, to="uxia", had="ines-p")
    assert any(c["turn"].startswith("Uxía Castro cannot review it any more") for c in ask("shift_get", "carmen")["cases"])
    ask("complaint_note", "uxia", 403, number=number, text="x")


# ---- Languages

def basque(page, ask, monkeypatch, answers_="translation"):      # noqa: F811
    number = complain(page, "ane", "eu", "Ez da bidezkoa", answers=answers_)
    ask("complaint_take", "ines-p", number=number)
    decided(ask, number)
    return number


def test_the_customer_chooses_the_language_of_the_answer(page, ask, signed, monkeypatch):      # noqa: F811
    signed()
    page.start("ane").speaks = "eu"
    form = page.do("complaint", language="eu")
    assert form["languages"] == ["translation", "es", "ca", "en"]
    assert page.call("complain", id=page.id, text="Ez", language="eu", answers="de")[0] == 400
    number = basque(page, ask, monkeypatch, "es")
    got = answers(ask, number)      # they chose Spanish
    assert got["answer"]["language"] == "es" and got["lacks"]
    assert page.start("lucia").do("complaint")["languages"] is None


def test_an_answer_with_translation_has_both_texts(page, ask, signed, monkeypatch):      # noqa: F811
    signed()
    number = basque(page, ask, monkeypatch, None)      # they were not asked, as with the assistant's card
    assert "See it in that language" in ask("complaint_see", "ines-p", 400, number=number, text="Te devolvemos el dinero.")
    translated(monkeypatch, "Dirua itzuliko dizugu.", "Te devolvemos el dinero.", "We return the money.")
    t = ask("case_translate", "ines-p", case=case_of(page, number)["id"], text="Te devolvemos el dinero.")["id"]
    given = {"text": "Te devolvemos el dinero.", "translation": t}
    seen = ask("complaint_see", "ines-p", number=number, **given)
    assert seen["can_send"] and seen["readers"] == [] and seen["next"].endswith("2027/12/16.")
    got = answers(ask, number, next=seen["next"], **given)
    assert got["answer"]["text"] == f"Dirua itzuliko dizugu.\n\n{seen['next']}" and got["answer"]["original"] == f"Te devolvemos el dinero.\n\n{NEXT}"


def test_a_language_reviewer_reads_it_first(page, ask, signed, staffed, monkeypatch):      # noqa: F811
    signed()
    reader = staffed("miren", ("language_reviewer", []))
    page.app.db.run("update permission set languages = '{eu}' where company = %s and person = 'miren'", BANK)
    number = basque(page, ask, monkeypatch)
    given = {"text": "Dirua itzuliko dizugu.", "written_in": "eu"}
    seen = ask("complaint_see", "ines-p", number=number, **given)
    assert not seen["can_send"] and seen["readers"] == ["Miren"]
    assert "has to read this answer first" in answers(ask, number, status=400, next=seen["next"], **given)
    ask("complaint_ask_reading", "ines-p", number=number, **given)
    ask("complaint_ask_reading", "ines-p", number=number, **given)      # twice is once
    got = queue(ask, reader)
    (r,) = got["to_read"]
    assert not got["handles"] and got["complaints"] == [] and r["text"] == given["text"] and "Ez da bidezkoa" not in json.dumps(got)
    ask("complaint_get", reader, 403, number=number)
    ask("complaint_read", "uxia", 403, reading=r["id"], good=True)      # she reviews Galician
    ask("complaint_read", "ines-p", 403, reading=r["id"], good=True)
    ask("complaint_read", reader, 400, reading=r["id"], good=False)      # without saying what
    ask("complaint_read", reader, reading=r["id"], good=False, note="It is too short")
    ask("complaint_read", reader, 409, reading=r["id"], good=True)
    assert ask("complaint_get", "ines-p", number=number)["readings"][0]["note"] == "It is too short"
    answers(ask, number, status=400, next=seen["next"], **given)
    better = {**given, "text": "Dirua itzuliko dizugu, barkatu."}
    ask("complaint_ask_reading", "ines-p", number=number, **better)
    ask("complaint_read", reader, reading=queue(ask, reader)["to_read"][0]["id"], good=True)
    answers(ask, number, status=400, next=seen["next"], **given)      # it counts for that text and no other
    assert answers(ask, number, next=seen["next"], **better)["state"] == "answered"


# ---- The AI

def test_the_draft_knows_the_complaint_and_the_translation_does_not_touch_it(page, ask, signed, monkeypatch):      # noqa: F811
    signed()
    number = basque(page, ask, monkeypatch)
    one = drafted(monkeypatch, sentence("Tienes razón en parte.", english="You are right in part."))
    ask("case_draft", "ines-p", case=case_of(page, number)["id"])
    asked = json.dumps(one.seen[-1], ensure_ascii=False, default=str)
    assert "Ez da bidezkoa" in asked and WHY in asked and "added by code" in asked
    assert row(page, number)["answer"] is None      # a draft is not an answer
    model(monkeypatch, [("Messages", {"messages": [{"n": 1, "text": "No es justo"}]})])
    got = ask("complaint_translate", "ines-p", number=number)
    assert got["translation"] == {"language": "es", "text": "No es justo"} and got["text"] == "Ez da bidezkoa" == row(page, number)["text"]


def test_an_action_of_the_complaint_goes_through_the_gate(page, ask, taken):      # noqa: F811
    id = case_of(page, taken)["id"]
    ask("case_prepare", "ines-p", 409, case=id, **GIVE, **amount(50))
    ask("case_prepare", "ines-p", case=id, **GIVE, **amount(20))
    assert prepared(page)["question"] and ask("complaint_get", "ines-p", number=taken)["case"]["prepared"]


def test_the_shop_opens_without_failing(db):
    for name in ("complaint_list",):
        status, got = api.answer(db, name, "olga", json.dumps({"company": "tienda-marejada"}))
        assert status == 403 and "permission" in got["error"]
