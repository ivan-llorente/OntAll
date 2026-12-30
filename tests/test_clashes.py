"""When two documents do not agree: what is a clash and what is not, what an answer writes, and what waits until somebody gives it. The model's replies are prepared."""
import datetime

import pytest
from test_extracting import BANK, FEES, HOLDS, add, article, desk, only, piece, run, says, written  # noqa: F401
from test_finding import key, until  # noqa: F401

from desk import drafts, evidence, full_check, people, publishing, runs, scheduled, sources, testing

SEVEN = "Money on hold is released when the shop collects it, or after 7 days."
FIVE = "The money comes back when the shop confirms it, or 5 days later."
HOLD = "How long is the money on hold in a hotel?"
KEPT = "It is released after {clash 1}."
LONG = {"number": 1, "concept": "account", "field": "hold", "question": "How long is money on hold?", "values": [("7 days", "7 days"), ("5 days", "5 days")]}


def two(desk, says, weights=("helps", "helps"), clash=LONG, pieces=None):  # noqa: F811
    """Two documents that do not agree about a hold, and what the model writes with both."""
    says.read = {"on hold": {"topics": [HOLDS], "concepts": ["account"]}, "comes back": {"topics": [HOLDS], "concepts": ["account"]}, "statement": {"topics": [HOLDS]}}
    says.write[HOLDS] = pieces or [article(HOLD, (KEPT, "7 days"))]
    says.clashes[HOLDS] = [clash]
    first, second = add(desk, SEVEN, name="Help: accounts", weight=weights[0]), add(desk, FIVE, name="Help: cards", weight=weights[1])
    run(desk, topic=HOLDS)
    return first, second


def clashes(desk, who="marta", topic=HOLDS):  # noqa: F811
    return desk("clash_list", who, topic=topic)["clashes"]


def settle(desk, value, who="marta", status=200, **more):  # noqa: F811
    (k,) = clashes(desk)
    return desk("clash_settle", who, status=status, id=k["id"], revision=k["revision"], chosen=next(v["n"] for v in k["values"] if v["value"] == value), **more)


def last(db, kind="topic"):
    return db.one("select * from draft where origin = 'ai' order by id desc limit 1")


# ---- What is a clash

def test_only_the_days_of_a_hold_are_a_clash_in_the_invented_documents(desk, db, says):  # noqa: F811
    """1. The model says that everything clashes. Code only lets through what neither a country nor a date solves."""
    sources.examples(db, BANK)
    for x in sources.check.read(sources.RAW / BANK / "sources.yaml").values():
        db.run("update source set weight = %s where company = %s and name = %s", x["weight"], BANK, x["name"])
    says.read = {"or after 7 days": {"topics": [HOLDS]}, "or 5 days": {"topics": [HOLDS]}, "Germany: 8": {"countries": ["DE"], "topics": [FEES]}, "Faro costs 50": {"countries": ["DE"], "topics": [FEES]}}
    says.clashes[HOLDS] = [LONG]
    everything = [("6 € a month", "| Vela |", "Vela"), ("8 €", "Germany: 8")], [("40 €", "40 € a year"), ("50 €", "Faro costs 50")], [("6 €", "Vela"), ("5 €", "Vela: 5 €")], [("1,500 €", "1,500"), ("2,000 €", "2,000 €")], [("2.1 %", "2.1"), ("3 %", "3 ")]
    says.clashes[FEES] = [{"number": n, "question": "Which one?", "values": v} for n, v in enumerate(everything, 1)]
    says.write = {HOLDS: [article(HOLD, (KEPT, "7 days"))], FEES: []}
    run(desk, topic=FEES)
    run(desk, topic=HOLDS)
    found = db.all("select question, values from clash where company = %s and state <> 'noted'", BANK)
    assert [{x["value"] for x in r["values"]} for r in found] == [{"7 days", "5 days"}]
    assert only(db)["answer"] == "It is released after [Missing: which one is right, 7 days or 5 days]."


