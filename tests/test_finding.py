"""Which topic the assistant opens first: how it is measured, the phrases, the table and who may do what. No real model is called."""
import json
import threading
import time

import pytest
from scripted import Scripted

import evaluate
import items
import server
from assistant import loading
from assistant.agents import build
from assistant.chat import Conversation, start
from assistant.knowledge import Company
from assistant.systems import Systems
from desk import api, drafts, finding, runs
from desk.errors import Mistake

BANK, SHOP = "banco-de-pruebas", "tienda-marejada"
FEES = "account-fees"
WRITES = ("support_case", "action_done", "to_sign", "conversation", "snapshot", "thing", "event")


def open_(*topics):
    return [("open_topic", {"topic": t}) for t in topics]


@pytest.fixture
def key(monkeypatch):
    for name, value in (("ANTHROPIC_API_KEY", "not-a-key"), ("MODEL_PROVIDER", "anthropic")):
        monkeypatch.setenv(name, value)
    monkeypatch.delenv("MODEL_ID", raising=False)


@pytest.fixture
def desk(db, published, key):
    """What the page can ask, as anybody of the staff, with no phrases at the beginning. At the end everything is as it was."""
    last = {t: db.one(f"select coalesce(max(id), 0) as n from {t}")["n"] for t in ("draft", "phrase", "finding_run")}
    before = db.all("select id, state from phrase where state <> 'removed'")
    db.run("update phrase set state = 'removed'")

    def ask(name, /, who="marta", company=BANK, status=200, **given):
        got, reply = api.answer(db, name, who, json.dumps({"company": company, **given}))
        assert got == status, reply
        return reply
    yield ask
    until(lambda: not runs.busy())
    db.run("delete from finding_run where id > %s", last["finding_run"])
    db.run("delete from phrase where id > %s", last["phrase"])
    for p in before:
        db.run("update phrase set state = %s where id = %s", p["state"], p["id"])
    db.run("delete from release where draft > %s", last["draft"])
    db.run("delete from draft where id > %s", last["draft"])


def until(ready):
    end = time.time() + 20
    while not ready():
        assert time.time() < end, "it does not finish"
        time.sleep(0.02)


@pytest.fixture
def says(monkeypatch):
    """What the stand-in answers to each phrase: a list of turns, or an exception. The model of each conversation is kept in `says.models`."""
    class Says(dict):
        models = []

    says = Says()

    class ByPhrase(Scripted):
        async def stream(self, messages, *given, **named):
            if len(self.seen) == 0:
                asked = next(b["text"] for b in messages[0]["content"] if "text" in b)
                self.turns = list(says.get(asked, ["ok"]))
            async for event in super().stream(messages, *given, **named):
                yield event

    def make(model=None):
        says.models.append(ByPhrase())
        return says.models[-1]
    says.models = []
    monkeypatch.setattr(evaluate, "make_model", make)
    return says


def add(desk, *lines, topic=FEES, market="ES", language="es", **more):
    return desk("phrase_add", topic=topic, market=market, language=language, text="\n".join(lines), **more)


def run_it(desk, status=200, **given):
    desk("finding_run", status=status, **given)
    until(lambda: not runs.busy())


def row(table, topic=FEES):
    return next(r for r in table["rows"] if r["id"] == topic)


def others(desk, n=3):
    return [r["id"] for r in desk("finding_table")["rows"] if r["id"] != FEES][:n]


# ---- 1: what counts as right

