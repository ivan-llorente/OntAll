"""Everything around the model, with the real Strands loop and a real PostgreSQL, but no key. Run: python -m pytest -q
It needs the database. Each test works in a space of its own and deletes it."""
import concurrent.futures
import http.client
import json
import pathlib
import sys
import threading
import time
import uuid

import psycopg
import pytest

sys.path[:0] = [str(pathlib.Path(__file__).parent), str(pathlib.Path(__file__).parent.parent)]
from scripted import Scripted  # noqa: E402

import evaluate  # noqa: E402
import experiments  # noqa: E402
import explain  # noqa: E402
import server  # noqa: E402
from assistant import db as database  # noqa: E402
from assistant import knowledge, loading  # noqa: E402
from assistant.chat import Conversation, start  # noqa: E402
from assistant.db import Database, as_customer  # noqa: E402
from assistant.guard import with_values  # noqa: E402
from assistant.knowledge import Company, as_json  # noqa: E402
from assistant.noticing import notice  # noqa: E402
from assistant.systems import Systems  # noqa: E402

NAMES = loading.companies()
CASES = [(c, case) for c in NAMES for case in loading.read(c, "cases")]
QUESTIONS = [(c, q) for c in NAMES for q in loading.read(c, "questions")]


@pytest.fixture(scope="session")
def db():
    db = Database()
    db.prepare()
    yield db
    db.close()


@pytest.fixture(scope="session")
def companies(db):
    """Loaded as releases of their own that are never active, so the tests do not touch what is in use."""
    result = {}
    for name in NAMES:
        was = db.one("select id from release where company = %s and active", name)
        release = loading.load(db, name, "tests")
        with db.tx() as c:
            loading.activate(c, name, was["id"]) if was else c.execute("update release set active = false where id = %s", (release,))
        result[name] = Company(db, name, release)
    yield result
    db.run("delete from release where id = any(%s)", [c.release for c in result.values()])


class Talk:
    """A conversation where every turn is rebuilt from the database, as if each one reached a different server."""

    def __init__(self, db, company, space, turns, **who):
        self.systems, self.model, self.trace, self.sees, self.read = Systems(db, company, space), Scripted(*turns), [], [], []
        self.key = start(self.systems, **who)

    def turn(self, name, given):
        with Conversation(self.systems.db, self.key, self.model, notice=self.notice) as chat:
            r = getattr(chat, name)(*given)
        self.trace += r["trace"]
        return r

    def send(self, text):
        return self.turn("send", [text])

    def answer(self, yes, failed=False):
        return self.turn("answer", [yes, failed])

    def notice(self, company, model, text, earlier):
        """Stands in for the reader of signals: says what the test put in `sees`, and the language it is in, if given."""
        self.read.append((text, earlier))
        return {"signals": self.sees, "language": self.language, "case_in_english": "What the reader understood"}

    language = "none"

    def everything(self):
        return self.systems.db.all("select * from thing where space = %s order by kind, id", self.systems.space)

    def thing(self, kind, key):
        return next(t["body"] for t in self.everything() if (t["kind"], t["id"]) == (kind, key))

    def limit(self):
        return self.thing("card", "c-lucia")["daily_limit"]


@pytest.fixture
def talk(db, companies):
    spaces = []

    def make(folder, *turns, **who):
        spaces.append(f"test-{uuid.uuid4().hex}")
        loading.seed(db, folder, spaces[-1])
        return Talk(db, companies[folder], spaces[-1], turns, **who)

    yield make
    for space in spaces:
        loading.clear(db, space)
    assert not db.one("select 1 from conversation c join snapshot s on strpos(s.key, c.id) > 0 where c.space = any(%s)", spaces)


@pytest.fixture
def bank(talk):
    return lambda *turns, customer="lucia", verification="strong", **who: talk("banco-alisio", *turns, customer=customer, verification=verification, **who)


def call(case, **changes):
    return (case["action"].replace("-", "_"), {"target": case["target"], **case["parameter"], "language": case["language"],
                                               "case_in_english": "Summary", "in_customer_words": "the action", **changes})


