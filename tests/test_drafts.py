"""Changing the content in a draft: what is saved, who may, what is told, and the release to test it. No key."""
import json
import re

import pytest

from assistant import loading
from assistant.knowledge import Company
from assistant.loading import check
from desk import api, drafts, wording
from desk.errors import Changed, Mistake, NotAllowed

BANK, SHOP = "banco-alisio", "tienda-marejada"
FEE, PRICE = {"kind": "article", "card": "avoid-vela-fee"}, {"kind": "article", "card": "vela-price"}
TOPIC = {"kind": "topic", "card": "account-fees"}


@pytest.fixture
def desk(db, published):
    """What the page can ask, as anybody of the staff. What the test wrote is deleted at the end."""
    before = db.one("select coalesce(max(id), 0) as n from draft")["n"]

    def ask(name, /, who="marta", company=BANK, status=200, **given):
        got, reply = api.answer(db, f"draft_{name}", who, json.dumps({"company": company, **given}))
        assert got == status, reply
        return reply
    yield ask
    db.run("delete from conversation where release in (select id from release where draft > %s)", before)
    db.run("delete from release where draft > %s", before)
    db.run("delete from draft where id > %s", before)


class Draft:
    """A draft with its revision, to write one edit after another."""

    def __init__(self, desk, who="marta", company=BANK, status=200, **piece):
        self.desk, self.who, self.company = desk, who, company
        self.id = desk("open", who, company, **piece)["id"]
        self.now = desk("get", who, company, id=self.id)

    def ask(self, name, /, who=None, status=200, **given):
        reply = self.desk(name, who or self.who, self.company, status, **{"id": self.id, "revision": self.now["draft"]["revision"], **given})
        if "draft" in reply:
            self.now = reply
        return reply

    def body(self, kind, card):
        return self.desk("get", self.who, self.company, id=self.id, page={"kind": kind, "card": card})["piece"]["body"]

    def put(self, piece, who=None, status=200, **changes):
        return self.ask("put", who, status, **piece, body={**self.body(**piece), **changes})


def without(body, *fields):
    return {k: v for k, v in body.items() if k not in fields}


def own(body, **countries):
    return {**body.get("by_market", {}), **countries}


def everything(db, release):
    return ({r["name"]: r["body"] for r in db.all("select name, body from document where release = %s", release)},
            {(r["kind"], r["id"]): r["body"] for r in db.all("select kind, id, body from source_card where release = %s", release)},
            {(r["market"], r["assistant"], r["kind"], r["id"]): r for r in db.all("select market, assistant, kind, id, topic, concepts, body from card where release = %s", release)})


# ---- 1 and 2: customers do not notice, and only what was edited changes

def test_changing_a_description_leaves_what_customers_get_as_it_was(db, desk, published):
    before, draft = everything(db, published[BANK]), Draft(desk, **TOPIC)
    draft.put(TOPIC, covers="What an account costs")
    release = drafts.release_for(db, draft.id)
    assert everything(db, published[BANK]) == before and drafts.active(db, BANK) == published[BANK] != release
    assert "Monthly fee, statements on paper" in Company(db, BANK).map("ES", "customer") and "What an account costs" in Company(db, BANK, release).map("ES", "customer")


def test_the_test_release_only_changes_in_what_was_edited(db, desk, published):
    draft = Draft(desk, **FEE)
    was, same = everything(db, published[BANK]), everything(db, drafts.release_for(db, draft.id))
    assert same == was
    draft.put(FEE, answer="Ask us.")
    now = everything(db, drafts.release_for(db, draft.id))
    assert now[0] == was[0] and {k for k in was[1].keys() | now[1].keys() if was[1].get(k) != now[1].get(k)} == {("article", "avoid-vela-fee")}
    assert {(k[0], *k[2:]) for k in was[2].keys() | now[2].keys() if was[2].get(k) != now[2].get(k)} == {(m, "article", "avoid-vela-fee") for m in ("ES", "FR", "IT")}
    row = db.one("select origin, parent, draft_revision, active from release where draft = %s", draft.id)
    assert row == {"origin": "draft", "parent": published[BANK], "draft_revision": 1, "active": False}


