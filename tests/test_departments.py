"""Departments with roles and with people: what reaches somebody because of the department they belong to, that it lets them sign nothing, and that changing it needs a yes. No key."""
import copy

import pytest
from test_access import ask, noted, today  # noqa: F401
from test_clashes import FIVE, SEVEN
from test_extracting import BANK, add, article, run, says, written  # noqa: F401
from test_extracting import desk as console  # noqa: F401
from test_finding import key  # noqa: F401
from test_signing import Draft, decide, desk, send  # noqa: F401

from assistant import loading
from desk import api, people, reviewing
from knowledge import check

DOCUMENTS, CARDS = loading.from_files(BANK)
LIMITS = "card-limits"


@pytest.fixture
def about_cards(console, says):  # noqa: F811
    """Two documents about cards that do not agree, and what the program shows of it."""
    clash = {"number": 1, "concept": "card", "field": "hold", "question": "How long is money on hold?", "values": [("7 days", "7 days"), ("5 days", "5 days")]}
    both = {"topics": [LIMITS], "concepts": ["card"]}
    says.read = {"on hold": both, "comes back": both}
    says.clashes[LIMITS], says.write[LIMITS] = [clash], [article("How long is the money on hold in a hotel?", ("It is released after {clash 1}.", "7 days"))]
    for text, name in ((SEVEN, "Help: accounts"), (FIVE, "Help: cards")):
        add(console, text, name=name, weight="helps")
    run(console, "teresa", topic=LIMITS)


def clashes_of(console, who):  # noqa: F811
    return [r for r in console("inbox_list", who)["look"] if r["what"] == "clash"]


# ---- What the cards say

def test_the_people_of_the_file_belong_to_departments_that_there_are():
    for company in loading.companies():
        cards = loading.from_files(company)[1]
        assert {p["department"] for p in people.of_file(company).values() if "department" in p} <= cards["department"].keys()


@pytest.mark.parametrize("change, wrong", [
    (lambda c: c["department"]["cards"].pop("human_hours"), "department cards: missing human_hours"),
    (lambda c: c["concept"]["card"].update(_dep="legal"), "concept card: department legal does not attend customers"),
    (lambda c: next(iter(c["escalation"].values())).update(hands_over_to="legal"), "hands_over_to is legal, which does not attend customers"),
    (lambda c: c["department"]["legal"].update(roles=["judge"]), "points at role judge, which does not exist"),
    (lambda c: c["department"]["legal"].pop("roles"), "role legal: nobody can have it")])
def test_what_is_refused(change, wrong):
    c = check.in_market(copy.deepcopy(CARDS), "ES")
    for kind, group in c.items():
        for card in group.values():
            card.update(check.with_hours(kind, card))
    assert not check.check_cards(DOCUMENTS["model"], c)
    change(c)
    assert [e for e in check.check_cards(DOCUMENTS["model"], c) if wrong in e]


def test_customers_never_hear_of_a_department_that_does_not_attend_them():
    for reader in ("customer", "visitor"):
        there = check.for_assistant(DOCUMENTS["model"], check.in_market(CARDS, "ES"), reader)["department"]
        assert "cards" in there and not {"legal", "risk"} & there.keys()


# ---- What it gives, and what it does not

def test_its_people_look_and_answer_but_never_sign(db, published):
    sofia = people.person(db, BANK, "sofia")
    assert (sofia.department, sofia.roles, sofia.permissions) == ("legal", ("legal",), ())
    assert people.may(sofia, "read") and people.somewhere(sofia, "read") and api.opens(sofia, "inbox") and not api.opens(sofia, "access")
    assert not [v for v in people.VERBS - {"read"} if people.may(sofia, v) or people.somewhere(sofia, v)]
    found = reviewing.Reviewing(CARDS, people.staff(db, BANK))
    assert set(found.of("contradiction", "cards", ["ES"])) == {"sofia", "bruno"} and "sofia" not in found.of("contradiction", "accounts", ["ES"])
    assert found.of("contradiction", "cards", ["ES"])["sofia"].shown() == {"key": "legal", "role": "Legal", "review": "contradictions-of-cards", "rule": "Legal decides when two documents about cards do not agree"}


def test_whoever_audits_gets_no_role_from_a_department(db, ask):  # noqa: F811
    db.run("update person set department = 'legal' where company = %s and id = 'claire'", BANK)
    assert people.person(db, BANK, "claire").roles == ()
    db.run("update person set department = null where company = %s and id = 'claire'", BANK)


