"""The second signature: what nobody may do alone on a customer's data, who may sign it, what they see before they say what proves it, and when it no longer counts. No key."""
import concurrent.futures
import copy
import json

import pytest
from test_cases import change, news, page, prepared, urgently  # noqa: F401
from test_customer import BANK
from test_shift import ask, care, staffed  # noqa: F401

from assistant import attending, signatures
from assistant.db import as_jsonb
from assistant.guard import Session, decide
from assistant.loading import check
from desk import cases, conversations, people, second

CLOSE = {"action": "close-alert", "target": "bruno"}
WHY = "He has gone over his last three transactions with me and they are all his"
SECRET = "recognises the three transactions"
AT_30 = "2026-12-16T11:30:00+00:00"


@pytest.fixture
def case(page, ask):      # noqa: F811
    """Bruno, with his alert open, in the hands of Nerea."""
    id = urgently(page, "bruno")
    ask("case_take", "nerea", case=id)
    return id


def identified(page, ask, case, who="nerea"):      # noqa: F811
    """The customer proves who they are in the chat, as whoever has the case asks them."""
    ask("case_prepare", who, case=case, **CLOSE)
    n = prepared(page)
    assert n["question"]["kind"] == "verify" and n["question"]["card"] is None
    return page.do("prepared", prepared=n["prepared"], kind="verify", yes=True)


def asked(ask, case, who="nerea", status=200, **more):      # noqa: F811
    given = {**CLOSE, "parameters": {"explanation": SECRET}, "phone": True, "reason": WHY, "proof": ["identity"], **more}
    return ask("second_ask", who, status, case=case, **given)


@pytest.fixture
def request_(page, ask, case):      # noqa: F811
    identified(page, ask, case)
    return asked(ask, case)["seconds"][-1]["id"]


def alert(page):      # noqa: F811
    return page.app.systems(BANK).customer_things("bruno")["customer"]["bruno"]["fraud_alert"]


def sign(ask, id, who="hugo", status=200, answer="identity"):      # noqa: F811
    ask("second_answer", who, id=id, answer=answer)
    return ask("second_decide", who, status, id=id, how="sign")


def runs(page):      # noqa: F811
    return page.app.db.all("select * from action_done where space = %s and action = 'close-alert'", page.space)


def option(ask, case, who="nerea"):      # noqa: F811
    return next(x for x in ask("case_get", who, case=case)["can"] if x["action"] == "close-alert")


# ---- From the beginning to the end

def test_from_asking_who_they_are_to_closing_the_alert(page, ask, case):      # noqa: F811
    x = option(ask, case)
    assert (x["prove"], x["sign"], x["phone"], x["chat"], x["second"]) == (True, False, False, False, "always") and "second person" in x["says"]
    r = identified(page, ask, case)
    assert "segunda persona" in r["results"][0]["text"] and not r["question"] and alert(page)
    x = option(ask, case)
    assert (x["prove"], x["sign"], x["phone"]) == (False, True, False) and "identity" in [f["id"] for f in x["proofs"]]
    got = asked(ask, case)
    assert got["seconds"][-1]["state"] == "asked" and "until somebody else signs" in got["seconds"][-1]["says"].lower() and "12:30" in got["seconds"][-1]["says"]
    (one,) = ask("second_list", "hugo")["signatures"]
    assert (one["country"], one["by"], one["customer"], one["seconds"]) == ("Spain", "Nerea Etxeberria", "Bruno", 1800)
    got = ask("second_get", "hugo", id=one["id"])
    assert got["changes"][0] == "Fraud alert: Yes becomes No." and "“Change the daily limit”" in got["changes"][1] and "it is still 1,000\u00a0€" in got["changes"][-1]
    assert alert(page)
    assert sign(ask, one["id"])["says"] == "Signed, and it is done."
    assert not alert(page) and len(runs(page)) == 1
    assert "Hugo Lima signed it" in ask("case_get", "nerea", case=case)["seconds"][-1]["says"]
    assert ask("second_list", "hugo")["signatures"] == [] and "You signed it" in ask("second_get", "hugo", id=one["id"])["ended"]
    assert [x["result"]["state"] for x in news(page)["news"] if x.get("result")] == ["done"]