# ---- 3: undo

def test_undoing_a_field_keeps_the_others(desk):
    draft = Draft(desk, **PRICE)
    was = draft.body(**PRICE)
    draft.put(PRICE, answer="Six euros.", questions=["What is the price of Vela?"], by_market=own(was, DE={"answer": "Eight euros."}))
    assert {c["field"] for c in draft.now["piece"]["changes"]} == {"answer", "questions", "by_market.DE"}
    body = draft.ask("undo", **PRICE, field="answer")["piece"]["body"]
    assert body["answer"] == was["answer"] and body["questions"] == ["What is the price of Vela?"] and body["by_market"]["DE"]["answer"] == "Eight euros."
    draft.ask("undo", **PRICE, field="by_market.DE")
    now = draft.ask("undo", **PRICE, field="questions")
    assert now["pieces"] == [] and now["piece"]["state"] == "published" and now["piece"]["body"] == was
    draft.put(PRICE, answer="Six euros.")
    assert draft.ask("undo", **PRICE)["pieces"] == [] and draft.now["draft"]["authors"] == ["Marta Ríos"]      # still an author: they cannot sign it


def test_undoing_brings_back_a_country_that_was_taken_out(desk):
    draft = Draft(desk, **PRICE)
    was = draft.body(**PRICE)
    body = draft.put(PRICE, markets=["ES", "PT"], by_market={"PT": was["by_market"]["PT"]})["piece"]["body"]
    assert body["markets"] == ["ES", "PT"] and "DE" not in body["by_market"]
    body = draft.ask("undo", **PRICE, field="by_market.DE")["piece"]["body"]
    assert set(body["markets"]) == {"ES", "PT", "DE"} and body["by_market"] == was["by_market"]


def test_the_same_text_as_the_published_one_leaves_the_draft(desk):
    draft = Draft(desk, **FEE)
    was = draft.body(**FEE)
    assert len(draft.put(FEE, answer="Ask us.")["pieces"]) == 1
    assert draft.put(FEE, answer=f"  {was['answer']} ")["pieces"] == [] and draft.now["draft"]["revision"] == 2
    draft.put(FEE, answer=was["answer"])
    assert draft.now["draft"]["revision"] == 2       # nothing changed, so tests and signatures would still count


# ---- 4: gaps

def test_a_gap_can_be_saved_and_built_but_not_signed(db, desk):
    draft = Draft(desk, **FEE)
    assert drafts.signable(db, draft.id) == {"ok": False, "reasons": ["Nothing has been changed yet."]}
    draft.put(FEE, answer="Ask us before [Missing: the last day].")
    assert drafts.release_for(db, draft.id)
    says = "A fact is missing: the last day. It can be saved and tested, but not signed."
    assert drafts.signable(db, draft.id) == {"ok": False, "reasons": [says]} and draft.now["left"] == [says] and draft.now["piece"]["gaps"][0]["field"] == "answer"
    body = draft.body(**FEE)
    draft.put(FEE, answer="Ask us.", by_market=own(body, PT={"answer": "Until [missing: ]"}))
    assert draft.now["left"] == ["A fact about Portugal is missing. It can be saved and tested, but not signed."] and draft.now["piece"]["gaps"][0]["field"] == "by_market.PT"
    draft.put(FEE, by_market={"DE": body["by_market"]["DE"]})
    assert drafts.signable(db, draft.id) == {"ok": True, "reasons": []}


# ---- 5: two people

