"""Building a release, testing it and throwing it away, while customers keep the published one. No key."""
import copy
import sys
import time
import uuid

import pytest

import evaluate
import experiments
import load
import server
from assistant import loading
from assistant.chat import start
from assistant.knowledge import Company
from assistant.systems import Systems

SHOP, BANK = "tienda-marejada", "banco-de-pruebas"


@pytest.fixture
def space(db):
    name = f"test-{uuid.uuid4().hex}"
    loading.seed(db, SHOP, name)
    yield name
    loading.clear(db, name)


@pytest.fixture
def key(monkeypatch):
    for name, value in (("ANTHROPIC_API_KEY", "not-a-key"), ("MODEL_PROVIDER", "anthropic"), ("MODEL_ID", "claude-haiku-5-5")):
        monkeypatch.setenv(name, value)


def active(db):
    return db.all("select id, company, activated from release where active order by company")


def shop(db, **changes):
    return loading.build(db, SHOP, *loading.from_files(SHOP), **changes)


def terminal(monkeypatch, module, *words):
    monkeypatch.setattr(sys, "argv", [module.__name__, *words])
    module.main()


def test_building_leaves_the_published_one_as_it_was(db, published, space):
    before, cards = active(db), loading.from_files(SHOP)
    with db.tx() as c:
        release = loading.insert_release(c, SHOP, *cards, note="mine", origin="draft", parent=published[SHOP])
        assert c.execute("select id from release where company = %s and active", (SHOP,)).fetchone()["id"] == published[SHOP]
    row = db.one("select * from release where id = %s", release)
    assert (row["active"], row["activated"], row["origin"], row["parent"], row["note"]) == (False, None, "draft", published[SHOP], "mine")
    assert active(db) == before and Company(db, SHOP).release == published[SHOP]
    talk = start(Systems(db, Company(db, SHOP), space), "elsa")
    assert db.one("select release from conversation where id = %s", talk)["release"] == published[SHOP]


@pytest.mark.parametrize("name", [SHOP, BANK])
def test_a_release_can_be_read_back_and_built_again(db, companies, name):
    release = companies[name].release
    documents, cards = found = loading.cards_of(db, release)
    assert loading.check_all(documents, cards) == []
    assert found == loading.from_files(name)
    assert {k: list(v) for k, v in cards.items()} == {k: list(v) for k, v in loading.from_files(name)[1].items()}      # in the same order too
    again = loading.build(db, name, documents, cards, "tests", "draft", release)
    try:
        for table in ("card", "source_card", "document"):
            rows = f"select to_jsonb(x) - 'release' from {table} x where release = %s"
            assert db.one(f"select count(*) as n from (({rows} except all {rows}) union all ({rows} except all {rows})) d", release, again, again, release)["n"] == 0
            assert db.one(f"select count(*) as n from {table} where release = %s", again)["n"]
    finally:
        db.run("delete from release where id = %s", again)
    with pytest.raises(ValueError, match="no release"):
        loading.cards_of(db, -1)


def test_cards_with_problems_leave_no_release(db):
    before, (documents, cards) = db.all("select id from release"), loading.from_files(SHOP)
    broken = copy.deepcopy(cards)
    next(iter(broken["article"].values())).pop("answer")
    assert any("missing answer" in p for p in loading.check_all(documents, broken))
    with pytest.raises(ValueError, match="missing answer"):
        loading.build(db, SHOP, documents, broken)
    assert db.all("select id from release") == before


def test_only_a_release_that_nobody_uses_can_be_deleted(db, published, space):
    release, other = shop(db), shop(db)
    start(Systems(db, Company(db, SHOP, release), space), "elsa")
    with pytest.raises(ValueError, match="1 conversation uses it"):
        loading.delete(db, SHOP, release)
    with pytest.raises(ValueError, match="the one customers use"):
        loading.delete(db, SHOP, published[SHOP])
    for company, key in ((BANK, other), (SHOP, -1)):
        with pytest.raises(ValueError, match="has no release"):
            loading.delete(db, company, key)
    assert db.one("select count(*) as n from release where id = any(%s)", [release, other, published[SHOP]])["n"] == 3
    loading.delete(db, SHOP, other)
    assert not db.one("select 1 from release where id = %s", other)


def test_a_conversation_that_begins_while_deleting_is_respected(db, published, space, monkeypatch):
    release, one = shop(db), db.one

    def late(*given):
        row = one(*given)
        monkeypatch.undo()
        start(Systems(db, Company(db, SHOP, release), space), "elsa")
        return row

    monkeypatch.setattr(db, "one", late)
    with pytest.raises(ValueError, match="some conversations use it"):
        loading.delete(db, SHOP, release)
    assert db.one("select 1 from release where id = %s", release)