def test_the_console_says_what_they_are(db, published):
    names, sofia = api.names_in(db, BANK), people.person(db, BANK, "sofia")
    assert people.role(sofia, names) == people.functions(sofia, names, {}) == "Legal"
    assert people.in_words(sofia, names, {}) == ["You belong to Legal, so what Legal looks at reaches your inbox, and you can answer it. It lets you sign nothing."]
    legal = next(g for g in api.sign_in(db, BANK)["groups"] if g["id"] == "legal")
    assert {p["id"] for p in legal["people"]} == {"sofia", "bruno"}
    andres = people.person(db, BANK, "andres")      # his department gives him a role that he already has: it is not said twice
    assert andres.department == "risk" and people.functions(andres, names, {}) == "Risk and compliance"


# ---- Changing who belongs to it

def test_another_department_waits_for_whoever_is_responsible(db, ask):  # noqa: F811
    ask("move", "marta", 403, person="oscar", department="legal", reason="He is a lawyer")
    ask("move", "iker", 403, person="iker", department="legal", reason="Me")
    ask("move", "iker", 400, person="oscar", department="courts", reason="x")
    ask("move", "iker", 400, person="oscar", department="lending", reason="x")
    ask("move", "iker", 400, person="oscar", department="legal", reason=" ")
    ask("move", "iker", person="oscar", department="legal", reason="He is a lawyer")
    (request,) = ask("list", "iker")["requests"]
    assert request["says"] == ["Óscar Rey will belong to Legal, and not to Lending. What Legal looks at reaches them, and they can answer it. It lets them sign nothing."]
    assert people.person(db, BANK, "oscar").roles == () and request["decides"] == "Alba Rey"
    ask("move", "iker", 409, person="oscar", department="cards", reason="Another")
    ask("answer", "alba", request=request["id"], decision="accept")
    assert people.person(db, BANK, "oscar").roles == ("legal",) and people.may(people.person(db, BANK, "oscar"), "handle_case", "lending", "ES")
    assert ask("get", "iker", person="oscar")["department"] == "legal" and any("Legal" in (r["says"] or "") for r in ask("get", "iker", person="oscar")["record"])


def test_refusing_it_changes_nothing(db, ask):  # noqa: F811
    ask("move", "iker", person="oscar", department="legal", reason="He is a lawyer")
    ask("answer", "alba", request=ask("list", "iker")["requests"][0]["id"], decision="refuse", reason="He is not")
    assert people.person(db, BANK, "oscar").department == "lending"


def test_leaving_a_role_without_anybody_is_said_first(db, ask):  # noqa: F811
    ask("suspend", "iker", person="bruno", reason="Away")
    last = "Nobody has the role Legal. What it looks at goes to whoever is next."
    assert ask("move", "iker", person="sofia", department=None, reason="She leaves")["sure"] == [last]
    ask("move", "iker", person="sofia", department=None, reason="She leaves", sure=True)
    request = ask("list", "iker")["requests"][-1]
    assert request["says"] == ["Sofía Mena will not belong to Legal, or to any other department."]
    noted(ask, request, sure=True)
    assert last in [x["says"] for x in ask("list", "iker")["solve"]]
    assert {w.role for w in reviewing.Reviewing(CARDS, people.staff(db, BANK)).of("contradiction", "cards", ["ES"]).values()} == {"Risk and compliance"}      # and it is not lost


def test_only_risk_signs_the_roles_of_a_department(desk):  # noqa: F811
    draft = Draft(desk, "marta", kind="department", card="accounts")
    draft.put({"kind": "department", "card": "accounts"}, roles=["legal"])
    send(draft)
    assert desk("risk", "marta", id=draft.id)["risk"] == "high"
    decide(desk, draft, "luis", status=403)
    decide(desk, draft, "andres")


# ---- From two documents to the answer of Legal

def test_a_contradiction_about_cards_is_for_legal(console, db, about_cards):  # noqa: F811
    (k,) = console("clash_list", "marta", topic=LIMITS)["clashes"]
    assert k["reviewers"] == "Legal" and k["team"] == "Cards"
    console("clash_ask", "teresa", id=k["id"], revision=k["revision"])
    assert not clashes_of(console, "andres")
    (r,) = clashes_of(console, "sofia")
    assert r["because"]["role"] == "Legal" and r["full"]["answers"] and clashes_of(console, "bruno")
    console("clash_settle", "andres", status=403, id=k["id"], revision=r["full"]["revision"], chosen=0)
    done = console("clash_settle", "sofia", id=k["id"], revision=r["full"]["revision"], chosen=next(v["n"] for v in r["full"]["values"] if v["value"] == "7 days"))
    assert done["state"] == "settled" and done["by"] == "Sofía Mena" and not clashes_of(console, "bruno")
    draft = db.one("select id, revision from draft where company = %s and origin = 'ai' order by id desc limit 1", BANK)
    console("draft_ask", "sofia", status=403, id=draft["id"], revision=draft["revision"], reason="Mine")