def test_the_second_who_saves_the_same_revision_loses_nothing(db, desk):
    draft = Draft(desk, **FEE)
    body, revision = draft.body(**FEE), draft.now["draft"]["revision"]
    draft.put(FEE, "luis", answer="With 1,500 € there is no fee.")
    late = draft.ask("put", status=409, **FEE, revision=revision, body={**body, "answer": "With 1,400 € there is no fee.", "questions": ["No fee?"]})
    now = late["now"]
    assert late["error"] == "Luis Otero has changed this draft meanwhile." and (now["name"], now["revision"]) == ("Luis Otero", 1) and now["body"]["answer"] == "With 1,500 € there is no fee."
    both = {d["field"]: ("".join(d["theirs"]), "".join(d["yours"])) for d in now["differences"]}
    assert both == {"answer": ("With 1,500 € there is no fee.", "With 1,400 € there is no fee."), "questions": ("How do I avoid the Vela fee?", "No fee?")}
    assert draft.body(**FEE)["answer"] == "With 1,500 € there is no fee."      # and Luis's stays until somebody chooses
    draft.ask("put", **FEE, revision=now["revision"], body={**body, "answer": "With 1,400 € there is no fee."})
    assert draft.now["draft"]["authors"] == ["Luis Otero", "Marta Ríos"]
    for call, more in (("undo", FEE), ("remove", FEE), ("settle", {**FEE, "keep": "mine"}), ("new", {"kind": "article", "topic": "account-fees", "name": "x"})):
        assert draft.ask(call, status=409, revision=0, **more)["now"]["by"] == "marta", call
    draft.desk("put", status=400, id=draft.id, **FEE, body=body)      # without a revision nobody knows what they were looking at


# ---- 6: new pieces, and removing

def test_a_new_article_is_in_its_topic_and_in_the_right_countries(db, desk):
    made = desk("new", kind="article", topic="account-fees", name="Is there a fee for children's accounts?")
    piece = {"kind": "article", "card": made["card"]}
    assert made["card"] == "is-there-a-fee-for-childrens-accounts"
    draft = Draft(desk, **FEE)
    draft.id, draft.now = made["id"], desk("get", id=made["id"])
    assert draft.now["piece"]["state"] == "new" and [p["text"] for p in draft.now["problems"]] == ["Answer is empty."]
    with pytest.raises(Mistake, match="Answer is empty"):
        drafts.release_for(db, draft.id)
    draft.put(piece, answer="No.", markets=["ES", "PT"], questions=["Another question"])
    assert draft.now["piece"]["id"] == made["card"]       # the id never changes
    c = Company(db, BANK, drafts.release_for(db, draft.id))
    assert {m for m in c.info["markets"] if made["card"] in c.topic(m, "customer", "account-fees")["articles"]} == {"ES", "PT"}
    again = desk("new", kind="article", topic="account-fees", name="Is there a fee for children's accounts?", id=draft.id, revision=draft.now["draft"]["revision"])
    assert again == {"id": draft.id, "kind": "article", "card": f"{made['card']}-2"}


def test_a_new_topic_with_its_first_article(db, desk):
    made = desk("new", kind="topic", department="accounts", name="Savings for children")
    assert made["card"] == "savings-for-children"
    article = desk("new", kind="article", topic=made["card"], name="Can a child save?", id=made["id"], revision=1)
    draft = Draft(desk, **FEE)
    draft.id, draft.now = made["id"], desk("get", id=made["id"])
    assert {p["text"] for p in draft.now["problems"]} == {"Description is empty.", "Choose at least one concept: they decide which rules and products come with it.", "Answer is empty."}
    draft.put({"kind": "topic", "card": made["card"]}, covers="Money for a child", concepts=["account"])
    draft.put({"kind": "article", "card": article["card"]}, answer="Yes.", concepts=["account"])
    assert "`savings-for-children`: Savings for children. Money for a child" in Company(db, BANK, drafts.release_for(db, draft.id)).map("IE", "customer")


@pytest.mark.parametrize("name, id", [("Ça coûte combien ?", "ca-coute-combien"), ("???", "piece"), ("guarantee", "guarantee-2")])
def test_ids_come_from_the_name_and_are_nobody_elses(desk, name, id):
    assert desk("new", kind="article", topic="account-fees", name=name)["card"] == id


