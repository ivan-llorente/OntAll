"""The supervisor's shift: by when each case has to be answered, who can have it, and the exceptions to a policy that somebody else authorises. No key."""
import datetime
import json
import zoneinfo

import pytest
from test_cases import change, news, page, passed, prepared, urgently  # noqa: F401
from test_customer import BANK
from test_requests import passes

from assistant import attending, exceptions, hours, loading
from assistant.db import as_jsonb
from assistant.loading import check
from desk import api, excepting, people, shift

GIVE = {"action": "goodwill-credit", "target": "a-lucia"}
SPAIN = zoneinfo.ZoneInfo("Europe/Madrid")
NOON = datetime.datetime(2026, 12, 16, 11, tzinfo=datetime.UTC)


def amount(n, why="Two days without her card"):
    return {"parameters": {"amount": n, "why": why}}


@pytest.fixture
def ask(page):      # noqa: F811
    def call(name, who, status=200, **given):
        got, reply = api.answer(page.app.db, name, who, json.dumps({"company": BANK, **given}))
        assert got == status, reply
        return reply if status == 200 else reply["error"]
    return call


@pytest.fixture
def staffed(page):      # noqa: F811
    """Other people for the staff, who are taken away at the end."""
    db, added = page.app.db, []

    def add(id, *permissions, agent=None, speaks=None):
        db.run("insert into person (company, id, name, human_agent, responsible, speaks) values (%s, %s, %s, %s, 'alba', %s)", BANK, id, id.title(), agent, speaks)
        added.append(id)
        for key, departments in permissions:
            db.run("insert into permission (company, person, key, departments, markets, given_by) values (%s, %s, %s, %s, '{ES}', 'iker')", BANK, id, key, departments)
        return id
    yield add
    for t, column in (("permission", "person"), ("person", "id")):
        db.run(f"delete from {t} where company = %s and {column} = any(%s)", BANK, added)


def care(page, customer="lucia", language="es", to="customer-care"):      # noqa: F811
    """A case of a team, sent by a customer. Returns its id."""
    page.speaks = language
    r = page.start(customer).say("Llevo dos días sin tarjeta", passes(to, language), "Lo pasa a una persona")
    page.press_send(r)
    return page.app.db.one("select id from support_case where conversation = %s order by at desc limit 1", page.id)["id"]


@pytest.fixture
def case(page, ask):      # noqa: F811
    id = care(page)
    ask("case_take", "ines-p", case=id)
    return id


def requested(ask, case, n=50, who="ines-p"):
    return ask("exception_ask", who, case=case, **GIVE, **amount(n), reason="She has lost two days")["exceptions"][-1]["id"]


def balance(page):      # noqa: F811
    return page.app.systems(BANK).customer_things("lucia")["account"]["a-lucia"]["balance"]


def confirm(page, n=None):      # noqa: F811
    """The customer confirms the last card, with who they are first if it is asked."""
    n = n or prepared(page)
    r = page.do("prepared", prepared=n["prepared"], kind=n["question"]["kind"], yes=True)
    return page.do("prepared", prepared=n["prepared"], kind="confirm", yes=True) if n["question"]["kind"] == "verify" and r["question"] else r


# ---- 1. More than their limit

def test_more_than_the_limit_is_asked_for_authorised_and_credited_once(page, ask, case):      # noqa: F811
    status, r = api.answer(page.app.db, "case_prepare", "ines-p", json.dumps({"company": BANK, "case": case, **GIVE, **amount(50)}))
    assert status == 409 and r["now"] == {"may_ask": True} and "supervisor can authorise it" in r["error"]
    id = requested(ask, case)
    (d,) = ask("shift_get", "carmen")["decisions"]
    assert (d["id"], d["can"], d["button"], d["reason"]) == (id, True, "Authorise 50\u00a0€", "She has lost two days") and "Inés Prado" in d["says"] and "Lucía" in d["says"]
    assert "30\u00a0€" in d["blocked"] and d["effect"] == "Balance: from 1,240\u00a0€ to 1,290\u00a0€"
    assert "until 13:00" in ask("exception_decide", "carmen", id=id, how="authorise")["says"]
    got = ask("case_get", "ines-p", case=case)["exceptions"][-1]
    assert got["state"] == "authorised" and got["chat"]
    ask("case_prepare", "ines-p", 409, case=case, **GIVE, **amount(60))
    ask("case_prepare", "ines-p", 409, case=case, **GIVE, **amount(50, "Another reason"))
    assert balance(page) == 1240
    ask("case_prepare", "ines-p", case=case, **GIVE, **amount(50))
    assert confirm(page)["results"][0]["state"] == "done" and balance(page) == 1290
    assert ask("case_get", "ines-p", case=case)["exceptions"][-1]["state"] == "used"
    ask("case_prepare", "ines-p", 409, case=case, **GIVE, **amount(50))
    assert balance(page) == 1290


