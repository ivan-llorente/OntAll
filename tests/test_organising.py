"""Moving, splitting and joining articles: that no text is lost without saying so, that all of it is undone together, and that the tests go with their article. No real model is called."""
import json
import random

import pytest
from scripted import Scripted
from test_signing import dated

import evaluate
import items
from assistant import loading
from assistant.db import as_jsonb
from assistant.loading import check
from desk import api, drafts, evidence, finding, full_check, organise, risk, signing, testing
from desk.errors import Mistake

BANK, SHOP = "banco-de-pruebas", "tienda-marejada"
WHERE = {"kind": "article", "card": "complain-further"}
VELA = {"kind": "article", "card": "vela-accountant"}
STAYS = {"*.q.0": "A", "*.q.1": "B", "*.s.0": "A", "*.s.1": "B"}      # how long it takes, and who to go to next
ABOUT = {"A": "deadline to reply", "B": "who to go to next"}


@pytest.fixture
def desk(db, published, monkeypatch):
    """What the page can ask, as anybody of the staff. What the test wrote is deleted at the end, and the tests are as they were."""
    for name, value in (("ANTHROPIC_API_KEY", "not-a-key"), ("MODEL_PROVIDER", "anthropic")):
        monkeypatch.setenv(name, value)
    monkeypatch.delenv("MODEL_ID", raising=False)
    finding.questions(db, BANK)
    last = {t: db.one(f"select coalesce(max(id), 0) as n from {t}")["n"] for t in ("draft", "phrase")}
    phrases, tests = db.all("select id, article, topic from phrase"), db.all("select company, id, version, current from test_item")

    def ask(name, /, who="marta", company=BANK, status=200, **given):
        got, reply = api.answer(db, name, who, json.dumps({"company": company, **dated(db, name, given)}))
        assert got == status, reply
        return reply
    yield ask
    db.run("delete from conversation where release in (select id from release where draft > %s)", last["draft"])
    db.run("update release set active = false where draft > %s", last["draft"])
    db.run("delete from release where draft > %s", last["draft"])
    db.run("delete from draft where id > %s", last["draft"])
    if db.one("select count(*) as n from test_item")["n"] != len(tests):
        with db.tx() as c, c.cursor() as cur:
            cur.execute("delete from test_item where (company, id, version) not in (select x.company, x.id, x.version from jsonb_to_recordset(%s) as x(company text, id text, version int))", (as_jsonb(tests),))
            cur.executemany("update test_item set current = true where (company, id, version) = (%s, %s, %s)", [(t["company"], t["id"], t["version"]) for t in tests if t["current"]])
    for p in phrases:
        db.run("update phrase set article = %s, topic = %s where id = %s and (article, topic) is distinct from (%s, %s)", p["article"], p["topic"], p["id"], p["article"], p["topic"])


@pytest.fixture
def draft(db, desk):
    class One:
        def open(self, piece, who="marta", company=BANK):
            self.who, self.company = who, company
            self.id = desk("draft_open", who, company, **piece)["id"]
            return self

        def ask(self, name, who=None, status=200, **given):
            return desk(name, who or self.who, self.company, status, **{"draft": self.id, "id": self.id, "revision": self.revision(), **given})

        def revision(self):
            return db.one("select revision from draft where id = %s", self.id)["revision"]

        def edits(self):
            """The draft as it is saved, without the marks of when."""
            return {(r["kind"], r["card"]): r for r in db.all("select kind, card, op, body, before, by, at from draft_edit where draft = %s", self.id)}

        def cards(self):
            cards = drafts._with(drafts._cards(db, drafts.active(db, self.company))[1], drafts._edits(db, self.id))
            return {k: {i: drafts.plain(c) for i, c in group.items()} for k, group in cards.items()}

        def article(self, id):
            return self.cards()["article"].get(id)

        def put(self, id, kind="article", who=None, **changes):
            body = self.cards()[kind][id]
            return self.ask("draft_put", who, kind=kind, card=id, body={**body, **changes})

        def step(self):
            return db.one("select * from draft_step where draft = %s order by id desc limit 1", self.id)
    return One()


