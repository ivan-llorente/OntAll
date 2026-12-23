"""What the chat does by itself in each country: the gate, the share of the customers, shadow, the plans and going back. No key."""
import json
import uuid

import pytest
from test_customer import LIMIT
from test_drafts import BANK, SHOP
from test_requests import passes
from test_signing import desk  # noqa: F401 a fixture
from test_stopping import Talk

from assistant import autonomy, complaints, loading, tracing
from assistant.db import as_jsonb
from assistant.guard import Session
from assistant.loading import check
from assistant.systems import Systems
from desk import api, replaying

HERE, PT = {"action": "change-limit", "market": "ES"}, {"action": "change-limit", "market": "PT"}
PERSON, SHADOW, FIVE, QUARTER, ALL = ({"state": s, "share": n} for s, n in (("person", 100), ("shadow", 100), ("chat", 5), ("chat", 25), ("chat", 100)))
MOST = {"not_applied": 2, "complaints": 1, "corrected": 1}
UNBLOCK = ("unblock_card", {"target": "c-lucia", "language": "es", "case_in_english": "Unblock it", "in_customer_words": "desbloquear"})


@pytest.fixture
def ask(db, desk):
    """The calls of this feature, as anybody of the staff. Afterwards, everything is as it was."""
    last, was = db.one("select coalesce(max(id), 0) as n from autonomy_plan")["n"], db.all("select * from autonomy")

    def call(name, /, who="rui-a", status=200, company=BANK, **given):
        got, reply = api.answer(db, f"autonomy_{name}", who, json.dumps({"company": company, **given}))
        assert got == status, reply
        return reply
    yield call
    with db.tx() as c:
        c.execute("delete from autonomy")
        for r in was:
            c.execute(f"insert into autonomy ({', '.join(r)}) values ({', '.join(['%s'] * len(r))})", tuple(r.values()))
        c.execute("delete from autonomy_plan where id > %s", (last,))


@pytest.fixture
def talk(db, companies):
    made = []

    def make(customer="lucia", **who):
        made.append(Talk(db, companies[BANK], customer, **who))
        return made[-1]
    yield make
    for t in made:
        t.end()


@pytest.fixture
def real(db, companies):
    """Conversations and actions among the company's own data, as those of customers, which are the ones that count. They are deleted at the end."""
    made = []

    def make(state="done", action="change-limit", market="PT", complaint=None, corrected=False, key="chat-1", test=False):
        id = uuid.uuid4().hex
        made.append(id)
        session = {"id": id, "customer": "x", "market": market, "language": "pt", "agent": None}
        db.run("insert into conversation (id, space, release, session, test) values (%s, %s, %s, %s, %s)", id, BANK, companies[BANK].release, as_jsonb(session), test)
        put = "insert into action_done (key, space, conversation, action, target, parameters, state) values (%s, %s, %s, %s, %s, '{}', %s)"
        if state:
            db.run(put, f"{id}:{key}", BANK, id, action, id, state)
        if corrected:
            db.run(put, f"{id}:case-1", BANK, id, action, id, "done")
        if complaint:
            n = db.one("insert into complaint (space, customer, market, language, text, conversation, about) values (%s, 'x', %s, 'pt', 'x', %s, '{}') returning number", BANK, market, id)["number"]
            db.run("insert into support_case (id, space, conversation, same, body, state, closed) values (%s, %s, %s, 'complaint', %s, %s, case when %s then now() end)",
                   id[:12], BANK, id, as_jsonb({"reason": "complaint", "complaint": {"number": n}}), "solved" if complaint == "solved" else "open", complaint == "solved")
        return id
    yield make
    for table, column in (("system_change", None), ("action_done", "conversation"), ("support_case", "conversation"), ("conversation", "id")):
        if column:
            db.run(f"delete from {table} where {column} = any(%s)", made)


def put(db, state, share=100, action="change-limit", market="ES"):
    db.run("update autonomy set state = %s, share = %s, plan = null, phase = null, since = now() where company = %s and action = %s and market = %s", state, share, BANK, action, market)