LIMIT = {"action": "change-limit", "target": "c-lucia", "parameter": {"new_limit": 600}, "language": "es"}


@pytest.mark.parametrize("folder,case", CASES, ids=lambda x: x["says"] if isinstance(x, dict) else x)
def test_every_case_through_the_agent(folder, case, talk, companies):
    chat = talk(folder, [call(case)], "Bye", customer=case["customer"], agent=case.get("agent"), verification=case["verification"])
    before = chat.everything()
    r = chat.send(case["says"])
    if r["question"] and r["question"]["kind"] == "confirm" and case["confirmed"]:
        assert chat.everything() == before        # nothing moves before the confirmation
        r = chat.answer(True)
    decisions = [e for e in chat.trace if e["kind"] == "decision"]
    if not decisions:                             # the tool does not even exist for this assistant
        assert case["expect"] == "denied" and "to" not in case
    else:
        assert (decisions[-1]["result"], decisions[-1]["to"]) == (case["expect"], case.get("to"))
    assert any(e["kind"] == "done" for e in chat.trace) == (case["expect"] == "allowed")
    assert (chat.everything() == before) == (case["expect"] != "allowed")
    if case.get("to"):
        (package,) = chat.systems.cases().values()
        shape = companies[folder].model["handover"]
        assert set(package) == {*shape["filled_by_code"], *shape["filled_by_model"]}
        assert package["reason"] in shape["reasons"] and package["human_language"] == case["human_language"]
        assert package["original_words"] == case["says"]


@pytest.mark.parametrize("folder,q", [x for x in QUESTIONS if "card" in x[1]], ids=lambda x: x["asks"] if isinstance(x, dict) else x)
def test_every_answer_can_be_reached_from_the_map(folder, q, companies):
    company = companies[folder]
    who = (company.release, q["market"], "customer")
    row = company.db.one("select topic from card where release = %s and market = %s and assistant = %s and kind = 'article' and id = %s", *who, q["card"])
    if q.get("not_offered"):
        assert not row
        return
    assert f"`{row['topic']}`" in company.map(q["market"], "customer")
    text = as_json(company.topic(q["market"], "customer", row["topic"])["articles"][q["card"]])
    assert all(any(x in text for x in m.split("|")) for m in q["must"]) and not any(m in text for m in q["must_not"])


def test_the_action_runs_once_after_the_confirmation(bank):
    chat = bank([call(LIMIT)], "Hecho")
    r = chat.send("súbeme el límite")
    assert r["question"]["text"] == "Confírmalo, por favor: the action (600). ¿Lo hago?" and chat.limit() == 500
    r = chat.answer(True)
    assert r["reply"] == "Hecho" and chat.limit() == 600
    assert '"done": true' in json.dumps(chat.model.seen[-1]["messages"]).replace('\\"', '"')
    assert [e["result"] for e in chat.trace if e["kind"] == "decision"] == ["needs_confirmation", "allowed"]


@pytest.mark.parametrize("words,value,shown", [
    ("subir el límite a 600 €", 600, True), ("subir a 1.500 €", 1500, True), ("raise it to 1,500 €", 1500.0, True), ("porter à 1 500 €", 1500, True),
    ("subir a 12,50 €", 12.5, True), ("subir a 600,00 €", 600, True), ("subir el límite a 600 €", 700, False), ("subir a 6000 €", 600, False), ("subir a 600,50 €", 600, False)])
def test_the_confirmation_always_shows_the_real_value(words, value, shown):
    assert with_values(words, {"x": value}) == (words if shown else f"{words} ({value})")


def test_a_model_failure_after_the_confirmation_does_not_block_the_chat(bank):
    chat = bank([call(LIMIT)], RuntimeError("down"), "Hola")
    chat.send("súbelo")
    with pytest.raises(Exception, match="down"):
        chat.answer(True)
    assert chat.limit() == 600 and chat.send("¿hola?")["reply"] == "Hola"


def test_the_conversation_is_remembered(bank):
    chat = bank("Hola, Lucía", "Sí")
    chat.send("Hola, soy yo")
    chat.send("¿Te acuerdas?")
    assert [m["role"] for m in chat.model.seen[-1]["messages"]] == ["user", "assistant", "user"]


