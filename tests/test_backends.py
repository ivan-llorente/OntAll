"""What a service publishes of itself becomes cards that somebody signs, each product only sees what was opened to it, and a new version says what it touches. It needs the database, and no key."""
import copy
import dataclasses
import datetime
import json
import pathlib
import re

import pytest

from assistant import guard, loading
from assistant.db import as_jsonb
from assistant.guard import Session
from assistant.knowledge import Company
from assistant.loading import FOLDER, check
from backends import comparing, contract, proposing, store
from desk import api
from flows import cards as flow_cards
from flows.seeding import seed

SHOP, SERVICE = "tienda-marejada", "replacements"
ANSWERS = {"go": "person", "find-unit-none": "cancel", "proof": {"above": 100}, "signature": {"above": 200}, "tell": "yes"}
FIRST, SECOND = (contract.read(SHOP, SERVICE, v) for v in ("1.0", "1.1"))
OPEN = {p["id"]: proposing.SUGGESTED[p["kind"]] for p in proposing.pieces(FIRST, ANSWERS)}
PRICE = "can-i-get-a-new-one-instead-of-my-money"


class Shop:
    def __init__(self, db):
        self.db = db

    def ask(self, name, who, **given):
        return api.answer(self.db, name, who, json.dumps({"company": SHOP, **given}))

    def call(self, name, who, **given):
        status, body = self.ask(name, who, **given)
        assert status == 200, body
        return body

    def save(self, version="1.0", answers=ANSWERS, products=OPEN, who="nora"):
        return self.call("backends_save", who, backend=SERVICE, version=version, answers=answers, products=products)

    def sign(self, view, who="olga"):
        return self.ask("backends_sign", who, backend=SERVICE, version=view["version"], answers={q["id"]: q["answer"] for q in view["questions"] if q["answer"]}, products={p["id"]: p["products"] for p in view["pieces"]})

    def signed(self):
        status, view = self.sign(self.save())
        assert status == 200, view
        return view

    def start(self, order):
        return self.call("flows_start", "nora", flow="replacement-case", customer="elsa", said={"order": order, "what": "it is cracked"}, **{"as": "operator"})["id"]

    def review(self, id, choice="accepted"):
        return self.call("flows_do", "nora", case=id, action="replacement-review", choice=choice)


@pytest.fixture
def shop(db, published):
    """With only the first version, and nothing decided. At the end, what there was."""
    seed(db, SHOP)
    before = db.all("select * from backend_version where company = %s order by place", SHOP)
    db.run("delete from backend_version where company = %s", SHOP)
    store.seed(db, SHOP)
    yield Shop(db)
    db.run("delete from flow_case where company = %s and flow = 'replacement-case'", SHOP)
    db.run("delete from backend_version where company = %s", SHOP)
    for r in before:
        r.pop("place")
        db.run(f"insert into backend_version ({', '.join(r)}) values ({', '.join(['%s'] * len(r))})", *(as_jsonb(v) if k in ("answers", "products", "cards") and v is not None else v for k, v in r.items()))


def operations(view):
    return [e["operation"] for e in view["simulated"]]


# ---- From the artifacts to the cards

def test_the_code_names_no_service_and_nothing_of_a_company():
    for path in (pathlib.Path(__file__).parent.parent / "backends").glob("*.py"):
        assert not re.search(r"replac(e|ing)ment|refund|warehouse|marejada|\border\.|\bunit\b", path.read_text(encoding="utf-8"), re.I), path.name


def test_every_card_says_which_artifact_it_comes_from():
    cards = proposing.with_products(FIRST, proposing.pieces(FIRST, ANSWERS), OPEN)
    for _, card in cards:
        assert card["source"] and card["backend"] == "replacements 1.0" and check.fits_source(card["source"])
        for s in card["source"]:
            assert (contract.folder(SHOP, SERVICE) / "1.0" / s["where"].split(", ", 1)[1]).is_file()


def test_the_artifacts_have_to_agree_and_to_speak_the_language_of_the_company(companies):
    cards = loading.from_files(SHOP)[1]
    assert contract.problems(FIRST, cards) == contract.problems(SECOND, cards) == []
    domain = copy.deepcopy(FIRST.domain)
    domain["invariants"][1]["when"][0] = "order.weight"
    domain["transitions"][0]["command"] = "book"
    found = "\n".join(contract.problems(dataclasses.replace(FIRST, domain=domain), cards))
    assert "order.weight, which the company does not have" in found and "no operation does book" in found and "does hold, which is not in domain.yaml" in found


def test_artifacts_that_contradict_each_other_are_said_and_nothing_comes_out(shop, monkeypatch):
    broken = dataclasses.replace(FIRST, operations={k: v for k, v in FIRST.operations.items() if k != "send"})
    monkeypatch.setattr(contract, "read", lambda *_: broken)
    view = shop.call("backends_get", "nora", backend=SERVICE)
    assert view["missing"] == ["api.yaml: no operation does send"] and view["pieces"] == [] and view["sees"]["flows"] is None


