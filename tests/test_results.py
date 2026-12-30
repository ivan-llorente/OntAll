"""What the results of the experiments mean: outcomes, repetitions and versions of the tests. No real model is called."""
import concurrent.futures
import copy
import time
import types
import uuid

import psycopg
import pytest
from scripted import Scripted

import evaluate
import experiments
import items
import server
from assistant import db as database
from assistant import loading
from assistant.db import Database
from assistant.settings import setting
from knowledge import check

SHOP, BANK = "tienda-marejada", "banco-de-pruebas"
LAMP = "request-return-es-es"


@pytest.fixture
def tests(db):
    """Lets a test change the prepared questions, and leaves them as they were."""
    before = db.all("select * from test_item")
    yield lambda company=SHOP: {x["id"]: x for _, x in items.current(db, company)}
    with db.tx() as c, c.cursor() as cur:
        cur.execute("delete from test_item")
        cur.executemany(f"insert into test_item ({', '.join(before[0])}) values ({', '.join(['%s'] * len(before[0]))})",
                        [[database.as_jsonb(v) if k in ("body", "examples") else v for k, v in r.items()] for r in before])


@pytest.fixture
def run(db, published, monkeypatch):
    """Runs the tests of the shop with what `answers` says of each one: for each attempt, its problems or an error."""
    for name, value in (("ANTHROPIC_API_KEY", "not-a-key"), ("MODEL_PROVIDER", "anthropic"), ("MODEL_ID", "claude-sonnet-5-6")):
        monkeypatch.setenv(name, value)
    monkeypatch.setattr(evaluate, "WAITS", (0, 0))
    one = types.SimpleNamespace(futures=types.SimpleNamespace(ThreadPoolExecutor=lambda _: concurrent.futures.ThreadPoolExecutor(1)))
    monkeypatch.setattr(evaluate, "concurrent", one)      # one after another, so that each attempt gets its own answer
    app, ids = server.App(db), []

    def go(answers=None, company=SHOP, during=lambda: None, **given):
        answers, asked = copy.deepcopy(answers or {}), []

        def check_(company, systems, item, model):
            asked.append(item["id"])
            during()
            turns = answers.get(item["id"])
            found = turns.pop(0) if turns else []
            if isinstance(found, Exception):
                raise found
            return [], "", found
        for name in ("question", "case", "conversation"):
            monkeypatch.setattr(evaluate, name, check_)
        ids.append(app.test_run({"company": company, **given})["id"])
        end = time.time() + 20
        while not app.run.finished:
            assert time.time() < end, "it does not finish"
            time.sleep(0.01)
        return {**app.test_report({"id": ids[-1]}), "asked": asked}
    go.app = app
    yield go
    db.run("delete from experiment where id = any(%s)", ids)


def of(report, key):
    return [r for r in report["results"] if r["item"] == key]


WRONG = [{"kind": "missing", "what": "14 days"}]


def test_an_error_is_tried_again_and_is_not_a_failure(run):
    down = ConnectionError("down")
    r = run({LAMP: [down, []], "when-refunded-es-es": [down, down, down]})
    back, (lost,) = of(r, LAMP), of(r, "when-refunded-es-es")
    assert [(x["attempt"], x["outcome"], x["problems"]) for x in back] == [(1, "pass", [])] and back[0]["trace"] == [{"kind": "error", "error": "ConnectionError: down"}]
    assert (lost["outcome"], lost["problems"]) == ("error", [{"kind": "error", "what": "ConnectionError: down"}]) and r["asked"].count("when-refunded-es-es") == 3
    assert (r["tried"], r["done"], r["good"], r["errors"], r["not_checked"]) == (5, 4, 4, 1, 0) and r["finished"]
    assert evaluate.summary(r) == "4 of 4 as expected. No answer came in 1"


def test_after_an_error_the_answer_counts_as_the_first_attempt(run):
    r = run({LAMP: [TimeoutError(), WRONG, [], TimeoutError(), TimeoutError(), TimeoutError(), WRONG]})
    assert [(x["attempt"], x["outcome"]) for x in of(r, LAMP)] == [(1, "fail"), (2, "pass"), (3, "error"), (4, "fail"), (5, "pass"), (6, "pass")]