def test_the_result_of_each_way_of_opening(db, desk, says):
    a, b, c = others(desk)
    says.update({"expected": [open_(FEES)], "another": [open_(a)], "two": [open_(a, FEES)], "three": [open_(FEES, a, b)], "none": ["No idea"],
                 "after reading": [[("customer_data", {})], open_(FEES)], "same twice": [open_(FEES, FEES, a)], "not a topic": [open_("nothing"), open_(FEES)],
                 "never": [[("customer_data", {})]] * 6, "at the fourth": [*[[("customer_data", {})]] * 3, open_(FEES)], "at the fifth": [*[[("customer_data", {})]] * 4, open_(FEES)]})
    add(desk, *says)
    run_it(desk, scope={"topic": FEES})
    got = {p["text"]: p["result"] for p in desk("finding_topic", topic=FEES)["phrases"]}
    assert {k: r["verdict"] for k, r in got.items()} == {
        "expected": "right", "another": "wrong", "two": "right", "three": "many", "none": "none", "after reading": "right", "same twice": "right", "not a topic": "right",
        "never": "none", "at the fourth": "right", "at the fifth": "none"}
    calls = {r["text"]: r["calls"] for r in db.all("select text, calls from finding_result where run = (select max(id) from finding_run)")}
    assert (calls["expected"], calls["after reading"], calls["never"], calls["none"], calls["at the fifth"]) == (1, 2, 4, 1, 4)
    assert [t["id"] for t in got["two"]["opened"]] == [a, FEES]
    r = row(desk("finding_table"))
    assert (r["right"], r["tested"], r["many"], r["none"], r["instead"]["id"], r["instead"]["n"]) == (6, 11, 1, 3, a, 1)
    assert [p["result"]["verdict"] for p in desk("finding_topic", topic=FEES)["phrases"]][-6:] == ["right"] * 6      # those that fail go first


# ---- 2: nothing else happens

def test_a_run_answers_nothing_and_does_nothing(db, desk, says, published):
    action = next(iter(Company(db, BANK).cards["action"])).replace("-", "_")
    tools = [[(action, {"target": "x", "language": "es", "case_in_english": "x", "in_customer_words": "x"}),
              ("pass_to_team", {"department": "accounts", "reason": "customer_asks", "language": "es", "case_in_english": "x"})], open_(FEES)]
    says.update({"do it": tools, "at once": [[*tools[0], *open_(FEES)]]})
    add(desk, *says)
    count = lambda: {t: db.one(f"select count(*) as n from {t}")["n"] for t in WRITES}  # noqa: E731
    before = count()
    run_it(desk, scope={"topic": FEES})
    assert count() == before
    assert (row(desk("finding_table"))["right"], len(says.models)) == (2, 2)
    seen = [m for x in says.models for m in x.seen]
    assert len(seen) == 3 and "This cannot be done right now." in json.dumps(seen)     # the action got an answer, and nothing was called after opening


def test_every_action_is_kept_away_from_the_gate(db, companies):
    """Those of every market, with a real target: none leaves anything to sign, no case and no change."""
    company, space = companies[BANK], "test-finding"
    loading.seed(db, BANK, space)
    try:
        systems, who = Systems(db, company, space), finding.customers(BANK)
        assert set(who) == set(company.info["markets"])
        was = db.all("select * from thing where space = %s order by kind, id", space)
        for market, customer in who.items():
            things = systems.customer_things(customer)
            calls = [(k.replace("-", "_"), {"target": next(iter(things.get(a["target"], {"x": 0}))), "language": "es", "case_in_english": "x", "in_customer_words": "x"}) for k, a in company.cards["action"].items()
                     if market in a.get("markets", [market]) and a.get("only", "customer") == "customer"]
            assert calls
            assert finding.first_topics(company, systems, market, customer, "x", Scripted(calls, "ok")) == ([], 2)
        assert db.all("select * from thing where space = %s order by kind, id", space) == was
        for table in ("support_case", "action_done", "to_sign", "event", "conversation"):
            assert not db.one(f"select 1 from {table} where space = %s limit 1", space), table
        assert not db.one("select 1 from snapshot where key like 'session/finding-%%' limit 1")
    finally:
        loading.clear(db, space)


# ---- 3: the same assistant as in the chat

@pytest.mark.parametrize("name", [BANK, SHOP])
def test_the_prompt_and_the_tools_are_those_of_the_chat(db, companies, name):
    company, space = companies[name], "test-finding"
    loading.seed(db, name, space)
    try:
        systems = Systems(db, company, space)
        for market, customer in finding.customers(name).items():
            chat, test = Scripted("ok"), Scripted("ok")
            with Conversation(db, start(systems, customer), chat, notice=lambda *_: {"signals": [], "language": company.info["markets"][market]["main"], "case_in_english": ""}) as c:
                c.send("Hola")
            finding.first_topics(company, systems, market, customer, "Hola", test)
            assert chat.seen == test.seen and chat.seen[0]["system"] and chat.seen[0]["tools"], market
    finally:
        loading.clear(db, space)