def test_removing_says_first_who_needs_it(db, desk):
    draft = Draft(desk, **FEE)
    asked = draft.ask("remove", **FEE)
    assert len(asked["questions"]) == 2 and asked["refers"] == [] and draft.ask("get")["pieces"] == []
    now = draft.ask("remove", **FEE, sure=True)
    assert now["piece"]["state"] == "removed" and now["pieces"][0]["state"] == "removed"
    assert ("article", "avoid-vela-fee") not in everything(db, drafts.release_for(db, draft.id))[1]
    draft.ask("undo", **FEE)
    asked = draft.ask("remove", **TOPIC)
    assert len(asked["refers"]) == 10 and asked["refers"][0]["kind"] == "article"
    now = draft.ask("remove", **TOPIC, sure=True)
    assert len(now["problems"]) == 10 and "needs the topic “Account fees and prices”, which does not exist any more." in now["problems"][0]["text"] and now["problems"][0]["card"] == "account-fees"
    made = desk("new", kind="article", topic="account-number", name="Something new")
    assert desk("remove", id=made["id"], revision=1, kind="article", card=made["card"])["pieces"] == []       # it never was: nothing remains


# ---- 7 and 8: countries and permissions

def test_a_text_for_a_country_where_it_does_not_exist_is_refused(desk):
    draft = Draft(desk, **FEE)
    refused = draft.put(FEE, status=400, by_market=own(draft.body(**FEE), IE={"answer": "No fee."}))
    assert refused == {"error": "This article does not exist in Ireland, so it cannot have its own text there. Say first that it exists there.", "field": "by_market.IE"}
    draft.put(FEE, markets=["ES", "PT", "IT", "DE", "FR", "IE"], by_market=own(draft.body(**FEE), IE={"answer": "No fee."}))
    assert "markets" not in draft.now["piece"]["body"] and draft.now["sees"]["articles"][3]["n"] == 6      # everywhere needs no list


def test_a_market_reviewer_changes_only_their_country(desk):
    draft = Draft(desk, "joana", **FEE)
    was = draft.body(**FEE)
    assert draft.now["piece"]["can"] == {"common": False, "markets": ["PT"]} and draft.now["topic"]["can"] == {"common": False, "markets": ["PT"]}
    draft.put(FEE, by_market=own(was, PT={"answer": "Nothing."}))
    for changes in ({"answer": "x"}, {"questions": ["x"]}, {"by_market": own(was, DE={"answer": "x"})}, {"by_market": {"PT": {"answer": "Nothing."}}}, {"markets": ["ES", "PT"], "by_market": {"PT": {"answer": "Nothing."}}}):
        assert draft.put(FEE, status=403, **changes)["error"] == "You can only change what is said in Portugal."
    draft.put(FEE, markets=["ES", "IT", "DE", "FR"], by_market={"DE": was["by_market"]["DE"]})      # it does not exist in Portugal
    draft.ask("remove", status=403, **FEE)
    assert draft.ask("undo", **FEE)["pieces"] == []
    draft.put(FEE, "marta", answer="Marta's.")
    draft.ask("undo", "joana", 403, **FEE)
    draft.ask("undo", "joana", 403, **FEE, field="answer")
    desk("new", "joana", status=403, kind="article", topic="account-fees", name="x")


def test_who_may_open_and_what(desk):
    for who in ("claire", "andres", "iker", "carmen", None):
        desk("open", who, status=403, **FEE)
    for who in ("nuria", "lena"):      # an owner of another department proposes too, and Quality
        assert Draft(desk, who, **FEE).now["piece"]["can"]["common"]
    for kind, card in (("policy", "x"), ("action", "x"), ("escalation", "x"), ("nothing", "x"), ("article", "nothing"), ("article", 3)):
        desk("open", status=400, kind=kind, card=card)
    assert desk("open", status=400, kind="action", card="x")["error"] == "Actions cannot be changed here yet."
    draft = Draft(desk, **FEE)
    assert desk("get", "claire", id=draft.id)["piece"]["can"] == {"common": False, "markets": []}
    desk("put", "claire", status=403, id=draft.id, revision=0, **FEE, body={**draft.body(**FEE), "answer": "x"})
    desk("get", "olga", SHOP, 400, id=draft.id)      # it is of another company
    desk("discard", "olga", SHOP, 400, id=draft.id)


# ---- 9: every problem in words

