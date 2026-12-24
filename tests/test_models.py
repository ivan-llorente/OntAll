"""Choosing the model of the tests, and what is kept to compare one with another. No real model is called."""
import asyncio
import time

import pytest
from scripted import Scripted

import evaluate
import experiments
import server
from assistant import agents

SHOP = "tienda-marejada"


@pytest.fixture
def key(monkeypatch):
    for name, value in (("ANTHROPIC_API_KEY", "not-a-key"), ("OPENAI_API_KEY", "not-a-key"), ("GEMINI_API_KEY", "not-a-key"), ("MISTRAL_API_KEY", "not-a-key"), ("MODEL_PROVIDER", "anthropic")):
        monkeypatch.setenv(name, value)
    monkeypatch.delenv("MODEL_ID", raising=False)


def test_the_provider_comes_from_the_name_of_the_model(key, monkeypatch):
    assert agents.provider()["model"] == "claude-sonnet-5-6"
    assert agents.provider("gpt-6-luna") == {"provider": "openai", "model": "gpt-6-luna", "key": "OPENAI_API_KEY", "ready": True}
    for model in evaluate.PRICES:
        assert agents.make_model(model).get_config()["model_id"] == model
    monkeypatch.delenv("OPENAI_API_KEY")
    assert not agents.provider("gpt-6-luna")["ready"] and agents.provider("claude-haiku-5-5")["ready"]
    with pytest.raises(ValueError, match="must begin with claude-, gpt-, .*as in ollama/llama"):
        agents.provider("llama")


def test_what_cannot_run_starts_nothing(db, published, key, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY")
    app, before = server.App(db), db.one("select count(*) as n from experiment")
    for model, message in (("gpt-6-luna", "OPENAI_API_KEY is not set"), ("llama", "must begin with")):
        with pytest.raises(ValueError, match=message):
            app.test_run({"company": SHOP, "model": model})
    assert app.run is None and db.one("select count(*) as n from experiment") == before


@pytest.mark.parametrize("provider, model, new", [("openai", "gpt-6.2-sol", 100), ("anthropic", "claude-sonnet-5-6", 1000)])
def test_the_cached_tokens_are_paid_once(provider, model, new):
    counted = evaluate.Counted({"provider": provider, "model": model})
    counted.add({"inputTokens": 1000, "cacheReadInputTokens": 700, "cacheWriteInputTokens": 200, "outputTokens": 10})
    assert counted.total() == {"calls": 1, "inputTokens": new, "cacheReadInputTokens": 700, "cacheWriteInputTokens": 200, "outputTokens": 10}
    assert evaluate.cost(model, counted.total()) == pytest.approx((new * 2 + 700 * 0.1 + 200 * 2.5 + 10 * 10) / 1e6)


def test_two_models_side_by_side(db, published, key, monkeypatch):
    made = []

    def make_model(model=None):
        made.append(model)
        return Scripted("es")       # says the language when it judges, and one call of 1 + 1 tokens always

    def answer(company, systems, item, model):
        async def read():
            return [e async for e in model().stream([])]
        asyncio.run(read())
        time.sleep(0.01)
        return [], "Sí", []

    monkeypatch.setattr(evaluate, "make_model", make_model)
    monkeypatch.setattr(evaluate, "question", answer)
    monkeypatch.setattr(evaluate, "case", answer)
    app, ids = server.App(db), []

    def run(**given):
        ids.append(app.test_run({"company": SHOP, "limit": 2, "repeat": False, **given})["id"])
        end = time.time() + 5
        while not app.run.finished:
            assert time.time() < end, "it does not finish"
            time.sleep(0.02)
        return app.test_report({"id": ids[-1]})

    try:
        usual, other = run(), run(model="gpt-6-luna")
        assert (usual["provider"], usual["model"]) == ("anthropic", "claude-sonnet-5-6") and (other["provider"], other["model"]) == ("openai", "gpt-6-luna")
        assert [r["asked"] for r in usual["results"]] == [r["asked"] for r in other["results"]]
        assert made.count("gpt-6-luna") == 2 and set(made) == {"claude-sonnet-5-6", "gpt-6-luna"}      # the judge is the same for both
        assert other["used"]["calls"] == 2 and other["used"]["judge"]["calls"] == 2 and other["used"]["judge"]["model"] == "claude-sonnet-5-6"
        assert other["cost"] == pytest.approx(2 * (0.05 + 0.25) / 1e6 + 2 * (2 + 10) / 1e6)
        assert other["seconds"] >= 0.01 and all(r["seconds"] >= 0.01 for r in other["results"])
        again = run(again=usual["id"], model="gpt-6-luna")
        failed = [r["asked"] for r in usual["results"] if r["problems"]]       # the one that was not asked in Spanish
        assert failed and [r["asked"] for r in again["results"]] == failed and again["model"] == "gpt-6-luna"
        assert app.info({})["model"]["model"] == "claude-sonnet-5-6"       # the chat goes on with its own

        offered = app.tests({"company": SHOP})["models"]
        assert [m["model"] for m in offered][0] == "claude-sonnet-5-6" and {m["model"] for m in offered} == set(evaluate.PRICES)
        by = {m["model"]: m for m in offered}
        assert not by["gpt-6-luna"]["guess"] and by["gpt-6-luna"]["each"] == pytest.approx(other["cost"] / 2)
        assert by["claude-opus-5-6"]["guess"] and by["claude-opus-5-6"]["each"] == pytest.approx((4 + 20) / 1e6)
    finally:
        db.run("delete from experiment where id = any(%s)", ids)


def test_the_choices_without_history_and_with_a_model_of_ones_own(key, monkeypatch):
    monkeypatch.setenv("MODEL_ID", "my-own")
    first, *others = evaluate.choices()
    assert (first["model"], first["provider"], first["each"]) == ("anthropic/my-own", "anthropic", None) and [m["model"] for m in others] == list(evaluate.PRICES)
    assert evaluate.choices([{"model": "anthropic/my-own", "cost": None, "talks": 3, "used": {}}])[0]["each"] is None


def test_the_terminal_takes_the_model(db, published, key, monkeypatch, capsys):
    monkeypatch.setattr(evaluate, "Database", lambda: db)
    monkeypatch.setattr(evaluate, "bring_in", lambda *_: None)
    monkeypatch.setattr(evaluate, "everything", lambda db, company: [])
    monkeypatch.setattr(db, "close", lambda: None)
    monkeypatch.setattr("sys.argv", ["evaluate.py", SHOP, "--model", "claude-haiku-5-5"])
    last = db.one("select coalesce(max(id), 0) as id from experiment")["id"]
    try:
        evaluate.main()
        assert "anthropic claude-haiku-5-5: 0 conversations" in capsys.readouterr().out
        (e,) = db.all("select id, model from experiment where id > %s", last)
        assert e["model"] == "claude-haiku-5-5" and experiments.report(db, e["id"])["planned"] == 0
    finally:
        db.run("delete from experiment where id > %s and company = %s", last, SHOP)
