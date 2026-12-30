"""The trace of a conversation: what the gate checked, what is kept and for how long, and who sees what. No key."""
import datetime
import hashlib
import json
import re
import uuid

import pytest

from scripted import Scripted

import server
from assistant import front, loading, tracing
from assistant.chat import Conversation, start
from assistant.db import as_jsonb
from assistant.settings import setting
from assistant.systems import Systems
from desk import api, conversations, masking, settings
from flows import cards as flows

BANK = "banco-de-pruebas"
NAMES = loading.companies()
CASES = [(c, case) for c in NAMES for case in loading.read(c, "cases")]
STATE = loading.read(BANK, "state")
LIMIT = {"target": "c-lucia", "language": "es", "case_in_english": "Wants more", "in_customer_words": "subir el límite"}
CONTACT = "612 345 678"


def later(days=0, **more):
    return datetime.datetime.now(datetime.UTC) + datetime.timedelta(days, **more)


class Chats:
    """Conversations in a space of their own. The staff's page only shows those of the company, so they are taken there when somebody looks."""

    def __init__(self, db, companies):
        self.db, self.companies, self.spaces, self.keys, self.turns, self.signals = db, companies, [], [], [], []

    def start(self, folder=BANK, test=False, **who):
        self.spaces.append(f"test-{uuid.uuid4().hex}")
        loading.seed(self.db, folder, self.spaces[-1])
        self.systems = Systems(self.db, self.companies[folder], self.spaces[-1])
        self.key = start(self.systems, **({"customer": "lucia"} | who if folder == BANK and "kind" not in who else who))
        self.db.run("update conversation set test = %s where id = %s", test, self.key)
        self.keys.append(self.key)
        return self

    def turn(self, name, *given, turns=(), signals=(), **more):
        with Conversation(self.db, self.key, Scripted(*turns), notice=lambda *_: {"signals": list(signals), "language": "es", "case_in_english": "What the reader understood"}) as chat:
            return getattr(chat, name)(*given, **more)

    def say(self, text, *turns, **more):
        return self.turn("send", text, turns=turns, **more)

    def button(self, name, **given):
        app = server.App(self.db)
        app.systems = lambda _: self.systems
        status, r = front.answer(app, name, json.dumps({"id": self.key, **given}))
        assert status == 200, r
        return r

    def events(self, kind=None, key=None):
        return self.db.all("select id, at, body from event where conversation = %s and (%s::text is null or body->>'kind' = %s) order by id", key or self.key, kind, kind)

    def number(self, key=None):
        """Takes it to the company, and says how the staff calls it."""
        key = key or self.key
        space, folder = self.db.one("select c.space, r.company from conversation c join release r on r.id = c.release where c.id = %s", key).values()
        for table in ("event", "support_case", "action_done"):
            self.db.run(f"update {table} set space = %s where conversation = %s", folder, key)
        self.db.run("update complaint set space = %s where conversation = %s", folder, key)
        return self.db.one("update conversation set space = %s where id = %s returning number", folder, key)["number"]

    def clean(self):
        for space in self.spaces:
            loading.clear(self.db, space)
        for key in self.keys:
            self.db.run("delete from snapshot where starts_with(key, %s)", f"session/{key}/")
            for table in ("support_case", "action_done", "event"):
                self.db.run(f"delete from {table} where conversation = %s", key)
            self.db.run("delete from conversation where id = %s", key)


@pytest.fixture
def chats(db, companies, published):
    made = Chats(db, companies)
    yield made
    made.clean()


@pytest.fixture
def desk(db, published):
    """A call of the staff's page, as it arrives at the server."""
    def ask(name, who="lena", status=200, company=BANK, **given):
        got, r = api.answer(db, name, who, json.dumps({"company": company, **given}))
        assert got == status, r
        return r
    return ask


def limit(chats, amount=1200, text="Súbeme el límite a 1.200 €", yes=True):
    r = chats.start(verification="strong").say(text, [("open_topic", {"topic": topic_of(chats, "change-limit")}), ("change_limit", {**LIMIT, "new_limit": amount})], "Listo")
    return chats.turn("answer", yes, turns=["Listo"]) if r["question"] else r