def test_every_problem_is_said_without_internal_names(db, desk, published):
    """Each way of spoiling a piece from the page, against what check_all finds."""
    documents, cards = loading.cards_of(db, published[BANK])
    concept, reason, department = {"kind": "concept", "card": "account"}, {"kind": "reason", "card": next(iter(cards["reason"]))}, {"kind": "department", "card": "accounts"}
    changes = [
        (FEE, {"answer": ""}, "Answer is empty."), (FEE, {"questions": []}, "Write at least one question."), (FEE, {"concepts": []}, "Choose at least one concept"),
        (FEE, {"questions": ["Price?", "price?"]}, "The same question is written twice."),
        (FEE, {"questions": ["How much does Vela cost?"]}, "“How much does Vela cost?” is also a question of the article “How much does Vela cost?”"),
        ({"kind": "article", "card": "brisa-price"}, {"questions": ["how much does vela cost?"]}, "is also a question of the article “How much does Vela cost?” in "),
        (FEE, {"by_market": {"DE": {"answer": cards["article"]["avoid-vela-fee"]["answer"]}}}, "Germany's own answer is the same as the common one."),
        (FEE, {"by_market": {"DE": {"answer": ""}}}, "Germany's own answer is empty."),
        (FEE, {"markets": [], "by_market": {}}, "It does not exist in any country."),
        (FEE, {"concepts": ["gone"]}, "needs the concept a piece that is no longer there, which does not exist any more."),
        (TOPIC, {"covers": ""}, "Description is empty."), (TOPIC, {"name": ""}, "Name is empty."),
        (concept, {"definition": ""}, "Definition is empty."), (concept, {"data": []}, "needs “owner” in the data of “Account”."),
        (concept, {"markets": ["ES"]}, "needs the concept “Account”, which does not exist in "),
        (concept, {"relations": [{"verb": "has", "to": "gone"}]}, "is related to a piece that is no longer there"),
        ({"kind": "concept", "card": "customer"}, {"markets": ["ES"]}, "The assistant needs “Customer” in every country."),
        (reason, {"say": ""}, "What the customer is told is empty."), (department, {"owner": ""}, "Owner is empty.")]
    states = next((k for k, c in cards["concept"].items() if c.get("states") and any(a["target"] == k and any(x[0].endswith(".state") for x in a["conditions"]) for a in cards["action"].values())))
    changes.append(({"kind": "concept", "card": states}, {"states": ["other"]}, "in the states of "))
    needs = next(a["id"] for a in cards["article"].values() if a.get("needs_market_answer"))
    changes.append(({"kind": "article", "card": needs}, {"by_market": {}}, " needs its own text: here the common one is not enough."))
    ids = "|".join(re.escape(k) for group in cards.values() for k in group if "-" in k)
    for piece, change, says in changes:
        draft = Draft(desk, **piece)
        found = draft.put(piece, **change)["problems"]
        assert any(says in p["text"] for p in found), (piece, change, found)
        assert bool(loading.check_all(*drafts.cards_with(db, draft.id, published[BANK]))) or change.get("markets") == [], change
        for p in found:
            assert not re.search(rf"_|\brefs?\b|\bNone\b|by_market|check\.py|\b({ids})\b|\b[A-Z]{{2}}\b", p["text"]), p
            assert (p["kind"], p["card"]) == tuple(piece.values()) or piece["kind"] == "concept", p       # it goes with the piece that was changed
        assert drafts.signable(db, draft.id)["ok"] is False
        draft.ask("discard")


def test_what_nobody_can_cause_here_is_also_said_in_plain_words(companies):
    c = companies[BANK]
    cards = {k: {} for k in ["department", *check.PLURAL]}
    odd = ["article x: declared twice", "action x: it_has no_sense", "something else"]
    said = wording.in_words({e: [] for e in odd}, cards, c.info, {})
    assert len(said) == 3 and all("Tell whoever maintains the assistant." in p["text"] and "_" not in p["text"] for p in said)


# ---- 10: the releases to test

def test_ten_edits_leave_one_test_release(db, desk, published):
    draft = Draft(desk, **{"kind": "article", "card": "when-refunded"}, who="olga", company=SHOP)
    for n in range(10):
        draft.put({"kind": "article", "card": "when-refunded"}, answer=f"In {n} days.")
        release = drafts.release_for(db, draft.id)
        assert release == drafts.release_for(db, draft.id)
    assert [r["id"] for r in db.all("select id from release where draft = %s", draft.id)] == [release]
    db.run("insert into conversation (id, space, release, session) values ('t-draft', 'tests', %s, '{}')", release)
    draft.put({"kind": "article", "card": "when-refunded"}, answer="Soon.")
    last = drafts.release_for(db, draft.id)
    assert {r["id"] for r in db.all("select id from release where draft = %s", draft.id)} == {release, last}      # a conversation still reads the first one
    db.run("delete from conversation where id = 't-draft'")
    draft.ask("discard")
    assert not db.one("select 1 from release where draft = %s", draft.id)