def test_the_trace_says_who_signed(page, ask, case, request_):      # noqa: F811
    bodies = lambda: [e["body"] for e in page.app.db.all("select body from event where conversation = %s order by id", page.id)]      # noqa: E731
    assert SECRET not in json.dumps(bodies()) and not page.app.db.one("select 1 from gate_value g join event e on e.id = g.event where e.conversation = %s and g.value::text like %s", page.id, f"%{SECRET}%")
    sign(ask, request_)
    last = [b for b in bodies() if b["kind"] == "decision"][-1]
    assert last["result"] == "allowed" and last["steps"][-1]["check"] == "second_signature" and last["steps"][-1]["signed_by"] == "hugo"
    says = conversations.Says(page.app.db, BANK, page.app.systems(BANK).company.release, cases.Open)
    assert says.check("close-alert", last["steps"][-1]) == "A second person has signed it"


# ---- 1. Without a second signature it does not run

def test_it_does_not_run_from_the_page_nor_by_hand(page, ask, case):      # noqa: F811
    ask("case_prepare", "nerea", 400, case=case, **CLOSE, parameters={"explanation": "x"}, phone=True)      # who they are is not proved
    identified(page, ask, case)
    for extra in ({}, {"signed": {"by": "hugo", "id": 1}}, {"signature": 1}, {"second": True}, {"confirmed": True}):
        assert second.NEEDED in ask("case_prepare", "nerea", 409, case=case, **CLOSE, parameters={"explanation": "x"}, phone=True, **extra)
    assert alert(page) and not runs(page)


def test_it_does_not_run_below_the_page(page, ask, case):      # noqa: F811
    """Neither the function that carries out what they confirm by telephone, nor the system with a signature that is not one."""
    systems = page.app.systems(BANK)
    session = Session(page.id, "bruno", "ES", "es", verification="strong", agent="es-security")
    action = {**systems.company.group("ES", "agent", "action")["close-alert"], "id": "close-alert"}
    row, d = attending.prepare(systems, session, {"id": case, "body": systems.case(case)}, action, "bruno", {"explanation": "x"}, "nerea", phone=True)
    assert row["state"] == "refused"
    for signature in (None, {"id": 1, "by": "hugo"}, {"id": 0, "by": "nerea"}):
        with pytest.raises(Exception) as refused:
            systems.run(f"{page.id}:x", session, action, "bruno", {"explanation": "x"}, lambda state: decide(systems.company, state, session, action, "bruno", {"explanation": "x"}, True), signature=signature)
        assert refused.value.decision["result"] == "needs_second_signature"
    assert alert(page) and not runs(page)


def test_the_tool_of_the_human_agents_assistant_does_not_run_it(page, case):      # noqa: F811
    systems = page.app.systems(BANK)
    session = Session(page.id, "bruno", "ES", "es", verification="strong", agent="es-security")
    action = {**systems.company.group("ES", "agent", "action")["close-alert"], "id": "close-alert"}
    d = decide(systems.company, systems.state(session, action, "bruno"), session, action, "bruno", {"explanation": "x"}, True)
    assert (d["result"], d["rule"], d["department"]) == ("needs_second_signature", "second_signature", None) and "second person" in d["say"]
    from assistant.guard import Gate
    g = Gate(systems.company, systems, session, {"close_alert": action}, lambda *a, **k: None)

    class Event:
        tool_use = {"name": "close_alert", "toolUseId": "t", "input": {"target": "bruno", "explanation": "x", "in_customer_words": "x"}}
        cancel_tool = None
        interrupt = staticmethod(lambda name, reason: {"confirmed": True, "seen": None})
    event = Event()
    g.before(event)
    assert json.loads(event.cancel_tool)["decision"] == "needs_second_signature" and not g.permits
    with pytest.raises(PermissionError):
        g.carry_out(action, "t")
    assert alert(page)