def plan(ask, *phases, place=PT, who="rui-a", status=200, cases=20, days=0, most=MOST, reason="It goes well"):
    return ask("propose", who, status, **place, phases=[{**x, "cases": max(cases, 30) if x == SHADOW else cases, "days": days} for x in phases], stop_when=most, reason=reason)


def signed(ask, *phases, place=PT, signer="paula", **more):
    made = plan(ask, *phases, place=place, **more)["pending"]["id"]
    return ask("sign", signer, plan=made, decision="approve")


def to_the_card(chat):
    chat.db.run("""update conversation set session = session || '{"verification": "strong"}' where id = %s""", chat.key)
    r = chat.say("Sube mi límite a 600", [LIMIT])
    assert r["question"]["kind"] == "confirm"
    return chat.limit()


def cases_of(chat):
    return [r["body"] for r in chat.db.all("select body from support_case where space = %s order by at", chat.space)]


def rules_of(r):
    return [(e["result"], e["rule"]) for e in r["trace"] if e["kind"] == "decision"]


# ---- 1: at the beginning, everything is as its level says

@pytest.mark.parametrize("company", [BANK, SHOP])
def test_with_the_initial_data_every_case_gives_the_same(db, company, companies):
    c, cases = companies[company], loading.read(company, "cases")
    rows = {(r["action"], r["market"]): r for r in db.all("select * from autonomy where company = %s", company)}
    state, n = loading.read(company, "state"), 0
    for case in cases:
        if "agent" in case or "action" not in case:
            continue
        customer = state["customer"][case["customer"]]
        if not (r := rows.get((case["action"], customer["market"]))):
            assert customer["market"] not in c.cards["action"][case["action"]].get("markets", [customer["market"]]) or c.cards["action"][case["action"]].get("only") == "agent"
            continue
        full = {"verification": "basic", "confirmed": False, "parameter": {}, "language": "en", **case}
        try:
            before = check.gate(c.model, c.cards, state, full)
        except KeyError:
            continue
        assert check.gate(c.model, c.cards, state, {**full, "autonomy": autonomy.of(r, case["customer"], case["action"], customer["market"])}) == before
        n += 1
    assert n >= 3


# ---- 2: who is in the share

def test_who_is_in_the_share_is_stable_and_grows_without_changing_anybody():
    everybody = [f"customer-{n}" for n in range(10_000)]
    first = {c for c in everybody if autonomy.inside(c, "change-limit", "PT", 5)}
    assert 400 <= len(first) <= 600
    assert first == {c for c in everybody if autonomy.inside(c, "change-limit", "PT", 5)}
    quarter = {c for c in everybody if autonomy.inside(c, "change-limit", "PT", 25)}
    assert first < quarter and 2300 <= len(quarter) <= 2700 and all(autonomy.inside(c, "change-limit", "PT", 100) for c in everybody)
    assert first != {c for c in everybody if autonomy.inside(c, "block-card", "PT", 5)}, "another action takes another part"


def test_the_share_decides_who_has_it_by_the_chat(talk, ask, db):
    where = autonomy.place("lucia", "change-limit", "ES")
    assert 1 < where < 99
    put(db, "chat", int(where) + 1)
    assert to_the_card(talk())
    put(db, "chat", int(where))
    r = talk().say("Sube mi límite a 600", [LIMIT], "Lo hace una persona.")
    assert rules_of(r) == [("to_a_person", "autonomy")]


# ---- 3: never more than the level allows

def test_what_is_reserved_never_goes_to_the_chat_even_if_the_table_says_so(talk, ask, db):
    put(db, "chat", 100, "close-account")
    r = talk().say("Cierra mi cuenta", [("close_account", {"target": "a-lucia", "language": "es", "case_in_english": "Close it", "in_customer_words": "cerrar"})], "Vale.")
    assert rules_of(r)[0] in (("to_a_person", "reserved"), ("denied", "account-at-zero"))
    c = {"on": True, "chat": True}
    model, cards = loading.from_files(BANK)[0]["model"], loading.from_files(BANK)[1]
    state = {"customer": {"x": {"owner": "x", "market": "ES"}}, "deposit": {"d": {"owner": "x", "state": "open"}}}
    case = {"action": "cancel-deposit", "target": "d", "customer": "x", "parameter": {}, "confirmed": True, "verification": "strong", "language": "es"}
    assert check.gate(model, cards, state, {**case, "autonomy": c})[:2] == check.gate(model, cards, state, case)[:2] == ("to_a_person", "reserved")
    there = ask("get", action="close-account", market="ES")
    assert there["state"] == "person" and [s["state"] for s in there["steps"]] == ["person"], "the page does not say more than what counts"
    plan(ask, PERSON, ALL, place={"action": "close-account", "market": "ES"}, status=400)


