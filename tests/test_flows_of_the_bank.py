"""The flow of the invented bank: a charge that the customer does not recognise. Through the pages, with the real permissions of its staff. It needs the database, and no key."""
import copy
import json

import pytest

from desk import api, flows
from flows.asking import dead_ends
from flows.seeding import seed
from flows.store import Store

BANK, FLOW = "banco-alisio", "charge-case"


@pytest.fixture
def ask(db, published):
    seed(db, BANK)

    def ask(name, person, **given):
        status, body = api.answer(db, name, person, json.dumps({"company": BANK, **given}))
        return status, json.loads(json.dumps(body, default=str))
    yield ask
    db.run("delete from flow_case where company = %s", BANK)


@pytest.fixture
def case(ask, db):
    return lambda customer, charge, by="hugo", answer="not theirs": Case(ask, db, customer, charge, by, answer)


class Case:
    def __init__(self, ask, db, customer, charge, by, answer):
        self.ask, self.store = ask, Store(db, BANK)
        status, new = ask("flows_start", by, flow=FLOW, customer=customer, said={"card-payment": charge, "what": "It is not mine"}, **{"as": "operator"})
        assert status == 200, new
        self.id = new["id"]
        if answer:
            self.do(by, "charge-ask", answer)

    def do(self, who, action, choice=None):
        return self.ask("flows_do", who, case=self.id, action=action, **({"choice": choice} if choice else {}))

    def answered(self, yes):
        return self.ask("flows_answered", "hugo", case=self.id, yes=yes)

    def sign(self, who):
        return self.ask("flows_sign", who, case=self.id, yes=True)

    def prove(self):
        return self.ask("flows_prove", "hugo", case=self.id, code=self.row["now"]["code"])

    @property
    def row(self):
        return self.store.get(self.id)[0]

    @property
    def at(self):
        row = self.row
        return row["state"], row["now"].get("action") or row["now"].get("why")

    @property
    def did(self):
        return [s["action"] for s in self.store.get(self.id)[1] if s["action"]]

    @property
    def made(self):
        """What the systems did, in no order."""
        return sorted(e["operation"] for e in self.store.get(self.id)[2])


def test_a_small_charge_only_needs_the_call(case):
    c = case("ane", "y-ane-1")
    assert c.at == ("waiting", "charge-claim") and c.did == ["charge-shop", "charge-ask", "charge-block", "charge-no-review", "charge-credit", "charge-claim"]
    assert c.made == ["cards.block", "mail.ask", "payments.pay"] and c.row["facts"]["credit"] == "for now"
    c.answered(False)
    assert c.at[0] == "finished" and c.row["facts"]["outcome"] == "refunded" and c.made.count("payments.pay") == 1


def test_with_the_real_name_of_the_shop_they_may_remember_it(case):
    c = case("ane", "y-ane-1", answer="theirs")
    assert c.at[0] == "finished" and c.row["facts"]["outcome"] == "recognised" and c.made == ["mail.send"]


def test_a_big_one_needs_proof_somebody_else_and_a_signature(case):
    c = case("jonas", "y-jonas-1")
    assert c.at[0] == "identity" and c.made == ["cards.block", "identity.send"]      # the card does not wait for anybody to prove anything
    c.prove()
    assert c.at == ("person", "charge-credit") and c.row["now"]["who"] == ["nerea"]
    assert "registered the case" in c.ask("flows_get", "hugo", case=c.id)[1]["waits"]["why_not"] and c.do("hugo", "charge-credit")[0] == 400
    c.do("nerea", "charge-credit")
    assert c.at[0] == "signature" and "payments.pay" not in c.made and c.sign("hugo")[0] == 400 and c.sign("nerea")[0] == 403
    c.sign("pablo")
    assert c.at == ("waiting", "charge-claim") and c.made.count("payments.pay") == 1


@pytest.mark.parametrize("review,then", [("fraud", "identity"), ("not fraud", "finished")])
def test_the_pin_is_looked_into_by_a_person(case, review, then):
    c = case("jonas", "y-jonas-2")
    assert c.at == ("person", "charge-review") and "cards.block" in c.made
    c.do("hugo", "charge-review", review)
    assert c.at[0] == then and "payments.pay" not in c.made


def test_a_subscription_does_not_block_the_card(case):
    c = case("ane", "y-ane-2")
    assert c.at == ("waiting", "charge-claim") and "cards.block" not in c.made and c.row["facts"]["card"] == "stays"


def test_the_shop_proves_that_they_bought_it(case):
    c = case("ane", "y-ane-1")
    c.answered(True)
    assert c.at == ("person", "charge-judge")
    c.do("hugo", "charge-judge", "the shop is right")
    assert c.at == ("person", "charge-take-back") and c.do("hugo", "charge-take-back")[0] == 400
    c.do("nerea", "charge-take-back")
    assert c.at[0] == "signature" and "payments.take" not in c.made
    c.sign("pablo")
    assert c.at[0] == "finished" and c.row["facts"]["outcome"] == "taken back" and c.made.count("payments.take") == 1


def test_the_bank_says_that_the_customer_is_right(case):
    c = case("ane", "y-ane-1")
    c.answered(True)
    c.do("hugo", "charge-judge", "the customer is right")
    assert c.at[0] == "finished" and c.row["facts"]["credit"] == "for good"