def test_the_chat_does_not_stop_when_it_opens_a_topic(db, companies):
    """What stops the test is added from outside: the agent that `build` makes goes on."""
    company, space = companies[BANK], "test-finding"
    loading.seed(db, BANK, space)
    try:
        systems, model = Systems(db, company, space), Scripted(open_(FEES), "It costs 5 €")
        with Conversation(db, start(systems, finding.customers(BANK)["ES"]), model, notice=lambda *_: {"signals": [], "language": "es", "case_in_english": ""}) as c:
            assert c.send("Hola")["reply"] == "It costs 5 €"
        assert build.__code__.co_varnames[:build.__code__.co_argcount] == ("company", "systems", "session", "tell", "model", "case")
    finally:
        loading.clear(db, space)


# ---- 4 and 5: what is expected, in each content and country

def test_moving_an_article_in_a_draft_changes_what_its_phrases_expect_there(db, desk, says, published):
    article = db.one("select id, body from source_card where release = %s and kind = 'article' and topic = %s and not body ? 'markets' limit 1", published[BANK], FEES)
    to = next(k for k in others(desk, 60) if db.one("select 1 from source_card where release = %s and kind = 'topic' and id = %s and department = 'accounts'", published[BANK], k))
    says["moved"] = [open_(FEES)]
    add(desk, "moved", article=article["id"])
    id = desk("draft_open", kind="article", card=article["id"])["id"]
    db.run("insert into draft_edit (draft, kind, card, op, body, before, by) values (%s, 'article', %s, 'put', %s, %s, 'marta')", id, article["id"],
           finding.as_jsonb({**article["body"], "topic": to}), finding.as_jsonb(article["body"]))
    run_it(desk, scope={"topic": FEES})
    run_it(desk, scope={"topic": to}, draft=id)
    assert row(desk("finding_table"))["right"] == 1 and row(desk("finding_table"), to)["phrases"] == 0
    there = desk("finding_table", draft=id)
    assert (row(there, to)["right"], row(there, to)["tested"], row(there)["phrases"], row(there, to)["instead"]["id"]) == (0, 1, 0, FEES)
    run = db.one("select * from finding_run order by id desc limit 1")
    assert (run["draft"], run["revision"], run["release_label"]) == (id, 0, there["label"]) and there["label"].startswith("Draft: ")
    # the draft changes: its test release goes, and the run stays with its name
    db.run("update draft set revision = 1 where id = %s", id)
    drafts.release_for(db, id)
    after = db.one("select * from finding_run where id = %s", run["id"])
    assert after["release"] is None and after["release_label"] == run["release_label"]
    assert row(desk("finding_table", draft=id), to)["tested"] == 0
    assert db.one("select line, map from finding_seen where run = %s and topic = %s", run["id"], to)


def test_a_phrase_where_its_article_does_not_exist_is_not_run(db, desk, says, published):
    a = db.one("""select id, topic from source_card where release = %s and kind = 'article' and not body->'markets' ? 'IE' and body->'markets' ? 'ES' limit 1""", published[BANK])
    says.update({"here": [open_(a["topic"])], "there": [open_(a["topic"])]})
    add(desk, "here", topic=a["topic"], article=a["id"])
    add(desk, "there", topic=a["topic"], article=a["id"], market="IE", language="en")
    run_it(desk, scope={"topic": a["topic"]})
    r = row(desk("finding_table"), a["topic"])
    assert (r["right"], r["tested"], r["phrases"]) == (1, 1, 1) and r["not_run"] == [{"n": 1, "why": "Its article does not exist in Ireland."}]
    assert db.one("select planned from finding_run order by id desc limit 1")["planned"] == 1 and len(says.models) == 1
    assert [p["reason"] for p in desk("finding_topic", topic=a["topic"])["phrases"]] == [None, "Its article does not exist in Ireland."]


# ---- 6, 7 and 8