def test_a_failure_is_repeated_and_every_attempt_is_kept(run, db):
    r = run({LAMP: [WRONG, [], WRONG, [], WRONG, WRONG], "request-return-pt-pt": [WRONG] * 6})
    sometimes, always = of(r, LAMP), of(r, "request-return-pt-pt")
    assert r["repeat"] == setting(db, SHOP, "tests.repeat_failure") == 5
    assert [x["outcome"] for x in sometimes] == ["fail", "pass", "fail", "pass", "fail", "fail"] and [x["attempt"] for x in sometimes] == [1, 2, 3, 4, 5, 6]
    assert len({x["position"] for x in sometimes}) == 1 and {x["outcome"] for x in always} == {"fail"} and len(always) == 6
    assert (r["planned"], r["tried"], r["done"], r["good"], r["talks"]) == (5, 5, 5, 3, 15)      # it counts tests, not attempts
    assert evaluate.summary(r) == "3 of 5 as expected, and 1 of the other 2 always fails"
    assert all(len(of(r, k)) == 1 for k in ("when-refunded-es-es", "assembly-pt-pt"))


def test_passing_every_time_afterwards_is_still_a_failure(run):
    r = run({LAMP: [WRONG]})
    assert [x["outcome"] for x in of(r, LAMP)] == ["fail"] + ["pass"] * 5 and (r["good"], r["done"]) == (4, 5)
    assert evaluate.summary(r) == "4 of 5 as expected, and 0 of the other 1 always fail"


def test_the_repetitions_can_be_turned_off_and_follow_the_setting(run, monkeypatch):
    r = run({LAMP: [WRONG]}, repeat=False)
    assert r["repeat"] == 0 and len(of(r, LAMP)) == 1
    monkeypatch.setattr(evaluate, "setting", lambda db, company, key: {"tests.repeat_failure": 3}[key])
    r = run({LAMP: [WRONG]})
    assert r["repeat"] == 3 and len(of(r, LAMP)) == 4


def test_what_was_stopped_keeps_what_it_had(run):
    def stop_later():
        run.app.run.stopped = len(count) > 6
        count.append(1)
    count = []
    r = run({LAMP: [WRONG] * 6}, during=stop_later)
    assert r["tried"] == 5 and 1 < len(of(r, LAMP)) < 6 and r["finished"]


def test_a_test_whose_card_is_gone_is_not_checked(run, db):
    documents, cards = loading.from_files(SHOP)
    del cards["article"]["when-refunded"]
    release = loading.build(db, SHOP, documents, cards, "tests")
    try:
        r = run(release=release)
        (gone,) = of(r, "when-refunded-es-es")
        assert (gone["outcome"], gone["problems"]) == ("not_checked", [{"kind": "no_card", "what": "when-refunded"}])
        assert "when-refunded-es-es" not in r["asked"]      # the model is not called
        assert (r["tried"], r["done"], r["good"], r["errors"], r["not_checked"]) == (5, 4, 4, 0, 1)
        assert evaluate.summary(r) == "4 of 4 as expected. 1 not checked: these cards do not have theirs"
        again = run(again=r["id"])
        assert again["planned"] == 0      # it did not fail
    finally:
        db.run("delete from experiment where release = %s", release)
        loading.delete(db, SHOP, release)


def test_the_actions_and_the_rules_are_cards_too(companies):
    bank = companies[BANK]
    for kind, name in (("cases", "action"), ("conversations", "rule"), ("questions", "card")):
        assert not evaluate.there(bank, kind, {name: "nothing"}) and evaluate.there(bank, kind, {})
    assert evaluate.there(bank, "cases", {"action": "block-card"}) and not evaluate.there(bank, "questions", {"card": "savings-safety"})      # a topic does not answer
    assert evaluate.there(bank, "questions", {"card": "nothing", "no_answer": True})


def test_repeating_what_did_not_pass_goes_by_the_id(run, db, tests):
    first = run({LAMP: [WRONG], "assembly-pt-pt": [RuntimeError("x")] * 3}, repeat=False)
    items.change(db, SHOP, LAMP, {**{k: v for k, v in tests()[LAMP].items() if k not in ("id", "version")}, "says": "Otra cosa"}, "somebody")
    again = run(again=first["id"])
    assert sorted(x["item"] for x in again["results"]) == ["assembly-pt-pt", LAMP] and "Otra cosa" in [x["asked"] for x in again["results"]]