def test_a_customer_never_gets_it(companies):
    company = companies[BANK]
    cards = copy.deepcopy(company.cards)
    cards["action"]["change-limit"]["second_signature"] = True
    state = _state()
    case = {"action": "change-limit", "target": "c-lucia", "customer": "lucia", "parameter": {"new_limit": 600}, "verification": "strong", "confirmed": True, "language": "es"}
    assert check.gate(company.model, cards, state, case)[0] == "allowed"
    assert check.gate(company.model, cards, state, {**case, "agent": "es-cards"})[0] == "needs_second_signature"


def _state():
    from assistant.loading import FOLDER
    return check.read(FOLDER / BANK / "state.yaml")


# ---- 2. Who may sign

def test_whoever_asked_does_not_sign(page, ask, case, request_):      # noqa: F811
    page.app.db.run("insert into permission (company, person, key, departments, markets, given_by) values (%s, 'nerea', 'second_signer', '{security}', '{ES}', 'iker')", BANK)
    assert ask("second_list", "nerea")["signatures"] == []
    for name, more in (("second_get", {}), ("second_answer", {"answer": "identity"}), ("second_decide", {"how": "sign"})):
        assert "You asked for it" in ask(name, "nerea", 403, id=request_, **more)
    with pytest.raises(Exception, match="check constraint"):
        page.app.db.run("update second_signature set state = 'signed', signed_by = asked_by, key = 'x' where id = %s", request_)
    assert alert(page)


def test_only_a_second_signer_of_that_team_and_country(page, ask, case, request_, staffed):      # noqa: F811
    page.app.db.run("insert into permission (company, person, key, departments, markets, given_by) values (%s, 'joana', 'second_signer', '{security}', '{PT}', 'iker')", BANK)
    for who in ("marta", "carmen", "joana", "gorka", "andres", staffed("other", ("second_signer", ["lending"]))):
        ask("second_get", who, 403, id=request_)
        ask("second_answer", who, 403, id=request_, answer="identity")
        ask("second_decide", who, 403, id=request_, how="sign")
    assert ask("second_list", "joana")["signatures"] == [] and alert(page)


def test_whoever_attended_it_before_does_not_sign(page, ask):      # noqa: F811
    id = urgently(page, "bruno")
    ask("case_take", "hugo", case=id)
    page.app.db.run("update support_case set assigned = 'nerea' where id = %s", id)
    page.app.db.run("insert into case_moved (case_id, from_person, to_person, by) values (%s, 'hugo', 'nerea', 'carmen')", id)
    identified(page, ask, id)
    one = asked(ask, id)["seconds"][-1]["id"]
    assert "taken part" in ask("second_decide", "hugo", 403, id=one, how="sign") and ask("second_list", "hugo")["signatures"] == []
    assert [s["id"] for s in ask("second_list", "pablo")["signatures"]] == [one]


def test_with_nobody_to_sign_whoever_asks_knows_at_once(page, ask, case):      # noqa: F811
    identified(page, ask, case)
    page.app.db.run("update person set active = false where company = %s and id in ('hugo', 'pablo')", BANK)
    try:
        assert "nobody now" in asked(ask, case, status=400)
    finally:
        page.app.db.run("update person set active = true where company = %s and id in ('hugo', 'pablo')", BANK)
    assert not page.app.db.one("select 1 from second_signature where case_id = %s", case)


def test_somebody_who_loses_the_permission_does_not_sign(page, ask, case, request_):      # noqa: F811
    ask("second_answer", "hugo", id=request_, answer="identity")
    page.app.db.run("update permission set until_date = current_date - 1, from_date = current_date - 2 where company = %s and person = 'hugo' and key = 'second_signer'", BANK)
    try:
        ask("second_decide", "hugo", 403, id=request_, how="sign")
    finally:
        page.app.db.run("update permission set until_date = null, from_date = current_date where company = %s and person = 'hugo' and key = 'second_signer'", BANK)


# ---- 3. Something changes between asking and signing