def divided(**more):
    """Every sentence of complain-further in its place: what each country says of how long it takes, and of where to go next."""
    card = loading.from_files(BANK)[1]["article"]["complain-further"]
    sides = dict(STAYS)
    for t in organise.to_divide(card, MARKETS)["texts"][1:]:
        for s in t["sentences"]:
            sides[s["id"]] = "A" if "We reply within" in s["text"] or "We may take" in s["text"] else "B"
    return {"op": "split", "article": "complain-further", "about": ABOUT, "sides": sides, **more}


DOCUMENTS, CARDS = loading.from_files(BANK)
MARKETS = DOCUMENTS["company"]["markets"]


def wrong(cards):
    found = set(check.check_variants(DOCUMENTS["model"], cards, MARKETS))
    for m in MARKETS:
        found |= set(check.check_cards(DOCUMENTS["model"], check.in_market(cards, m)))
    return found


def with_(result, cards=CARDS):
    cards = {k: dict(g) for k, g in cards.items()}
    for (kind, id), card in result.cards.items():
        cards[kind].pop(id, None)
        if card:
            cards[kind][id] = card
    return cards


# ---- 1: moving

def test_moving_changes_the_topic_and_nothing_else(db, desk, draft):
    was, d = draft.open(VELA).article("vela-accountant"), draft
    d.ask("organise_save", op="move", articles=["vela-accountant"], to="joint-accounts")
    assert d.article("vela-accountant") == {**was, "topic": "joint-accounts"} and list(d.edits()) == [("article", "vela-accountant")]
    release = drafts.release_for(db, d.id)
    rows = {r["market"]: r["topic"] for r in db.all("select market, topic from card where release = %s and kind = 'article' and id = 'vela-accountant'", release)}
    assert set(rows) == {"ES", "PT", "IT", "DE", "FR"} and set(rows.values()) == {"joint-accounts"}


def test_before_moving_it_says_what_is_alike_and_what_the_description_does_not_cover(draft):
    seen = draft.open(VELA).ask("organise_try", op="move", articles=["vela-accountant"], to="joint-accounts")
    kinds = {n["kind"]: n for n in seen["notices"]}
    assert seen["ready"] and "authorised-person" in [a["id"] for a in kinds["alike"]["articles"]]
    assert seen["pieces"][0]["parts"][0]["before"] and not draft.edits(), "Trying saves nothing"
    assert "covers" in {n["kind"] for n in draft.ask("organise_try", op="move", articles=["vela-accountant"], to="complaints")["notices"]}


def test_a_topic_is_split_by_moving_some_articles_to_a_new_one(db, draft):
    draft.open(VELA)
    given = {"op": "move", "articles": ["vela-accountant", "vela-invoices", "vela-tax-return"], "new": {"name": "Tax and invoices", "covers": "Invoices, taxes and what an accountant can see"}}
    assert [x["at"] for x in draft.ask("organise_try", **{**given, "new": {"name": "Tax and invoices", "covers": ""}})["open"]] == ["new.covers"]
    draft.ask("organise_save", **given)
    cards = draft.cards()
    assert cards["topic"]["tax-and-invoices"]["concepts"] == ["account"] and all(cards["article"][a]["topic"] == "tax-and-invoices" for a in given["articles"])
    assert len(draft.edits()) == 4
    draft.ask("organise_undo", step=draft.step()["id"])
    assert not draft.edits() and not draft.step()


def test_moving_each_article_and_back_leaves_the_same_cards():
    topics = list(CARDS["topic"])
    for id, a in CARDS["article"].items():
        moved = organise.move(CARDS, MARKETS, [id], next(t for t in topics if t != a["topic"]))
        assert organise.move(with_(moved), MARKETS, [id], a["topic"]).cards == {("article", id): a}
    assert len(CARDS["article"]) == 510


def test_a_topic_left_empty_warns_and_cannot_be_published(db, draft):
    topic, ids = min(((t, [a["id"] for a in CARDS["article"].values() if a["topic"] == t]) for t in CARDS["topic"]), key=lambda x: (CARDS["topic"][x[0]]["_dep"] != "accounts", len(x[1])))
    other = next(t for t in CARDS["topic"] if t != topic and CARDS["topic"][t]["_dep"] == "accounts")
    draft.open({"kind": "article", "card": ids[0]})
    seen = draft.ask("organise_try", op="move", articles=ids, to=other)
    assert [n["topic"] for n in seen["notices"] if n["kind"] == "empty"] == [topic] and seen["ready"]
    draft.ask("organise_save", op="move", articles=ids, to=other)
    assert any("is left with no articles" in x for x in draft.ask("draft_get")["left"])
    assert "no articles" in draft.ask("draft_ask", status=400, reason="Tidier")["error"]
    draft.ask("organise_undo", step=draft.step()["id"])
    draft.ask("organise_save", op="move", articles=ids, to=other, remove=[topic])
    assert topic not in draft.cards()["topic"] and not any("no articles" in x for x in draft.ask("draft_get")["left"])