def topic_of(chats, action):
    company = chats.companies[BANK]
    return next(t for t in company.group("ES", "customer", "topic") if action in (company.topic("ES", "customer", t).get("actions") or {}))


def steps(trace, kind):
    return [s for t in trace["turns"] for s in t["steps"] if s["kind"] == kind]


# ---- What the gate checked

@pytest.mark.parametrize("folder,case", CASES, ids=lambda x: x["says"] if isinstance(x, dict) else x)
def test_the_steps_end_in_the_check_that_decided(folder, case, companies):
    company, state = companies[folder], loading.read(folder, "state")
    result, rule, to, checked = loading.check.gate_steps(company.model, company.cards, state, case)
    assert (result, rule, to) == loading.check.gate(company.model, company.cards, state, case) and (result, to) == (case["expect"], case.get("to"))
    answers = [s["holds"] for s in checked if not s.get("waits")]
    if result == "allowed":
        assert all(answers)
        return
    n = answers.index(False)
    assert all(answers[:n]) and not any(x is not None for x in answers[n + 1:])      # what is after the one that decided was not reached
    decided = [s for s in checked if not s.get("waits")][n]
    said = {"ownership": "ownership", "market": "not_in_market", "condition": f"condition {[decided['left'], decided['op'], decided['right']]}", "policy": decided.get("rule"), "data": str(decided["left"]).removeprefix("parameter.")}
    assert rule == said.get(decided["check"], rule) and (decided["check"] in said or decided["check"] in ("level", "verification", "confirmation", "assistant", "second_signature"))


def test_the_decision_keeps_its_steps_and_its_values_go_apart(chats):
    limit(chats, 5000)
    (event,) = chats.events("decision")
    assert "parameters" not in event["body"] and event["body"]["kept"] and not any("values" in s for s in event["body"]["steps"])
    values = {(r["position"], r["name"]): (r["value"], r["expires"]) for r in chats.db.all("select * from gate_value where event = %s", event["id"])}
    assert values[0, "parameter.new_limit"][0] == 5000 and next(v for (n, k), (v, _) in values.items() if k == "card.maximum_limit") == 1500
    assert not any(k.endswith(".owner") or "lucia" in str(v).lower() for (_, k), (v, _) in values.items())       # never who they are
    assert {(e - event["at"]).days for _, e in values.values()} == {setting(chats.db, BANK, "trace.days")}


def test_without_keeping_the_values_the_steps_are_there(chats, desk, monkeypatch):
    monkeypatch.setattr(tracing, "setting", lambda db, company, key: False if key == "trace.keep_values" else 90)
    limit(chats, 5000)
    (event,) = chats.events("decision")
    assert event["body"]["steps"] and event["body"]["kept"] is False and not chats.db.all("select 1 from gate_value where event = %s", event["id"])
    monkeypatch.undo()
    (gate,) = steps(desk("trace_get", number=chats.number()), "gate")
    assert gate["values"] == "off" and gate["checks"]


def test_what_the_application_decides_is_the_last_step(chats, desk):
    rule = next(iter(chats.companies[BANK].cards["escalation"]))
    chats.start(verification="strong").db.run("update conversation set session = session || %s where id = %s", as_jsonb({"escalated": [rule]}), chats.key)
    chats.say("Súbeme el límite", [("change_limit", {**LIMIT, "new_limit": 600})], "No puedo")
    body = chats.events("decision")[-1]["body"]
    assert body["rule"] == "escalated" and body["steps"][-1] == {"check": "escalated", "left": None, "op": None, "right": None, "holds": False}


# ---- What was shown