@pytest.mark.parametrize("what", ["changed", "new", "gone"])
def test_a_change_of_data_makes_it_expire(page, ask, case, request_, what):      # noqa: F811
    ask("second_answer", "hugo", id=request_, answer="identity")
    if what == "changed":
        change(page, "card", "c-bruno", spent_today=900)
    elif what == "new":
        page.app.db.run("insert into thing (space, kind, id, owner, body) values (%s, 'card-payment', 'y-new', 'bruno', %s)", page.space, as_jsonb({"shop": "X", "amount": 900, "state": "charged"}))
    else:
        page.app.db.run("delete from thing where space = %s and id = 'c-bruno'", page.space)
    says = ask("second_decide", "hugo", 409, id=request_, how="sign")
    assert "expired" in says and {"new": "there is a new card payment", "changed": "data of the card", "gone": "no longer a card"}[what] in says.lower() and "asked for again" in says
    assert alert(page) and not runs(page)
    one = ask("case_get", "nerea", case=case)
    assert one["seconds"][-1]["state"] == "expired" and "did not get" in one["prepared"][-1]["state_says"]


def test_a_change_that_arrives_when_they_press_is_seen_with_the_data_locked(page, ask, case, request_, monkeypatch):      # noqa: F811
    ask("second_answer", "hugo", id=request_, answer="identity")
    real = attending.signed

    def late(*given):      # after all that the page checks, and before the data are locked
        change(page, "card", "c-bruno", spent_today=900)
        return real(*given)
    monkeypatch.setattr(attending, "signed", late)
    assert "expired" in ask("second_decide", "hugo", 409, id=request_, how="sign")
    assert alert(page) and not runs(page) and page.app.db.one("select state from second_signature where id = %s", request_)["state"] == "expired"


def test_a_change_after_locking_and_before_the_system_is_seen_too(page, ask, case, request_, monkeypatch):      # noqa: F811
    from assistant.systems import Simulated
    ask("second_answer", "hugo", id=request_, answer="identity")
    real, once = Simulated.ask, []

    def late(self, *given):
        if not once:
            once.append(1)
            change(page, "card", "c-bruno", spent_today=900)
        return real(self, *given)
    monkeypatch.setattr(Simulated, "ask", late)
    ask("second_decide", "hugo", 409, id=request_, how="sign")
    assert alert(page) and not runs(page)


def test_what_is_stopped_meanwhile_does_not_run(page, ask, case, request_, monkeypatch):      # noqa: F811
    from assistant import stops
    ask("second_answer", "hugo", id=request_, answer="identity")
    monkeypatch.setattr(stops, "of", lambda all_, kind, id, market: {"kind": kind, "card": id} if id == "close-alert" else None)
    monkeypatch.setattr(type(page.app.systems(BANK)), "heeds", True, raising=False)
    systems = page.app.systems
    monkeypatch.setattr(cases, "systems_of", lambda db, company: _heeding(systems(company)))
    assert "stopped" in ask("second_decide", "hugo", 409, id=request_, how="sign").lower()
    assert alert(page)


def _heeding(systems):
    systems.heeds = True
    return systems


# ---- 4. The opinion of whoever asks

def test_the_opinion_is_not_sent_until_they_answer(page, ask, case, request_):      # noqa: F811
    got = ask("second_get", "hugo", id=request_)
    seen = json.dumps([got, ask("second_list", "hugo"), ask("case_get", "hugo", case=case), ask("case_list", "hugo")], ensure_ascii=False)
    assert got["opinion"] is None and WHY not in seen and SECRET not in seen
    number = page.app.db.one("select number from conversation where id = %s", page.id)["number"]
    assert WHY not in json.dumps(ask("home", "hugo")) and number
    got = ask("second_answer", "hugo", id=request_, answer="nothing")
    assert got["opinion"]["reason"] == WHY and got["opinion"]["wrote"][0]["text"] == SECRET and got["opinion"]["proof"] == ["They have proved who they are"]
    assert ask("second_get", "pablo", id=request_)["opinion"] is None
    assert ask("second_answer", "hugo", id=request_, answer="identity")["answer"] == "identity"      # it may be changed until it is sent
    assert "what proof" in ask("second_decide", "pablo", 400, id=request_, how="sign")