# ---- 4: what a policy refuses

@pytest.mark.parametrize("state", ["person", "shadow"])
def test_what_a_policy_refuses_is_refused_also_with_a_person(talk, ask, db, state):
    put(db, state)
    chat = talk()
    r = chat.say("Sube mi límite a 9000", [("change_limit", {**LIMIT[1], "new_limit": 9000})], "No se puede.")
    assert rules_of(r) == [("denied", "product-maximum")]
    assert not any(b["reason"] == "reserved_action" for b in cases_of(chat)) and not db.all("select 1 from shadow_proposal where space = %s", chat.space)


# ---- 5: shadow

def test_in_shadow_nobody_notices_anything(talk, ask, db):
    seen = {}
    for state in ("person", "shadow"):
        put(db, state)
        chat = talk()
        r = chat.say("Sube mi límite a 600", [LIMIT], "Te paso con una persona.")
        (case,) = cases_of(chat)
        events = db.all("select body from event where conversation = %s order by id", chat.key)
        same = lambda x: json.dumps(x, ensure_ascii=False, sort_keys=True).replace(chat.key, "KEY")  # noqa: E731
        shown = {k: v for k, v in r.items() if k not in ("trace", "requests", "message")}
        seen[state] = (same(shown), same([{k: v for k, v in e["body"].items() if k not in ("at", "case")} for e in events]), same(case), same(chat.model.seen))
        assert ("shadow" in "".join(seen[state])) is False
        noted = db.all("select action, target, parameters, outcome from shadow_proposal where space = %s", chat.space)
        assert noted == ([{"action": "change-limit", "target": "c-lucia", "parameters": {"new_limit": 600}, "outcome": None}] if state == "shadow" else [])
    assert seen["person"] == seen["shadow"]


def test_shadow_is_compared_with_what_the_person_did(talk, ask, db):
    def compared(did=None, closed=True, last=False):
        chat = talk()
        put(db, "shadow")
        chat.say("Sube mi límite a 600", [LIMIT], "Te paso con una persona.")
        id = db.one("select id from support_case where space = %s", chat.space)["id"]
        db.run("update support_case set waiting = false where id = %s", id)
        if did is not None:
            db.run("insert into case_action (case_id, action, target, parameters, by, agent, state) values (%s, 'change-limit', 'c-lucia', %s, 'x', 'x', 'done')", id, as_jsonb(did))
        if closed:
            db.run("update support_case set state = 'solved', closed = now() where id = %s", id)
        with db.tx() as c:
            (tracing.forget(c, chat.key) if last else autonomy.settle(c, chat.key))
        return db.one("select outcome, parameters from shadow_proposal where conversation = %s", chat.key)
    assert compared({"new_limit": 600.0}, closed=False)["outcome"] == "same"
    assert compared({"new_limit": 500})["outcome"] == "different" and compared()["outcome"] == "different"
    assert compared(closed=False)["outcome"] is None
    assert compared(closed=False, last=True) == {"outcome": "not_comparable", "parameters": {}}, "what it said goes with the rest of the data"
    assert compared({"new_limit": 600}, last=True) == {"outcome": "same", "parameters": {}}


def test_words_that_differ_are_not_said_to_be_the_same():
    assert autonomy._alike({"phone": "600 1"}, {"phone": " 600  1"}) == "same" and autonomy._alike({"a": 5, "to": "Ana"}, {"a": 5, "to": "Eva"}) == "not_comparable" and autonomy._alike({"a": 5, "to": "Ana"}, {"a": 6, "to": "Ana"}) is None


# ---- Off