@pytest.mark.parametrize("first, second, read", [
    ("Vela costs 6 € a month.", "Vela costs 8 € a month there.", {"8 €": {"countries": ["DE"]}}),
    ("Vela costs 6 € a month there.", "Vela costs 8 € a month there.", {"8 €": {"countries": ["DE"]}, "6 €": {"countries": ["ES"]}}),
    ("Vela costs 6 € a month.", "It has cost 8 € a month until 2026-01-31.", {"8 €": {"valid_until": "2026-01-31"}}),
    ("Vela costs 6 € a month.", "It will cost 8 € a month from 2030-02-01.", {"8 €": {"valid_from": "2030-02-01"}})])
def test_another_country_or_another_date_is_not_a_clash(desk, db, says, first, second, read):  # noqa: F811
    says.read, says.write[FEES] = read, [article("What does the Vela package cost?", ("It costs {clash 1} a month.", "6 €"))]
    says.clashes[FEES] = [{"number": 1, "question": "What does it cost?", "values": [("6 €", "6 €"), ("8 €", "8 €")]}]
    run(desk, source=add(desk, f"{first}\n\n{second}"))
    assert not db.all("select * from clash where company = %s", BANK)
    assert "[Missing: which one" not in str(only(db)) and "8 €" not in str(only(db))


def test_a_signal_against_a_document_is_only_noted(desk, db, says):  # noqa: F811
    two(desk, says, ("helps", "signal"))
    (k,) = clashes(desk)
    assert k["state"] == "noted" and not k["answers"] and only(db)["answer"] == "It is released after 7 days."
    assert desk("clash_settle", status=400, id=k["id"], revision=0, chosen=0)


def test_what_a_document_says_against_what_is_published_is_a_clash(desk, db, says):  # noqa: F811
    says.read, says.write[HOLDS] = {"or": {"topics": [HOLDS]}}, [piece("article", {"answer": [("The available amount leaves out money on hold.",), ("It is released when the shop collects it, or after 5 days.", "5 days")]}, changes="less-available-than-balance")]
    run(desk, source=add(desk, "It is released when the shop collects it, or after 5 days.", weight="helps"))
    (k,) = clashes(desk)
    assert {(v["value"], v["published"]) for v in k["values"]} == {("5 days", False), ("7 days", True)} and k["equal"]
    assert "[Missing: which one is right, 5 days or 7 days]" in written(db)["less-available-than-balance"]["answer"]
    settle(desk, "7 days")
    assert "less-available-than-balance" not in written(db), "what is published is right, so there is nothing to propose"
    settle(desk, "5 days")
    assert written(db)["less-available-than-balance"]["answer"].endswith("or after 5 days.")


# ---- What an answer does

def test_an_answer_is_written_and_can_change_until_it_is_signed(desk, db, says):  # noqa: F811
    first, second = two(desk, says)
    (k,) = clashes(desk)
    assert k["equal"] and not any(v["less"] for v in k["values"]) and k["answers"] and [p["name"] for p in k["pieces"]] == [HOLD]
    got = settle(desk, "5 days")
    assert only(db)["answer"] == "It is released after 5 days." and got["says"] == "“Help: cards” rules: 5 days. The passage of “Help: accounts” is marked as out of date and will not be proposed again."
    assert not db.one("select 1 from draft_author where draft = %s", last(db)["id"]), "answering does not make anybody an author"
    settle(desk, "7 days")
    assert only(db)["answer"] == "It is released after 7 days."
    assert desk("clash_settle", status=409, id=k["id"], revision=k["revision"], chosen=0)
    db.run("update draft set state = 'published' where id = %s", last(db)["id"])
    row = db.one("select * from clash where id = %s", k["id"])
    assert "already signed" in str(desk("clash_settle", status=400, id=row["id"], revision=row["revision"], chosen=0))