def test_the_words_of_the_customer_are_never_in_favour(page, ask, case, request_):      # noqa: F811
    got = ask("second_get", "hugo", id=request_)
    words = "Me han llamado y les he dado el código"
    assert words in [x["quote"] for x in got["against"]] and words not in json.dumps(got["facts"], ensure_ascii=False)
    assert any("by telephone" in x["text"] for x in got["against"]) and any("Scam in progress" in x["text"] for x in got["against"])
    assert not any("raud alert" in f["text"] for f in got["facts"]) and all(f["origin"] for f in got["facts"])


# ---- 5. None is sufficient

def test_none_is_sufficient_does_not_let_them_sign(page, ask, case, request_):      # noqa: F811
    assert "cannot sign" in sign(ask, request_, status=400, answer="nothing")
    ask("second_answer", "hugo", 400, id=request_, answer="whatever")
    assert alert(page)
    assert "why" in ask("second_decide", "hugo", 400, id=request_, how="refuse").lower()
    ask("second_decide", "hugo", id=request_, how="refuse", note="One of the transactions is not in the list")
    one = ask("case_get", "nerea", case=case)["seconds"][-1]
    assert one["state"] == "refused" and one["why"] == "One of the transactions is not in the list" and alert(page)
    assert "already refused" in ask("second_answer", "pablo", 409, id=request_, answer="identity")


# ---- 6. Two at the same time

def test_two_people_at_once_run_it_once(page, ask, case, request_):      # noqa: F811
    for who in ("hugo", "pablo"):
        ask("second_answer", who, id=request_, answer="identity")
    from desk import api
    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        got = list(pool.map(lambda who: api.answer(page.app.db, "second_decide", who, json.dumps({"company": BANK, "id": request_, "how": "sign"}))[0], ("hugo", "pablo")))
    assert sorted(got) == [200, 409] and len(runs(page)) == 1 and not alert(page)
    ask("second_decide", "hugo", 409, id=request_, how="sign")


# ---- 7. Its time

def test_expired_by_a_second_it_is_refused(page, ask, case, request_, now):      # noqa: F811
    ask("second_answer", "hugo", id=request_, answer="identity")
    now("2026-12-16T11:30:01+00:00")
    assert "time passed" in ask("second_decide", "hugo", 409, id=request_, how="sign")
    assert alert(page) and not runs(page) and ask("second_list", "hugo")["signatures"] == []
    assert "asked for again" in ask("case_get", "nerea", case=case)["seconds"][-1]["says"]
    asked(ask, case)      # and it can be


def test_a_second_before_it_counts(page, ask, case, request_, now):      # noqa: F811
    now("2026-12-16T11:29:59+00:00")
    sign(ask, request_)
    assert not alert(page)


def test_it_expires_at_the_moment_of_running_too(page, ask, case, request_, now, monkeypatch):      # noqa: F811
    ask("second_answer", "hugo", id=request_, answer="identity")
    real = attending.signed

    def late(*given):
        now(AT_30)
        return real(*given)
    monkeypatch.setattr(attending, "signed", late)
    assert "time passed" in ask("second_decide", "hugo", 409, id=request_, how="sign")
    assert alert(page)


def test_asking_for_more_proof_stops_the_clock(page, ask, case, request_, now):      # noqa: F811
    ask("second_answer", "hugo", id=request_, answer="nothing")
    now("2026-12-16T11:20:00+00:00")
    ask("second_decide", "hugo", id=request_, how="more", note="Which transactions did you go over?")
    one = ask("case_get", "nerea", case=case)["seconds"][-1]
    assert one["state"] == "more" and one["asks"] == "Which transactions did you go over?"
    assert ask("second_decide", "pablo", 409, id=request_, how="sign") and ask("second_list", "pablo")["signatures"] == []
    now("2026-12-16T15:00:00+00:00")
    ask("second_reply", "hugo", 403, case=case, id=request_, text="x")
    ask("second_reply", "nerea", case=case, id=request_, text="The three of yesterday")
    got = ask("second_get", "hugo", id=request_)
    assert got["seconds"] == 600 and got["answer"] is None and got["replied"] and "The three of yesterday" not in json.dumps(got)
    assert ask("second_answer", "hugo", id=request_, answer="identity")["opinion"]["answers"] == ["The three of yesterday"]
    ask("second_decide", "hugo", id=request_, how="sign")
    assert not alert(page)