def test_stopping_keeps_what_was_done(db, desk, says, monkeypatch):
    go, lines = threading.Event(), [f"phrase {'abcdefghij'[n]}" for n in range(10)]
    says.update({x: [open_(FEES)] for x in lines})
    real = finding.first_topics

    def slow(*given):
        assert go.wait(10)
        return real(*given)
    monkeypatch.setattr(finding, "first_topics", slow)
    add(desk, *lines)
    desk("finding_run", scope={"topic": FEES})
    table = desk("finding_table")
    assert table["run"]["running"] and table["busy"] and table["run"]["planned"] == 10
    assert "already running" in desk("finding_run", status=400, scope={"topic": FEES})["error"]
    with pytest.raises(Mistake, match="already running"):
        server.App(db).test_run({"company": BANK, "limit": 1})      # they share the key and its limits
    assert desk("finding_table", company=SHOP, who=shop_person(db))["run"] is None
    desk("finding_stop")
    assert desk("finding_table")["run"]["stopping"]
    go.set()
    until(lambda: not runs.busy())
    run = desk("finding_table")["run"]
    assert 0 < run["done"] < 10 and run["planned"] == 10 and not run["running"] and run["of"]
    assert row(desk("finding_table"))["right"] == run["done"]


def shop_person(db):
    return db.one("select person from permission where company = %s and key <> 'audit' limit 1", SHOP)["person"]


def test_a_failure_of_the_provider_is_not_a_wrong_answer(db, desk, says):
    says.update({"fails": [RuntimeError("overloaded")], "good": [open_(FEES)]})
    add(desk, *says)
    run_it(desk, scope={"topic": FEES})
    table = desk("finding_table")
    assert (row(table)["right"], row(table)["tested"], row(table)["errors"], row(table)["do"], table["errors"]) == (1, 1, 1, None, 1)
    says["fails"], says["good"] = [open_(FEES)], [RuntimeError("overloaded")]
    run_it(desk, scope={"topic": FEES})      # a failure does not hide a result that there was
    assert (row(desk("finding_table"))["right"], row(desk("finding_table"))["errors"]) == (2, 0)


def test_results_of_two_models_are_not_mixed(db, desk, says, monkeypatch):
    a, = others(desk, 1)
    says.update({"one": [open_(FEES)], "two": [open_(FEES)]})
    add(desk, "one", "two")
    run_it(desk, scope={"topic": FEES})
    first = desk("finding_table")
    assert first["model"] == "claude-sonnet-5-6" and row(first)["right"] == 2 and first["each"] == pytest.approx((2 + 10) / 1e6)
    monkeypatch.setenv("MODEL_ID", "claude-haiku-5-5")
    assert desk("finding_table")["model"] == "claude-sonnet-5-6" and desk("finding_table")["each"] is None      # no price until this one has run
    says["one"] = [open_(a)]
    db.run("update phrase set state = 'removed' where text = 'two'")
    run_it(desk, scope={"topic": FEES})
    db.run("update phrase set state = 'kept' where text = 'two'")
    second = desk("finding_table")
    assert second["model"] == "claude-haiku-5-5" and (row(second)["right"], row(second)["tested"], row(second)["phrases"]) == (0, 1, 2)


# ---- The table

def test_the_order_the_word_and_what_to_do(db, desk, says, published):
    c = Company(db, BANK)
    topics = c.group("ES", "customer", "topic")
    near = "cash-machines" if "cash-machines" in topics else others(desk, 1)[0]
    word = next(w for w in finding._split(topics[near]["name"]) if len(w) > 4)
    says.update({f"about {word} please": [open_(near)], "good": [open_(FEES)], "fine": [open_(near)]})
    add(desk, f"about {word} please", "good")
    add(desk, "fine", topic=near)
    run_it(desk, scope={})
    table = desk("finding_table")
    assert [r["id"] for r in table["rows"][:2]] == [FEES, near] and not table["rows"][2]["tested"]
    r = row(table)
    assert (r["word"], r["do"], r["instead"]["id"], r["change"]) == (word, "apart", near, {"kind": "topic", "card": FEES})
    assert row(table, near)["do"] is None and row(table, near)["word"] is None
    assert (table["right"], table["tested"], table["phrases"]) == (2, 3, 3)
    detail = desk("finding_topic", topic=FEES)
    assert [x["line"] for x in detail["sees"]["lines"]] == [Company.map_line(k, topics[k]) for k in (FEES, near)] and detail["word"] == word