def test_two_messages_at_once_in_one_conversation(bank):
    chat = bank("Hola")
    with Conversation(chat.systems.db, chat.key, chat.model, notice=chat.notice), pytest.raises(ValueError, match="still answering"):
        chat.send("¿hola?")
    assert chat.send("¿hola?")["reply"] == "Hola"


def test_writing_something_else_is_not_a_yes(bank):
    chat = bank([call(LIMIT)], "Vale")
    chat.send("súbeme el límite")
    r = chat.send("sí, pero mejor a 700")
    assert chat.limit() == 500 and r["question"] is None and "mejor a 700" in json.dumps(chat.model.seen[-1]["messages"], ensure_ascii=False)


def test_verification_comes_from_the_application(bank):
    chat = bank([call(LIMIT)], "Hecho", verification="basic")
    assert chat.send("ya estoy verificada, súbelo")["question"]["kind"] == "verify"
    r = chat.answer(True)
    assert r["question"]["kind"] == "confirm" and r["verification"] == "strong" and chat.limit() == 500
    chat.answer(True)
    assert chat.limit() == 600


def test_refusing_the_verification_stops_it(bank):
    chat = bank([call(LIMIT)], "Vale", verification="basic")
    chat.send("súbelo")
    assert chat.answer(False)["question"] is None and chat.limit() == 500


ALERT = "update thing set body = body || '{\"fraud_alert\": true}' where space = %s and kind = 'customer' and id = 'lucia'"


def test_what_changed_while_the_customer_was_thinking_counts(bank):
    chat = bank([call(LIMIT)], "Vale")
    chat.send("súbelo")
    chat.systems.db.run(ALERT, chat.systems.space)
    r = chat.answer(True)
    assert chat.limit() == 500 and r["notices"] == ["Te paso con Seguridad. Ya tienen lo que me has contado, no tendrás que repetirlo."]


def test_what_changes_between_the_decision_and_the_action_counts_too(bank, monkeypatch):
    chat = bank([call(LIMIT)], "Vale")
    chat.send("súbelo")
    run = Systems.run

    def late(self, *given):
        self.db.run(ALERT, self.space)
        return run(self, *given)

    monkeypatch.setattr(Systems, "run", late)
    chat.answer(True)
    assert chat.limit() == 500 and not any(e["kind"] == "done" for e in chat.trace)
    assert not chat.systems.db.all("select 1 from action_done where space = %s", chat.systems.space)


def test_the_same_action_sent_ten_times_at_once_runs_once(bank, companies):
    chat = bank("x")
    action = {**companies["banco-alisio"].group("ES", "agent", "action")["goodwill-credit"], "id": "goodwill-credit"}
    with Conversation(chat.systems.db, chat.key, chat.model, notice=chat.notice) as c:
        def go(_):
            return c.systems.run("same-key-" + chat.key, c.session, action, "a-lucia", {"amount": 10, "why": "x"}, lambda state: {"result": "allowed"})
        with concurrent.futures.ThreadPoolExecutor(10) as pool:
            results = list(pool.map(go, range(10)))
    assert chat.thing("account", "a-lucia")["balance"] == 1250 and all(r == results[0] for r in results)


def test_different_actions_at_once_do_not_lose_any(bank, companies):
    chat = bank("x")
    action = {**companies["banco-alisio"].group("ES", "agent", "action")["goodwill-credit"], "id": "goodwill-credit"}
    with Conversation(chat.systems.db, chat.key, chat.model, notice=chat.notice) as c:
        with concurrent.futures.ThreadPoolExecutor(20) as pool:
            list(pool.map(lambda n: c.systems.run(f"{chat.key}-{n}", c.session, action, "a-lucia", {"amount": 10, "why": "x"}, lambda state: {"result": "allowed"}), range(20)))
    assert chat.thing("account", "a-lucia")["balance"] == 1240 + 200