# ---- 2 and 4: splitting

def test_splitting_divides_every_country_and_leaves_a_gap_where_there_is_nothing(db, draft):
    was = draft.open(WHERE, "alba").article("complain-further")
    made = draft.ask("organise_save", **divided())
    a, b = draft.article("complain-further"), draft.article(draft.step()["body"]["made"])
    assert made["card"] == "complain-further" and a["questions"] == ["How long does my complaint take?"] and b["questions"] == ["Where can I go if I disagree with your answer?"]
    assert a["by_market"]["ES"]["answer"] == "We reply within 15 business days for payment services and one month for other matters."
    assert b["by_market"]["ES"]["answer"].startswith("If you disagree") and "Financial Services" in b["by_market"]["IE"]["answer"]
    assert a["by_market"]["FR"]["answer"] == "[Missing: deadline to reply]" and "source" not in a["by_market"]["FR"], "What proved the other half proves nothing here"
    assert set(a["by_market"]) == set(b["by_market"]) == set(was["by_market"]) == set(MARKETS)
    assert b["topic"] == a["topic"] and b["concepts"] == a["concepts"]
    for m in MARKETS:
        for s in risk.sentences(was["by_market"][m]["answer"]):
            assert s in a["by_market"][m]["answer"] + b["by_market"][m]["answer"]
    assert any("[Missing" in x or "missing" in x.lower() for x in draft.ask("draft_get")["left"]), "With a gap it cannot be signed"


def test_the_gap_is_said_before_saving(draft):
    seen = draft.open(WHERE, "alba").ask("organise_try", **divided())
    assert "France, in the first one: [Missing: deadline to reply]" in [n["text"] for n in seen["notices"]]
    assert [(p["id"], p["state"]) for p in seen["pieces"]][0] == ("complain-further", "changed") and seen["pieces"][1]["state"] == "new"


def test_a_sentence_of_nobody_stops_it_and_is_named(draft):
    given = divided()
    del given["sides"]["IT.s.1"]
    draft.open(WHERE, "alba")
    error = draft.ask("organise_save", status=400, **given)
    assert "would be lost, in Italy: “It costs 20 euros, returned if you win even in part.”" in error["error"] and error["field"] == "IT.s.1"
    assert not draft.edits() and not draft.step()
    given["sides"]["IT.s.1"] = "out"      # somebody decides that it is not said any more, and it is written down
    draft.ask("organise_save", **given)
    assert draft.step()["body"]["lost"] == [{"where": "Italy", "text": "It costs 20 euros, returned if you win even in part."}]


def test_undoing_a_split_leaves_the_draft_as_it_was(draft):
    draft.open(WHERE, "alba")
    draft.put("complain-further", questions=["How long does my complaint take?", "Where can I go next?"])
    was = draft.edits()
    draft.ask("organise_save", **divided())
    assert len(draft.edits()) == 2
    draft.ask("organise_undo", step=draft.step()["id"])
    assert draft.edits() == was and not draft.step()


def test_undoing_after_changing_something_says_what_would_be_lost(draft):
    draft.open(WHERE, "alba").ask("organise_save", **divided())
    new = draft.step()["body"]["made"]
    draft.put(new, questions=["Who can I complain to next?"])
    said = draft.ask("organise_undo", step=draft.step()["id"])
    assert said == {"lost": ["What was changed afterwards in “Who can I complain to next?”: Questions."]}
    assert len(draft.edits()) == 2
    draft.ask("organise_undo", step=draft.step()["id"], sure=True)
    assert not draft.edits()


def test_a_later_step_on_the_same_piece_is_undone_with_it(draft):
    draft.open(WHERE, "alba").ask("organise_save", **divided())
    first, new = draft.step()["id"], draft.step()["body"]["made"]
    draft.ask("organise_save", op="move", articles=[new], to="account-fees")
    assert draft.step()["id"] != first
    assert len(draft.ask("organise_undo", step=first)["lost"]) == 1
    draft.ask("organise_undo", step=first, sure=True)
    assert not draft.edits() and not draft.step()