def test_what_was_corrected_or_removed_does_not_count_and_history_stays(db, desk, says):
    says.update({"first": [open_(FEES)], "second": [open_(FEES)]})
    add(desk, "first", "second")
    run_it(desk, scope={"topic": FEES})
    ids = {p["text"]: p["id"] for p in desk("finding_topic", topic=FEES)["phrases"]}
    desk("phrase_set", id=ids["first"], state="kept", text="corrected")
    desk("phrase_set", id=ids["second"], state="removed")
    r = row(desk("finding_table"))
    assert (r["tested"], r["phrases"]) == (0, 1)
    assert {x["text"] for x in db.all("select text from finding_result where run = (select max(id) from finding_run)")} == {"first", "second"}


# ---- The phrases

def test_adding_several_at_once(db, desk):
    assert add(desk, "¿Cuánto cuesta?", "", "  Otra   cosa ", "¿cuánto cuesta?") == {"added": 2, "already": 0}
    assert add(desk, "Otra cosa", "Una más") == {"added": 1, "already": 1}
    assert add(desk, "Otra cosa", market="IE", language="en")["added"] == 1       # in another country it is another phrase
    p = desk("finding_topic", topic=FEES)
    assert [x["text"] for x in p["phrases"]] == ["¿Cuánto cuesta?", "Otra cosa", "Una más", "Otra cosa"] and p["ready"] == 4
    for wrong, field in (({"text": " "}, "text"), ({"text": "a" * 301}, "text"), ({"language": "xx"}, "language"), ({"market": "XX"}, "market"), ({"topic": "nothing"}, "topic"), ({"article": "nothing"}, "article"),
                         ({"text": 3}, "text"), ({"text": "\n".join(map(str, range(51)))}, "text")):
        reply = desk("phrase_add", status=400, **{"topic": FEES, "market": "ES", "language": "es", "text": "x", **wrong})
        assert reply["field"] == field, wrong


@pytest.mark.parametrize("text, what", [("Soy ana.lopez@example.com, ayuda", "an email"), ("Mi cuenta es ES91 2100 0418 4502 0005 1332", "an IBAN"), ("es9121000418450200051332", "an IBAN"),
                                        ("llamadme al 600 123 456", "a long number"), ("tarjeta 4111-1111-1111-1111", "a long number")])
def test_personal_data_is_refused(db, desk, text, what):
    reply = add_refused(desk, f"Una buena\n{text}")
    assert what in reply["error"] and reply["field"] == "text"
    assert desk("finding_topic", topic=FEES)["phrases"] == []


def add_refused(desk, text):
    return desk("phrase_add", status=400, topic=FEES, market="ES", language="es", text=text)


@pytest.mark.parametrize("text", ["Me han cobrado 1.250.000 € dos veces", "Desde el 12/03/2026 no puedo", "Quiero pasar de 600 a 1000", "¿El 24/7 es de verdad?"])
def test_ordinary_figures_are_not_personal_data(text):
    assert finding.personal(text) is None


def test_two_people_with_the_same_phrase(db, desk):
    add(desk, "one", "two")
    p = desk("finding_topic", topic=FEES)["phrases"][0]
    was = {"text": "one", "state": "kept"}
    desk("phrase_set", id=p["id"], state="kept", text="better", was=was)
    assert desk("phrase_set", status=409, id=p["id"], state="removed", was=was)["now"] == {"text": "better", "state": "kept"}
    assert "already there" in desk("phrase_set", status=400, id=p["id"], state="kept", text="TWO")["error"]
    assert "no such phrase" in desk("phrase_set", status=400, who=shop_person(db), company=SHOP, id=p["id"], state="removed")["error"]      # it is another company's
    desk("phrase_set", status=400, id=p["id"], state="suggested")
    desk("phrase_set", status=400, id=p["id"], state="kept", text="call 600123456")
    record = [r["what"] for r in db.all("select what from record where about_kind = 'topic' and about_id = %s order by id desc limit 2", FEES)]
    assert record == ["corrected a phrase", "added phrases"]