def test_an_answer_goes_to_every_piece_and_respects_what_a_person_wrote(desk, db, says):  # noqa: F811
    two(desk, says, pieces=[article(HOLD, (KEPT, "7 days")), article("When does a shop let go of the money?", ("It takes {clash 1}.", "5 days"))])
    d = last(db)
    ids = {b["questions"][0]: i for i, b in written(db).items()}
    mine = ids["When does a shop let go of the money?"]
    desk("draft_put", id=d["id"], revision=d["revision"], kind="article", card=mine, body={**written(db)[mine], "answer": "Ask the shop."})
    settle(desk, "7 days")
    assert written(db)[ids[HOLD]]["answer"] == "It is released after 7 days." and written(db)[mine]["answer"] == "Ask the shop."


def test_nothing_affected_is_sent_until_somebody_answers_and_the_rest_goes_on(desk, db, says):  # noqa: F811
    """2. Also if somebody writes over the gap, and also in another draft with the same piece."""
    two(desk, says, pieces=[article(HOLD, (KEPT, "7 days")), article("How is a statement kept?", ("The statement is kept.", "statement"))])
    says.read["statement"] = {"topics": [HOLDS]}
    add(desk, "The statement is kept.", name="Statements")
    run(desk, topic=HOLDS)
    d = last(db)
    assert len(written(db)) == 2
    hold = next(i for i, b in written(db).items() if b["questions"] == [HOLD])
    desk("draft_put", id=d["id"], revision=d["revision"], kind="article", card=hold, body={**written(db)[hold], "answer": "It is released after 5 days."})
    left = drafts.signable(db, d["id"])["reasons"]
    assert any("the documents do not agree. How long is money on hold?" in x for x in left) and not any("statement" in x for x in left)
    said = desk("draft_ask", status=400, id=d["id"], revision=last(db)["revision"], reason="Ready", sure=True)
    assert "do not agree" in str(said)
    got = desk("clash_apart", id=d["id"], revision=last(db)["revision"])
    assert drafts.unsettled(db, BANK, drafts._edits(db, got["waiting"])) and not drafts.unsettled(db, BANK, drafts._edits(db, got["draft"]))
    assert not any("agree" in x for x in drafts.signable(db, got["draft"])["reasons"]) and any("agree" in x for x in drafts.signable(db, got["waiting"])["reasons"])


def test_less_weight_needs_a_document_and_risk_is_told(desk, db, says):  # noqa: F811
    """3."""
    first, second = two(desk, says, ("rules", "helps"))
    (k,) = clashes(desk)
    assert not k["equal"] and k["values"][0]["value"] == "7 days" and k["values"][1]["less"]
    assert "document that supports it is needed" in str(settle(desk, "5 days", status=400))
    assert "another document" in str(settle(desk, "5 days", status=400, document=second))
    other = add(desk, "Nothing about it.", name="Another")
    assert "does not say 5 days" in str(settle(desk, "5 days", status=400, document=other))
    proof = add(desk, "Minutes of cards: a hold is 5 days from today on.", name="Minutes")
    settle(desk, "5 days", document=proof)
    row = db.one("select lighter, document from clash where id = %s", k["id"])
    assert row == {"lighter": True, "document": proof} and only(db)["source"][0]["where"] == "Minutes"
    look = [r for r in desk("inbox_list", "andres")["look"] if r["what"] == "clash"]
    assert [(r["title"], r["lighter"]) for r in look] == [("How long is money on hold?", True)] and not [r for r in desk("inbox_list", "marta")["look"] if r["what"] == "clash"]
    desk("inbox_nothing", "andres", what="clash", clash=k["id"], reason="Seen with cards")
    assert not [r for r in desk("inbox_list", "andres")["look"] if r["what"] == "clash"]