def test_off_says_that_it_is_not_available_and_passes_to_the_team(talk, ask, db):
    ask("back", **HERE, state="off", reason="There is no trained team")
    chat = talk()
    r = chat.say("Sube mi límite a 600", [LIMIT], "No está disponible.")
    assert rules_of(r) == [("denied", "not_available")] and "not available in the customer's country" in chat.told()
    assert [(b["reason"], b["department"]) for b in cases_of(chat)] == [("not_available", "cards")]
    cell = next(a for a in ask("list")["actions"] if a["id"] == "change-limit")["cells"]["ES"]
    assert (cell["says"], cell["reason"]) == ("Off", "There is no trained team")


def test_somebody_elses_card_says_nothing_of_the_country(talk, ask, db):
    put(db, "off")
    r = talk().say("Sube el límite", [("change_limit", {**LIMIT[1], "target": "c-ines"})], "No.")
    assert rules_of(r) == [("denied", "ownership")]


def test_a_new_action_is_born_off_in_every_country(db, ask, companies):
    """It is what the publication does with the actions that it did not have."""
    release = companies[BANK].release
    db.run("delete from autonomy where company = %s and action = 'block-card'", BANK)
    db.run("select save_autonomy(%s, %s, false)", BANK, release)
    rows = db.all("select state, reason from autonomy where company = %s and action = 'block-card'", BANK)
    assert len(rows) == 6 and {r["state"] for r in rows} == {"off"} and "new action" in rows[0]["reason"]
    assert not db.all("select 1 from autonomy a join source_card s on s.release = %s and s.kind = 'action' and s.id = a.action where s.body->>'only' = 'agent'", release)
    with db.tx() as c:
        assert autonomy.row(c, BANK, "nothing", "ES")["state"] == "off", "without a row, it is off"


# ---- The human agent, and the tests

def test_the_human_agent_is_not_affected(talk, ask, db):
    put(db, "off")
    r = talk(agent="es-cards", verification="strong").say("Raise it", [LIMIT], language="en")
    assert r["question"]["kind"] == "confirm"


def test_a_test_does_not_look_at_it(db, companies, ask):
    put(db, "off")
    space = f"test-{uuid.uuid4().hex}"
    systems = Systems(db, companies[BANK], space)
    loading.seed(db, BANK, space)
    try:
        assert "autonomy" not in systems.state(Session("x", "lucia", "ES", "es"), companies[BANK].cards["action"]["change-limit"] | {"id": "change-limit"}, "c-lucia")
    finally:
        loading.clear(db, space)


def test_a_formal_complaint_is_registered_whatever_the_autonomy(talk, ask, db):
    put(db, "person", action="open-complaint")
    chat = talk()
    session = Session(**db.one("select session from conversation where id = %s", chat.key)["session"])
    made = complaints.file(db, chat.company, Systems(db, chat.company, chat.space, stopped=True), session, "Me cobraron de más")
    assert db.one("select 1 from complaint where space = %s and number = %s", chat.space, made["number"])
    assert db.one("select body->>'rule' as rule from event where conversation = %s and body->>'kind' = 'decision'", chat.key)["rule"] == "autonomy"


# ---- 7: with a question waiting

@pytest.mark.parametrize("state, result", [("person", ("to_a_person", "autonomy")), ("off", ("denied", "not_available"))])
def test_a_yes_after_the_change_gets_the_new_one(talk, ask, state, result):
    chat = talk()
    was = to_the_card(chat)
    ask("back", **HERE, state=state, reason="It goes wrong")
    r = chat.say((True,), "Lo hará una persona.", call="answer")
    assert rules_of(r) == [result] and chat.limit() == was and len(cases_of(chat)) == 1
    assert [x["state"] for x in r["results"]] == ["none"], "they are told that it was not done"


def test_a_no_after_the_change_is_still_a_no(talk, ask):
    chat = talk()
    to_the_card(chat)
    ask("back", **HERE, **PERSON)
    chat.say((False,), "De acuerdo.", call="answer")
    assert not cases_of(chat)