def test_an_alert_stops_the_money_and_not_the_block(case):
    """With the rule of the assistant."""
    c = case("bruno", "y-bruno-1")
    assert c.at == ("stuck", "rules") and "For security reasons" in c.row["now"]["says"][0]["says"]
    assert c.did == ["charge-shop", "charge-ask", "charge-block"] and c.made == ["cards.block"]
    c.ask("flows_again", "hugo", case=c.id)
    assert c.at[0] == "stuck" and c.made == ["cards.block"]


def test_with_an_alert_they_may_still_remember_it(case):
    c = case("bruno", "y-bruno-1", answer="theirs")
    assert c.at[0] == "finished" and c.made == ["mail.send"]


def test_the_card_is_blocked_also_when_nobody_can_give_the_money_back(case):
    c = case("jonas", "y-jonas-1", by="nerea")      # nobody else has enough limit
    assert c.at == ("stuck", "rules") and c.made == ["cards.block"]


def test_what_the_bank_adds_for_the_flows(ask, db):
    """They already use the console: they get what a rule reads, and nobody new comes in."""
    assert db.one("select body from human_agent where space = %s and id = 'es-cards'", BANK)["body"] == {"department": "cards", "market": "ES", "goodwill_limit": 20, "pay_limit": 1000}
    db.run("""update human_agent set body = body || '{"pay_limit": 70}' where space = %s and id = 'es-cards'""", BANK)
    seed(db, BANK)
    assert db.one("select body->>'pay_limit' as x from human_agent where space = %s and id = 'es-cards'", BANK)["x"] == "70"      # what somebody has changed stays
    db.run("""update human_agent set body = body || '{"pay_limit": 1000}' where space = %s and id = 'es-cards'""", BANK)


def test_the_process_and_its_questions(ask):
    _, found = ask("flows_cards", "hugo", flow=FLOW, country="ES")
    steps, says = {s["id"]: s for s in found["steps"]}, " ".join(q["says"] for q in found["questions"])
    assert steps["charge-credit"]["proof"] == "If the amount of the card payment is more than 100" and steps["charge-credit"]["signature"] == "If the amount of the card payment is more than 500"
    assert [s["id"] for s in found["steps"] if s["anyway"]] == ["charge-block"] and not [s["id"] for s in found["steps"] if s["loose"]] and [r["id"] for r in steps["charge-credit"]["rules"] if r["shared"]] == ["dispute-window", "no-fraud-alert"]
    assert "120 days" in says and "above the limit" in says and "For security reasons" in says and found["seen"] > found["stuck"] > 0


# ---- An account that is blocked because it may be fraud

BLOCK = "suspicion-case"


@pytest.fixture
def blocked(ask, db):
    def begin(customer, answer):
        case = Case.__new__(Case)
        case.ask, case.store = ask, Store(db, BANK)
        case.id = ask("flows_start", "hugo", flow=BLOCK, customer=customer, said={"account": f"a-{customer}", "what": "Four transfers in ten minutes"}, **{"as": "operator"})[1]["id"]
        case.do("hugo", "block-look", "it may be fraud")
        assert case.at == ("person", "block-call") and case.made == ["accounts.block"]      # before anybody calls
        case.do("hugo", "block-call", answer)
        return case
    return begin


def test_it_was_them(blocked):
    c = blocked("ane", "it was them")
    assert c.at[0] == "identity" and "accounts.unblock" not in c.made
    c.prove()
    assert c.at[0] == "finished" and c.row["facts"]["outcome"] == "unblocked" and c.made.count("accounts.unblock") == 1


def test_it_was_not_them(blocked):
    c = blocked("jonas", "it was not them")
    c.prove()
    assert c.at == ("person", "block-move")
    c.do("hugo", "block-move")
    assert c.at[0] == "signature" and "accounts.move" not in c.made      # 1,890 euros
    c.sign("pablo")
    assert c.at[0] == "finished" and c.did[-3:] == ["block-move", "block-close", "block-tell"]


@pytest.mark.parametrize("answer", ["nobody answers", "the customer has died"])
def test_what_nobody_has_written_stops_with_the_account_blocked(blocked, answer):
    c = blocked("ane", answer)
    assert c.at == ("stuck", "rules") and c.made == ["accounts.block"] and c.row["now"]["says"] == []


def test_each_thing_that_nobody_has_written_is_a_question(ask):
    """Those without a rule that says why are not mixed in one."""
    _, found = ask("flows_cards", "hugo", flow=BLOCK, country="ES")
    no_card = [q["when"] for q in found["questions"] if not q["step"]]
    assert len(found["questions"]) == 4 and len(no_card) == 3 and [q["step"] for q in found["questions"] if q["step"]] == ["Close the old account"]
    assert {w.get("answer") for w in no_card} == {"nobody answers", "the customer has died", None} and next(w for w in no_card if "answer" not in w)["account state"] == "blocked"


def test_an_answer_closes_its_question_and_no_other(db, ask):
    desk = flows.Desk(db, BANK, None)
    actions = copy.deepcopy(desk.cards["action"])
    actions["block-heirs"] = {**actions["block-nothing"], "id": "block-heirs", "conditions": [[f"{BLOCK}.answer", "=", "the customer has died"], [f"{BLOCK}.outcome", "=", None]], "sets": {"outcome": "for the heirs", "message": "not needed"}}
    found = dead_ends(desk.model, {**desk.cards, "action": actions}, BLOCK, "ES", *desk.staff("cards", "ES"))
    assert len(found["questions"]) == 3 and "the customer has died" not in [q["when"].get("answer") for q in found["questions"]]