def test_each_message_says_who_wrote_it(chats):
    limit(chats, 700)
    shown = [(e["body"]["origin"], e["body"]["text"]) for e in chats.events("shown")]
    assert shown[0][0] == "approved_text" and "700" in shown[0][1] and shown[-1] == ("model", "Listo") and shown[-2][0] == "approved_text"
    chats.start()
    chats.say("Vengo de parte de mi madre", "Hace falta una autorización", signals=["on_behalf"])
    origins = [e["body"]["origin"] for e in chats.events("shown")]
    assert origins[:2] == ["interface", "model"] and "approved_text" in origins


def test_the_topic_keeps_the_version_that_there_was(chats, desk, db, published):
    chats.companies = {**chats.companies, BANK: server.Company(db, BANK)}      # what customers get
    chats.start().say("¿Qué límite tengo?", [("open_topic", {"topic": topic_of(chats, "change-limit")})], "500 €")
    (topic,) = chats.events("topic")
    assert topic["body"]["release"] == published[BANK] and all(v >= 1 for _, _, v in topic["body"]["pieces"])
    kind, id, version = topic["body"]["pieces"][-1]
    number = chats.number()
    made = db.one("""insert into piece_version (company, kind, card, version, publication, release, at, department, body)
                     select company, kind, card, version + 1, publication, release, now(), department, body from piece_version where (company, kind, card, version) = (%s, %s, %s, %s) returning version""", BANK, kind, id, version)["version"]
    try:
        (read,) = steps(desk("trace_get", number=number), "read")
        assert next(p for p in read["main"] + read["rest"] if (p["kind"], p["id"]) == (kind, id))["version"] == version == made - 1
    finally:
        db.run("delete from piece_version where (company, kind, card, version) = (%s, %s, %s, %s)", BANK, kind, id, made)


def test_a_conversation_ends_after_half_an_hour_without_messages(chats):
    chats.start().say("Hola", "Hola")
    at = chats.db.one("select last_at from conversation where id = %s", chats.key)["last_at"]
    assert not tracing.ended(at, at + datetime.timedelta(minutes=29)) and tracing.ended(at, at + datetime.timedelta(minutes=30))
    chats.db.run("update conversation set last_at = now() - interval '1 day' where id = %s", chats.key)
    chats.button("person")
    assert not tracing.ended(chats.db.one("select last_at from conversation where id = %s", chats.key)["last_at"], later())


# ---- Whether what was promised arrived

def urgent(chats):
    chats.start()
    chats.button("person", urgent=True)
    return chats.db.one("select space from conversation where id = %s", chats.key)["space"]


def test_a_promise_without_a_case_is_a_fault(chats, desk):
    space = urgent(chats)
    lost = chats.key
    chats.db.run("delete from support_case where conversation = %s", lost)
    assert tracing.check_promises(chats.db, later(minutes=4), space) == 0
    assert "five minutes later" in steps(desk("trace_get", number=chats.number(lost)), "handover")[-1]["text"]
    assert tracing.check_promises(chats.db, later(minutes=6), BANK) >= 1 and tracing.check_promises(chats.db, later(minutes=6), BANK) == 0
    trace = desk("trace_get", number=chats.number(lost))
    (step,) = [s for s in steps(trace, "handover") if s["arrived"] is False]
    assert re.fullmatch(r"The chat promised to pass the case to .+, and there is no record that it arrived\.", step["text"]) and trace["lost"] and "was not kept" in trace["title"]
    assert trace["number"] in [r["number"] for r in desk("trace_list", person="lost")["conversations"]]


def test_a_promise_that_arrived_is_not(chats, desk):
    space = urgent(chats)
    assert tracing.check_promises(chats.db, later(minutes=6), space) == 1
    trace = desk("trace_get", number=chats.number())
    assert [s["arrived"] for s in steps(trace, "handover")] == [True] and not trace["lost"] and trace["cases"][0] in steps(trace, "handover")[0]["text"]
    assert trace["number"] not in [r["number"] for r in desk("trace_list", person="lost")["conversations"]]


# ---- What is hidden

