"""The home page: what it says of each company, to whoever works there, and that nothing leaves with it that customers do not get. No key."""
import json

import pytest

from desk import api, overview

BANK, SHOP = "banco-alisio", "tienda-marejada"


@pytest.fixture
def ask(db, published):
    def one(company=BANK, person="nuria"):
        status, found = api.answer(db, "overview", person, json.dumps({"company": company}).encode())
        assert status == 200, found
        return found
    return one


def test_anybody_can_open_it(db, ask):
    assert api.answer(db, "screen", "jon", json.dumps({"company": BANK, "screen": ""}).encode()) == (200, {"name": "Home", "ready": True})
    assert ask(person="jon") == {**ask(), "counts": None, "last": None}
    assert api.answer(db, "overview", "jon", b'{"company": "nothing"}')[0] == 400


def test_the_examples_change_with_the_country(ask):
    found = ask()["examples"]
    assert len(found) == overview.EXAMPLES == len({x["department"] for x in found})
    for x in found:
        assert x["question"] and x["topic"] and len({a["text"] for a in x["answers"]}) > 1
        assert all(a["name"] and len(a["text"]) <= overview.SHORT and "[Missing" not in a["text"] for a in x["answers"])


def test_a_company_without_topics(ask):
    found = ask(SHOP, "olga")
    assert found["examples"] and all(x["topic"] for x in found["examples"]) and found["counts"]["topics"] == 0 and found["counts"]["markets"] == 2


def test_what_is_stopped_is_not_shown(ask, monkeypatch):
    first = ask()["examples"][0]
    gone = first["answers"][0]["market"]
    monkeypatch.setattr(overview.stops, "active", lambda *_: [{"kind": "article", "card": first["id"], "markets": [gone]}])
    assert gone not in [a["market"] for x in ask()["examples"] if x["id"] == first["id"] for a in x["answers"]]
    monkeypatch.setattr(overview.stops, "active", lambda *_: [{"kind": "topic", "card": x, "markets": [a["market"] for a in first["answers"]]} for x in [first["topic_id"]]])
    assert first["id"] not in [x["id"] for x in ask()["examples"]]


def test_the_counts(db, ask):
    before = ask()["counts"]
    draft = db.one("insert into draft (company, title, kind, card, state) values (%s, 'x', 'article', 'x', 'in_review') returning id", BANK)["id"]
    try:
        after = ask()["counts"]
        assert after == {**before, "to_sign": before["to_sign"] + 1} and before["articles"] > 500 and before["tests"]
    finally:
        db.run("delete from draft where id = %s", draft)