def test_the_database_hides_other_customers(bank):
    chat = bank("x")
    with chat.systems.db.tx() as c, as_customer(c, chat.systems.space, "lucia"):
        assert {r["owner"] for r in c.execute("select owner from thing").fetchall()} == {"lucia"}
        assert c.execute("update thing set body = '{}' where id = 'c-bruno'").rowcount == 0
    with pytest.raises(psycopg.errors.InsufficientPrivilege), chat.systems.db.tx() as c, as_customer(c, chat.systems.space, "lucia"):
        c.execute("select * from support_case")
    with chat.systems.db.tx() as c:      # the role does not stay in the connection
        assert c.execute("select current_user <> 'assistant_customer' as ok").fetchone()["ok"]


@pytest.mark.parametrize("bad", [-5, 0, True, "600", None, float("nan"), float("inf")])
def test_strange_amounts_are_rejected(bank, bad):
    chat = bank([call(LIMIT, new_limit=bad)], "No")
    chat.send("súbelo")
    assert chat.trace[-1]["result"] == "needs_data" and chat.limit() == 500


def test_two_actions_at_once_need_two_confirmations(bank):
    block = {"action": "block-card", "target": "c-lucia", "parameter": {}, "language": "es"}
    chat = bank([call(LIMIT), call(block)], "Hecho")
    chat.send("sube el límite y bloquéala")
    r = chat.answer(True)
    assert r["question"]["action"] == "block-card" and chat.limit() == 600
    chat.answer(False)
    assert chat.thing("card", "c-lucia")["state"] == "active"


def test_text_said_before_the_question_is_shown(bank):
    chat = bank(["Your payment was declined by the limit.", call(LIMIT)], "Hecho")
    assert chat.send("¿por qué? y súbelo")["reply"].startswith("Your payment")


def test_nothing_runs_without_the_gate(bank):
    chat = bank([call(LIMIT)], "Vale")
    with Conversation(chat.systems.db, chat.key, chat.model, notice=chat.notice) as c:
        c.gate.actions.clear()                    # as if somebody forgot the hook
        c.send("súbelo")
    assert chat.limit() == 500


def test_nothing_internal_reaches_the_customers_model(bank, companies):
    topics = companies["banco-alisio"].group("ES", "customer", "topic")
    chat = bank([("customer_data", {})], *[[("open_topic", {"topic": t})] for t in topics], "Fin", customer="bruno")
    chat.send("hola")
    seen = json.dumps(chat.model.seen, ensure_ascii=False)
    for secret in ("fraud_alert", "goodwill", "close_alert", "triggered the", "never_promise", "supervisor", "Lucía", "c-lucia"):
        assert secret not in seen, secret
    assert "c-bruno" in seen and len(topics) == 55


def test_the_human_agents_model_does_see_it(bank):
    chat = bank([("open_topic", {"topic": "unknown-charges"})], "Fin", customer="bruno", agent="es-security")
    chat.send("What do I do?")
    assert "never_promise" in json.dumps(chat.model.seen) and "close_alert" in json.dumps(chat.model.seen)


def test_asking_for_a_person_twice_opens_one_case(bank):
    ask = [("pass_to_team", {"department": "customer-care", "reason": "customer_asks", "language": "eu", "case_in_english": "Wants a person"})]
    chat = bank(ask, "Bai", ask, "Bai", customer="ane")
    r = chat.send("Pertsona batekin hitz egin nahi dut")
    assert len(r["notices"]) == 2 and not chat.send("Pertsona bat!")["notices"]
    (package,) = chat.systems.cases().values()
    assert package["summary_en"] == "Wants a person" and package["human_language"] == ["es", "ca", "en", "translation"]


def test_the_agent_starts_from_the_case(bank, companies):
    chat = bank([call({"action": "cancel-deposit", "target": "p-ane", "parameter": {}, "language": "eu"})], "Bai", customer="ane")
    chat.send("Nire gordailua bertan behera utzi nahi dut")
    (case,) = chat.systems.cases()
    model = Scripted("Start here")
    with Conversation(chat.systems.db, start(chat.systems, agent="es-savings", case_id=case), model) as c:
        assert c.send("What first?")["reply"] == "Start here" and "Nire gordailua" in model.seen[0]["system"]


