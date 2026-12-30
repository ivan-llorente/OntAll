"""Who looks at each incident: what the cards say, that it was so before there were cards, and that a change of the cards moves it once it is signed. No key."""
import copy
import itertools

import pytest
from test_clashes import clashes, last, only, settle, two  # noqa: F401
from test_extracting import BANK, says, written  # noqa: F401
from test_extracting import desk as console  # noqa: F401
from test_finding import key  # noqa: F401
from test_inbox import desk, reported, reports  # noqa: F401
from test_signing import Draft, decide, send

from assistant import loading
from desk import people, reviewing, wording
from desk.inbox import _from_anywhere
from knowledge import check

DOCUMENTS, CARDS = loading.from_files(BANK)
CARDS["review"].pop("contradictions-of-cards")      # the bank's own choice: test_departments.py has it. Here, only what there was before the cards
MARKETS, DEPARTMENTS = list(DOCUMENTS["company"]["markets"]), list(CARDS["department"])
STAFF = [people.Person(BANK, id, p["name"], True, None, None, tuple({**{s: [] for s in people.SCOPES}, "deputy_of": None, "until_date": None, **x} for x in p["permissions"])) for id, p in people.of_file(BANK).items()]
CONTRADICTIONS = {"kind": "review", "card": "contradictions"}


def cards(*reviews, **by_id):
    """The bank's, with other reviews: new ones, or some fields of those that there are."""
    result = copy.deepcopy(CARDS)
    result["review"].update({r["id"]: {"_dep": "customer-care", **r} for r in reviews})
    for id, fields in by_id.items():
        result["review"][id.replace("_", "-")] |= fields
    return result


def ids(cards, incident, *place, staff=STAFF, **more):
    return set(reviewing.Reviewing(cards, staff).of(incident, *place, **more))


# ---- The cards of the invented companies say what the program did before

def before(p, incident, dep, market):
    if incident == "stuck-case":
        return people.may(p, "handle_case", dep, market)
    if incident == "new-version":
        return people.may(p, "sign_as_owner", dep, market)
    if incident == "contradiction":
        return people.may(p, "sign_as_risk", dep, market)
    if incident == "lost-proof":
        return people.may(p, "sign_as_owner", dep, market, "article")
    return (people.may(p, "sign_as_market", dep, market, "article") if market else people.somewhere(p, "sign_as_market")) or people.may(p, "sign_as_owner", dep, market, "article")


@pytest.mark.parametrize("cards", [CARDS, {**CARDS, "review": {}, "role": {}, "incident": {}}], ids=["with the cards", "a release from before them"])
def test_everybody_gets_what_they_got(cards):
    for incident, dep, market in itertools.product(reviewing.INCIDENTS, DEPARTMENTS, [None, *MARKETS]):
        holds = _from_anywhere if incident == "wrong-reply" and not market else people.holds
        assert ids(cards, incident, dep, [market] if market else [], "article", holds=holds) == {p.id for p in STAFF if before(p, incident, dep, market)}, (incident, dep, market)


# ---- Which rule counts

def test_the_department_counts_before_the_general_one_and_a_country_has_its_own():
    c = cards({"id": "of-cards", "rule": "Quality decides", "incident": "contradiction", "departments": ["cards"], "reviewed_by": ["quality"], "by_market": {"PT": {"reviewed_by": ["quality", "risk"]}}})
    risk, quality = ids(CARDS, "contradiction", "cards", ["ES"]), {p.id for p in STAFF if people.holds(p, "quality", "cards", "ES")}
    assert quality and risk and not risk & quality
    assert ids(c, "contradiction", "cards", ["ES"]) == quality and ids(c, "contradiction", "accounts", ["ES"]) == risk
    assert ids(c, "contradiction", "cards", ["PT"]) >= quality | risk
    assert reviewing.Reviewing(c, STAFF).named("contradiction", "cards", ["PT"]) == "Risk and compliance and Quality"


def test_about_several_countries_it_is_for_whoever_has_all_of_them():
    one = [p.id for p in STAFF if people.holds(p, "risk", "cards", "PT") and not people.holds(p, "risk", "cards", "ES")]
    assert one and set(one) <= ids(CARDS, "contradiction", "cards", ["PT"]) and not set(one) & ids(CARDS, "contradiction", "cards", ["PT", "ES"])


def test_a_role_without_anybody_does_not_lose_the_incident():
    c = cards({"id": "of-cards", "rule": "Quality decides", "incident": "contradiction", "departments": ["cards"], "reviewed_by": ["quality"]})
    left = [p for p in STAFF if not people.holds(p, "quality", "cards", "ES")]
    found = reviewing.Reviewing(c, left).of("contradiction", "cards", ["ES"])
    assert set(found) == ids(CARDS, "contradiction", "cards", ["ES"]) and {w.review for w in found.values()} == {"contradictions"}