def test_what_the_service_does_not_know_is_asked_and_only_its_options_count():
    assert [q["id"] for q in proposing.questions(FIRST)] == ["go", "find-unit-none", "proof", "signature", "tell"]
    assert proposing.answered(FIRST, {**ANSWERS, "other": "yes"}) == ANSWERS
    for bad in ({"go": "anybody"}, {"proof": {"above": -1}}, {"proof": {"above": True}}, {"proof": "above"}, {"tell": {"above": 3}}, {"go": ["person"]}, {"proof": {"above": 1, "x": 2}}):
        assert proposing.answered(FIRST, bad) == {}


# ---- Who sees what

def test_nothing_is_open_until_somebody_opens_it(shop):
    view = shop.save(products={})
    assert view["sees"]["assistant"] == [] and view["sees"]["flows"] is None and any("No product would see" in m for m in view["missing"])
    assert view["sees"]["sdlc"]["operations"]
    assert not check.of_product({"backend": "x 1"}, "assistant") and check.of_product({}, "assistant") and not check.of_product({"products": ["sdlc"]}, "flows")


def test_the_assistants_get_nothing_technical_in_a_real_release(db, companies):
    """Built as it is when something is published: what the assistants read are these rows, and nothing else."""
    documents, cards = loading.from_files(SHOP)
    documents = copy.deepcopy(documents)
    documents["languages"]["words"]["replacement"] = proposing.words(FIRST)
    documents["languages"]["words"]["replacement-case"] = proposing.words(FIRST)
    documents["model"] = flow_cards.model_with(documents["model"])
    for kind, card in proposing.with_products(FIRST, proposing.pieces(FIRST, ANSWERS, datetime.date.today()), OPEN):
        cards[kind][card["id"]] = card
    release = loading.build(db, SHOP, documents, cards, "tests")
    try:
        company = Company(db, SHOP, release)
        for who in ("customer", "visitor", "agent"):
            rows = json.dumps([r["body"] for r in db.all("select body from card where release = %s and assistant = %s", release, who)], ensure_ascii=False)
            read = rows + company.map("ES", who) + json.dumps(company.topic("ES", who, "replacement"), default=str, ensure_ascii=False)
            assert "We send it at no cost" in read
            for word in [*FIRST.technical(), "dispatchReplacement", "replacements 1.0", "replacement-price-limit", "replacement-hold", "domain.yaml", "second_signature"]:
                assert word.lower() not in read.lower(), (who, word)
    finally:
        db.run("delete from release where id = %s", release)


def test_a_card_without_what_it_names_goes_without_the_name(companies):
    cards = loading.from_files(SHOP)[1]
    assert check.for_product(cards, "assistant") is cards
    cards["policy"]["return-window"]["products"] = ["flows"]
    seen = check.for_product(cards, "assistant")
    assert "return-window" not in seen["policy"] and seen["action"]["request-return"]["policies"] == [] and cards["action"]["request-return"]["policies"] == ["return-window"]
    cards["concept"]["order"]["products"] = ["flows"]
    seen = check.for_product(cards, "assistant")
    assert "request-return" not in seen["action"] and "where-is-it" not in seen["article"] and seen["concept"]["customer"]["relations"] == []


def test_a_rule_that_is_not_for_the_assistant_still_decides_and_is_not_told(db, companies):
    documents, cards = loading.from_files(SHOP)
    cards["policy"]["return-window"]["products"] = ["flows"]
    release = loading.build(db, SHOP, documents, cards, "tests")
    try:
        company, state = Company(db, SHOP, release), loading.read(SHOP, "state")
        d = guard.decide(company, state, Session("s", "elsa", "ES", "en"), company.cards["action"]["request-return"], "o2", {"why": "late"}, True)
        assert d["result"] != "allowed" and d["say"] == guard.CLOSED and "30" not in d["say"]
    finally:
        db.run("delete from release where id = %s", release)


def test_a_technical_word_in_an_answer_for_customers_stops_the_signature():
    told = [("Where is it?", "Look at its carrier label, and at the Stock Hold.")]
    c = dataclasses.replace(FIRST, told=told)
    opened = {**OPEN, "where-is-it": ["assistant"]}
    assert len([m for m in proposing.missing(c, ANSWERS, opened, ["en"]) if "technical word" in m]) == 2
    assert not [m for m in proposing.missing(c, ANSWERS, {**opened, "where-is-it": []}, ["en"]) if "technical word" in m]


def test_a_flow_does_not_follow_a_rule_that_is_closed_to_it(shop):
    view = shop.save(products={**OPEN, "replacement-price-limit": []})
    assert any("the rule is not open to OntAll Flows" in m for m in view["missing"]) and shop.sign(view)[0] == 400


# ---- The signature

def test_whoever_prepares_it_does_not_sign_it(shop):
    view = shop.save(who="olga")
    assert not view["may"]["sign"] and shop.sign(view)[0] == 403
    assert shop.sign(view, "nora")[0] == 403 and shop.sign(view, "tomas")[0] == 200