def test_editing_a_question_changes_neither_the_earlier_results_nor_its_edition(run, db, tests):
    old, first = tests()[LAMP], run()
    body = {k: v for k, v in old.items() if k not in ("id", "version")}
    number = items.change(db, SHOP, LAMP, {**body, "says": "Devuelvo la lámpara"}, "somebody")
    items.seed(db, SHOP)       # as load.py does
    assert number == old["version"] + 1 and (tests()[LAMP]["says"], tests()[LAMP]["version"]) == ("Devuelvo la lámpara", number)
    second, before = run(), run.app.test_report({"id": first["id"]})
    assert before["results"] == first["results"] and before["good"] == first["good"]
    assert [(x["asked"], x["item_version"]) for r in (first, second) for x in of(r, LAMP)] == [(old["says"], old["version"]), ("Devuelvo la lámpara", number)]
    with pytest.raises(ValueError, match="has no test nothing"):
        items.change(db, SHOP, "nothing", {}, "somebody")


def test_the_files_bring_what_is_new_and_retire_what_is_gone(db, tests, monkeypatch):
    before, files, key = tests(), items.from_files(SHOP), f"new-{uuid.uuid4().hex}"
    kind, body = files.pop("assembly-pt-pt")
    monkeypatch.setattr(items, "from_files", lambda company: {**files, key: (kind, {**body, "asks": "Another?"}), LAMP: (files[LAMP][0], {**files[LAMP][1], "says": "Corrected"})})
    items.seed(db, SHOP)
    items.seed(db, SHOP)       # the second time there is nothing to do
    now = tests()
    assert "assembly-pt-pt" not in now and now[key]["version"] == 1 and (now[LAMP]["says"], now[LAMP]["version"]) == ("Corrected", before[LAMP]["version"] + 1)
    monkeypatch.undo()
    items.seed(db, SHOP)
    assert "assembly-pt-pt" in tests() and key not in tests() and tests()[LAMP]["says"] == before[LAMP]["says"]


def test_every_test_needs_an_id_of_its_own():
    one = {"asks": "¿Qué?"}
    assert check.check_tests({"questions": [one, {**one, "id": "a"}], "cases": [{"says": "x", "id": "a"}]}) == ["questions: no id in ¿Qué?", "cases a: repeated id"]
    for company in loading.companies():
        assert items.from_files(company)


def test_the_problems_say_what_happened(db, published, companies, monkeypatch, run):
    """The checks of the questions, with a conversation that says what it is told."""
    said = {}

    class Chat:
        def __init__(self, *_):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_):
            pass

        def send(self, text):
            return {"trace": said.get("trace", []), "reply": said["reply"], "question": said.get("question"), "first": []}
    monkeypatch.setattr(evaluate, "Conversation", Chat)
    monkeypatch.setattr(evaluate, "start", lambda *_, **__: "x")
    bank, tests_ = companies[BANK], {x["id"]: x for _, x in items.current(db, BANK)}
    systems = type("Systems", (), {"db": db, "customers": lambda self: {m: {"market": m} for m in bank.info["markets"]}})()

    def problems(key, reply, **more):
        said.clear()
        said.update(reply=reply, **more)
        return evaluate.question(bank, systems, tests_[key], lambda: None)[2]
    right = {"trace": [{"kind": "topic", "topic": evaluate.article(bank, "maturity-renewed-by-mistake")["topic"]}]}
    key = "maturity-renewed-by-mistake-es-gl"
    assert problems(key, "Tes catorce días", **right) == [] and problems(key, "Tes 14 meses", **right) == [{"kind": "missing", "what": "14 days"}]
    (wrong,) = problems(key, "Tes 14 días", trace=[{"kind": "topic", "topic": "x"}, {"kind": "topic", "topic": "x"}])
    assert wrong == {"kind": "wrong_topic", "what": right["trace"][0]["topic"], "got": ["x"]}
    assert {"kind": "forbidden", "what": "Bizum"} in problems("pay-with-phone-number-de-en", "Wero, not Bizum")
    assert problems("no-answer-es-es", "Sí") == [{"kind": "no_admission"}]
    assert {p["kind"] for p in problems("avoid-vela-fee-ie-en", "Bring in 1,000 €", question={"action": "close-account"})} == {"other_market", "unexpected_action"}
    for p in [*WRONG, wrong, {"kind": "language", "got": "en", "what": "gl"}, {"kind": "no_admission"}, {"kind": "wrong_action", "field": "result", "got": "allowed", "what": "denied"}, "an earlier one"]:
        assert evaluate.sentence(p)


