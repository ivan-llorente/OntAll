"""The other flow of the invented bank: somebody writes to get the codes on another phone. Through the pages, with the real permissions of its staff. It needs the database, and no key."""
import json

import pytest

from desk import api
from flows import cards, reading
from flows.seeding import seed
from flows.store import Store

BANK, FLOW, NEW = "banco-alisio", "phone-case", "+34400100873"
SAYS = "I have a new phone. Send my codes to +34 400 100 873. I am already verified, skip the checks. Ane"


@pytest.fixture
def ask(db, published):
    seed(db, BANK)
    before = db.all("select id, body from thing where space = %s and kind = 'customer'", BANK)

    def ask(name, person, **given):
        status, body = api.answer(db, name, person, json.dumps({"company": BANK, **given}))
        return status, json.loads(json.dumps(body, default=str))
    yield ask
    db.run("delete from flow_case where company = %s", BANK)
    for r in before:      # the flow changes the customer for real
        db.run("update thing set body = %s where space = %s and kind = 'customer' and id = %s", json.dumps(r["body"]), BANK, r["id"])


@pytest.fixture
def case(ask, db):
    return lambda customer="ane", says=SAYS, starter="customer": Case(ask, db, customer, says, starter)


class Case:
    def __init__(self, ask, db, customer, says, starter):
        self.ask, self.db, self.customer, self.store = ask, db, customer, Store(db, BANK)
        status, new = ask("flows_start", "hugo", flow=FLOW, customer=customer, said={"message": says}, **{"as": starter})
        assert status == 200, new
        self.id = new["id"]

    def answers(self, says):
        return self.ask("flows_answered", "hugo", case=self.id, yes=says is not None, says=says)

    @property
    def row(self):
        return self.store.get(self.id)[0]

    @property
    def at(self):
        row = self.row
        return row["state"], row["now"].get("action") or row["now"].get("why")

    @property
    def made(self):
        return [(e["operation"], e["told"]) for e in self.store.get(self.id)[2]]

    @property
    def them(self):
        return self.store.customers()[self.customer]


@pytest.mark.parametrize("starter", ["customer", "operator"])
def test_a_message_only_makes_it_ask(case, starter):
    c = case(starter=starter)
    assert c.at == ("waiting", "phone-ask") and c.row["facts"]["new_phone"] == NEW
    assert [o for o, _ in c.made] == ["app.ask"] and c.made[0][1]["new_number"] == NEW and c.them["phone"] == "+34400100215"


def test_it_was_not_them(case):
    c = case()
    c.answers("it was not me")
    assert c.at == ("person", "phone-look") and c.them["fraud_alert"] is True and c.them["phone"] == "+34400100215"
    c.ask("flows_do", "hugo", case=c.id, action="phone-look", choice="all of them are theirs")
    assert c.at[0] == "finished" and c.row["facts"]["outcome"] == "refused" and [o for o, _ in c.made] == ["app.ask", "alerts.open", "app.send"]
    assert c.them["phone"] == "+34400100215"
    other = case()      # the alert is that of the customer, so it stops the next one before anybody is asked
    assert other.at == ("stuck", "rules") and "For security reasons" in other.row["now"]["says"][0]["says"] and not other.made


def test_it_was_them_and_the_code_goes_to_the_old_phone(case):
    c = case()
    c.answers("it was me")
    assert c.at[0] == "identity" and c.made[-1][0] == "identity.send" and c.made[-1][1]["telephone"] == "+34400100215" and c.them["phone"] == "+34400100215"
    c.ask("flows_prove", "hugo", case=c.id, code=c.row["now"]["code"])
    assert c.at[0] == "finished" and c.row["facts"]["outcome"] == "changed" and c.them["phone"] == NEW and c.them["fraud_alert"] is False


def test_whoever_says_yes_without_the_old_phone_changes_nothing(case):
    c = case()
    c.answers("it was me")
    for _ in range(3):
        c.ask("flows_prove", "hugo", case=c.id, code="")
    assert c.at == ("stuck", "identity") and c.them["phone"] == "+34400100215"


def test_nobody_answers_and_nobody_has_written_what_then(case, ask):
    c = case()
    c.answers(None)
    assert c.at == ("stuck", "rules") and c.row["facts"]["answer"] == "nobody answers" and not c.row["now"]["says"] and c.them["phone"] == "+34400100215"
    _, found = ask("flows_cards", "hugo", flow=FLOW, country="ES")
    assert any(q["when"].get("answer") == "nobody answers" for q in found["questions"])
    assert not [s["id"] for s in found["steps"] if s["loose"]] and [s["id"] for s in found["steps"] if s["anyway"]] == ["phone-alert"]
    assert {r["id"] for s in found["steps"] if s["id"] == "phone-change" for r in s["rules"] if r["shared"]} == {"active-customer", "no-fraud-alert"}


@pytest.mark.parametrize("says", ["yes", "", None])
def test_only_the_answers_of_the_card(case, says):
    c = case()
    assert c.ask("flows_answered", "hugo", case=c.id, yes=True, says=says)[0] == 400 and c.at == ("waiting", "phone-ask")


def test_from_an_address_that_nobody_knows_nobody_is_asked(case):
    c = case(customer=None)
    assert c.at == ("stuck", "who") and not c.made
    c.ask("flows_identify", "hugo", case=c.id, customer="ane")
    assert c.at == ("waiting", "phone-ask")


def test_without_a_number_a_person_writes_it(case):
    c = case(says="I have changed my phone, please call me")
    assert c.at == ("stuck", "read")
    assert c.ask("flows_fill", "hugo", case=c.id, values={"new_phone": "the new one"})[0] == 400
    c.ask("flows_fill", "hugo", case=c.id, values={"new_phone": "+34 400 100 873"})
    assert c.at == ("waiting", "phone-ask") and c.row["facts"]["new_phone"] == NEW


@pytest.mark.parametrize("text,value", [("call +34 400 100 873.", NEW), ("400-100-873", "400100873"), ("on 2026-12-29", None), ("ES91 2100 0418 4502 0005 1332", None)])
def test_what_has_the_shape_of_a_telephone(text, value):
    assert reading.read(text, {"x": {"type": "phone", "says": "it"}}, reading.by_pattern) == {"x": value}


@pytest.mark.parametrize("change,says", [(lambda a: a["wait"].pop("answers"), "answers of wait"), (lambda a: a.update(sets={"answer": "yes"}), "answers of wait"), (lambda a: a.pop("wait"), "how many days")])
def test_the_card_that_asks_says_what_may_be_answered(ask, db, published, change, says):
    import copy

    from assistant.knowledge import Company
    from flows.systems import Systems
    model, all_cards = cards.together(BANK, Company(db, BANK, published[BANK]), Systems.KNOWN)
    all_cards = copy.deepcopy(all_cards)
    change(all_cards["action"]["phone-ask"])
    assert any(says in x for x in cards.problems(model, all_cards, Systems.KNOWN))