def test_risk_is_asked_and_can_answer(desk, db, says):  # noqa: F811
    two(desk, says)
    (k,) = clashes(desk)
    got = desk("clash_ask", id=k["id"], revision=k["revision"])
    assert got["state"] == "asked" and got["reviewers"] == "Risk and compliance"
    (r,) = [r for r in desk("inbox_list", "andres")["look"] if r["what"] == "clash"]
    assert r["asks"] and not r["lighter"]
    assert desk("clash_settle", "paula", status=403, id=k["id"], revision=got["revision"], chosen=0)
    settle(desk, "7 days", "andres")
    assert only(db)["answer"] == "It is released after 7 days." and not [r for r in desk("inbox_list", "andres")["look"] if r["what"] == "clash"]


def test_what_lost_does_not_come_back_until_its_words_change(desk, db, says):  # noqa: F811
    """4."""
    first, second = two(desk, says)
    settle(desk, "7 days")
    db.run("update draft set state = 'discarded' where origin = 'ai'")
    db.run("update extraction set key = 'x'")
    run(desk, topic=HOLDS)
    assert db.one("select count(*) as n from clash")["n"] == 1 and only(db)["answer"] == "It is released after 7 days."
    # The model takes the value that lost for good, without saying that there is a clash
    says.write[HOLDS], says.clashes[HOLDS] = [article("When does a hold end?", ("It ends in 5 days.", "5 days"))], []
    db.run("update extraction set key = 'x'")
    run(desk, topic=HOLDS)
    assert "It ends in 5 days." not in str(written(db))
    # Another version of the document says it with other words
    s = db.one("select * from source where id = %s", second)
    desk("source_add", source=second, revision=s["revision"], looked=True, text="The money comes back by itself, or 5 days later, as agreed in November.")
    says.write[HOLDS], says.clashes[HOLDS] = [article(HOLD, (KEPT, "7 days"))], [LONG]
    run(desk, topic=HOLDS)
    assert [r["state"] for r in db.all("select state from clash order by id")] == ["settled", "open"]


# ---- Another version of a document

CARDS, FEE = "card-limits", "What does the Vela package cost?"


def versioned(desk, says, db, before, after, publish=True, **more):  # noqa: F811
    """A document with its pieces, published or not, and another version of it."""
    id = add(desk, before, name="Schedule")
    run(desk, source=id)
    if publish:
        put_out(db, last(db)["id"])
    desk("source_add", source=id, revision=db.one("select revision from source where id = %s", id)["revision"], looked=True, text=after, **more)
    return id


def put_out(db, draft):
    """What customers would get if somebody signed the draft, without the signatures."""
    with db.tx() as c:
        row = c.execute("select * from draft where id = %s", (draft,)).fetchone()
        return publishing.publish(c, db, people.person(db, BANK, "luis"), [(row, {"id": 0, "asked_by": "luis"}, [])])


def apply(desk, id, version=2):  # noqa: F811
    got = desk("source_apply", source=id, version=version)
    until(lambda: not runs.busy())
    return got


def scripted(says):
    says.write[FEES] = [article(FEE, ("The Vela package costs 6 € a month.", "Vela costs 6 €"), ("It includes a card.", "includes a card")),
                        article("What does a paper statement cost?", ("Paper statements cost 2 € each.", "Paper statements")),
                        article("Does the package have a card?", ("The Vela package includes a card.", "includes a card"))]


DOCUMENT = "Vela costs 6 € a month.\n\nThe Vela package includes a card.\n\nPaper statements cost 2 € each."