def test_half_of_a_split_is_not_undone_alone(draft):
    draft.open(WHERE, "alba").ask("organise_save", **divided())
    new = draft.step()["body"]["made"]
    for card in ("complain-further", new):
        assert "part of a bigger change" in draft.ask("draft_undo", status=400, kind="article", card=card)["error"]
    assert "part of a bigger change" in draft.ask("draft_remove", status=400, kind="article", card=new, sure=True)["error"]


# ---- 3: joining

PAIR = {"op": "join", "keep": "vela-invoices", "other": "vela-tax-return"}


def test_joining_keeps_the_answer_of_a_country(db, draft):
    draft.open({"kind": "article", "card": "brisa-price"})
    draft.put("paper-statement-price", by_market={"IE": {"answer": "3 € each."}})
    given = {"op": "join", "keep": "brisa-price", "other": "paper-statement-price", "choices": {"*": {"text": "Brisa has no monthly fee. A paper statement is 2 €."}}}
    seen = draft.ask("organise_try", **given)
    assert next(r for r in seen["rows"] if r["market"] == "IE")["text"] == "3 € each."
    draft.ask("organise_save", **given)
    cards = draft.cards()["article"]
    assert cards["brisa-price"]["by_market"]["IE"]["answer"] == "3 € each." and "paper-statement-price" not in cards
    assert cards["brisa-price"]["questions"] == ["How much does Brisa cost?", "How much is a paper statement?"]


def test_joining_asks_when_the_figures_are_not_the_same(draft):
    draft.open({"kind": "article", "card": "brisa-price"})
    given = {"op": "join", "keep": "vela-price", "other": "paper-statement-price"}
    seen = draft.ask("organise_try", **given)
    assert not seen["ready"] and seen["open"][0]["at"] == "*"
    assert "different figures" in draft.ask("organise_save", status=400, **given)["error"] and not draft.edits()


def test_a_country_that_had_no_answer_and_now_will_is_said_and_counts(draft):
    draft.open({"kind": "article", "card": "vela-invoices"})
    given = {"op": "join", "keep": "vela-invoices", "other": "paper-statement-price", "choices": {"*": "B"}}
    seen = draft.ask("organise_try", **given)
    assert "In Ireland, “Can I issue invoices from Vela?” had no answer and now it will. Confirm it with its market reviewer." in [n["text"] for n in seen["notices"]]
    before = draft.article("vela-invoices")
    draft.ask("organise_save", **given)
    assert "IE" in risk.affected(before, draft.article("vela-invoices"), MARKETS)


def test_an_internal_piece_is_not_joined_with_a_public_one():
    a, b = CARDS["article"]["vela-invoices"], {**CARDS["article"]["vela-tax-return"], "only": "agent"}
    with pytest.raises(Mistake, match="cannot be joined"):
        organise.join(a, b, MARKETS)


# ---- 5: no new problems, whatever is done

def test_no_operation_leaves_problems_or_loses_a_sentence():
    rnd, base, articles = random.Random(11), wrong(CARDS), list(CARDS["article"].values())
    own = [a for a in articles if a.get("by_market")]
    for a in rnd.sample(own, 14) + rnd.sample(articles, 6):
        parts = organise.to_divide(a, MARKETS)
        sides = {q["id"]: rnd.choice("AB") for q in parts["questions"]} | {s["id"]: rnd.choice(["A", "B", "both"]) for t in parts["texts"] for s in t["sentences"]}
        result = organise.split(a, MARKETS, sides, add={"A": ["Zed one?"], "B": ["Zed two?"]})
        first, second = result.cards.values()
        assert not result.open and not wrong(with_(result)) - base
        for m in organise.exists(a, MARKETS):
            assert all(s in organise.in_full(first, m)["answer"] + organise.in_full(second, m)["answer"] for s in risk.sentences(organise.in_full(a, m)["answer"]))
    for _ in range(20):
        a, b = rnd.choice(articles), rnd.choice(own)
        if a is b:
            continue
        result = organise.join(a, b, MARKETS, {x["at"]: "A" for x in organise.join(a, b, MARKETS).open})
        stays, lost = result.cards[("article", a["id"])], {x["text"] for x in result.lost}
        assert not result.open and not wrong(with_(result)) - base
        for m in MARKETS:
            for c in (a, b):
                assert m not in organise.exists(c, MARKETS) or all(s in organise.in_full(stays, m)["answer"] or s in lost for s in risk.sentences(organise.in_full(c, m)["answer"]))