def test_a_change_while_more_proof_is_asked_for_makes_it_expire(page, ask, case, request_):      # noqa: F811
    ask("second_answer", "hugo", id=request_, answer="nothing")
    ask("second_decide", "hugo", id=request_, how="more", note="Which ones?")
    change(page, "card", "c-bruno", spent_today=900)
    assert "expired" in ask("case_get", "nerea", case=case)["seconds"][-1]["says"]
    ask("second_reply", "nerea", 409, case=case, id=request_, text="x")


# ---- 8. By amount, with the card confirmed in the chat

@pytest.fixture
def by_amount(page, db):      # noqa: F811
    """Goodwill credits that need a second signature above 1,000, for agents who may give that much."""
    card = db.one("select body from source_card where release = %s and kind = 'action' and id = 'goodwill-credit'", page.app.systems(BANK).company.release)["body"]
    company = page.app.systems(BANK).company
    own = company.cards["action"]["goodwill-credit"]
    own["second_signature"], own["signature_minutes"] = ["parameter.amount", ">", 1000], 10
    db.run("update human_agent set body = body || '{\"goodwill_limit\": 5000}' where space = %s", page.space)
    db.run("insert into permission (company, person, key, departments, markets, given_by) values (%s, 'carmen', 'second_signer', '{customer-care}', '{ES}', 'iker')", BANK)
    yield card
    own.pop("second_signature"), own.pop("signature_minutes")


GIVE = {"action": "goodwill-credit", "target": "a-lucia"}


def credit(ask, case, n, status=200, phone=False):      # noqa: F811
    return ask("case_prepare", "ines-p", status, case=case, **GIVE, parameters={"amount": n, "why": "Two days"}, phone=phone)


def test_the_gate_asks_for_it_above_the_amount(companies):
    company, state = companies[BANK], _state()
    cards = copy.deepcopy(company.cards)
    cards["action"]["goodwill-credit"]["second_signature"] = ["parameter.amount", ">", 1000]
    state["agent"]["es-care"]["goodwill_limit"] = 5000
    case = {"action": "goodwill-credit", "target": "a-lucia", "customer": "lucia", "parameter": {"amount": 1000, "why": "x"}, "verification": "strong", "confirmed": True, "language": "es", "agent": "es-care"}
    result, _, _, steps = check.gate_steps(company.model, cards, state, case)
    assert result == "allowed" and steps[-1]["holds"] and steps[-1]["values"] == {"parameter.amount": 1000}
    case["parameter"]["amount"] = 1001
    assert check.gate(company.model, cards, state, case)[0] == "needs_second_signature"
    assert check.gate(company.model, cards, state, {**case, "confirmed": False})[0] == "needs_confirmation"
    assert check.gate(company.model, cards, state, {**case, "signed": {"by": "hugo", "id": 1}})[0] == "allowed"
    cards["action"]["goodwill-credit"]["by_market"] = {"ES": {"second_signature": False}}
    assert check.gate(company.model, cards, state, case)[0] == "allowed"