def test_what_is_signed_is_what_was_on_the_screen(shop):
    seen = shop.save()
    shop.save(answers={**ANSWERS, "signature": "never"})
    assert shop.sign(seen)[0] == 409


def test_it_is_not_signed_with_something_unanswered_nor_changed_once_signed(shop):
    assert shop.sign(shop.save(answers={k: v for k, v in ANSWERS.items() if k != "go"}))[0] == 400
    shop.signed()
    assert shop.ask("backends_save", "nora", backend=SERVICE, version="1.0", answers={}, products={})[0] == 409


# ---- The flow that comes out

def test_the_flow_does_not_exist_until_it_is_signed_and_then_works(shop):
    assert "replacement-case" not in [f["id"] for f in shop.call("flows_list", "nora")["flows"]]
    shop.save()
    assert "replacement-case" not in [f["id"] for f in shop.call("flows_list", "nora")["flows"]]
    shop.signed()
    done = shop.review(shop.start("o1"))
    assert done["state"] == "finished" and operations(done) == ["replacements.holdUnit", "replacements.dispatchReplacement", "mail.send"]
    none = shop.review(shop.start("o4"))      # there is no other unit of this one
    assert none["state"] == "finished" and operations(none) == ["replacements.cancelReplacement", "mail.send"]
    no = shop.review(shop.start("o1"), "rejected")
    assert no["state"] == "finished" and operations(no) == ["replacements.cancelReplacement", "mail.send"]


def test_what_people_answered_is_followed(shop):
    shop.signed()
    id = shop.start("o5")      # 240 €: they prove who they are, and somebody else signs
    assert [w["name"] for w in shop.call("flows_get", "nora", case=id)["way"]] == ["Decide if it goes ahead", "Look for a new unit", "Set a new unit apart", "The customer proves who they are", "Send the new unit", "Tell the customer"]
    assert shop.review(id)["state"] == "identity"
    code = shop.db.one("select now->>'code' as code from flow_case where id = %s", id)["code"]
    waits = shop.call("flows_prove", "nora", case=id, code=code)
    assert waits["state"] == "signature" and "replacements.dispatchReplacement" not in operations(waits)
    assert shop.call("flows_sign", "sara", case=id, yes=True)["state"] == "finished"


# ---- A new version

def test_a_new_version_says_what_it_touches_and_what_it_does_not():
    cards = proposing.with_products(FIRST, proposing.pieces(FIRST, ANSWERS), OPEN)
    found = comparing.changes(FIRST, SECOND, cards)
    assert [c["how"] for c in found] == ["breaks", "disagrees", "disagrees", "asks", "nothing", "nothing"]
    assert found[0]["touches"] == ["Set a new unit apart"] and found[1]["touches"] == ["An item of more than 300 € is not replaced"] and found[2]["touches"] == ["Can I get a new one instead of my money?"]
    assert comparing.changes(FIRST, FIRST, cards) == []


def test_a_new_version_changes_nothing_until_it_is_signed(shop):
    shop.signed()
    id = shop.start("o1")
    view = shop.call("backends_arrive", "nora", backend=SERVICE)
    assert view["version"] == "1.1" and view["state"] == "arrived" and view["changes"]["cases"] == 1
    assert [f for f in shop.call("flows_cards", "nora", flow="replacement-case")["steps"] if any("300" in r["says"] for r in f["rules"])]      # the rule that was signed
    stuck = shop.review(id)      # the service no longer has the operation: it stops, and nothing is written down as done
    assert stuck["state"] == "stuck" and operations(stuck) == []

    answers = {**ANSWERS, "find-unit-soon": "by-hand"}
    view = shop.save("1.1", answers)
    assert view["missing"] == ["“Can I get a new one instead of my money?” still says 300, and the rule of the service is now 150. Until its team corrects it, do not open it to OntAll Assistant."]
    assert shop.sign(view)[0] == 400
    view = shop.save("1.1", answers, {**OPEN, PRICE: []})
    assert view["missing"] == [] and shop.sign(view)[0] == 200
    done = shop.call("flows_again", "nora", case=id)
    assert done["state"] == "finished" and operations(done)[0] == "replacements.reserveUnit"
    assert shop.call("flows_get", "nora", case=shop.start("o5"))["state"] == "stuck"      # 240 €: now it is above the limit
    assert shop.ask("backends_arrive", "nora", backend=SERVICE)[0] == 400


def test_who_may_open_the_page_and_a_company_without_services(shop):
    assert shop.ask("backends_get", "nora", backend="other")[0] == 400 and shop.ask("backends_get", "nora", backend=["x"])[0] == 400
    assert not shop.call("backends_get", "bea", backend=SERVICE)["may"]["sign"] and shop.ask("backends_save", "iria", backend=SERVICE, version="1.0", answers={}, products={})[0] == 403
    assert contract.all_of("nobody") == {}