def test_no_data_of_any_invented_customer_reach_quality(chats, desk, companies):
    """Every case of the tests, with each customer saying who they are, and more numbers of all kinds."""
    names = {c["name"] for folder in NAMES for c in loading.read(folder, "state")["customer"].values()}
    things = [t for folder in NAMES for kind, group in loading.read(folder, "state").items() if kind != "agent" for t in group]
    numbers = {CONTACT, "612345678", "4111 1111 1111 1111", "ES91 2100 0418 4502 0005 1332", "12345678Z", "ana.ruiz@example.com", *(d for t in STATE["card"].values() for d in re.findall(r"\d{4}", t["name"])), *(c["phone"] for c in flows.settings("banco-alisio")["customers"].values())}
    kept = []
    for folder, case in CASES:
        chats.start(folder, customer=case["customer"], agent=case.get("agent"), verification=case["verification"])
        name = loading.read(folder, "state")["customer"][case["customer"]]["name"]
        call = (case["action"].replace("-", "_"), {"target": case["target"], **case["parameter"], "language": case["language"], "case_in_english": f"{name} wants it", "in_customer_words": "the action"})
        r = chats.say(f"{case['says']}. Soy {name}, {name.upper()}, mi teléfono es {CONTACT} y mi correo ana.ruiz@example.com. DNI 12345678Z, cuenta ES91 2100 0418 4502 0005 1332, {case['target']}", [call], f"De acuerdo, {name}: te llamo al 612345678")
        if r["question"]:
            chats.turn("answer", True, turns=[f"Hecho, {name}"])
        if not case.get("agent"):
            chats.button("person")
        kept.append((folder, chats.number()))
    for folder, number in kept:
        who = {BANK: "lena"}.get(folder) or next(k for k, p in loading.read(folder, "people").items() if any(x["key"] in ("quality", "risk", "audit") for x in p["permissions"]))
        got = json.dumps([desk("trace_get", who, company=folder, number=number), desk("trace_list", who, company=folder)], ensure_ascii=False)
        plain = re.sub(r'"[a-z]+:[0-9a-f]{16}"|"[0-9a-f]{6}"|"event": \d+|"\d{4}-\d\d-\d\dt[^"]+"', "", masking.flat(got)[0])      # the marks of each datum, the numbers of the cases and of the events and the hours have digits by chance
        for name in names:
            assert not re.search(rf"(?<!\w){re.escape(masking.flat(name)[0])}(?!\w)", plain), (name, number)
        for n in numbers:
            assert n.lower() not in plain, (n, plain[max(0, plain.find(n.lower()) - 200):][:300])
        for t in things:
            assert len(t) < 4 or t not in plain, t
        assert not any(key in got for key in chats.keys)      # whoever has the id can write as the customer


@pytest.mark.parametrize("text,hidden", [("Soy Lucía", "Lucía"), ("soy LUCIA", "LUCIA"), ("Lucía's card", "Lucía"), ("tel. +34 612 34 56 78", "612 34 56 78"), ("la terminada en 4821", "4821"), ("me llamo Juana Peral", "Juana Peral"), ("ref 1234567", "1234567")])
def test_what_is_hidden_in_a_message(chats, desk, text, hidden):
    chats.start().say(text, "Vale")
    said = desk("trace_get", number=chats.number())["turns"][0]["said"][0]["text"]
    assert hidden not in said and said != text


def test_what_stays_in_view(chats, desk):
    text = "El 16/12/2026 pagué 1.250.000 € con la tarjeta Costa, y son 14 días"
    chats.start().say(text, "Vale")
    trace = desk("trace_get", number=chats.number())
    assert trace["turns"][0]["said"][0]["text"] == text and trace["customer"] == "L•••"