def test_within_the_limit_nobody_is_asked(page, ask, case):      # noqa: F811
    assert "nobody's authorisation" in ask("exception_ask", "ines-p", 400, case=case, **GIVE, **amount(30), reason="x")
    ask("case_prepare", "ines-p", case=case, **GIVE, **amount(30))


def test_what_a_supervisor_cannot_authorise_is_not_asked(page, ask, case):      # noqa: F811
    assert "Nobody can authorise that" in ask("exception_ask", "ines-p", 409, case=case, **GIVE, **amount(101), reason="x")
    change(page, "customer", "lucia", fraud_alert=True)
    assert "something else" in ask("exception_ask", "ines-p", 409, case=case, **GIVE, **amount(50), reason="x")
    assert not page.app.db.one("select 1 from exception_request where case_id = %s", case)


def test_another_amount_needs_another_request(page, ask, case):      # noqa: F811
    id = requested(ask, case, 80)
    assert "amount that they have asked" in ask("exception_decide", "carmen", 400, id=id, how="another", amount=80)
    ask("exception_decide", "carmen", 400, id=id, how="another", amount=500)
    ask("exception_decide", "carmen", id=id, how="another", amount=50, note="Fifty is what we give")
    got = ask("case_get", "ines-p", case=case)["exceptions"][-1]
    assert got["state"] == "another" and got["other"]["amount"] == 50 and got["note"] == "Fifty is what we give"
    ask("case_prepare", "ines-p", 409, case=case, **GIVE, **amount(50))      # it says what would be authorised, and authorises nothing
    again = requested(ask, case, 50)
    ask("exception_decide", "carmen", id=again, how="authorise")
    ask("case_prepare", "ines-p", case=case, **GIVE, **amount(50))


def test_refused_is_refused(page, ask, case):      # noqa: F811
    id = requested(ask, case)
    ask("exception_decide", "carmen", id=id, how="refuse")
    ask("case_prepare", "ines-p", 409, case=case, **GIVE, **amount(50))
    assert "already decided" in ask("exception_decide", "carmen", 409, id=id, how="authorise")


# ---- 2. By hand

def test_nobody_authorises_what_is_not_theirs_to_authorise(page, ask, case, staffed):      # noqa: F811
    id = requested(ask, case)
    for who in ("uxia", "oscar", "lena", "marta", "joana", staffed("lending-boss", ("care", ["lending"]), ("supervisor", ["lending"]), agent="es-lending")):
        ask("exception_decide", who, 403, id=id, how="authorise")
    assert ask("shift_get", "lending-boss")["decisions"] == []
    # whoever asked does not decide, although they are a supervisor
    page.app.db.run("insert into permission (company, person, key, markets, given_by) values (%s, 'ines-p', 'supervisor', '{ES}', 'iker')", BANK)
    assert "somebody else has to decide" in ask("exception_decide", "ines-p", 403, id=id, how="authorise")
    assert page.app.db.one("select state from exception_request where id = %s", id)["state"] == "asked"
    with pytest.raises(Exception, match="exception_request_check|check constraint"):
        page.app.db.run("update exception_request set state = 'authorised', decided_by = asked_by, expires = now() + interval '1 hour' where id = %s", id)


def test_whoever_authorised_it_does_not_use_it(page, ask, case, staffed):      # noqa: F811
    id = requested(ask, case)
    ask("exception_decide", "carmen", id=id, how="authorise")
    page.app.db.run("update human_agent set body = body || '{\"goodwill_limit\": 30}' where space = %s and id = 'es-care-lead'", page.space)
    ask("shift_assign", "carmen", case=case, to="carmen", had="ines-p")
    ask("case_prepare", "carmen", 409, case=case, **GIVE, **amount(50))
    assert balance(page) == 1240