def test_one_amount_makes_again_only_the_pieces_that_use_it(desk, db, says):  # noqa: F811
    """5 and 8."""
    scripted(says)
    id = versioned(desk, says, db, DOCUMENT, DOCUMENT.replace("6 €", "7 €"))
    seen = desk("source_compare", source=id)
    assert (seen["changed"], seen["total"], seen["pieces"]) == (1, 3, 1) and seen["list"][0]["name"] == FEE and seen["says"].startswith("Changes 1 of 3 passages. They affect 1 piece and 6 countries.")
    says.write[FEES] = [article(FEE, ("The Vela package costs 7 € a month.", "Vela costs 7 €"), ("It includes a card.",), changes=seen["list"][0]["id"]), article("A new one", ("Paper statements cost 2 € each.", "Paper"))]
    was = last(db)["id"]
    assert apply(desk, id)["pieces"] == 1
    d = last(db)
    assert d["id"] != was and d["state"] == "open" and [b["answer"] for b in written(db).values()] == ["The Vela package costs 7 € a month. It includes a card."]
    assert db.one("select before from draft_edit where draft = %s", d["id"])["before"]["answer"].startswith("The Vela package costs 6 €")
    assert desk("source_compare", source=id)["nothing"], "it is already done for this version"


def test_if_the_model_changes_nothing_code_takes_out_what_is_not_true(desk, db, says):  # noqa: F811
    scripted(says)
    id = versioned(desk, says, db, DOCUMENT, DOCUMENT.replace("6 €", "7 €").replace("includes a card", "does not include a card"))
    says.write[FEES] = []
    n = desk("source_compare", source=id)["pieces"]
    apply(desk, id)
    answers = " ".join(b["answer"] for b in written(db).values())
    assert n == len(written(db)) == 2 and "[Missing: a figure that the documents do not give]" in answers and "another way" in answers and "6 €" not in answers


def test_other_words_only_change_the_link(desk, db, says):  # noqa: F811
    scripted(says)
    id = versioned(desk, says, db, DOCUMENT, DOCUMENT.replace("Paper statements cost 2 € each", "Paper statements have a cost of 2 € each"))
    seen, calls = desk("source_compare", source=id), len(says.calls)
    assert [x["how"] for x in seen["list"]] == ["link"] and not seen["calls"]
    apply(desk, id)
    (body,) = written(db).values()
    assert body["answer"] == "Paper statements cost 2 € each." and body["source"][0]["sentence"] == "Paper statements have a cost of 2 € each." and len(says.calls) == calls
    assert desk("draft_risk", id=last(db)["id"])["risk"] == "low"


def test_a_sentence_without_its_proof_goes_to_the_owner(desk, db, says):  # noqa: F811
    """7."""
    scripted(says)
    id = versioned(desk, says, db, DOCUMENT, DOCUMENT.replace("\n\nPaper statements cost 2 € each.", "") + "\n\nA new thing.")
    seen = desk("source_compare", source=id)
    assert not seen["pieces"] and [x["text"] for x in seen["lost"]] == ["Paper statements cost 2 € each."]
    apply(desk, id)
    (r,) = [r for r in desk("inbox_list")["look"] if r["what"] == "lost"]
    assert (r["text"], r["why"]) == ("Paper statements cost 2 € each.", "removed") and not [r for r in desk("inbox_list", "teresa")["look"] if r["what"] == "lost"]
    assert "2 €" in str(drafts._cards(db, drafts.active(db, BANK))[1]["article"][r["card"]]["answer"]), "what is published stays"
    desk("inbox_nothing", what="lost", lost=r["lost"], status=400)
    opened = desk("inbox_draft", what="lost", lost=r["lost"])
    assert opened["card"] == r["card"] and not [r for r in desk("inbox_list")["look"] if r["what"] == "lost"] and desk("source_compare", source=id)["nothing"]


def test_a_source_that_does_not_rule_any_more_leaves_its_pieces_without_one(desk, db, says):  # noqa: F811
    scripted(says)
    id = add(desk, DOCUMENT, name="Schedule")
    run(desk, source=id)
    put_out(db, last(db)["id"])
    desk("source_set", id=id, revision=db.one("select revision from source where id = %s", id)["revision"], weight="helps")
    assert {(r["text"], r["why"]) for r in desk("inbox_list")["look"] if r["what"] == "lost"} == {("The Vela package costs 6 € a month.", "weight"), ("Paper statements cost 2 € each.", "weight")}