def test_who_opens_it(chats, desk):
    urgent(chats)
    number, to = chats.number(), chats.db.one("select body->>'department' as d from support_case where conversation = %s", chats.key)["d"]
    assert to == "security"
    for who in ("lena", "andres", "claire"):
        r = desk("trace_get", who, number=number)
        assert not r["clear"] and r["customer"] == "L•••" and number in [x["number"] for x in desk("trace_list", who)["conversations"]]
    r = desk("trace_get", "hugo", number=number)      # he has the case
    assert r["clear"] and r["customer"] == "Lucía" and not r["hidden"] and not r["can"]["reveal"] and r["similar"] is None
    assert [x["number"] for x in desk("trace_list", "hugo")["conversations"]].count(number) == 1
    for who in ("oscar", "paula"):                    # of another team, and Risk only in Portugal
        desk("trace_get", who, 403, number=number)
        assert number not in [x["number"] for x in desk("trace_list", who)["conversations"]]
    for who in ("nuria", "iker", "joana"):
        for name in ("trace_list", "trace_get", "trace_export", "trace_accesses"):
            desk(name, who, 403, number=number, what="conversation")


def test_whoever_gives_permissions_reads_none(chats, desk, db):
    chats.start().say("Hola", "Hola")
    number = chats.number()
    id = db.one("insert into permission (company, person, key, given_by) values (%s, 'iker', 'quality', 'test') returning id", BANK)["id"]
    try:
        desk("trace_get", "iker", 403, number=number)
        assert "conversations" not in [p["id"] for g in desk("me", "iker")["menu"] for p in g["pages"]]
    finally:
        db.run("delete from permission where id = %s", id)


# ---- Seeing one

def case_number(chats):
    return chats.db.one("select id from support_case where conversation = %s", chats.key)["id"][:6].upper()


def test_a_datum_is_seen_for_half_an_hour_by_one_person(chats, desk, now):
    chats.start().say(f"Soy Lucía, llama al {CONTACT}", "Vale")
    chats.button("person", urgent=True)
    number, case = chats.number(), case_number(chats)
    trace = desk("trace_get", number=number)
    phone = next(h for h in trace["hidden"] if h["kind"] == "A telephone number")
    now("2026-12-16T12:00+01:00")
    r = desk("trace_reveal", number=number, field=phone["field"], reason="To call them back", case=case.lower())
    said = r["turns"][0]["said"][0]["text"]
    assert CONTACT in said and "Lucía" not in said and [h["open"] for h in r["hidden"] if h["field"] == phone["field"]] == [True] and sum(h["open"] for h in r["hidden"]) == 1
    assert CONTACT not in json.dumps(desk("trace_get", "andres", number=number))
    now("2026-12-16T12:29+01:00")
    assert CONTACT in json.dumps(desk("trace_get", number=number))
    now("2026-12-16T12:30+01:00")
    assert CONTACT not in json.dumps(desk("trace_get", number=number))
    (note,) = chats.db.all("select * from record where company = %s and what = 'saw a hidden datum' and about_id = %s", BANK, str(number))
    assert note["person"] == "lena" and note["body"]["why"] == "To call them back" and note["body"]["case"] == case and CONTACT not in json.dumps(note["body"])
    seen = desk("trace_accesses", "claire")["accesses"][0]
    assert (seen["by"], seen["number"], seen["what"], seen["case"]) == ("Lena Weber", number, "A telephone number", case)


def test_it_needs_a_reason_and_a_case(chats, desk):
    urgent(chats)
    chats.say("Soy Lucía", "Vale")
    number, case = chats.number(), case_number(chats)
    field = desk("trace_get", number=number)["hidden"][0]["field"]
    for given, wrong in (({"case": case}, "reason"), ({"reason": " ", "case": case}, "reason"), ({"reason": "x"}, "case"), ({"reason": "x", "case": "ZZZZZZ"}, "case")):
        assert desk("trace_reveal", status=400, number=number, field=field, **given)["field"] == wrong
    desk("trace_reveal", status=409, number=number, field="phone:0", reason="x", case=case)
    for who in ("nuria", "hugo", "iker", "paula", "carmen"):      # the owner and whoever has the case, not even through the API
        desk("trace_reveal", who, 403, number=number, field=field, reason="x", case=case)
    assert not chats.db.all("select 1 from reveal where conversation = %s", chats.key)