def test_the_test_questions_enter_by_themselves(db, desk, monkeypatch):
    db.run("delete from phrase p where origin = 'question' and not exists (select 1 from finding_result where phrase = p.id)")
    items.seed(db, BANK)
    asked = [q for kind, q in items.current(db, BANK) if kind == "questions" and q.get("card")]
    mine = "select * from phrase where company = %s and origin = 'question' and state = 'kept' order by id"
    try:
        finding.questions(db, BANK)
        first = db.all(mine, BANK)
        assert first and {(p["market"], p["text"], p["article"]) for p in first} <= {(q["market"], q["asks"], q["card"]) for q in asked}
        assert "correct" in desk("phrase_set", status=400, id=first[0]["id"], state="kept", text="other")["error"]
        desk("phrase_set", id=first[0]["id"], state="removed")
        finding.questions(db, BANK)
        assert [p["id"] for p in db.all(mine, BANK)] == [p["id"] for p in first[1:]]       # what a person removed stays removed
        current, all_ = items.current, items.current(db, BANK)
        less = [(kind, {**q, "reserved": q.get("asks") == first[2]["text"]}) for kind, q in all_ if q.get("asks") != first[1]["text"]]
        monkeypatch.setattr(items, "current", lambda *_: less)
        finding.questions(db, BANK)
        assert not {first[1]["id"], first[2]["id"]} & {p["id"] for p in db.all(mine, BANK)}      # one is not there any more and the other is reserved
        monkeypatch.setattr(items, "current", current)
        finding.questions(db, BANK)
        assert len(db.all(mine, BANK)) == len(first) - 1
    finally:
        db.run("delete from phrase where origin = 'question' and by = 'marta'")
        finding.questions(db, BANK)


# ---- Those that the model writes

def test_the_model_suggests_and_a_person_decides(db, desk, says, monkeypatch, published):
    c = Company(db, BANK)
    ids = [r["id"] for r in db.all("select id from card where release = %s and market = 'ES' and assistant = 'customer' and kind = 'article' and topic = %s order by id", c.release, FEES)]
    covers = c.group("ES", "customer", "topic")[FEES]["covers"]
    good = [{"article": ids[0], "market": "ES", "language": "es", "text": "me cobráis demasiado"}, {"article": ids[1], "market": "ES", "language": "ca", "text": "què em cobreu?"}]
    bad = [{"article": "nothing", "market": "ES", "language": "es", "text": "a"}, {"article": ids[0], "market": "DE", "language": "es", "text": "b"}, {"article": ids[0], "market": "ES", "language": "xx", "text": "c"},
           {"article": ids[0], "market": "ES", "language": "en", "text": f"I ask about {covers}"[:290]}, {"article": ids[0], "market": "ES", "language": "gl", "text": "chamade ao 600123456"},
           {"article": ids[0], "market": "ES", "language": "es", "text": "Me cobráis demasiado"}, {"article": ids[0], "market": "ES", "language": "es", "text": "una tercera en español"}]
    model = Scripted([("Phrases", {"phrases": good + bad})])
    monkeypatch.setattr(evaluate, "make_model", lambda name=None: model)
    assert desk("finding_topic", topic=FEES)["write"] == {"n": 18, "cost": None}      # two for each of the nine languages
    assert desk("phrase_suggest", topic=FEES)["added"] == 2
    page = desk("finding_topic", topic=FEES)
    assert [p["text"] for p in page["suggested"]] == ["me cobráis demasiado", "què em cobreu?"] and page["phrases"] == [] and page["ready"] == 0
    assert page["write"]["cost"] == pytest.approx((2 + 10) / 1e6)
    assert "no phrases" in desk("finding_run", status=400, scope={"topic": FEES})["error"]       # suggested ones do not count
    first = page["suggested"][0]["id"]
    desk("phrase_set", id=first, state="removed")
    desk("phrase_set", id=first, state="suggested")      # undone: nobody has kept it yet
    assert len(desk("finding_topic", topic=FEES)["suggested"]) == 2
    desk("phrase_set", id=first, state="kept")
    desk("phrase_set", status=400, id=first, state="suggested")
    desk("phrase_set", id=page["suggested"][1]["id"], state="kept", text="què val?")
    assert [p["text"] for p in desk("finding_topic", topic=FEES)["phrases"]] == ["me cobráis demasiado", "què val?"]