def test_the_terminal(db, published, space, monkeypatch, capsys):
    before = active(db)
    terminal(monkeypatch, load, SHOP, "--draft", "--note", "to try")
    said = capsys.readouterr().out
    release = db.one("select max(id) as id from release")["id"]
    assert said == f"Release {release} is ready to test. Customers still use release {published[SHOP]}.\n" and active(db) == before
    terminal(monkeypatch, load, "--list")
    lines = capsys.readouterr().out.splitlines()
    assert any(x.startswith(f"  {SHOP} release {release},") and x.endswith("articles, test to try") for x in lines)
    assert any(x.startswith(f"* {SHOP} release {published[SHOP]},") and ", test" not in x for x in lines)
    with pytest.raises(SystemExit, match="the one customers use"):
        terminal(monkeypatch, load, SHOP, "--delete", str(published[SHOP]))
    with pytest.raises(SystemExit, match="which company"):
        terminal(monkeypatch, load, "--draft")
    terminal(monkeypatch, load, SHOP, "--use", str(release))        # published, and then the earlier one again: it is no longer a test
    terminal(monkeypatch, load, SHOP, "--use", str(published[SHOP]))
    capsys.readouterr()
    terminal(monkeypatch, load, "--list")
    assert any(x.startswith(f"  {SHOP} release {release},") and x.endswith("articles to try") for x in capsys.readouterr().out.splitlines())
    terminal(monkeypatch, load, SHOP, "--delete", str(release))
    assert capsys.readouterr().out == f"Release {release} is deleted.\n" and not db.one("select 1 from release where id = %s", release)


def test_the_tests_run_on_the_release_that_was_asked_for(db, published, key, monkeypatch, capsys):
    """Also the expected topic: here it only exists in the release that is not published."""
    documents, cards = loading.from_files(BANK)
    q = next(q for q in loading.read(BANK, "questions") if "card" in q and not q.get("not_offered") and not q.get("no_answer"))
    topic = cards["topic"].pop(cards["article"][q["card"]]["topic"])
    cards["topic"]["moved"] = {**topic, "id": "moved"}
    for a in cards["article"].values():
        if a["topic"] == topic["id"]:
            a["topic"] = "moved"
    release, seen = loading.build(db, BANK, documents, cards, "tests"), []

    class Chat:     # stands in for the conversation with the model: it opens the topic that the question's article has in the release being tested
        def __init__(self, db, key, model):
            seen.append(db.one("select release from conversation where id = %s", key)["release"])

        def __enter__(self):
            return self

        def __exit__(self, *_):
            pass

        def send(self, text):
            return {"trace": [{"kind": "topic", "topic": "moved"}], "reply": " ".join(m.split("|")[0] for m in q["must"]), "question": None}

    monkeypatch.setattr(evaluate, "Conversation", Chat)
    monkeypatch.setattr(evaluate, "language_of", lambda *_: q["language"])
    monkeypatch.setattr(evaluate, "everything", lambda db, company: [("questions", q, evaluate.question)])
    monkeypatch.setattr(evaluate, "Database", lambda: db)
    monkeypatch.setattr(evaluate, "bring_in", lambda *_: None)
    monkeypatch.setattr(db, "close", lambda: None)
    last = db.one("select coalesce(max(id), 0) as id from experiment")["id"]
    try:
        terminal(monkeypatch, evaluate, BANK, "--release", str(release))
        (e,) = db.all("select * from experiment where id > %s", last)
        report = experiments.report(db, e["id"])
        assert e["release"] == release and seen == [release] and report["results"][0]["problems"] == [] and report["unpublished"]
        assert f"with release {release}" in capsys.readouterr().out
        terminal(monkeypatch, evaluate, BANK)       # without it, the published one
        report = experiments.report(db, db.one("select max(id) as id from experiment")["id"])
        assert report["release"] == published[BANK] and report["results"][0]["problems"] == [{"kind": "wrong_topic", "what": topic["id"], "got": ["moved"]}] and not report["unpublished"]
        evaluate.show_history(db, BANK)
        assert f"cards {release} (not published)" in capsys.readouterr().out
        loading.delete(db, BANK, release)           # the experiment stays, without its release
        report = experiments.report(db, e["id"])
        assert report["release"] is None and not report["unpublished"] and report["done"] == 1
    finally:
        db.run("delete from experiment where id > %s and company = %s", last, BANK)


def test_a_release_that_is_not_of_the_company_starts_nothing(db, published, key):
    app, before = server.App(db), db.one("select count(*) as n from experiment")
    for release in (published[BANK], -1):
        with pytest.raises(ValueError, match=f"{SHOP} has no release {release}"):
            app.test_run({"company": SHOP, "release": release})
    assert app.run is None and db.one("select count(*) as n from experiment") == before


def test_the_page_offers_the_published_one_first_and_repeats_with_the_chosen_one(db, published, key, monkeypatch):
    fake = lambda company, systems, item, model: ([], "", ["wrong"])  # noqa: E731
    monkeypatch.setattr(evaluate, "question", fake)
    monkeypatch.setattr(evaluate, "case", fake)
    app, release, ids = server.App(db), shop(db, note="to try"), []
    offered = app.tests({"company": SHOP})["releases"]
    assert [r["id"] for r in offered[:2]] == [published[SHOP], release] and offered[0]["active"] and offered[0]["activated"]
    assert (offered[1]["note"], offered[1]["activated"]) == ("to try", None) and published[BANK] not in [r["id"] for r in offered]

    def run(**given):
        ids.append(app.test_run({"company": SHOP, "limit": 1, **given})["id"])
        end = time.time() + 5
        while not app.run.finished:
            assert time.time() < end, "it does not finish"
            time.sleep(0.02)
        return app.test_report({"id": ids[-1]})

    try:
        first = run()
        again = run(again=first["id"], release=release)
        assert first["release"] == published[SHOP] and (again["release"], again["chosen"]["again"], again["unpublished"]) == (release, first["id"], True)
    finally:
        db.run("delete from experiment where id = any(%s)", ids)