def test_a_later_publication_gives_another_test_release(db, desk, published):
    draft = Draft(desk, **FEE)
    draft.put(FEE, answer="Ask us.")
    first = drafts.release_for(db, draft.id)
    publish(db, "brisa-price", answer="Free.")
    second = drafts.release_for(db, draft.id)
    cards = everything(db, second)[1]
    assert second != first and cards["article", "brisa-price"]["answer"] == "Free." and cards["article", "avoid-vela-fee"]["answer"] == "Ask us."


# ---- When what is published changes, or another draft has the same piece

def publish(db, article, **changes):
    documents, cards = loading.cards_of(db, drafts.active(db, BANK))
    cards["article"][article] = {**cards["article"][article], **changes}
    release = loading.build(db, BANK, documents, cards, "tests")
    with db.tx() as c:
        loading.activate(c, BANK, release)


def test_a_published_piece_that_changed_has_to_be_settled(db, desk):
    draft = Draft(desk, **FEE)
    was = draft.body(**FEE)
    draft.put(FEE, answer="Mine.")
    publish(db, "avoid-vela-fee", answer="Theirs.", questions=["A new question"])
    now = draft.ask("get")
    texts = {d["name"]: (d["began"], d["published"], d["yours"]) for d in now["piece"]["moved"]["differences"]}
    assert texts == {"Answer": (was["answer"], "Theirs.", "Mine."), "Questions": (was["questions"][0], "A new question", was["questions"][0])}
    assert drafts.signable(db, draft.id)["reasons"] == ["“How do I avoid the Vela fee?”: the published version has changed since you began."]
    now = draft.ask("settle", **FEE, keep="mine")
    assert now["piece"]["moved"] is None and (now["piece"]["body"]["answer"], now["piece"]["body"]["questions"]) == ("Mine.", ["A new question"]) and drafts.signable(db, draft.id)["ok"]
    assert [c["field"] for c in now["piece"]["changes"]] == ["answer"]
    publish(db, "avoid-vela-fee", answer="Theirs again.")
    assert draft.ask("settle", **FEE, keep="published")["pieces"] == [] and draft.body(**FEE)["answer"] == "Theirs again."
    draft.ask("settle", status=400, **FEE, keep="mine")


def test_two_drafts_with_the_same_piece_both_say_it(desk):
    one, two = Draft(desk, **FEE), Draft(desk, "joana", **FEE)
    assert two.id != one.id
    one.put(FEE, answer="Mine.")
    two.put(FEE, by_market=own(two.body(**FEE), PT={"answer": "Nada."}))
    assert one.ask("get")["piece"]["others"] == [{"id": two.id, "text": "Joana Pires also has a draft with this piece."}]
    assert two.ask("get")["piece"]["others"] == [{"id": one.id, "text": "Marta Ríos also has a draft with this piece."}]


# ---- Opening, listing, discarding

def test_change_opens_the_draft_that_the_person_already_has(desk):
    draft = Draft(desk, **FEE)
    assert desk("open", **FEE)["id"] == draft.id and desk("open", **PRICE)["id"] != draft.id
    draft.put(FEE, answer="Mine.")
    draft.put(TOPIC, covers="Costs")
    assert desk("open", **TOPIC)["id"] == desk("open", **FEE)["id"] == draft.id and len(draft.now["pieces"]) == 2
    mine = desk("list", mine=True)["drafts"]
    assert [(d["id"], d["pieces"], d["author"], d["mine"]) for d in mine] == [(draft.id, 2, "Marta Ríos", True)]      # those without changes are not shown
    assert desk("list", "joana", mine=True)["drafts"] == [] and [d["id"] for d in desk("list", "joana")["drafts"]] == [draft.id]
    desk("discard", "joana", status=403, id=draft.id)
    draft.ask("discard")
    assert draft.ask("get")["draft"]["state"] == "discarded" and desk("list")["drafts"] == []
    draft.put(FEE, status=400, answer="More.")
    assert desk("open", **FEE)["id"] != draft.id