def test_a_new_version_does_not_pay_again_for_what_is_the_same(desk, db, says):  # noqa: F811
    scripted(says)
    id = versioned(desk, says, db, DOCUMENT, DOCUMENT + "\n\nVela has five sub-accounts.")
    before = len(says.calls)
    got = desk("extract_plan", source=id)
    assert got["to_read"] == 1 and desk("source_compare", source=id)["nothing"]
    run(desk, source=id)
    assert [len(given["passages"]) for what, given in says.calls[before:] if what == "read"] == [1]


def test_a_version_for_a_later_day_makes_a_draft_for_that_day(desk, db, says):  # noqa: F811
    scripted(says)
    id = versioned(desk, says, db, DOCUMENT, DOCUMENT.replace("6 €", "7 €"), valid_from=f"{datetime.date.today().year + 1}-02-01")
    says.write[FEES] = [article(FEE, ("The Vela package costs 7 € a month.", "Vela costs 7 €"), ("It includes a card.",), changes=desk("source_compare", source=id)["list"][0]["id"])]
    assert apply(desk, id)["pieces"] == 1
    assert last(db)["publish_on"] == datetime.date(datetime.date.today().year + 1, 2, 1) and last(db)["state"] == "open"


def test_the_date_of_the_review_is_not_a_figure(desk, db, says):  # noqa: F811
    """Without this, each new piece would be of high risk, and the ones that are would not go first."""
    says.read, says.write[FEES] = {"card": {"topics": [FEES]}}, [article("Does the package have a card?", ("The Vela package includes a card.", "includes a card"))]
    run(desk, source=add(desk, "The Vela package includes a card.", name="Schedule"))
    assert not [r for r in desk("draft_risk", id=last(db)["id"])["why"] if str(datetime.date.today().year) in str(r)]


# ---- What is signed for a day

NEXT = datetime.date.today().year + 1
MEMO = f"The Pricing Committee has approved raising the maximum daily limit of Costa from 1,500 € to 2,000 €.\n\nIt applies from 1 February {NEXT} in all markets."


@pytest.fixture
def signing(monkeypatch):
    monkeypatch.setattr(testing, "ready", lambda db, draft: {"ok": True, "state": "tested", "reasons": []})
    monkeypatch.setattr(full_check, "ready", lambda *_: {"ok": True, "state": "ok", "reasons": []})
    monkeypatch.setattr(evidence, "question", lambda *_: None)


def limit(db):
    return drafts._cards(db, drafts.active(db, BANK))[1]["product"]["costa"]["terms"]["maximum_daily_limit"]


def scheduled_limit(desk, db, says):  # noqa: F811
    """The change of the limit of Costa, written from the memo and signed today."""
    says.read = {"Costa": {"topics": [CARDS], "concepts": ["card"]}, "applies": {"topics": [CARDS]}}
    says.write[CARDS] = [piece("product", {"terms.maximum_daily_limit": [("2,000 €", "2,000 €")]}, changes="costa")]
    run(desk, who="teresa", source=add(desk, MEMO, who="teresa", name="Memo", department="cards", internal=True, valid_from=f"{NEXT}-02-01"))
    d = last(db)
    assert d["publish_on"] == datetime.date(NEXT, 2, 1) and not db.all("select 1 from clash"), "another date is not a clash"
    got = desk("draft_ask", "teresa", id=d["id"], revision=d["revision"], reason="The committee has approved it", sure=True)
    assert got["state"] == "in_review" and got["on"] == f"{NEXT}-02-01"
    signer = next(p for p in ("teresa", "diego", "andres", "marta", "luis") if desk("review_get", p, draft=d["id"])["can"])
    said = desk("review_decide", signer, draft=d["id"], decision="approve", revision=last(db)["revision"])
    assert said["draft"]["state"] == "scheduled" and said["release"] is None
    return d["id"]