def test_a_policy_without_exception_cannot_be_skipped(page, ask):      # noqa: F811
    id = passed(page, "lucia", "es")
    ask("case_take", "oscar", case=id)
    loan = {"action": "defer-instalment", "target": "l-lucia", "parameters": {}}
    option = next(x for x in ask("case_get", "oscar", case=id)["can"] if x["action"] == "defer-instalment")
    assert not option["may_ask"] and option["why"].endswith(excepting.NONE)
    assert excepting.NONE in ask("exception_ask", "oscar", 409, case=id, **loan, reason="Please")
    for extra in ({"exception": {"policy": option["rule"], "by": "carmen", "id": 1}}, {"exception": 1}, {"authorised": True}):
        ask("case_prepare", "oscar", 409, case=id, **loan, **extra)
    # and a row that somebody wrote in the table is not enough: the card of the policy decides
    page.app.db.run("""insert into exception_request (case_id, action, target, parameters, policy, reason, asked_by, state, decided_by, expires)
                       values (%s, 'defer-instalment', 'l-lucia', '{}', %s, 'x', 'oscar', 'authorised', 'carmen', %s)""", id, option["rule"], NOON + datetime.timedelta(hours=1))
    ask("case_prepare", "oscar", 409, case=id, **loan)
    assert not page.app.db.one("select 1 from case_action where case_id = %s", id)


def test_an_exception_never_counts_for_a_customer(page):      # noqa: F811
    page.start()
    systems, session = page.app.systems(BANK), attending.session_of(page.app.db.one("select * from conversation where id = %s", page.id), None)
    action = {**systems.company.group("ES", "agent", "action")["goodwill-credit"], "id": "goodwill-credit"}
    d = attending.rule(systems, session, action, "a-lucia", {"amount": 50, "why": "x"}, exception={"policy": "goodwill-within-limit", "by": "carmen", "id": 1})
    assert d["result"] == "denied"


# ---- 3 and 4. Between authorising it and doing it

@pytest.mark.parametrize("before", [True, False])
def test_a_fraud_alert_after_it_was_authorised_stops_it(page, ask, case, before):      # noqa: F811
    ask("exception_decide", "carmen", id=requested(ask, case), how="authorise")
    if before:
        change(page, "customer", "lucia", fraud_alert=True)
        ask("case_prepare", "ines-p", 409, case=case, **GIVE, **amount(50))
    else:
        ask("case_prepare", "ines-p", case=case, **GIVE, **amount(50))
        n = prepared(page)
        change(page, "customer", "lucia", fraud_alert=True)
        confirm(page, n)
        assert not [x for x in news(page)["news"] if x.get("question")]
    assert balance(page) == 1240 and not page.app.db.one("select 1 from action_done where key like %s", f"{page.id}%")


def test_after_an_hour_it_no_longer_counts(page, ask, case, now):      # noqa: F811
    ask("exception_decide", "carmen", id=requested(ask, case), how="authorise")
    now(NOON + datetime.timedelta(minutes=59))
    ask("case_prepare", "ines-p", case=case, **GIVE, **amount(50))      # in time, and the customer takes longer
    n = prepared(page)
    now(NOON + exceptions.LASTS)
    confirm(page, n)
    assert balance(page) == 1240
    ask("case_prepare", "ines-p", 409, case=case, **GIVE, **amount(50))
    assert ask("case_get", "ines-p", case=case)["exceptions"][-1]["state"] == "expired"


def test_a_closed_case_asks_for_nothing(page, ask, case):      # noqa: F811
    id = requested(ask, case)
    ask("case_close", "ines-p", case=case, how="solved", sentence="Le hemos explicado todo")
    assert ask("shift_get", "carmen")["decisions"] == []
    ask("exception_decide", "carmen", 409, id=id, how="authorise")


# ---- 5. The time to answer

def at(text):
    return datetime.datetime.fromisoformat(text).replace(tzinfo=SPAIN)