def test_a_thousand_and_one_confirmed_in_the_chat_waits_for_the_signature(page, ask, by_amount):      # noqa: F811
    id = care(page)
    ask("case_take", "ines-p", case=id)
    balance = lambda: page.app.systems(BANK).customer_things("lucia")["account"]["a-lucia"]["balance"]      # noqa: E731

    def confirm():
        n = prepared(page)
        return page.do("prepared", prepared=n["prepared"], kind="confirm", yes=True)["results"][0]
    credit(ask, id, 1000)
    assert confirm()["state"] == "done" and balance() == 2240
    credit(ask, id, 1001)
    n = prepared(page)
    r = confirm()
    assert r["state"] == "none" and "segunda persona" in r["text"] and balance() == 2240
    assert "segunda persona" in page.do("prepared", prepared=n["prepared"], kind="confirm", yes=True)["results"][0]["text"]
    got = ask("case_get", "ines-p", case=id)
    proofs = [f["id"] for f in got["lacks"][n["prepared"]]]
    assert "confirmed" in proofs
    got = ask("second_ask", "ines-p", case=id, prepared=n["prepared"], reason="Large", proof=["confirmed"])["seconds"][-1]
    assert "12:10" in got["says"]
    page_ = ask("second_get", "carmen", id=got["id"])
    assert page_["seconds"] == 600 and page_["values"] == ["Amount: 1,001\u00a0€"] and not any("telephone" in x["text"] for x in page_["against"])
    sign(ask, got["id"], "carmen", answer="confirmed")
    assert balance() == 3241


def test_by_telephone_the_page_learns_that_it_needs_it(page, ask, by_amount):      # noqa: F811
    from desk import api
    id = care(page)
    ask("case_take", "ines-p", case=id)
    status, r = api.answer(page.app.db, "case_prepare", "ines-p", json.dumps({"company": BANK, "case": id, **GIVE, "parameters": {"amount": 1001, "why": "x"}, "phone": True}))
    assert status == 409 and r["now"]["second"] and r["now"]["proofs"]
    assert "does not need" in ask("second_ask", "ines-p", 400, case=id, **GIVE, parameters={"amount": 1000, "why": "x"}, phone=True, reason="x", proof=[r["now"]["proofs"][0]["id"]])


def test_what_they_confirmed_and_expired_can_be_asked_for_again_unless_it_has_changed(page, ask, by_amount, now):      # noqa: F811
    id = care(page)
    ask("case_take", "ines-p", case=id)
    credit(ask, id, 1001)
    n = prepared(page)["prepared"]
    page.do("prepared", prepared=n, kind="confirm", yes=True)
    more = {"case": id, "prepared": n, "reason": "Large", "proof": ["confirmed"]}
    ask("second_ask", "ines-p", **more)
    now("2026-12-16T11:10:00+00:00")
    assert n in ask("case_get", "ines-p", case=id)["lacks"]
    ask("second_ask", "ines-p", **more)
    now("2026-12-16T11:20:00+00:00")
    change(page, "account", "a-lucia", balance=5)
    assert "confirm it" in ask("second_ask", "ines-p", 409, **more)


# ---- 9. What does not have the mark is as before

def test_the_prepared_requests_give_the_same_without_the_mark(companies):
    from assistant.loading import FOLDER
    company, state = companies[BANK], _state()
    bare = copy.deepcopy(company.cards)
    assert [k for k, a in bare["action"].items() if a.pop("second_signature", None)] == ["close-alert"]
    for c in check.read(FOLDER / BANK / "cases.yaml"):
        a, b = check.gate(company.model, company.cards, state, c), check.gate(company.model, bare, state, c)
        assert a == b or c["action"] == "close-alert" and (a[0], b[0]) == ("needs_second_signature", "allowed")


# ---- The rest

def test_closing_or_giving_away_the_case_withdraws_it(page, ask, case, request_):      # noqa: F811
    ask("case_close", "nerea", case=case, how="solved", sentence="Nothing was done")
    ask("second_answer", "hugo", 409, id=request_, answer="identity")
    assert page.app.db.one("select state from second_signature where id = %s", request_)["state"] == "withdrawn" and alert(page)


def test_asking_again_withdraws_the_one_before(page, ask, case, request_):      # noqa: F811
    new = asked(ask, case)["seconds"][-1]["id"]
    assert new != request_ and "no longer asked for" in ask("second_answer", "hugo", 409, id=request_, answer="identity")
    sign(ask, new)
    assert len(runs(page)) == 1