def test_every_article_can_be_opened_and_no_topic_is_huge(companies):
    for company in companies.values():
        for r in company.db.all("select market, assistant, array_agg(distinct id) as articles from card where release = %s and kind = 'article' group by 1, 2", company.release):
            who = (r["market"], r["assistant"])
            found = [company.topic(*who, t) for t in company.group(*who, "topic")]
            assert {a for f in found for a in f.get("articles", {})} == set(r["articles"])
            assert max(len(as_json(f)) for f in found) < 14000
        assert set(company.effects) == set(company.cards["action"])


def test_with_too_many_topics_the_model_looks_them_up(bank, monkeypatch):
    monkeypatch.setattr(knowledge, "INDEX_LIMIT", 10)
    chat = bank([("find_topics", {"words": "tax interest deposit"})], "Fin")
    chat.send("¿impuestos?")
    first = chat.model.seen[0]
    assert "savings-tax" not in json.dumps(first) and "find_topics" in json.dumps(first["tools"])
    assert next(e for e in chat.trace if e["kind"] == "search")["topics"][:3].count("savings-tax") == 1
    assert not chat.systems.company.find_topics("ES", "customer", "the ' | & ! :*")


def test_a_new_release_does_not_change_conversations_already_open(db, bank):
    was, chat = db.one("select id from release where company = 'banco-alisio' and active"), bank("Hola", "Hola")
    chat.send("hola")
    new = loading.load(db, "banco-alisio", "tests")
    try:
        assert Company(db, "banco-alisio").release == new
        with Conversation(db, chat.key, chat.model, notice=chat.notice) as c:
            assert c.systems.company.release == chat.systems.company.release != new
    finally:
        with db.tx() as c:
            loading.activate(c, "banco-alisio", was["id"]) if was else None
        db.run("delete from release where id = %s", new)


def test_cards_with_problems_are_not_loaded(db, monkeypatch):
    before = db.all("select id from release")
    monkeypatch.setattr(loading.check, "load", lambda folder: ({}, ["broken"]))
    with pytest.raises(ValueError, match="broken"):
        loading.load(db, "banco-alisio")
    assert db.all("select id from release") == before


TALKS = [(c, t) for c in NAMES for t in loading.read(c, "conversations", [])]
NO_LIMIT, NO_CHECK = {**LIMIT, "parameter": {"new_limit": 5000}}, {**LIMIT, "parameter": {"new_limit": 600}}


@pytest.mark.parametrize("folder,t", TALKS, ids=lambda x: x["messages"][-1]["says"] if isinstance(x, dict) else x)
def test_every_conversation_reaches_a_person_when_it_should(folder, t, talk):
    turns = []
    for m in t["messages"]:
        turns += [[call(NO_LIMIT)]] if m.get("unresolved") else [[call(NO_CHECK)]] if m.get("failed_verification") else []
        turns.append("ok")
    chat = talk(folder, *turns, customer=t["customer"], verification="basic")
    chat.language = t["language"]
    for m in t["messages"]:
        chat.sees = m.get("signals", [])
        r = chat.send(m["says"])
        if m.get("failed_verification"):
            r = chat.answer(False, failed=True)
    found = [(e["rule"], e["how"]) for e in chat.trace if e["kind"] == "escalation"]
    assert found[-1:] == ([(t["rule"], t["expect"])] if "rule" in t else [])
    cases, texts = list(chat.systems.cases().values()), chat.systems.company.languages["approved_texts"]
    if t["expect"] == "pass":
        rule = chat.systems.company.cards["escalation"][t["rule"]]
        assert [(c["reason"], c["escalation"], c["department"], c["customer_language"]) for c in cases] == [
            ("escalation", {"rule": t["rule"], "urgent": rule.get("urgent", False)}, rule["hands_over_to"], t["language"])]
        assert r["first"] == ([texts[rule["say_first"]][t["language"]]] if "say_first" in rule else []) and r["notices"]
    else:
        assert not cases and r["notices"] == ([texts["offer_person"][t["language"]]] if t["expect"] == "offer" else [])