@pytest.fixture
def term(companies, monkeypatch):
    def work(begins, length, until="19:00", department="lending"):
        monkeypatch.setattr(hours, "opening", lambda *_: [{"days": check.DAYS[:5], "from": "9:00", "to": until}])
        return [x and x.astimezone(SPAIN).strftime("%d %b %H:%M") for x in hours.term(companies[BANK], department, "ES", length, at(begins))]
    return work


@pytest.mark.parametrize("begins, length, due, hurry", [
    ("2026-12-16T17:00", {"hours": 4}, "17 Dec 11:00", "17 Dec 10:00"),      # two hours that day and two the next one
    ("2026-12-16T10:00", {"hours": 4}, "16 Dec 14:00", "16 Dec 13:00"),
    ("2026-12-16T15:00", {"hours": 4}, "16 Dec 19:00", "16 Dec 18:00"),
    ("2026-12-18T17:00", {"hours": 4}, "21 Dec 11:00", "21 Dec 10:00"),      # over a weekend
    ("2026-12-24T17:00", {"hours": 4}, "28 Dec 11:00", "28 Dec 10:00"),      # and over a public holiday
    ("2026-12-16T23:00", {"hours": 4}, "17 Dec 13:00", "17 Dec 12:00"),      # from when they open
    ("2026-12-16T12:00", {"working_days": 1}, "17 Dec 12:00", "17 Dec 09:30"),
    ("2026-12-24T12:00", {"working_days": 1}, "28 Dec 12:00", "28 Dec 09:30")])
def test_the_time_to_answer_is_that_in_which_the_team_is_there(term, begins, length, due, hurry):
    assert term(begins, length) == [due, hurry]


def test_the_day_that_the_hour_changes_has_the_same_hours(companies):
    due, _ = hours.term(companies[BANK], "customer-care", "ES", {"hours": 4}, at("2027-03-27T20:00"))      # they close at 22:00 and open at 8:00
    assert due.astimezone(SPAIN).strftime("%d %b %H:%M") == "28 Mar 10:00"


def test_each_kind_of_case_has_its_term(page, ask, now):      # noqa: F811
    kept = lambda id: page.app.db.one("select answer_by, hurry, late from support_case where id = %s", id)      # noqa: E731
    urgent = urgently(page, "lucia")
    assert kept(urgent)["answer_by"] == NOON + datetime.timedelta(minutes=15) and kept(urgent)["hurry"] == NOON
    other = care(page)
    assert kept(other)["answer_by"] == NOON + datetime.timedelta(days=1)
    ask("case_take", "ines-p", case=other)
    ask("case_close", "ines-p", case=other, how="for_customer", sentence="Nos dirá la fecha")
    assert kept(other)["answer_by"] is None
    now("2026-12-16T15:00+00:00")
    page.say("El día 12", "Gracias")
    assert kept(other)["answer_by"] == datetime.datetime(2026, 12, 17, 15, tzinfo=datetime.UTC)      # it begins again


def test_a_missed_term_is_noted(page, ask, now):      # noqa: F811
    id = urgently(page, "lucia")
    due = page.app.db.one("select answer_by from support_case where id = %s", id)["answer_by"]
    now(due + datetime.timedelta(minutes=12))
    got = ask("shift_get", "carmen")
    assert got["cases"][0]["due"] == {"says": "12 minutes late", "late": True} and got["heading"] == "1 case is late"
    assert page.app.db.one("select late from support_case where id = %s", id)["late"] == due


# ---- 6. Giving a case

def test_only_whoever_may_have_it_appears_and_the_server_refuses_the_rest(page, ask, case):      # noqa: F811
    got = ask("shift_people", "carmen", case=case)
    assert {p["id"] for p in got["people"]} == {"carmen", "ines-p", "uxia"} and "Spain" in got["says"]
    assert next(p for p in got["people"] if p["id"] == "ines-p") | {"name": ""} == {"id": "ines-p", "name": "", "cases": 1, "speaks": True, "has": True, "you": False}
    for to in ("oscar", "hugo", "marta", "lena", "nobody"):
        assert "cannot have this case" in ask("shift_assign", "carmen", 403, case=case, to=to, had="ines-p")
    for who in ("ines-p", "uxia", "marta", "lena"):
        ask("shift_people", who, 403, case=case)
        ask("shift_assign", who, 403, case=case, to="uxia", had="ines-p")
    assert page.app.db.one("select assigned from support_case where id = %s", case)["assigned"] == "ines-p"