def test_what_code_did_not_hide_can_be_said(chats, desk):
    chats.start().say("dile a mi vecina manoli que sí", "Vale, a manoli")
    number = chats.number()
    assert desk("trace_hide", status=400, number=number, text="ausente")["field"] == "text"
    r = desk("trace_hide", number=number, text="Manoli")
    assert "manoli" not in json.dumps(r).lower() and "manoli" not in json.dumps(desk("trace_get", "claire", number=number)).lower()
    assert "manoli" not in json.dumps(chats.db.all("select body from record where company = %s and about_id = %s", BANK, str(number))).lower()
    desk("trace_hide", "nuria", 403, number=number, text="Vale")


# ---- For how long

def test_after_ninety_days_the_values_are_nowhere(chats, desk, db):
    """The amounts are odd ones, so that nothing else has them."""
    chats.start(verification="strong").say("Manda 73,19 € a Marta Quintanal, y súbeme el límite a 987,31 €", [("change_limit", {**LIMIT, "new_limit": 987.31})], "Vale")
    chats.turn("answer", True, turns=["Ya son 987,31 €"])
    chats.say("Y manda 73,19", [("send_money", {"target": "a-lucia", "amount": 73.19, "recipient": "Marta Quintanal", "language": "es", "case_in_english": "Send 73.19 to Marta Quintanal", "in_customer_words": "mandar 73,19"})], "Son 73,19 € para Marta Quintanal")
    chats.button("person", urgent=True)
    number, space = chats.number(), chats.spaces[-1]
    db.run("delete from thing where space = %s", space)                # the company's own system is another one
    marks = ("987.31", "987,31", "73.19", "73,19", "Quintanal")
    tables = [r["tablename"] for r in db.all("select tablename from pg_tables where schemaname = 'public'")]

    def found():
        return {(t, x) for t in tables for x in marks if db.one(f"select 1 from {t} x where strpos(x::text, %s) > 0 limit 1" if t != "snapshot" else "select 1 from snapshot where position(convert_to(%s, 'UTF8') in data) > 0 limit 1", x)}
    before = found()
    assert {"gate_value", "event", "snapshot", "action_done", "support_case"} <= {t for t, _ in before}
    assert tracing.expire(db, later(89), BANK) == 0 and found() == before
    assert tracing.expire(db, later(91), BANK) >= 1 and not found()
    trace = desk("trace_get", number=number)
    assert trace["forgotten"] and trace["result"] in conversations.RESULTS
    assert {g["values"] for g in steps(trace, "gate") if g["checks"]} & {"deleted"} and "•••" in trace["turns"][0]["said"][0]["text"] and any(s["state"] == "done" for s in steps(trace, "result"))
    chats.say("¿Sigues ahí?", "Sí")                                   # they can go on, and it is a new period
    assert not db.one("select forgotten from conversation where id = %s", chats.key)["forgotten"]


def test_a_change_of_the_days_counts_and_deletes(chats, desk, db):
    limit(chats, 5000)
    chats.number()
    before = settings._deletes(db, BANK, "trace.keep_values", True, False)
    assert before >= 1 and settings._deletes(db, BANK, "trace.days", 90, 365) is None
    db.run("update event set at = now() - interval '40 days' where conversation = %s", chats.key)
    assert settings._deletes(db, BANK, "trace.days", 90, 30) >= 1 and "will be deleted" in settings._loses(db, BANK, "trace.days", 90, 30)
    with pytest.raises(ZeroDivisionError), db.tx() as c:      # undone at the end: there may be conversations of somebody here
        settings._delete(c, BANK, "trace.days", 90, 30)
        assert not c.execute("select 1 from gate_value g join event e on e.id = g.event where e.conversation = %s", (chats.key,)).fetchone()
        settings._delete(c, BANK, "trace.keep_values", True, False)
        assert not c.execute("select 1 from gate_value g join event e on e.id = g.event join conversation v on v.id = e.conversation join release r on r.id = v.release where r.company = %s", (BANK,)).fetchone()
        raise ZeroDivisionError
    assert db.one("select 1 from gate_value g join event e on e.id = g.event where e.conversation = %s", chats.key)


# ---- The page