def test_every_change_is_in_the_record(db, desk):
    last = db.one("select coalesce(max(id), 0) as n from record")["n"]
    draft = Draft(desk, **FEE)
    for n in range(3):
        draft.put(FEE, answer=f"{n}")
    draft.ask("discard")
    rows = db.all("select person, what, about_id from record where id > %s order by id", last)
    assert [r["what"] for r in rows] == ["opened a draft", *["changed a draft"] * 3, "discarded a draft"] and {(r["person"], r["about_id"]) for r in rows} == {("marta", str(draft.id))}
    shown = api.answer(db, "home", "marta", json.dumps({"company": BANK}))[1]["record"][:3]
    assert [(r["what"], r["about"]) for r in shown] == [(w, "How do I avoid the Vela fee?") for w in ("discarded a draft", "changed a draft", "opened a draft")]


# ---- What the assistant will see, the source, and the small company

def test_what_the_assistant_will_see_is_what_the_release_gives(db, desk):
    draft = Draft(desk, **FEE)
    sees = draft.ask("put", **TOPIC, body={**draft.body(**TOPIC), "covers": "Monthly fee, sharing an account with somebody"}, page=FEE)["sees"]
    c = Company(db, BANK, drafts.release_for(db, draft.id))
    lines = c.map("DE", "customer").splitlines()
    assert sees["market"] == "Germany" and sees["line"] in lines and len(sees["near"]) == 2 and set(sees["near"]) < set(lines)
    assert sees["notices"] == ["The topic «Joint accounts and authorised people» also uses «sharing an account with somebody»."]
    assert {a["id"]: a["n"] for a in sees["articles"]} == {m: len(c.topic(m, "customer", "account-fees")["articles"]) for m in c.info["markets"]}
    assert draft.now["piece"]["id"] == "avoid-vela-fee" and draft.now["topic"]["state"] == "changed" and draft.now["piece"]["topic"]["articles"] == 10


def test_above_the_limit_the_topics_are_searched(desk, monkeypatch):
    monkeypatch.setattr(drafts, "INDEX_LIMIT", 20)
    sees = Draft(desk, **FEE).now["sees"]
    assert not sees["listed"] and len(sees["near"]) == 2


def test_a_source_may_say_which_sentence_it_proves(db, desk):
    draft = Draft(desk, **FEE)
    assert "No source. It can be saved, and whoever signs will see it." in [n["text"] for n in draft.now["piece"]["notices"]]
    long = [{"where": "Fee schedule 2026", "proves": "There is no fee.", "sentence": "Vela is free from 1,500 €."}, {"where": "https://example.com"}]
    draft.put(FEE, source=long)
    assert draft.now["piece"]["body"]["source"] == long and "source" not in [n["field"] for n in draft.now["piece"]["notices"]]
    release = drafts.release_for(db, draft.id)
    c = Company(db, BANK, release)
    assert "Fee schedule" not in json.dumps(c.topic("ES", "customer", "account-fees"))
    documents, cards = loading.cards_of(db, release)
    assert "([source](Fee schedule 2026)) ([source](https://example.com))" in check.readable(documents["company"], {**cards, "article": {"x": {**cards["article"]["avoid-vela-fee"], "by_market": {"DE": {"answer": "x", "source": long}}}}})
    assert draft.put(FEE, source=[{"where": "A page", "proves": ""}])["piece"]["body"]["source"] == "A page"
    assert "source" not in draft.put(FEE, source="")["piece"]["body"]
    assert draft.put(FEE, status=400, source=[{"proves": "x"}])["field"] == "source"
    for bad in ([], [{"proves": "x"}], [{"where": "x", "page": "3"}], 3, " "):
        assert not check.fits_source(bad), bad