# ---- A country's own answer

def test_a_country_gets_its_own_answer_from_the_same_page(draft):
    draft.open({"kind": "article", "card": "brisa-price"})
    seen = draft.ask("organise_try", op="own_answer", article="brisa-price", market="IE", answer="Nothing in Ireland either.")
    assert seen["notices"][0]["text"].endswith("If the general one changes tomorrow, Ireland does not change by itself.")
    draft.ask("organise_save", op="own_answer", article="brisa-price", market="IE", answer="Nothing in Ireland either.")
    assert draft.article("brisa-price")["by_market"] == {"IE": {"answer": "Nothing in Ireland either."}}
    draft.ask("draft_undo", kind="article", card="brisa-price")      # it only touches this piece, so undoing the piece is undoing it
    assert not draft.edits() and not draft.step()


# ---- The tests go with their article

def test_the_tests_of_a_joined_article_go_to_the_one_that_stays(db, desk, draft):
    draft.open(WHERE, "alba")
    d = {"op": "join", "keep": "complaint-who", "other": "complain-further"}
    d["choices"] = {x["at"]: "B" for x in draft.ask("organise_try", **d)["open"]}
    assert len(draft.ask("organise_try", **d)["tests"]) >= 5
    draft.ask("organise_save", **d)
    release = drafts.release_for(db, draft.id)
    asked = {x["id"]: x["card"] for _, x, _ in evaluate.Evaluation(db, BANK, release=release).todo if x["id"].startswith("complain-further")}
    assert asked and set(asked.values()) == {d["keep"]}
    live = {x["id"]: x["card"] for _, x, _ in evaluate.Evaluation(db, BANK).todo if x["id"].startswith("complain-further")}
    assert set(live.values()) == {"complain-further"}, "What is published is still asked as before"
    with db.tx() as c:
        items.apply(c, BANK, draft.id, "alba")
    now = {x["id"]: x.get("card") for kind, x in items.current(db, BANK) if kind == "questions" and x["id"].startswith("complain-further")}
    assert set(now.values()) == {d["keep"]}
    assert not db.one("select 1 as x from phrase where company = %s and article = 'complain-further' and state <> 'removed'", BANK)


def test_the_tests_that_nobody_places_stay_and_are_marked(db, draft):
    seen = draft.open(WHERE, "alba").ask("organise_get", card="complain-further")
    keys = {t["text"]: t["key"] for t in seen["tests"]}
    long, next_ = keys["Canto tarda a miña queixa?"], keys["Who can I complain to next?"]
    draft.ask("organise_save", **divided(tests={long: "A", next_: "B"}))
    step = draft.step()
    new = step["body"]["made"]
    assert step["body"]["tests"]["items"] == {"complain-further-ie-en": ["complain-further", new]} and len(step["body"]["unsure"]) == len(keys) - 2
    marked = draft.ask("organise_tests", step=step["id"])
    assert len(marked["tests"]) == len(keys) - 2 and marked["can"] and marked["halves"][1]["id"] == new
    left = draft.ask("organise_belongs", step=step["id"], tests={keys["Comment saisir un médiateur ?"]: "B"})
    assert len(left["tests"]) == len(keys) - 3 and draft.step()["body"]["tests"]["items"]["complain-further-fr-fr"] == ["complain-further", new]


# ---- Risk, proof and who signs

def level(db, draft):
    return risk.of_draft(db, db.one("select * from draft where id = %s", draft.id))["risk"]


def asked(db, draft):
    now = signing._now(db, db.one("select * from draft where id = %s", draft.id))
    return evidence.question(now["documents"], now["cards"], now["edits"], now["together"])


def test_the_risk_is_that_of_the_result(db, draft):
    draft.open(VELA).ask("organise_save", op="move", articles=["vela-accountant"], to="joint-accounts")
    assert level(db, draft) == "low"
    draft.ask("organise_undo", step=draft.step()["id"])
    draft.ask("organise_save", op="split", article="paper-statement-price", sides={"*.q.0": "A", "*.s.0": "A", "*.s.1": "B"}, add={"B": ["Is the PDF free?"]})
    assert level(db, draft) == "medium"
    assert asked(db, draft) is None, "It says nothing that was not said"
    draft.ask("organise_undo", step=draft.step()["id"])
    draft.ask("organise_save", op="join", keep="vela-price", other="paper-statement-price", choices={"*": "B"})
    assert level(db, draft) == "high"