def test_one_from_before_opens_with_what_is_missing(chats, desk, db):
    limit(chats, 5000)
    db.run("delete from event where conversation = %s and body->>'kind' = 'shown'", chats.key)
    db.run("delete from gate_value where event in (select id from event where conversation = %s)", chats.key)
    db.run("update event set body = body - 'steps' - 'kept' - 'pieces' - 'release' where conversation = %s", chats.key)
    trace = desk("trace_get", number=chats.number())
    assert steps(trace, "gate")[0]["checks"] is None and steps(trace, "read")[0]["recorded"] is False and steps(trace, "result")
    said = trace["turns"][0]["said"]
    assert [m["who"] for m in said][:2] == ["customer", "chat"] and said[1]["origin"] is None and said[1]["text"]


def test_the_heading_and_the_steps_of_a_refusal(chats, desk):
    limit(chats, 5000)
    trace = desk("trace_get", number=chats.number())
    assert trace["title"] == "Why “Change the daily limit” was refused" and (trace["country"], trace["language"], trace["result"]) == ("Spain", "Spanish", "refused")
    assert [s["title"] for t in trace["turns"] for s in t["steps"]] == ["Read", "Proposed", "The gate checked", "Result"]
    assert steps(trace, "proposed")[0]["values"] == ["New limit: 5,000\u00a0€"]
    checks = steps(trace, "gate")[0]["checks"]
    (no,) = [c for c in checks if c["holds"] is False]
    assert "New limit is at most maximum limit of the card" in no["text"] and sorted(no["values"]) == ["Maximum limit of the card: 1,500\u00a0€", "New limit: 5,000\u00a0€"]
    assert all(c["holds"] is None for c in checks[checks.index(no) + 1:]) and steps(trace, "result")[0]["text"] == "Refused. Nothing was run."


def test_finding_one(chats, desk):
    limit(chats, 5000)
    refused, card = chats.number(), topic_of(chats, "change-limit")
    urgent(chats)
    passed, case = chats.number(), case_number(chats)
    chats.start(test=True).say("Hola", "Hola")
    test = chats.number()

    def got(**given):
        return {r["number"] for r in desk("trace_list", **given)["conversations"]} & {refused, passed, test}
    assert got() == {refused, passed} and got(tests=True) == {refused, passed, test}
    assert got(result="refused") == got(action="change-limit") == got(piece=card) == {refused} and got(person="yes") == got(number=case) == got(result="person") == {passed}
    assert got(number=str(refused)) == {refused} and got(market="PT") == got(language="de") == set() and got(market="ES", language="es") == {refused, passed}
    rule = chats.db.one("select body->>'rule' as r from event e join conversation c on c.id = e.conversation where c.number = %s and body->>'kind' = 'decision'", refused)["r"]
    assert got(rule=rule) == {refused} and got(**{"from": "2999-01-01"}) == set() and got(until="x") == {refused, passed}
    assert got(number="Lucía") == got(piece="Lucía") == set()                      # never by who they are
    for wrong in ({"market": "XX"}, {"result": "x"}, {"from": "x"}, {"from": "2026-02-01", "to": "2026-01-01"}, {"person": "x"}, {"page": -1}):
        desk("trace_list", status=400, **wrong)
    assert desk("trace_get", number=test)["test"]


def test_similar_ones(chats, desk):
    limit(chats, 5000)
    first = chats.number()
    limit(chats, 700)
    second = chats.number()
    found = {r["number"]: r["result"] for r in desk("trace_get", number=second)["similar"]}
    assert found[first] == "refused" and second not in found


def test_a_draft_that_began_in_a_conversation(chats, desk, db):
    limit(chats, 5000)
    number = chats.number()
    pieces = desk("trace_get", number=number)["pieces"]
    assert pieces and not desk("trace_get", "claire", number=number)["pieces"]
    topic = next(p for p in pieces if p["kind"] == "topic")
    made = desk("trace_draft", number=number, kind="topic", card=topic["id"])
    try:
        row = db.one("select origin, turn from draft where id = %s", made["id"])
        assert row["origin"] == "conversation" and db.one("select conversation from event where id = %s", row["turn"])["conversation"] == chats.key
        assert desk("draft_get", id=made["id"])["draft"]["conversation"] == number
        desk("trace_draft", "claire", 403, number=number, kind="topic", card=topic["id"])
        desk("trace_draft", "nuria", 403, number=number, kind="topic", card=topic["id"])
    finally:
        db.run("delete from draft where id = %s", made["id"])