def test_it_is_read_again_with_the_data_locked(talk, ask, monkeypatch):
    chat, begin, done = talk(), Systems._begin, []
    was = to_the_card(chat)

    def late(self, *given, **named):
        if not done:
            done.append(ask("back", **HERE, **PERSON))
        return begin(self, *given, **named)
    monkeypatch.setattr(Systems, "_begin", late)
    chat.say((True,), "Lo hará una persona.", call="answer")
    assert done and chat.limit() == was and [b["reason"] for b in cases_of(chat)] == ["reserved_action"]


# ---- The plan

def test_a_plan_is_signed_by_another_person_and_changes_nothing_by_itself(ask, db):
    put(db, "person", market="PT")
    r = plan(ask, PERSON, SHADOW, FIVE, QUARTER, ALL)
    id = r["pending"]["id"]
    ask("sign", "rui-a", 403, plan=id, decision="approve")
    ask("sign", "marta", 403, plan=id, decision="approve")
    plan(ask, PERSON, FIVE, status=409)
    r = ask("sign", "paula", plan=id, decision="approve")
    assert r["state"] == "person" and r["plan"]["signed"] == ["Paula Reis"] and r["phase"] == 0 and r["next"]["state"] == "shadow"
    ask("sign", "andres", 409, plan=id, decision="approve")
    assert [h["what"] for h in r["history"][:2]] == ["signed a plan of autonomy", "asked for a plan of autonomy"]


def test_a_plan_that_makes_no_sense_is_refused(ask, db):
    put(db, "person", market="PT")
    for phases in ((PERSON,), (PERSON, QUARTER, FIVE), (PERSON, PERSON), (PERSON, {"state": "chat", "share": 40})):
        plan(ask, *phases, status=400)
    plan(ask, FIVE, ALL, status=409)
    for bad in ({"cases": -1}, {"cases": 1.5}, {"days": 366}, {"cases": True}):
        plan(ask, PERSON, FIVE, status=400, **bad)
    plan(ask, PERSON, FIVE, status=400, most={"not_applied": 1})
    ask("propose", status=400, **PT, phases=[{**PERSON, "cases": 1, "days": 1}, {**SHADOW, "cases": 29, "days": 0}, FIVE], stop_when=MOST, reason="x")
    plan(ask, PERSON, FIVE, status=400, reason=" ")
    for who in ("marta", "andres", "joana"):
        plan(ask, PERSON, FIVE, status=403, who=who)


def test_the_setting_asks_for_more_signatures(ask, db, monkeypatch):
    import desk.autonomy
    was = desk.autonomy.setting
    monkeypatch.setattr(desk.autonomy, "setting", lambda db, company, key, *more: 3 if key == "signatures.autonomy" else was(db, company, key, *more))
    put(db, "person", market="PT")
    id = plan(ask, PERSON, FIVE)["pending"]["id"]
    assert not ask("sign", "joana", plan=id, decision="approve")["plan"]
    r = ask("sign", "paula", plan=id, decision="approve")
    assert not r["plan"] and r["pending"]["signed"]
    ask("sign", "paula", 409, plan=id, decision="approve")
    assert len(ask("sign", "andres", plan=id, decision="approve")["plan"]["signed"]) == 3


def test_it_can_be_rejected_or_withdrawn_and_it_is_in_the_inbox(ask, desk, db):
    put(db, "person", market="PT")
    id = plan(ask, PERSON, FIVE)["pending"]["id"]
    row = next(r for r in desk("inbox_list", "paula")["sign"] if r.get("what") == "autonomy")
    assert (row["id"], row["action"], row["market"]) == (id, "change-limit", "PT") and "Portugal" in row["title"]
    assert any(r.get("what") == "autonomy" for r in desk("inbox_list", "rui-a")["sent"])
    ask("sign", "paula", 400, plan=id, decision="reject")
    ask("sign", "paula", plan=id, decision="reject", reason="Too fast")
    assert next(r["reason"] for r in desk("inbox_list", "rui-a")["back"] if r.get("what") == "autonomy") == "Too fast" and ask("get", **PT)["rejected"]["why"] == "Too fast"
    id = plan(ask, PERSON, FIVE)["pending"]["id"]
    ask("withdraw", "andres", 403, plan=id)
    assert ask("withdraw", plan=id)["pending"] is None


# ---- 6: moving on