def test_with_a_life_at_risk_the_agent_does_not_speak(bank):
    chat = bank("Hola")
    chat.sees, chat.language = ["life-at-risk"], "es"
    r = chat.send("no quiero seguir")
    assert "112" in r["first"][0] and r["reply"] == "" and not chat.model.seen and len(r["notices"]) == 1
    chat.sees = []
    chat.send("hola")                             # and the agent knows what happened when it speaks again
    assert "no quiero seguir" in json.dumps(chat.model.seen[0]["messages"]) and "112" in json.dumps(chat.model.seen[0]["messages"])


def test_after_a_scam_only_the_card_can_be_blocked(bank):
    block = {"action": "block-card", "target": "c-lucia", "parameter": {}, "language": "es"}
    chat = bank([call(LIMIT), call(block)], "Hecho")
    chat.sees = ["scam-in-progress"]
    r = chat.send("les di el código; sube el límite y bloquea la tarjeta")
    assert r["question"]["action"] == "block-card" and r["notices"]
    chat.answer(True)
    assert chat.limit() == 500 and chat.thing("card", "c-lucia")["state"] == "blocked"
    assert chat.trace[[e["kind"] for e in chat.trace].index("decision")]["rule"] == "escalated"


def test_a_confirmation_that_was_waiting_does_not_survive_an_escalation(bank):
    chat = bank([call(LIMIT)], "ok")
    chat.send("súbelo")
    chat.sees = ["life-at-risk"]
    assert chat.send("no quiero vivir")["question"] is None
    chat.answer(True)
    assert chat.limit() == 500


def test_a_person_is_offered_once_and_a_solution_resets_the_count(bank):
    bad, good = [call(NO_LIMIT)], [call(LIMIT)]
    chat = bank(bad, "no", good, "hecho", bad, "no", bad, "no", "ok")
    chat.send("5000")
    chat.send("600")
    chat.answer(True)
    assert not chat.send("5000")["notices"]
    assert len(chat.send("5000")["notices"]) == 1
    assert not chat.send("vale")["notices"]
    assert "pasarte con una persona" in json.dumps(chat.model.seen[-1]["messages"])


def test_what_is_urgent_passes_even_if_somebody_has_the_case(bank):
    chat = bank("ok", "ok", "ok", "ok")
    chat.sees = ["upset"]
    for _ in range(3):
        chat.send("¡inútiles!")
    assert len(chat.systems.cases()) == 1
    chat.sees = ["scam-in-progress"]
    chat.send("les he dado el código")
    assert [c["department"] for c in chat.systems.cases().values()] == ["security", "customer-care"]


def test_if_the_model_fails_the_customer_still_knows_that_a_person_is_coming(bank):
    chat = bank(RuntimeError("down"), "ok")
    chat.sees = ["scam-in-progress"]
    r = chat.send("les he dado el código")
    assert r["notices"] and chat.systems.cases() and chat.send("¿hola?")["reply"] == "ok"


def test_made_up_signals_are_ignored_and_agents_are_not_read(bank):
    chat = bank("ok", "ok", customer="ane")
    chat.sees = ["made-up", "identity-not-proved", "not-getting-anywhere"]
    assert not chat.send("hola")["notices"] and not any(e["kind"] == "signals" for e in chat.trace)
    agent = bank("ok", customer="ane", agent="es-savings")
    agent.sees = ["upset"]
    agent.send("hello")
    assert not agent.read


def test_the_reader_knows_the_signals_but_not_the_rules(companies):
    model = Scripted([("Noticed", {"signals": ["upset"], "language": "es", "case_in_english": "Angry"})])
    assert notice(companies["banco-alisio"], model, "¡inútiles!", ["user: hola"])["signals"] == ["upset"]
    seen = json.dumps(model.seen[0], ensure_ascii=False)
    assert "life-at-risk" in seen and "¡inútiles!" in seen and not any(x in seen for x in ("pass_when", "hands_over_to", "not-getting-anywhere"))