@pytest.mark.parametrize("answer, states", [("It costs 6 €.", True), ("You have two months.", True), ("You must be of age.", True), ("Within ten working days.", True), ("Open the app.", False), ("One of us calls you.", False)])
def test_what_states_a_fact(companies, answer, states):
    card = {"answer": answer, "questions": ["x"]}
    assert bool(wording.without_source(card, companies[BANK].info)) == states and not wording.without_source({**card, "source": "A page"}, companies[BANK].info)


def test_the_small_company_without_topics(db, desk):
    piece = {"kind": "article", "card": "when-refunded"}
    draft = Draft(desk, "olga", SHOP, **piece)
    assert draft.now["topic"] is None and draft.now["piece"]["topic"] == {"id": "return", "name": "Return", "made": True, "articles": 1} and "When do I get my money back?" in draft.now["sees"]["line"]
    draft.put(piece, questions=["Where is my refund?"])
    assert "Where is my refund?" in draft.now["sees"]["line"] and draft.now["sees"]["line"] in Company(db, SHOP, drafts.release_for(db, draft.id)).map("ES", "customer")
    assert draft.put(piece, concepts=[])["problems"][0]["text"].startswith("Choose at least one concept")
    assert desk("new", "olga", SHOP, kind="article", topic="order", name="Can I change it?")["card"] == "can-i-change-it"
    assert "made from its concepts" in desk("new", "olga", SHOP, 400, kind="topic", department="returns", name="x")["error"]
    assert "Change the concept instead" in desk("open", "olga", SHOP, 400, kind="topic", card="return")["error"]


def test_every_kind_opens_and_saves_without_changing_anything(db, desk, published):
    """The way there and back: what comes from the page is the same card."""
    cards = loading.cards_of(db, published[BANK])[1]
    model = loading.cards_of(db, published[BANK])[0]
    for kind in drafts.EDITED:
        for id, card in list(cards[kind].items())[:: 40 if kind == "article" else 1]:
            card = drafts.plain(card)
            assert not drafts.differing(card, drafts.written(model, kind, json.loads(json.dumps(card)), card), model["company"]["markets"]), (kind, id)
            assert not drafts.differing(card, drafts.joined(drafts.parts(card, model["company"]["markets"]), card, model["company"]["markets"]), model["company"]["markets"])
        desk("open", "lena", kind=kind, card=next(iter(cards[kind])))


@pytest.mark.parametrize("body", [None, [], {"answer": 3}, {"questions": "x"}, {"concepts": [3]}, {"by_market": []}, {"by_market": {"XX": {}}}, {"markets": ["XX"]}, {"markets": 3},
                                  {"by_market": {"ES": {"by_market": {}}}}, {"nothing": "x"}, {"source": 3}, {"answer": "x" * 10_001}, {"questions": ["x"] * 201}])
def test_odd_requests_are_refused(desk, body):
    draft = Draft(desk, **FEE)
    draft.ask("put", status=400, **FEE, body={**draft.body(**FEE), **body} if isinstance(body, dict) else body)


@pytest.mark.parametrize("call, given", [("get", {}), ("get", {"id": "1"}), ("get", {"id": 10**9}), ("get", {"id": True}), ("put", {"id": None}), ("undo", {**FEE, "id": 10**9}), ("discard", {"id": 10**9}),
                                         ("discard", {}), ("new", {}), ("new", {"kind": "product", "name": "x"}), ("new", {"kind": "article", "name": "x", "topic": "gone"}), ("new", {"kind": "topic", "name": "x"}), ("open", {})])
def test_odd_calls_are_refused(desk, call, given):
    desk(call, status=400, **given)


def test_what_is_not_edited_here_stays(desk):
    draft = Draft(desk, **FEE)
    now = draft.put(FEE, answer="A\0b\x02 <b>c</b>", topic="savings-basics", reviewed="1999-01-01", id="other", _dep="cards")["piece"]["body"]
    assert (now["id"], now["_dep"], now["topic"], now["reviewed"], now["answer"]) == ("avoid-vela-fee", "accounts", "account-fees", "2026-11-20", "Ab <b>c</b>")


def test_nothing_is_raised_but_what_the_page_understands():
    assert (Mistake.status, NotAllowed.status, Changed.status) == (400, 403, 409)
