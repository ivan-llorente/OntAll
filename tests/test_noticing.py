"""What OntAll Flows and the services of the backend tell the inbox: a case that cannot go on and a new version, for whoever the cards say, and what that lets them do. It needs the database, and no key."""
import copy

import pytest
from test_backends import SERVICE, SHOP
from test_backends import shop as services  # noqa: F401
from test_flows import ask, shop  # noqa: F401
from test_signing import Draft, desk  # noqa: F401

from assistant import loading
from desk import people, reviewing

CARDS = loading.from_files(SHOP)[1]


@pytest.fixture
def says(monkeypatch):
    """The reviews of the shop with others on top, without publishing them."""
    real = reviewing.Reviewing

    def change(*reviews):
        cards = copy.deepcopy(CARDS)
        cards["review"].update({r["id"]: {"_dep": "returns", **r} for r in reviews})
        monkeypatch.setattr(reviewing, "Reviewing", lambda _, staff: real(cards, staff))
    return change


def looks(ask, who, what):  # noqa: F811
    status, got = ask("inbox_list", who)
    assert status == 200, got
    return [r for r in got["look"] if r["what"] == what]


TO_RISK = {"id": "stuck-of-returns", "rule": "Risk looks at a refund that cannot go on", "incident": "stuck-case", "departments": ["returns"], "reviewed_by": ["risk"]}
TO_MARKET = {"id": "versions-of-returns", "rule": "Risk looks at the versions of returns", "incident": "new-version", "departments": ["returns"], "reviewed_by": ["risk"]}


# ---- A case that cannot go on

def test_a_case_that_cannot_go_on_reaches_whoever_attends_it(ask, shop):  # noqa: F811
    id = shop.refund("o2")      # too late for the rules of Spain
    (r,) = looks(ask, "nora", "flow")
    assert (r["case"], r["why"], r["team"]) == (id, "No rule lets anybody go on", "Returns and warranty") and any("More than 30 days" in x for x in r["says"])
    assert r["because"] == {"key": "care", "role": "Human agent", "review": "stuck-cases", "rule": "Whoever attends the cases of the department looks at one that cannot go on"}
    assert not looks(ask, "bea", "flow") and not looks(ask, "rita", "flow")      # Risk, and who attends Portugal
    assert ask("flows_close", "nora", case=id, why="Too late")[0] == 200 and not looks(ask, "nora", "flow")


def test_a_case_that_goes_on_is_in_no_inbox(ask, shop):  # noqa: F811
    shop.refund()
    assert not looks(ask, "nora", "flow")


def test_another_review_sends_it_to_others_who_can_open_it_only_while_it_is_stuck(ask, shop, says):  # noqa: F811
    stuck, fine = shop.refund("o2"), shop.refund("o4")
    assert ask("flows_get", "bea", case=stuck)[0] == 400
    says(TO_RISK)
    assert [r["case"] for r in looks(ask, "bea", "flow")] == [stuck] and not looks(ask, "nora", "flow")
    assert looks(ask, "bea", "flow")[0]["because"]["review"] == "stuck-of-returns"
    assert ask("flows_get", "bea", case=stuck)[0] == 200 and ask("flows_get", "bea", case=fine)[0] == 400
    assert ask("flows_get", "nora", case=stuck)[0] == 200      # it is still of her team
    assert ask("flows_list", "bea")[0] == 403 and ask("flows_start", "bea", flow="refund-case", customer="elsa")[0] == 403
    assert ask("flows_do", "bea", case=stuck, action="refund-review", choice="accepted")[0] == 403      # looking at it is not deciding it
    status, after = ask("flows_close", "bea", case=stuck, why="It is too late, and nobody can make an exception")
    assert status == 200 and after["state"] == "closed"
    assert ask("flows_get", "bea", case=stuck)[0] == 400 and not looks(ask, "bea", "flow")


def test_whoever_looks_at_nothing_can_open_nothing(ask, shop):  # noqa: F811
    stuck = shop.refund("o2")
    for name in ("get", "close", "again", "identify", "fill"):
        assert ask(f"flows_{name}", "olga", case=stuck, why="x")[0] == 400
    assert shop.state(stuck) == ("stuck", "rules")


# ---- A new version of a service

def inbox(services, who):  # noqa: F811
    return [r for r in services.call("inbox_list", who)["look"] if r["what"] == "version"]


def test_a_new_version_reaches_the_head_of_the_department_until_it_is_signed(services):  # noqa: F811
    (r,) = inbox(services, "olga")
    assert (r["backend"], r["version"], r["before"], r["team"], r["wrote"]) == (SERVICE, "1.0", None, "Returns and warranty", False)
    assert r["because"]["review"] == "new-versions" and inbox(services, "tomas") and not inbox(services, "bea") and not inbox(services, "nora")
    services.signed()
    assert not inbox(services, "olga")
    services.call("backends_arrive", "nora", backend=SERVICE)
    (r,) = inbox(services, "olga")
    assert (r["version"], r["before"]) == ("1.1", "1.0")


def test_whoever_looks_at_it_answers_what_it_asks_and_does_not_sign_it(services, says):  # noqa: F811
    assert services.ask("backends_save", "bea", backend=SERVICE, version="1.0", answers={}, products={})[0] == 403
    says(TO_MARKET)
    assert inbox(services, "bea") and not inbox(services, "olga")
    view = services.save(who="bea")
    assert view["may"]["answer"] and inbox(services, "bea")[0]["wrote"]
    assert services.sign(view, "bea")[0] == 403
    assert services.sign(view, "olga")[0] == 200


# ---- Another one, from the console

def test_a_review_is_written_from_nothing(desk):  # noqa: F811
    given = {"kind": "review", "name": "Quality looks at the wrong replies about cards", "department": "cards", "incident": "wrong-reply"}
    desk("new", "andres", status=400, **{**given, "incident": "flood"})
    desk("new", "andres", status=400, **{**given, "incident": None})
    assert "already says it" in str(desk("new", "andres", status=400, **{**given, "incident": "contradiction"}))
    made = desk("new", "andres", **given)
    body = desk("get", "andres", id=made["id"], page={"kind": "review", "card": made["card"]})["piece"]["body"]
    assert (body["incident"], body["departments"], body["reviewed_by"]) == ("wrong-reply", ["cards"], ["owner", "market"])      # as it is today


def test_those_who_look_at_them_exist_in_every_company(db, published):
    for company in loading.companies():
        cards = loading.from_files(company)[1]
        found = reviewing.Reviewing(cards, people.staff(db, company))
        for department in (d for d, x in cards["department"].items() if x.get("only") != "agent"):
            assert found.of("new-version", department), (company, department)