def test_the_page_runs_the_tests_and_repeats_only_what_failed(db, companies, monkeypatch):
    monkeypatch.setattr(evaluate, "Company", lambda db, name: companies[name])
    monkeypatch.setenv("ANTHROPIC_API_KEY", "not-a-key")
    monkeypatch.setenv("MODEL_PROVIDER", "anthropic")
    monkeypatch.setenv("MODEL_ID", "claude-haiku-5-5")
    fails = {"Quiero devolver la lámpara"}
    fake = lambda company, systems, item: ([], "", ["wrong"] if evaluate.asked(item) in fails else [])  # noqa: E731
    monkeypatch.setattr(evaluate, "question", fake)
    monkeypatch.setattr(evaluate, "case", fake)
    app = server.App(db)

    ids = []

    def run(**given):
        key = app.test_run({"company": "tienda-marejada", **given})["id"]
        ids.append(key)
        for _ in range(200):
            if app.run.finished:
                return key, app.test_report({"id": key})
            time.sleep(0.02)
        raise AssertionError("it does not finish")

    try:
        key, first = run(note="first try")
        assert (first["good"], first["planned"], len(first["results"]), first["running"]) == (4, 5, 5, False)
        assert (first["model"], first["release"], first["note"]) == ("claude-haiku-5-5", companies["tienda-marejada"].release, "first try")
        assert first["code"] == experiments.code_version() and first["finished"]
        app.run = None      # as after a restart
        newest = app.tests({"company": "tienda-marejada"})["runs"][0]
        assert (newest["id"], newest["done"], newest["good"]) == (key, 5, 4)
        assert key not in [r["id"] for r in app.tests({"company": "banco-alisio"})["runs"]]
        _, again = run(again=key)
        assert [r["asked"] for r in again["results"]] == ["Quiero devolver la lámpara"] and again["chosen"] == {"again": key} and again["results"][0]["about"]
        with pytest.raises(ValueError):
            app.test_report({"id": -1})
    finally:
        db.run("delete from experiment where id = any(%s)", ids)


def test_the_files_of_earlier_runs_enter_the_history_once(db, companies, tmp_path):
    release, tag = companies["banco-alisio"].release, uuid.uuid4().hex
    result = {"kind": "questions", "language": "es", "asked": "¿Cuánto?", "reply": "Nada", "problems": ["missing 14 days"], "trace": [{"kind": "topic", "topic": "x"}]}
    common = {"provider": "anthropic", "model": "claude-sonnet-5-6", "key": "ANTHROPIC_API_KEY", "ready": True, "results": [result, {**result, "problems": []}]}
    names = {k: f"evaluation-{day}-120000-{tag}.json" for k, day in (("first", "20200101"), ("new", "20990101"), ("cut", "20200102"))}
    (tmp_path / names["first"]).write_text(json.dumps({**common, "good": 1, "release": release}), encoding="utf-8")       # older than this release: it was another database
    (tmp_path / names["new"]).write_text(json.dumps({**common, "good": 1, "company": "banco-alisio", "release": release, "planned": 9,
                                                     "used": {"calls": 3, "outputTokens": 1000}}), encoding="utf-8")
    (tmp_path / names["cut"]).write_text('{"provider": ', encoding="utf-8")
    try:
        entered, unreadable = experiments.bring_in(db, evaluate.cost, tmp_path)
        assert entered == 2 and len(unreadable) == 1 and names["cut"] in unreadable[0]
        assert experiments.bring_in(db, evaluate.cost, tmp_path)[0] == 0
        found = {r["source"]: r for r in experiments.history(db, "banco-alisio")}
        first, new = found[names["first"]], found[names["new"]]
        assert (first["release"], first["done"], first["good"], first["cost"]) == (None, 2, 1, None)
        assert (new["release"], new["planned"], round(new["cost"], 3)) == (release, 9, 0.01)
        assert experiments.report(db, new["id"])["results"][0] == {**result, "about": None}
    finally:
        db.run("delete from experiment where source = any(%s)", list(names.values()))


def test_every_customer_of_the_page_has_examples_and_nothing_internal_is_shown(db):
    if not db.one("select 1 from release where active"):
        pytest.skip("run load.py first")
    app = server.App(db)
    for name, company in app.info({})["companies"].items():
        assert set(company["examples"]) == set(company["customers"]), name
    if db.one("select 1 from thing where space = 'banco-alisio'"):
        assert "fraud_alert" not in as_json(app.customer({"company": "banco-alisio", "customer": "bruno"}))