# ---- Independent control

def test_a_finding_goes_to_whoever_is_in_charge_and_changes_nothing(chats, desk, db):
    limit(chats, 5000)
    number, before = chats.number(), chats.events()
    desk("trace_remark", "lena", 403, number=number, text="Look", finding=True)
    r = desk("trace_remark", "claire", number=number, text="Refused without saying the maximum", finding=True)
    assert r["remarks"][0]["finding"] and r["remarks"][0]["department"] == "Cards" and chats.events() == before
    (row,) = [x for x in desk("inbox_list", "teresa")["look"] if x["what"] == "finding" and x["conversation"] == number]
    assert row["by"] == "Claire Roux" and not [x for x in desk("inbox_list", "nuria")["look"] if x["what"] == "finding" and x["conversation"] == number]
    desk("inbox_nothing", "nuria", 409, what="finding", finding=row["finding"], reason="No")
    desk("inbox_nothing", "teresa", what="finding", finding=row["finding"], reason="The text says it now")
    assert desk("trace_get", "claire", number=number)["remarks"][0]["answer"] == "The text says it now" and row["finding"] not in [x.get("finding") for x in desk("inbox_list", "teresa")["look"]]
    assert desk("trace_remark", "lena", number=number, text="Seen, Lucía")["remarks"][1]["text"] == "Seen, L•••"
    db.run("delete from remark where company = %s and conversation = %s", BANK, chats.key)


def test_a_finding_about_a_piece(desk, db):
    last = db.one("select coalesce(max(id), 0) as n from remark")["n"]
    made = None
    try:
        desk("trace_remark", "claire", 400, kind="article", card="there-is-none", text="x", finding=True)
        kind, card = "topic", db.one("select card from piece_version where company = %s and kind = 'topic' and department = 'cards' order by card limit 1", BANK)["card"]
        desk("trace_remark", "claire", kind=kind, card=card, text="Nobody has looked at it", finding=True)
        row = next(x for x in desk("inbox_list", "teresa")["look"] if x["what"] == "finding" and x["card"] == card)
        made = desk("inbox_draft", "teresa", what="finding", finding=row["finding"])
        assert (made["kind"], made["card"]) == (kind, card)
    finally:
        db.run("delete from remark where id > %s", last)
        if made:
            db.run("delete from draft where id = %s", made["id"])


def test_the_files_have_a_fingerprint_and_no_data(chats, desk, db):
    limit(chats, 5000, f"Soy Lucía, {CONTACT}: súbeme el límite")
    number = chats.number()
    topic = db.one("select card from piece_version where company = %s and kind = 'topic' limit 1", BANK)["card"]
    for given, holds in (({"what": "conversation", "number": number}, "Refused"), ({"what": "piece", "kind": "topic", "card": topic}, "versions"), ({"what": "person", "person": "marta"}, "owner")):
        r = desk("trace_export", "claire", **given)
        body = json.loads(r["text"])
        assert r["fingerprint"] == hashlib.sha256(r["text"].encode()).hexdigest() and body["made"].startswith("2026-12-16") and body["by"] == "Claire Roux" and holds in r["text"]
        assert "Lucía" not in r["text"] and CONTACT not in r["text"] and chats.key not in r["text"]
        assert db.one("select body from record where company = %s and what = 'exported a file' order by id desc limit 1", BANK)["body"]["fingerprint"] == r["fingerprint"]
        for who in ("lena", "nuria", "andres"):
            desk("trace_export", who, 403, **given)
    desk("trace_export", "claire", 400, what="person", person="nobody")