def test_a_gap_is_not_a_fact_without_a_source(db, draft):
    draft.open(WHERE, "alba").ask("organise_save", **divided())
    assert level(db, draft) == "medium"


def test_published_the_history_says_where_the_joined_one_went(db, desk, draft, monkeypatch):
    monkeypatch.setattr(testing, "ready", lambda db, draft: {"ok": True, "state": "tested", "reasons": []})
    monkeypatch.setattr(full_check, "ready", lambda *_: {"ok": True, "state": "ok", "reasons": []})
    was = drafts.active(db, BANK)
    draft.open({"kind": "article", "card": "vela-invoices"}).ask("organise_save", **PAIR)
    draft.ask("draft_ask", reason="They are asked together")
    seen = desk("review_get", "luis", draft=draft.id)
    assert seen["steps"][0]["says"] == "“Does Vela file my taxes?” is joined to “Can I issue invoices from Vela?”."
    desk("review_decide", "luis", draft=draft.id, decision="approve", revision=seen["draft"]["revision"])
    assert drafts.active(db, BANK) != was
    old = desk("version_list", kind="article", card="vela-tax-return")
    assert old["removed"] and old["organised"][0]["to"]["id"] == "vela-invoices" and not desk("version_list", kind="article", card="vela-invoices")["organised"]


def test_whoever_reads_and_does_not_write_cannot(desk, draft):
    draft.open(VELA)
    draft.ask("organise_save", who="claire", status=403, op="move", articles=["vela-accountant"], to="joint-accounts")
    assert not draft.edits()


def test_a_draft_that_changed_meanwhile_is_not_touched(draft):
    draft.open(VELA)
    draft.put("vela-accountant", answer="Ask us.")
    draft.ask("organise_save", status=409, op="move", articles=["vela-accountant"], to="joint-accounts", revision=0)


# ---- With the AI

def answer(**more):
    sides = divided()["sides"]
    return [("Division", {"parts": [{"id": k, "to": {"A": "first", "B": "second"}[v]} for k, v in sides.items()], "first_is": "deadline to reply", "second_is": "who to go to next", "why": "By how long and where.", **more})]


def test_the_ai_proposes_the_division_and_nothing_changes(db, draft, monkeypatch):
    monkeypatch.setattr(evaluate, "make_model", lambda name=None: Scripted(answer(second_is="who to go to in 40 days")))
    got = draft.open(WHERE, "alba").ask("organise_divide", article="complain-further")
    assert got["sides"] == divided()["sides"] and got["about"] == {"A": "deadline to reply", "B": ""}, "A figure there would be a fact that nobody has checked"
    assert not draft.edits() and not draft.ask("propose_get", **WHERE)["proposals"]
    draft.ask("organise_save", **divided(proposal=got["proposal"]))
    assert db.one("select fate from proposal where id = %s", got["proposal"])["fate"] == "used"
    assert draft.step()["body"]["divided"] == "The AI proposed how to divide it."


def test_what_the_ai_leaves_out_is_left_for_the_person(draft, monkeypatch):
    parts = answer()[0][1]["parts"]
    monkeypatch.setattr(evaluate, "make_model", lambda name=None: Scripted(answer(parts=[*parts[:-1], {"id": "XX.s.9", "to": "first"}])))
    got = draft.open(WHERE, "alba").ask("organise_divide", article="complain-further")
    assert set(got["sides"]) == {p["id"] for p in parts[:-1]}
    monkeypatch.setattr(evaluate, "make_model", lambda name=None: Scripted(RuntimeError("no")))
    assert "Nothing has changed" in draft.ask("organise_divide", status=400, article="complain-further")["error"]


# ---- A company that writes no topics

def test_the_shop_can_split_and_is_told_why_it_cannot_move(db, draft, published):
    id = next(iter(loading.from_files(SHOP)[1]["article"]))
    seen = draft.open({"kind": "article", "card": id}, "olga", SHOP).ask("organise_get", card=id)
    assert not seen["topics"]
    assert "no topics of its own" in draft.ask("organise_try", status=400, op="move", articles=[id], to="x")["error"]
