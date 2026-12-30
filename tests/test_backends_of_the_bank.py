"""The service of card limits of the invented bank, which lowers the amount that it accepts. Through the pages, with the real permissions of its staff. It needs the database, and no key."""
import dataclasses
import json

import pytest

from assistant import loading
from backends import comparing, contract, proposing, store
from desk import api
from flows.seeding import seed

BANK, SERVICE, FLOW = "banco-alisio", "card-limits", "extra-limit-case"
ANSWERS = {"go": "person", "check-card-blocked": "leave", "proof": "always", "signature": {"above": 500}, "tell": "yes"}
FIRST, SECOND = (contract.read(BANK, SERVICE, v) for v in ("1.0", "1.1"))
OPEN = {p["id"]: proposing.SUGGESTED[p["kind"]] for p in proposing.pieces(FIRST, ANSWERS)}
ONCE = "can-i-make-one-payment-above-my-daily-limit"


@pytest.fixture
def bank(db, published):
    seed(db, BANK)
    db.run("delete from backend_version where company = %s", BANK)
    store.seed(db, BANK)
    yield Bank(db)
    db.run("delete from flow_case where company = %s", BANK)
    db.run("delete from backend_version where company = %s", BANK)
    store.seed(db, BANK)


class Bank:
    def __init__(self, db):
        self.db = db

    def ask(self, name, who, **given):
        return api.answer(self.db, name, who, json.dumps({"company": BANK, **given}))

    def call(self, name, who, **given):
        status, body = self.ask(name, who, **given)
        assert status == 200, body
        return body

    def save(self, version="1.0", answers=ANSWERS, products=OPEN):
        return self.call("backends_save", "emma", backend=SERVICE, version=version, answers=answers, products=products)

    def sign(self, view, who="teresa"):
        return self.ask("backends_sign", who, backend=SERVICE, version=view["version"], answers={q["id"]: q["answer"] for q in view["questions"] if q["answer"]}, products={p["id"]: p["products"] for p in view["pieces"]})

    def start(self, customer, payment):
        return self.call("flows_start", "emma", flow=FLOW, customer=customer, said={"card-payment": payment, "what": "They want to try again today"}, **{"as": "operator"})["id"]

    def accept(self, id):
        return self.call("flows_do", "emma", case=id, action="extra-limit-review", choice="accepted")

    def finish(self, id):
        """The customer proves who they are, and somebody else signs."""
        code = self.db.one("select now->>'code' as code from flow_case where id = %s", id)["code"]
        assert self.call("flows_prove", "emma", case=id, code=code)["state"] == "signature"
        return self.call("flows_sign", "martin", case=id, yes=True)


def operations(view):
    return [e["operation"] for e in view["simulated"] if e["operation"].startswith(SERVICE)]


def test_its_artifacts_agree_and_speak_the_language_of_the_bank():
    cards = loading.from_files(BANK)[1]
    assert contract.problems(FIRST, cards) == contract.problems(SECOND, cards) == []


def test_the_new_version_says_what_it_touches():
    found = comparing.changes(FIRST, SECOND, proposing.with_products(FIRST, proposing.pieces(FIRST, ANSWERS), OPEN))
    assert [(c["how"], c["touches"]) for c in found] == [
        ("breaks", ["Prepare the extra limit"]), ("disagrees", ["A payment of more than 2,000 € gets no extra limit"]), ("disagrees", ["Can I make one payment above my daily limit?"]), ("asks", []), ("nothing", []), ("nothing", [])]


@pytest.mark.parametrize("text, found", [("up to 2,000 €", True), ("hasta 2.000 €", True), ("up to 2000 €", True), ("up to 12,000 €", False), ("up to 2,000,000 €", False), ("up to 2,000.50 €", False), ("from 1,000 to 2,000 €", False)])
def test_a_figure_with_thousands_is_the_same_figure(text, found):
    assert bool(comparing.stale(FIRST, dataclasses.replace(SECOND, told=[("How much?", text)]))) is found


def test_its_answers_have_a_topic_that_tells_nothing_of_a_closed_one(bank):
    seen = {x["kind"] for x in bank.save()["sees"]["assistant"]}
    assert seen == {"Concept", "Topic", "Answer"}
    view = bank.save(products={**OPEN, **{p: [] for p, all_ in OPEN.items() if all_ == ["assistant"]}})
    assert {x["kind"] for x in view["sees"]["assistant"]} == {"Concept"} and view["missing"] == []


def test_a_case_that_was_open_stops_and_ends_with_the_new_version(bank):
    view = bank.save()
    assert view["missing"] == [] and bank.sign(view, "emma")[0] == 403 and bank.sign(view)[0] == 200
    before = bank.start("jonas", "y-jonas-3")      # 1,600 €: version 1.0 accepts it
    bank.accept(before)
    done = bank.finish(before)
    assert done["state"] == "finished" and operations(done) == ["card-limits.openExtraLimit", "card-limits.activateExtraLimit"]

    lucia = bank.start("lucia", "y-lucia")
    view = bank.call("backends_arrive", "emma", backend=SERVICE)
    assert view["version"] == "1.1" and view["changes"]["cases"] == 1
    stuck = bank.accept(lucia)
    assert stuck["state"] == "stuck" and operations(stuck) == []

    answers = {**ANSWERS, "check-card-under review": "by-hand"}
    view = bank.save("1.1", answers)
    assert len(view["missing"]) == 1 and "still says 2,000, and the rule of the service is now 1,000" in view["missing"][0] and bank.sign(view)[0] == 400
    assert bank.sign(bank.save("1.1", answers, {**OPEN, ONCE: []}))[0] == 200
    bank.call("flows_again", "emma", case=lucia)
    done = bank.finish(lucia)
    assert done["state"] == "finished" and operations(done) == ["card-limits.requestExtraLimit", "card-limits.activateExtraLimit"]
    ane = bank.call("flows_get", "emma", case=bank.start("ane", "y-ane-3"))      # 1,400 €: now it is above the ceiling
    assert ane["waits"]["says"][0]["says"].startswith("Payments of more than 1,000 €") and ane["state"] == "stuck" and operations(ane) == []