def test_why_says_the_role_and_the_rule():
    why = reviewing.Reviewing(CARDS, STAFF).of("contradiction", "cards", ["ES"])["andres"]
    assert why.shown() == {"key": "risk", "role": "Risk and compliance", "review": "contradictions", "rule": "Risk decides when two documents do not agree"}


# ---- What is not let in

@pytest.mark.parametrize("change, says", [
    (lambda c: c["review"]["contradictions"].update(reviewed_by=["market"]), "role market does not resolve contradiction"),
    (lambda c: c["review"]["contradictions"].update(reviewed_by=[]), "reviewed_by is empty"),
    (lambda c: c["review"]["contradictions"].update(reviewed_by=["lawyers"]), "points at role lawyers, which does not exist"),
    (lambda c: c["review"].update(other={**c["review"]["contradictions"], "id": "other"}), "review contradictions already says who looks at it there"),
    (lambda c: c["incident"].update(flood={"id": "flood", "_dep": "cards", "name": "A flood", "definition": "Water"}), "incident flood: the program does not find it"),
    (lambda c: c["role"].update(audit={"id": "audit", "_dep": "cards", "name": "Control", "covers": "All", "resolves": ["contradiction"]}), "role audit: nobody can have it")])
def test_what_would_leave_an_incident_without_anybody_is_refused(change, says):  # noqa: F811
    c = copy.deepcopy(CARDS)
    change(c)
    assert [e for e in check.check_cards(DOCUMENTS["model"], check.in_market(c, "ES")) if says in e]


@pytest.mark.parametrize("error, text", [
    ("role market does not resolve contradiction", "The role “Market reviewer” does not resolve “Two documents do not agree”. Choose another one, or change first what that role resolves."),
    ("review lost-proofs already says who looks at it there", "“The head of the department looks at a sentence that lost its proof” already says who looks at it there. Change that one, or choose another department."),
    ("reviewed_by is empty", "Reviewed by is empty.")])
def test_it_is_said_in_words(error, text):
    (found,) = wording.in_words({f"review contradictions: {error}": MARKETS}, CARDS, DOCUMENTS["company"], {("review", "contradictions"): {}})
    assert found["text"] == text and found["card"] == "contradictions"


def test_the_model_only_names_permissions_that_there_are():
    assert set(DOCUMENTS["model"]["reviewers"]) <= people.KEYS.keys() and all(set(x["starts"]) <= set(DOCUMENTS["model"]["reviewers"]) for x in DOCUMENTS["model"]["incidents"].values())


def test_the_customer_never_gets_them():
    for reader in ("customer", "visitor"):
        view = check.for_assistant(DOCUMENTS["model"], check.in_market(CARDS, "ES"), reader)
        assert not any(view.get(kind) for kind in ("incident", "role", "review"))


# ---- In the console

def test_a_signed_change_moves_the_reports(db, desk, reported):  # noqa: F811
    """Risk looks at wrong replies in place of the owner. Risk signs it, as any policy, and nothing changes until then. No document has to prove it."""
    reported(("article", "vela-price"))
    (r,) = reports(desk, "marta")
    assert r["because"]["role"] == "Head of a department" and r["because"]["review"] == "wrong-replies"
    draft = Draft(desk, "marta", kind="review", card="wrong-replies")
    draft.put({"kind": "review", "card": "wrong-replies"}, rule="Risk looks at a wrong reply", reviewed_by=["risk"])
    send(draft)
    assert reports(desk, "marta") and not reports(desk, "andres")
    decide(desk, draft, "luis", status=403)
    decide(desk, draft, "andres")
    assert not reports(desk, "marta") and [x["because"]["rule"] for x in reports(desk, "andres")] == ["Risk looks at a wrong reply"]


def test_who_gets_a_contradiction_can_answer_it_and_is_named(console, db, says, monkeypatch):  # noqa: F811
    """The question goes to the role that the cards say, and Risk, who does not look at it there, cannot answer."""
    changed = cards(contradictions={"reviewed_by": ["quality"], "rule": "Quality decides"})
    monkeypatch.setattr("desk.clashes.reviewing.Reviewing", lambda _, staff, real=reviewing.Reviewing: real(changed, staff))
    quality = next(p.id for p in STAFF if p.active and people.holds(p, "quality"))
    two(console, says)
    (k,) = clashes(console)
    got = console("clash_ask", id=k["id"], revision=k["revision"])
    assert got["reviewers"] == "Quality" and not [r for r in console("inbox_list", "andres")["look"] if r["what"] == "clash"]
    assert "Quality" in str(console("clash_settle", "andres", status=403, id=k["id"], revision=got["revision"], chosen=0))
    settle(console, "7 days", quality)
    assert only(db)["answer"] == "It is released after 7 days."