def test_it_does_not_move_on_with_one_case_less(ask, db, real):
    put(db, "chat", 25, market="PT")
    r = signed(ask, QUARTER, ALL, cases=200)
    step = {**PT, "plan": r["next"]["plan"], "phase": r["next"]["phase"]}
    for _ in range(199):
        real()
    real(test=True), real("asking"), real(market="ES"), real(action="block-card"), real(key="case-9")
    there = ask("get", **PT)["next"]
    assert not there["ok"] and there["missing"] == ["cases"] and there["conditions"][0]["says"] == "199 of 200 needed"
    assert "199 of 200" in ask("move", status=400, **step)["error"]
    assert ask("get", **PT)["share"] == 25
    real()
    ask("move", "paula", 403, **step)
    r = ask("move", **step)
    assert (r["state"], r["share"], r["next"], r["figure"]) == ("chat", 100, None, "No cases yet")
    ask("move", status=409, **step)


def test_the_time_and_the_criteria_also_count(ask, db, real):
    put(db, "chat", 25, market="PT")
    r = signed(ask, QUARTER, ALL, cases=3, days=7)
    step = {**PT, "plan": r["next"]["plan"], "phase": 1}
    for _ in range(3):
        real()
    assert ask("get", **PT)["next"]["missing"] == ["time"]
    db.run("update autonomy set since = now() - interval '8 days' where company = %s and action = 'change-limit' and market = 'PT'", BANK)
    assert ask("get", **PT)["next"]["ok"]
    real(complaint="open")
    assert ask("get", **PT)["next"]["missing"] == ["complaints"], "one is allowed, but nobody has solved it"
    db.run("update support_case set state = 'solved', closed = now() where space = %s and body->>'reason' = 'complaint' and closed is null and same = 'complaint'", BANK)
    now = ask("get", **PT)["next"]
    assert now["ok"] and "1, solved. The maximum is 1" in [c["says"] for c in now["conditions"]]
    real(corrected=True), real(corrected=True)
    assert ask("get", **PT)["next"]["missing"] == ["corrected by a person"]
    real("failed"), real("unknown"), real("failed")
    r = ask("list")
    (notice,) = [n for n in r["notices"] if n["market"] == "PT"]
    assert "Portugal exceeds your criterion to stop" in notice["says"] and "3 of 9 had not been applied. The maximum that the plan sets is 2." in notice["says"] and notice["stop"]
    ask("move", status=400, **step)


def test_shadow_needs_thirty_comparisons(ask, db, real):
    put(db, "shadow", market="PT")
    r = signed(ask, SHADOW, FIVE)
    for n in range(41):
        id = real(None)
        db.run("insert into shadow_proposal (space, conversation, action, market, target, parameters, outcome, settled) values (%s, %s, 'change-limit', 'PT', 'x', '{}', %s, now())", BANK, id, "same" if n < 38 else "different" if n < 40 else "not_comparable")
        if n == 28:
            assert ask("get", **PT)["next"]["conditions"][0] == {"name": "Cases", "says": "29 of 30 needed", "ok": False}
    r = ask("get", **PT)
    assert r["figure"] == "In 38 of 40 the person did the same" and r["next"]["ok"]


def test_what_is_stopped_or_reserved_since_does_not_move_on(ask, db, real):
    put(db, "person", market="PT")
    r = signed(ask, PERSON, ALL, cases=0)
    last = db.one("select coalesce(max(id), 0) as n from stop")["n"]
    try:
        assert api.answer(db, "stop_now", "rui-a", json.dumps({"company": BANK, "kind": "action", "card": "change-limit", "markets": ["PT"]}))[0] == 200
        r = ask("get", **PT)
        assert r["stopped"] and r["next"]["missing"] == ["stopped"]
        ask("move", status=400, **PT, plan=r["next"]["plan"], phase=1)
    finally:
        db.run("delete from stop where id > %s", last)
    assert ask("move", **PT, plan=r["next"]["plan"], phase=1)["state"] == "chat"


# ---- 8: going back