def test_if_the_model_fails_nothing_is_saved(db, desk, says, monkeypatch):
    for turn in (RuntimeError("down"), [("Phrases", {"phrases": []})]):
        monkeypatch.setattr(evaluate, "make_model", lambda name=None, turn=turn: Scripted(turn))
        assert "Try again" in desk("phrase_suggest", status=400, topic=FEES)["error"]
    assert desk("finding_topic", topic=FEES)["suggested"] == []


# ---- Who may, and other companies

def test_reading_is_for_everybody_and_the_rest_for_whoever_proposes(db, desk, says):
    add(desk, "one")
    id = desk("finding_topic", topic=FEES)["phrases"][0]["id"]
    for who in ("claire", "carmen", "iker", "andres"):      # audit, care, access and risk, who only proposes policies
        assert desk("finding_table", who=who)["can"] is False and desk("finding_topic", who=who, topic=FEES)["can"] is False
        for name, given in (("finding_run", {"scope": {}}), ("finding_stop", {}), ("phrase_suggest", {"topic": FEES}), ("phrase_set", {"id": id, "state": "removed"}),
                            ("phrase_add", {"topic": FEES, "market": "ES", "language": "es", "text": "x"})):
            desk(name, who=who, status=403, **given)
    assert says.models == []
    assert desk("finding_table", who="lena")["can"]
    joana = desk("finding_topic", who="joana", topic=FEES)      # only Portugal
    assert joana["can"] and joana["allowed"] == ["PT"] and joana["place"] == "PT" and joana["write"]["n"] == 4 and joana["topic"]["change"] is None and not joana["phrases"][0]["change"]
    desk("phrase_add", who="joana", status=403, topic=FEES, market="ES", language="es", text="x")
    desk("phrase_set", who="joana", status=403, id=id, state="removed")
    desk("phrase_add", who="joana", topic=FEES, market="PT", language="pt", text="x")


def test_a_small_company_without_topics(db, desk, says):
    who = next(r["person"] for r in db.all("select person from permission where company = %s and key = 'owner'", SHOP))
    table = desk("finding_table", company=SHOP, who=who)
    assert table["rows"] and table["topics"] == len(table["rows"]) and not table["run"]
    id = table["rows"][0]["id"]
    says["x"] = [open_(id)]
    desk("phrase_add", company=SHOP, who=who, topic=id, market="ES", language="es", text="x")
    run_it(desk, company=SHOP, who=who, scope={})
    assert row(desk("finding_table", company=SHOP, who=who), id)["right"] == 1
    assert row(desk("finding_table", company=SHOP, who=who), id)["change"] == {"kind": "concept", "card": id}


def test_what_the_page_may_not_ask(db, desk, says, monkeypatch, published):
    add(desk, "one")
    for given in ({"scope": 3}, {"scope": {"topic": FEES, "department": "accounts"}}, {"scope": {"topic": "nothing"}}, {"scope": {"department": "nothing"}}, {"scope": {"other": "x"}}, {"scope": {"topic": 3}},
                  {"scope": {}, "release": published[SHOP]}, {"scope": {}, "release": "1"}, {"scope": {}, "draft": 10**9}):
        desk("finding_run", status=400, **given)
    desk("finding_topic", status=400, topic="nothing")
    monkeypatch.delenv("ANTHROPIC_API_KEY")
    assert "ANTHROPIC_API_KEY is not set" in desk("finding_run", status=400, scope={})["error"]
    assert "ANTHROPIC_API_KEY is not set" in desk("phrase_suggest", status=400, topic=FEES)["error"]
    assert not desk("finding_table")["engine"]["ready"] and says.models == []


def test_with_too_many_topics_to_list_it_looks_for_them_first(db, desk, says, monkeypatch):
    monkeypatch.setattr("assistant.knowledge.INDEX_LIMIT", 10)
    finding.release_of.cache_clear()
    says["x"] = [[("find_topics", {"words": "fee"})], open_(FEES)]
    add(desk, "x")
    try:
        run_it(desk, scope={"topic": FEES})
        page = desk("finding_topic", topic=FEES)
        assert page["right"] == 1 and page["sees"]["listed"] is False and len(says.models[0].seen) == 2
    finally:
        finding.release_of.cache_clear()