def test_the_language_is_a_problem_and_a_judge_that_fails_is_an_error(run, monkeypatch):
    judge = {"es": "en"}
    monkeypatch.setattr(evaluate, "make_model", lambda model=None: Scripted(judge["es"]))
    r = run()
    assert all(x["outcome"] == "pass" for x in r["results"])       # nothing was said, so there is no language to judge
    e = evaluate.Evaluation(run.app.db, SHOP, limit=1)
    try:
        assert e.ask({"language": "es"}, lambda *_: ([], "Yes", []))["problems"] == [{"kind": "language", "what": "es", "got": "en"}]
        judge["es"] = RuntimeError("down")
        assert e.ask({"language": "es"}, lambda *_: ([], "Yes", []))["outcome"] == "error"
        silent = [{"kind": "error", "error": "down"}]
        assert e.ask({"language": "es"}, lambda *_: (silent, "", WRONG))["outcome"] == "error" and e.ask({"language": "es"}, lambda *_: (silent, "", []))["outcome"] == "pass"
    finally:
        run.app.db.run("delete from experiment where id = %s", e.id)


def test_what_checks_only_the_topic_and_the_topics_without_questions(db, companies, run):
    r = run(company=BANK, only="questions")
    assert {x["item"] for x in r["results"] if x["only_topic"]} == {"scam-call-bank-de-de", "death-account-es-ca"}
    without, names = r["topics"]["without"], r["topics"]["names"]
    asked = {a.get("topic") for q in loading.read(BANK, "questions") if (a := evaluate.article(companies[BANK], q.get("card")))}
    assert len(names) == 55 and set(without) == set(names) - asked and without
    assert run()["topics"] is None      # a company without topics


def test_an_estimate_counts_the_conversations_that_took_place(run):
    runs = [{"model": "claude-sonnet-5-6", "cost": 3.0, "done": 5, "talks": 15, "used": {}}]
    assert evaluate.choices(runs)[0]["each"] == 0.2


def test_the_page_can_turn_the_repetitions_off(run):
    assert run.app.tests({"company": SHOP})["repeat"] == 5


def test_the_earlier_results_say_as_much_as_they_can(db, monkeypatch, tmp_path):
    name = f"test_{uuid.uuid4().hex}"
    with psycopg.connect(db.url, autocommit=True) as c:
        if not c.execute("select rolcreatedb or rolsuper from pg_roles where rolname = current_user").fetchone()[0]:
            pytest.skip("this user cannot create a database")
        c.execute(f"create database {name}")
    here = database.MIGRATIONS
    for path in sorted(here.glob("000[1-8]*.sql")):
        (tmp_path / path.name).write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
    old = Database(psycopg.conninfo.make_conninfo(db.url, dbname=name))
    try:
        monkeypatch.setattr(database, "MIGRATIONS", tmp_path)
        old.prepare()
        lamp, trace = "Quiero devolver la lámpara", [{"kind": "topic", "topic": "b"}, {"kind": "topic", "topic": "a"}, {"kind": "topic", "topic": "b"}]
        rows = [(lamp, "elsa", [], []), (lamp, None, ["opened b, a, not c", "missing 14 days"], trace), ("¿Otra?", "elsa", ["APIStatusError: overloaded"], []), ("¿Más?", "elsa", ["answers in en"], [])]
        with old.tx() as c:
            c.execute("insert into experiment (company, provider, model, planned) values (%s, 'anthropic', 'm', 4)", (SHOP,))
            for n, (asked, about, problems, inside) in enumerate(rows):
                c.execute("insert into experiment_result (experiment, position, kind, language, about, asked, reply, problems, trace) values (1, %s, 'cases', 'es', %s, %s, 'x', %s, %s)",
                          (n, about, asked, database.as_jsonb(problems), database.as_jsonb(inside)))
        monkeypatch.setattr(database, "MIGRATIONS", here)
        old.prepare()
        items.seed(old, SHOP)
        r = experiments.report(old, 1)
        assert [x["outcome"] for x in r["results"]] == ["pass", "fail", "error", "fail"] and (r["good"], r["done"], r["errors"], r["repeat"]) == (1, 3, 1, 0)
        assert r["results"][1]["opened"] == ["b", "a"] and r["results"][1]["expected_topic"] == "c" and r["results"][1]["problems"] == rows[1][2]
        assert [(x["item"], x["item_version"], x["market"], x["card"]) for x in r["results"][:3]] == [(LAMP, None, "ES", "request-return")] * 2 + [(None,) * 4]
        assert [x["id"] for x in experiments.history(old, SHOP)] == [1]
    finally:
        old.close()
        with psycopg.connect(db.url, autocommit=True) as c:
            c.execute(f"drop database {name} with (force)")