def test_the_limit_changes_on_its_day_and_not_before(desk, db, says, signing):  # noqa: F811
    """6. Midnight in Madrid is an hour before in UTC."""
    before = drafts.active(db, BANK)
    id = scheduled_limit(desk, db, says)
    minute = datetime.datetime(NEXT, 1, 31, 22, 59, tzinfo=datetime.UTC)
    assert scheduled.due(db, minute) == [] and limit(db) == "1,500 €" and drafts.active(db, BANK) == before
    (made,) = scheduled.due(db, minute + datetime.timedelta(minutes=1))
    assert limit(db) == "2,000 €" and drafts.active(db, BANK) == made and scheduled.due(db, minute + datetime.timedelta(days=1)) == []
    assert db.one("select state, release from draft where id = %s", id) == {"state": "published", "release": made}
    assert db.one("select person from record where what = 'published a change' order by id desc limit 1")["person"] == "The program"


def test_what_does_not_fit_on_its_day_is_not_published(desk, db, says, signing):  # noqa: F811
    id = scheduled_limit(desk, db, says)
    db.run("update draft_edit set before = jsonb_set(before, '{description}', '\"Another one\"') where draft = %s", id)      # as if somebody had published another text meanwhile
    assert scheduled.due(db, datetime.datetime(NEXT, 2, 1, tzinfo=datetime.UTC)) == [] and limit(db) == "1,500 €"
    assert db.one("select state from draft where id = %s", id)["state"] == "returned"
    (r,) = [r for r in desk("inbox_list", "teresa")["look"] if r["what"] == "late"]
    assert r["draft"] == id and "has changed since you began" in r["why"]


def test_what_is_signed_for_a_day_can_be_withdrawn(desk, db, says, signing):  # noqa: F811
    id = scheduled_limit(desk, db, says)
    assert "already signed" in str(desk("review_decide", "andres", status=409, draft=id, decision="approve", revision=last(db)["revision"]))
    assert "will be published on 1 February" in desk("draft_get", "teresa", id=id)["draft"]["says"]
    desk("draft_withdraw", "teresa", id=id)
    assert scheduled.due(db, datetime.datetime(NEXT, 2, 1, tzinfo=datetime.UTC)) == [] and limit(db) == "1,500 €"


# ---- The review by topic

def test_the_topics_say_what_there_is_to_do(desk, db, says):  # noqa: F811
    two(desk, says, pieces=[article(HOLD, (KEPT, "7 days")), article("When does a shop let go of the money?", ("The shop confirms it.", "shop confirms it"))])
    got = desk("topic_queue")
    mine = next(t for t in got["topics"] if t["id"] == HOLDS)
    assert mine["says"] == "2 pieces to sign, 1 clash" and mine["todo"] and got["progress"]["review"] == 1 and got["next"]["id"] == HOLDS
    assert sum(got["progress"].values()) == len(got["topics"]) and any(t["says"] == "Published in 6 of 6 countries" for t in got["topics"])
    counts = [t["phrases"] + t["tickets"] for t in got["topics"]]
    assert counts == sorted(counts, reverse=True)
    review = desk("extract_review", topic=HOLDS)
    assert [p["name"] for p in review["pieces"]][0] == HOLD and review["pieces"][0]["waits"] and len(review["clashes"]) == 1 and review["waiting"] == 1


def test_sending_what_nobody_has_opened_asks_first(desk, db, says, signing):  # noqa: F811
    scripted(says)
    run(desk, source=add(desk, DOCUMENT))
    d, ids = last(db), list(written(db))
    desk("piece_open", draft=d["id"], kind="article", card=ids[0])
    desk("draft_get", id=d["id"], page={"kind": "article", "card": ids[1]})
    assert desk("extract_review", topic=FEES)["unopened"] == 1
    assert desk("draft_ask", id=d["id"], revision=d["revision"], reason="Ready") == {"unopened": 1, "of": 3} and last(db)["state"] == "open"
    assert desk("draft_ask", id=d["id"], revision=d["revision"], reason="Ready", sure=True)["state"] == "in_review"