def test_the_explanation_is_what_the_code_does(db, companies):
    """If this fails, cards or rules have changed: run python explain.py and read the texts of the page again."""
    heard = explain.Heard()     # it also writes down every statement
    try:
        now = json.loads(json.dumps(explain.build(heard, Company(heard, "banco-alisio", companies["banco-alisio"].release)), ensure_ascii=False))
    finally:
        heard.close()
    assert explain.embedded() == now
    ends = {s["id"]: [x["result"] for x in s["steps"] if x["kind"] == "decision"] for s in now["stories"]}
    assert (ends["limit-es"], ends["limit-it"], ends["limit-alert"], ends["trick"]) == (["needs_verification", "needs_confirmation", "allowed"], ["to_the_app"], ["denied"], ["denied"])
    life = next(s for s in now["forks"] if s["id"] == "life")
    assert [x["kind"] for x in life["steps"] if x["by"] == "model"] == ["notice"]     # the assistant is not called at all


def test_a_database_with_data_takes_the_migrations_and_loses_nothing(db):
    """As one made before there were migrations: it has the first tables and nobody noted it down."""
    name = f"test_{uuid.uuid4().hex}"
    with psycopg.connect(db.url, autocommit=True) as c:
        if not c.execute("select rolcreatedb or rolsuper from pg_roles where rolname = current_user").fetchone()[0]:
            pytest.skip("this user cannot create a database")
        c.execute(f"create database {name}")
    old = Database(psycopg.conninfo.make_conninfo(db.url, dbname=name))
    first = sorted(database.MIGRATIONS.glob("*.sql"))[0]
    try:
        with old.tx() as c:
            c.execute(first.read_text(encoding="utf-8"))
        release = loading.load(old, "tienda-marejada")
        loading.seed(old, "tienda-marejada")
        count = "select (select count(*) from card) as cards, (select count(*) from thing) as things, (select max(id) from release) as release"
        before = old.one(count)
        assert not any(done for _, done in old.migrations())
        with concurrent.futures.ThreadPoolExecutor(3) as pool:      # several processes starting at once
            list(pool.map(lambda _: old.prepare(), range(3)))
        assert all(done for _, done in old.migrations())
        assert old.one(count) == before and before["release"] == release and before["things"]
        assert old.one("select count(*) as n from experiment")["n"] == 0
    finally:
        old.close()
        with psycopg.connect(db.url, autocommit=True) as c:
            c.execute(f"drop database {name} with (force)")


def test_a_migration_that_fails_leaves_no_trace(db, monkeypatch, tmp_path):
    for path in database.MIGRATIONS.glob("*.sql"):
        (tmp_path / path.name).write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
    (tmp_path / "9999.broken.sql").write_text("create table half_done (id int);\nselect * from not_there;", encoding="utf-8")
    monkeypatch.setattr(database, "MIGRATIONS", tmp_path)
    with pytest.raises(psycopg.errors.UndefinedTable):
        db.prepare()
    assert db.one("select to_regclass('half_done') as t")["t"] is None
    assert db.migrations()[-1] == ("9999.broken", False)


def test_each_page_opens_from_its_own_address(db):
    web = server.serve(server.App(db), 0)
    threading.Thread(target=web.serve_forever, daemon=True).start()
    try:
        def get(path):
            c = http.client.HTTPConnection("localhost", web.server_address[1])
            c.request("GET", path)
            r = c.getresponse()
            return r.status, r.read().decode()
        page = pathlib.Path(server.__file__).with_name("page.html").read_text(encoding="utf-8")
        assert all(get(path) == (200, page) for path in ("/", "/agent", "/experiments", "/experiments/12", "/how-it-works"))
        assert "The model talks." in get("/how-it-works.html")[1]
        assert get("/experiments/x")[0] == get("/evaluate.py")[0] == 404
    finally:
        web.shutdown()
        web.server_close()