def test_giving_it_tells_both_and_keeps_what_was_being_written(page, ask, case):      # noqa: F811
    ask("case_keep", "ines-p", case=case, text="Hola, Lucía. Vamos a")
    assert "Somebody else has this case now" in ask("shift_assign", "carmen", 409, case=case, to="uxia", had=None)
    assert "Inés Prado has been told" in ask("shift_assign", "carmen", case=case, to="uxia", had="ines-p")["says"]
    got = ask("case_get", "uxia", case=case)
    assert got["mine"] and got["kept"] == {"text": "Hola, Lucía. Vamos a", "by": "Inés Prado"} and not ask("case_get", "ines-p", case=case)["kept"]
    ask("case_keep", "ines-p", 403, case=case, text="Something else")
    (had,), (has,) = ask("case_list", "ines-p")["moved"], ask("case_list", "uxia")["moved"]
    assert had["case"] is None and "to Uxía Castro" in had["says"] and has["case"] == case and "Inés Prado had" in has["says"]
    ask("case_moved_seen", "oscar", id=had["id"])
    assert ask("case_list", "ines-p")["moved"]
    ask("case_moved_seen", "ines-p", id=had["id"])
    assert not ask("case_list", "ines-p")["moved"] and ask("case_list", "uxia")["moved"]
    ask("case_send", "uxia", case=case, text="Hola, Lucía.", last=0)
    assert ask("case_get", "uxia", case=case)["kept"] is None


def test_an_authorisation_goes_with_the_case(page, ask, case):      # noqa: F811
    ask("exception_decide", "carmen", id=requested(ask, case), how="authorise")
    ask("shift_assign", "carmen", case=case, to="uxia", had="ines-p")
    ask("case_prepare", "uxia", case=case, **GIVE, **amount(50))


def test_a_complaint_goes_to_somebody_who_did_not_take_part(page, ask, case):      # noqa: F811
    page.do("complain", text="No es justo")
    id = page.app.db.one("select id from support_case where conversation = %s and kind = 'complaint'", page.id)["id"]
    got = ask("shift_people", "carmen", case=id)
    assert "ines-p" not in {p["id"] for p in got["people"]} and got["apart"].startswith("1 person")
    ask("shift_assign", "carmen", 403, case=id, to="ines-p", had=None)
    ask("shift_assign", "carmen", case=id, to="uxia", had=None)


# ---- 7. The order

def test_the_order_changes_by_itself(page, ask, now):      # noqa: F811
    first = care(page)      # tomorrow at noon
    page.app.db.run("update support_case set answer_by = %s, hurry = %s where id = %s", NOON + datetime.timedelta(hours=8), NOON + datetime.timedelta(hours=2), first)
    second = passed(page, "lucia", "es")
    page.app.db.run("update support_case set answer_by = %s, hurry = %s where id = %s", NOON + datetime.timedelta(hours=4), NOON + datetime.timedelta(hours=3), second)
    order = lambda: [c["id"] for c in ask("shift_get", "carmen")["cases"]]      # noqa: E731
    assert order() == [second, first]
    now(NOON + datetime.timedelta(hours=2, minutes=1))      # nothing else has happened: the first one has less than a quarter left
    assert order() == [first, second]
    now(NOON + datetime.timedelta(hours=4, minutes=1))
    assert order() == [second, first]
    assert ask("shift_get", "carmen")["heading"] == "1 case is late"


def test_the_heading_says_the_most_urgent(page, ask, now, case):      # noqa: F811
    assert ask("shift_get", "carmen")["heading"] == "Nothing is about to be late"
    requested(ask, case)
    assert ask("shift_get", "carmen")["heading"] == "1 request waits for your decision"
    urgently(page, "lucia")
    got = ask("shift_get", "carmen")
    assert got["heading"] == "1 case is due in the next half hour" and got["now"].startswith("Wednesday 16 December, 12:00")
    assert {c["turn"] for c in got["cases"]} == {"You: Inés Prado asks you to decide", "Not assigned"}