def test_what_is_missing_when_it_is_asked_for(page, ask, case):      # noqa: F811
    assert "confirm it first" in asked(ask, case, status=400, phone=False)
    assert "prove who they are" in asked(ask, case, status=400)
    identified(page, ask, case)
    assert "why" in asked(ask, case, status=400, reason=" ")
    assert "what proves it" in asked(ask, case, status=400, proof=[])
    asked(ask, case, status=400, proof=["invented"])
    ask("second_ask", "hugo", 403, case=case, **CLOSE)


def test_who_they_are_not_proved_leaves_it_as_it_was(page, ask, case):      # noqa: F811
    ask("case_prepare", "nerea", case=case, **CLOSE)
    n = prepared(page)
    page.do("prepared", prepared=n["prepared"], kind="verify", yes=False, failed=True)
    assert option(ask, case)["prove"] and "prove who they are" in asked(ask, case, status=400)


@pytest.mark.parametrize("mark, minutes, level, good", [(True, None, "reserved", True), (["parameter.amount", ">", 1000], 10, "sensitive", True), ("yes", None, "reserved", False), (["parameter.other", ">", 1], None, "reserved", False),
                                                        (["parameter.amount", "~", 1], None, "reserved", False), (True, 0, "reserved", False), (None, 10, "reserved", False), (True, None, "signed", False)])
def test_the_mark_of_a_card_is_checked(companies, mark, minutes, level, good):
    company = companies[BANK]
    cards = copy.deepcopy(company.cards)
    card = cards["action"]["goodwill-credit"]
    card["level"] = level
    card |= {k: v for k, v in (("second_signature", mark), ("signature_minutes", minutes)) if v is not None}
    assert (not [e for e in check.check_cards(company.model, check.in_market(cards, "ES")) if "goodwill" in e]) == good


def test_the_customers_assistant_does_not_read_the_mark(companies):
    assert "second_signature" not in json.dumps(check.for_assistant(companies[BANK].model, companies[BANK].cards, "customer")["action"], default=str)


def test_removing_the_mark_widens(companies):
    from desk import rules
    company = companies[BANK]
    documents, bare = {"model": company.model}, copy.deepcopy(company.cards)
    del bare["action"]["close-alert"]["second_signature"]
    assert rules.way_in(documents, company.cards, bare, "action", "close-alert", "ES") == rules.WIDENS
    assert rules.way_in(documents, bare, company.cards, "action", "close-alert", "ES") == rules.RESTRICTS


def test_signing_without_looking_is_seen(page, ask, case, request_):      # noqa: F811
    db = page.app.db
    for _ in range(10):
        db.run("""insert into second_signature (case_id, prepared, action, target, parameters, reason, proof, fingerprint, asked_by, minutes, state, signed_by, decided_at, opened, key)
                  select case_id, prepared, action, target, parameters, reason, proof, fingerprint, asked_by, minutes, 'signed', 'hugo', '2026-12-16T11:00:00Z', '{"hugo": "2026-12-16T10:59:55+00:00"}', 'x' from second_signature where id = %s""", request_)
    assert "authorised or signed" in ask("second_list", "hugo")["quick"][0]["says"]
    from desk import excepting
    assert excepting.quick(db, people.person(db, BANK, "lena"), page.app.systems(BANK))[0]["review"]


def test_the_marks_do_not_depend_on_the_order():
    a = {"card": {"x": {"a": 1, "b": 2}}}
    assert signatures.marks(a) == signatures.marks({"card": {"x": {"b": 2, "a": 1}}}) and signatures.moved(signatures.marks(a), {"card": {"y": {}}}) == [("card", "x", "gone"), ("card", "y", "new")]


def test_whoever_signed_does_not_review_a_complaint_about_it(page, ask, case, request_):      # noqa: F811
    sign(ask, request_)
    did = cases.apart(page.app.db, page.id)
    assert did["hugo"]["signed"] and cases.apart_says(BANK, "ES", did["hugo"]).startswith("You signed or refused something in this case")
    assert "pablo" not in did and not did["nerea"]["signed"]