def test_going_back_is_one_step_and_is_noted(ask, db):
    put(db, "chat", 25)
    r = ask("back", "nerea", **HERE, **PERSON)      # whoever can stop it can also do this
    assert (r["state"], r["by"]) == ("person", "Nerea Etxeberria")
    assert (r["history"][0]["what"], r["history"][0]["from"], r["history"][0]["to"]) == ("took an action back to an earlier phase", "Chat, 25 % of customers", "Person")
    assert ask("reason", "nerea", **HERE, reason="Too many mistakes")["reason"] == "Too many mistakes"
    ask("back", status=409, **HERE, **QUARTER)
    ask("back", status=400, **HERE, state="off")
    ask("back", "claire", 403, **HERE, state="off", reason="x")
    assert ask("back", **HERE, state="off", reason="There is no trained team")["state"] == "off"


def test_going_back_to_a_phase_of_the_plan_goes_on_from_there(ask, db):
    put(db, "person", market="PT")
    r = signed(ask, PERSON, FIVE, ALL, cases=0)
    for phase in (1, 2):
        r = ask("move", **PT, plan=r["plan"]["id"], phase=phase)
    assert r["share"] == 100
    r = ask("back", **PT, **FIVE)
    assert r["phase"] == 1 and r["next"]["share"] == 100
    r = ask("back", **PT, **SHADOW)
    assert r["plan"] is None and r["next"] is None, "the plan does not have that phase, so it needs another one"


# ---- The page

def test_the_app_does_not_say_what_was_signed(ask, db, real):
    there = {"action": "change-limit", "market": "IT"}
    put(db, "chat", 25, market="IT")
    signed(ask, QUARTER, ALL, place=there, signer="andres", cases=1)
    id = real(None, market="IT")
    db.run("insert into to_sign (key, space, action, target, parameters) values (%s, %s, 'change-limit', 'x', '{}')", f"{id}:t1", BANK)
    try:
        r = ask("get", **there)
        assert (r["says"], r["figure"]) == ("App, 25 % of customers", "1 left to sign") and r["next"]["ok"]
        assert next(c for c in r["next"]["conditions"] if c["name"] == "Not applied") == {"name": "Not applied", "says": "Not known: the app does not say what the customer signed", "ok": None}
    finally:
        db.run("delete from to_sign where key = %s", f"{id}:t1")


def test_the_grid_has_every_action_of_the_customers_and_opens_in_the_small_shop(ask, db):
    r = ask("list", "claire")
    limit = next(a for a in r["actions"] if a["id"] == "change-limit")
    assert limit["says"] == "Sensitive. In Italy the customer signs it in the app." and len(limit["cells"]) == 6 and not limit["stop"]
    assert "goodwill-credit" not in [a["id"] for a in r["actions"]]
    shop = ask("list", "olga", company=SHOP)
    assert shop["actions"] and not shop["anybody"] and ask("get", "olga", company=SHOP, action=shop["actions"][0]["id"], market=next(iter(shop["actions"][0]["cells"])))["can"]["move"] is False
    ask("get", status=400, action="goodwill-credit", market="ES")
    ask("get", status=400, action="change-limit", market="XX")


def test_a_replay_of_a_rule_keeps_the_autonomy_of_that_day(companies):
    c, decided = companies[BANK], {"action": "block-card", "result": "to_a_person", "rule": "autonomy"}
    state = {"customer": {"x": {"owner": "x", "market": "ES"}}, "card": {"k": {"owner": "x", "state": "active"}}}
    case = {"action": "block-card", "target": "k", "customer": "x", "parameter": {}, "confirmed": False, "verification": "basic", "language": "es", "autonomy": {"on": True, "chat": False}}
    steps = check.gate_steps(c.model, c.cards, state, case)[3]
    d = replaying.rebuilt({**decided, "steps": steps}, {"customer.market": "ES", "card.state": "active", "conversation.verification": "basic"}, c.model, c.cards)
    assert d.autonomy == {"on": True, "chat": False} and replaying.asked(c.model, c.cards, d, "basic", False)[:2] == ("to_a_person", "autonomy")


def test_what_the_assistant_reads_never_names_it(talk, ask, db):
    put(db, "person")
    chat = talk()
    chat.say("Sube mi límite a 600", [LIMIT], passes("cards"), "Vale.")
    read = json.dumps(chat.model.seen, ensure_ascii=False).lower()
    assert "autonomy" not in read and "shadow" not in read