def test_whose_turn_it_is(page, ask, case):      # noqa: F811
    turn = lambda: ask("shift_get", "carmen")["cases"][0]["turn"]      # noqa: E731
    assert turn() == "Inés Prado, attending"
    ask("case_prepare", "ines-p", case=case, **GIVE, **amount(20))
    assert turn() in ("Inés Prado, identity check pending", "Inés Prado, confirmation pending")
    confirm(page)
    ask("case_close", "ines-p", case=case, how="for_customer", sentence="Nos dirá la fecha")
    assert turn() == "Inés Prado, waiting for the customer"


def test_the_languages_that_nobody_speaks(page, ask):      # noqa: F811
    care(page, "bruno", "gl")
    care(page, "bruno", "eu")
    got = ask("shift_get", "carmen")
    assert {c["language"] for c in got["cases"]} == {"Galician", "Basque, translated"} or {c["language"] for c in got["cases"]} == {"Galician, translated", "Basque, translated"}
    assert [(g["language"], g["cases"], g["complaints"]) for g in got["gaps"]] == [("Basque", 1, 0)]      # Uxía speaks Galician


# ---- 8. The cards

def test_the_cards_with_an_exception_pass_and_the_rest_do_not_change(companies):
    documents, cards = loading.from_files(BANK)
    assert not loading.check_all(documents, cards)
    assert [k for k, c in companies[BANK].cards["policy"].items() if "exception" in c] == ["goodwill-within-limit"]


@pytest.mark.parametrize("exception", [{"by": "anybody", "up_to": [["parameter.amount", "<=", 100]]}, {"by": "supervisor"}, {"by": "supervisor", "up_to": []}, "supervisor",
                                       {"by": "supervisor", "up_to": [["parameter.nothing", "<=", 100]]}, {"by": "supervisor", "up_to": [["parameter.amount", "~", 100]]}])
def test_a_wrong_exception_does_not_load(exception):
    documents, cards = loading.from_files(BANK)
    found = next(c for c in cards if c.get("id") == "goodwill-within-limit") if isinstance(cards, list) else cards["policy"]["goodwill-within-limit"]
    found["exception"] = exception
    assert any("goodwill-within-limit" in x or "cannot read parameter.nothing" in x for x in loading.check_all(documents, cards))


# ---- Signatures that are too quick

def signed(page, case, n, seconds, refused=0):      # noqa: F811
    for i in range(n):
        page.app.db.run("""insert into exception_request (case_id, action, target, parameters, policy, reason, asked_by, state, decided_by, decided_at, expires, opened)
                           values (%s, 'goodwill-credit', 'a-lucia', '{}', 'goodwill-within-limit', 'x', 'ines-p', %s, 'carmen', %s, %s, %s)""", case, "refused" if i < refused else "authorised", NOON - datetime.timedelta(hours=i), NOON,
                        as_jsonb({"carmen": (NOON - datetime.timedelta(hours=i, seconds=seconds)).isoformat()}))


def test_signing_too_quickly_is_shown_to_quality_and_to_oneself(page, ask, case, staffed):      # noqa: F811
    staffed("boss", ("care", []), ("supervisor", []), agent="es-care-2")
    signed(page, case, 31, 9)
    (own,) = ask("shift_get", "carmen")["quick"]
    assert own["yours"] and own["says"] == "31 of 31 authorised this week, with a median of 9 seconds. Quality will review 5 at random." and not own["review"]
    assert ask("shift_get", "boss")["quick"] == []
    got = ask("shift_get", "lena")
    assert not got["supervises"] and got["cases"] == [] and got["quick"][0]["who"] == "Carmen Gil" and len(got["quick"][0]["review"]) == 5
    assert got["quick"] == ask("shift_get", "lena")["quick"]      # the same five each time


@pytest.mark.parametrize("n, seconds, refused", [(9, 9, 0), (31, 90, 0), (31, 9, 10)])
def test_few_slow_or_different_ones_are_not_too_quick(page, ask, case, n, seconds, refused):      # noqa: F811
    signed(page, case, n, seconds, refused)
    assert ask("shift_get", "carmen")["quick"] == []


def test_the_page_is_only_for_whoever_supervises(page, ask):      # noqa: F811
    for who in ("ines-p", "marta", "iker"):
        ask("shift_get", who, 403)
    assert "supervise" in people.VERBS and set(shift.READS) <= people.VERBS
    ask("shift_get", "carmen")
