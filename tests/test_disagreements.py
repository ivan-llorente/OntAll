"""Warning whoever writes that something else is already said: what is seen, what each answer does, what stops the signature, and what the AI may not do. No key: a stand-in answers for the model."""
import json

import pytest
from test_drafts import BANK, PRICE, Draft
from test_signing import choose, dated

import measure_disagreements as measure
from desk import api, disagreeing, disagreements, drafts, evidence, full_check, replaying, testing
from desk.disagreements import Pair, Pairs

ASKED, SAID = "How long do I have to dispute a card payment?", "You have 90 days from the charge."
OTHER = {"kind": "article", "other": "dispute-deadline"}
PUBLISHED = "Up to 120 days from the charge."
SECOND = "If somebody else made the payment, tell us as soon as you see it."
MARKETS = {m: {"name": m} for m in ("ES", "DE", "IE")}


# ---- The rules by themselves

def card(answer, id="a", questions=("How long?",), **more):
    return {"id": id, "_dep": "security", "questions": list(questions), "answer": answer, "concepts": ["dispute"], **more}


def one(mine, other):
    a, b = (disagreeing.views("article", x, MARKETS) for x in (mine, other))
    return next((c for x in a for y in b if x.markets & y.markets and (c := disagreeing.by_figures(x, y))), None)


def test_two_figures_of_the_same_kind_are_a_clash_and_the_same_one_written_in_another_way_is_not():
    found = one(card("Hello. You have 90 days."), card("Up to 120 days. Tell us.", "b"))
    assert (found.said, found.published, disagreeing.figures_of(found)) == ("You have 90 days.", "Up to 120 days.", ("90 days", "120 days"))
    assert one(card("You pay 1,500 €."), card("It is 1.500 €.", "b")) is None and one(card("In 2 days."), card("It costs 2 €.", "b")) is None


def test_the_text_of_a_country_is_only_compared_there():
    general = card("40 € a year.", "b", by_market={"DE": {"answer": "50 € a year."}})
    assert one(card("50 € a year.", markets=["DE"]), general) is None
    assert one(card("60 € a year.", markets=["DE"]), general).published == "50 € a year."


@pytest.mark.parametrize("question, facts, clash, label", [(True, False, True, "version"), (True, True, False, "duplicate"), (False, False, True, "datum"), (False, False, False, "nothing"), (False, True, False, "nothing"), (True, False, False, "nothing"), (True, True, True, "duplicate")])
def test_the_label_comes_from_two_separate_answers(question, facts, clash, label):
    assert disagreeing.label_of(question, facts, clash) == label


def test_code_lets_nothing_through_that_it_cannot_prove():
    mine, other = (disagreeing.views("article", x, MARKETS) for x in (card("You can pay cash in. It is free."), card("We do not accept cash.", "b")))
    checked = lambda said, published, label="version": disagreeing.checked(mine, other, label, said, published, "Both are about cash.")      # noqa: E731
    assert checked("You can  pay cash in", "We do not accept cash.").said == "You can pay cash in."
    assert checked("You may pay cash in.", "We do not accept cash.") is None and checked("You can pay cash in.", "We never accept cash.") is None and checked("", "We do not accept cash.") is None
    assert checked("You can pay cash in.", "We do not accept cash.", "nothing") is None
    same = [disagreeing.views("article", card(t, i), MARKETS) for t, i in (("It takes 3 days.", "a"), ("Wait 3 days.", "b"))]
    assert disagreeing.checked(*same, "version", "It takes 3 days.", "Wait 3 days.", "") is None
    apart = [disagreeing.views("article", card(t, t[0], markets=[m]), MARKETS) for t, m in (("Yes, you can.", "ES"), ("No, you cannot.", "DE"))]
    assert disagreeing.checked(*apart, "version", "Yes, you can.", "No, you cannot.", "") is None


def test_the_ai_does_not_take_back_what_code_sees():
    code = one(card("90 days."), card("120 days.", "b"))
    assert disagreeing.together(code, None) is code and disagreeing.together(code, disagreeing.dataclasses.replace(code, label="duplicate", by="ai")) is code
    both = disagreeing.together(code, disagreeing.dataclasses.replace(code, label="version", why="Same thing.", by="ai"))
    assert (both.by, both.label, both.why) == ("both", "version", "Same thing.")


def test_which_answer_goes_first():
    code = one(card("90 days."), card("120 days.", "b"))
    label = lambda x: disagreeing.dataclasses.replace(code, label=x)      # noqa: E731
    assert disagreeing.offered(code, True, True) == ["published", "version", "both", "right", "ask"]
    assert disagreeing.offered(label("version"), True, True)[0] == "version" and disagreeing.offered(label("datum"), True, True)[0] == "both"
    assert disagreeing.offered(label("version"), True, False) == ["published", "right", "ask"]
    assert disagreeing.offered(label("version"), False, True)[0] == "both"      # an article that is published does not stop being one
    assert disagreeing.offered(label("duplicate"), True, True) == ["published"] and disagreeing.offered(label("duplicate"), False, True) == []


def test_a_new_version_keeps_what_belongs_to_the_other_article():
    mine = card("You have 90 days. Do it in the app.", "a", ["How long do I have?"], source="Conditions 2027", markets=["ES", "DE"])
    old = card("Up to 120 days. Tell us soon.", "b", ["Until when?"], source=[{"where": "Old", "proves": "Up to 120 days."}, {"where": "Guide", "proves": "Tell us soon."}], topic="t", by_market={"DE": {"answer": "Up to 60 days."}})
    clash = one(mine, old)
    made = disagreeing.next_version(clash, old, mine, MARKETS)
    assert made.body["answer"] == old["answer"] and made.body["by_market"]["ES"] == {"answer": "You have 90 days. Do it in the app.", "source": [{"where": "Conditions 2027"}]}      # only where the new one is
    assert (made.body["id"], made.body["topic"], made.body["questions"], made.lost, made.own, made.nowhere) == ("b", "t", ["Until when?", "How long do I have?"], ["Tell us soon."], ["DE"], [])
    everywhere = {k: v for k, v in mine.items() if k != "markets"}
    made = disagreeing.next_version(one(everywhere, old), old, everywhere, MARKETS, ["Tell us soon."])
    assert made.body["answer"] == "You have 90 days. Do it in the app. Tell us soon." and made.lost == [] and made.body["by_market"] == old["by_market"]
    assert made.body["source"] == [{"where": "Conditions 2027"}, {"where": "Guide", "proves": "Tell us soon."}]


def test_what_proved_the_old_fact_does_not_prove_the_new_one():
    mine = card("You have 90 days.", source=[{"where": "Conditions 2027", "proves": "You have 90 days."}])
    old = card("Up to 120 days. Tell us.", "b", source=[{"where": "Old", "proves": "Up to 120 days."}, {"where": "Guide", "proves": "Tell us."}])
    body = disagreeing.with_mine(one(mine, old), old, mine)
    assert body["answer"] == "Up to 90 days. Tell us." and body["source"] == [{"where": "Guide", "proves": "Tell us."}, {"where": "Conditions 2027", "proves": "Up to 90 days."}]
    assert "source" not in disagreeing.corrected(one(mine, old), mine) and disagreeing.corrected(one(mine, old), mine)["answer"] == "You have 120 days."
    spain = {**mine, "markets": ["ES"]}
    body = disagreeing.with_mine(one(spain, old), old, spain)
    assert body["answer"] == old["answer"] and body["by_market"]["ES"]["answer"] == "Up to 90 days. Tell us."


# ---- In a draft

@pytest.fixture
def desk(db, published, monkeypatch):
    """What the page can ask, with drafts that need no test. At the end everything is as it was."""
    monkeypatch.setattr(testing, "ready", lambda db, draft: {"ok": True, "state": "tested", "reasons": []})
    monkeypatch.setattr(full_check, "ready", lambda *_: {"ok": True, "state": "ok", "reasons": []})
    monkeypatch.setattr(replaying, "ready", lambda *_: {"ok": True, "way": None, "reasons": []})
    monkeypatch.setattr(evidence, "question", lambda *_: None)
    last = {t: db.one(f"select coalesce(max(id), 0) as n from {t}")["n"] for t in ("draft", "setting_request")}

    def ask(name, /, who="teresa", company=BANK, status=200, **given):
        got, reply = api.answer(db, name if name.startswith(("review", "inbox", "disagree")) else f"draft_{name}", who, json.dumps({"company": company, **dated(db, name, given)}))
        assert got == status, reply
        return reply
    yield ask
    db.run("update draft set release = null where id > %s", last["draft"])
    db.run("delete from release where draft > %s and not active and activated is null", last["draft"])
    db.run("delete from draft where id > %s", last["draft"])
    db.run("delete from setting_request where id > %s", last["setting_request"])


class New(Draft):
    """A new article about disputes, in a draft of its own."""

    def __init__(self, desk, answer=SAID, who="diego", asks=ASKED, topic="disputes", **more):
        self.desk, self.who, self.company = desk, who, BANK
        made = desk("new", who, kind="article", topic=topic, name=asks)
        self.id, self.piece = made["id"], {"kind": "article", "card": made["card"]}
        self.now = desk("get", who, id=self.id)
        self.write(answer, **more)

    def write(self, answer, **more):
        return self.put(self.piece, answer=answer, **more)

    def notices(self):
        return self.desk("get", self.who, id=self.id, page=self.piece)["disagree"]["notices"]

    def answer(self, answer, status=200, who=None, other=OTHER, **given):
        return self.ask("disagree_answer", who, status, card=self.piece["card"], **other, answer=answer, **given)

    def review(self, who="nerea"):
        return self.desk("review_get", who, draft=self.id)


def text(parts):
    return "".join(parts)


def test_another_figure_for_the_same_question_is_said_at_once(desk):      # criteria 1 and 2
    d = New(desk)
    [x] = d.notices()
    assert (x["said"], x["published"]) == (["You have ", "90 days", " from the charge."], ["Up to ", "120 days", " from the charge."])
    assert (x["other"], x["place"], x["field"], x["countries"], x["found_by"], x["state"]) == ("dispute-deadline", "Disputes", "answer", [], "code", "open")
    assert [a["text"] for a in x["answers"]] == ["120 days is right", "Make mine the new version", "Keep both, with 90 days", "Both are right", "I do not know, ask its owner"]
    says = f"“{ASKED}” does not say what “Until when can I dispute a payment?” says. Answer it below the field."
    assert says in d.now["left"] and says in d.ask("ask", status=400, reason="New limit")["error"]
    d.write("You have 120 days from the charge.")
    assert d.notices() == [] and d.now["left"] == []


def test_what_is_published_and_did_not_change_is_not_warned_about(desk):
    d = Draft(desk, "marta", **PRICE)
    d.put(PRICE, concepts=[*d.body(**PRICE)["concepts"]], questions=[*d.body(**PRICE)["questions"], "And another question entirely?"])
    assert desk("get", "marta", id=d.id)["disagree"]["notices"] == []


def test_what_is_published_is_right(desk):
    d = New(desk)
    now = d.answer("published")
    assert now["piece"]["body"]["answer"] == "You have 120 days from the charge." and now["disagree"]["notices"] == [] and now["left"] == []


def test_keeping_both_puts_the_other_article_in_the_same_draft(desk):      # criterion 3
    d = New(desk)
    now = d.answer("both")
    assert {(p["id"], p["state"]) for p in now["pieces"]} == {(d.piece["card"], "new"), ("dispute-deadline", "changed")} and now["disagree"]["notices"] == [] and now["left"] == []
    assert d.body("article", "dispute-deadline")["answer"] == f"Up to 90 days from the charge. {SECOND}"


def test_the_new_text_becomes_the_next_version_and_can_go_back(db, desk):      # criteria 12 and 13
    d, before = New(desk), db.one("select count(*) as n from piece_version where company = %s and card = 'dispute-deadline'", BANK)["n"]
    revision = d.now["draft"]["revision"]
    assert d.answer("version")["version"] == {"lost": [SECOND], "own": [], "nowhere": []} and d.now["draft"]["revision"] == revision      # nothing changes until they have seen it
    now = d.answer("version", sure=True, keep=[SECOND])
    assert [(p["id"], p["state"]) for p in now["pieces"]] == [("dispute-deadline", "changed")] and now["left"] == []
    assert now["piece"]["id"] == "dispute-deadline" and now["piece"]["body"]["answer"] == f"{SAID} {SECOND}" and now["piece"]["body"]["questions"] == ["Until when can I dispute a payment?", ASKED]
    assert now["disagree"]["version_of"] == {"card": d.piece["card"], "name": ASKED, "by": "Diego Lara", "can": True}
    now = d.ask("disagree_back", card=d.piece["card"], other="dispute-deadline")
    assert [(p["id"], p["state"]) for p in now["pieces"]] == [(d.piece["card"], "new")] and now["piece"]["body"]["answer"] == SAID and len(now["disagree"]["notices"]) == 1
    d.answer("version", sure=True)
    d.ask("ask", reason="The limit changes")
    assert d.review()["disagreed"]["answers"][0]["says"] == "It is the new version of what was published."
    release = desk("review_decide", "nerea", draft=d.id, decision="approve", revision=d.desk("get", d.who, id=d.id)["draft"]["revision"])["release"]
    cards = drafts._cards(db, release)[1]["article"]
    assert cards["dispute-deadline"]["answer"] == SAID and d.piece["card"] not in cards
    assert db.one("select count(*) as n from piece_version where company = %s and card = 'dispute-deadline'", BANK)["n"] > before


def test_whoever_does_not_know_asks_the_owner_who_changes_nothing(desk):
    d = New(desk, "It should arrive in 10 days.", "teresa", "Until when can I dispute a payment by card?", "card-limits")
    now = d.answer("ask", reason="Is it 120?")
    [x] = now["disagree"]["notices"]
    assert (x["state"], x["asked_to"], x["reason"]) == ("asked", "The owner of Security and fraud", "Is it 120?") and now["left"] and "ask" not in [a["id"] for a in x["answers"]]
    row = lambda who: [r for r in desk("inbox_list", who)["look"] if r["what"] == "disagree"]      # noqa: E731
    assert row("marta") == [] and row("teresa") == []
    [r] = row("nerea")
    assert (r["by"], r["note"], r["says"], text(r["full"]["published"])) == ("Teresa Mota", "Is it 120?", {"published": "120 days is right", "mine": "10 days is right", "right": "Both are right"}, PUBLISHED)
    given = {"draft": d.id, "card": d.piece["card"], **OTHER}
    desk("disagree_reply", "marta", status=403, **given, answer="published")
    desk("disagree_reply", "nerea", status=400, **given, answer="right")
    desk("disagree_reply", "nerea", **given, answer="published", reason="The law says so")
    assert row("nerea") == [] and "changed" in desk("disagree_reply", "nerea", status=409, **given, answer="published")["error"]
    [x] = d.notices()
    assert x["state"] == "open" and x["reply"]["by"] == "Nerea Etxeberria" and x["reply"]["reason"] == "The law says so"
    assert desk("get", "teresa", id=d.id)["draft"]["authors"] == ["Teresa Mota"]      # whoever says which one is right can still sign


def test_both_are_right_needs_a_reason_that_whoever_signs_agrees_with(desk):      # criteria 5 and 7
    d = New(desk)
    assert d.answer("right", 400)["field"] == "reason"
    d.answer("right", reason="This one is for business cards")
    assert d.now["left"] == [] and d.notices()[0]["state"] == "answered"
    d.ask("ask", reason="Business cards")
    shown = d.review()["disagreed"]
    assert (shown["answers"][0]["reason"], shown["answers"][0]["by"], shown["ai"], shown["looked"]) == ("This one is for business cards", "Diego Lara", True, False)
    decide = {"draft": d.id, "decision": "approve", "revision": d.now["draft"]["revision"]}
    assert desk("review_decide", "nerea", status=400, **decide)["field"] == "agrees"
    d.write("You have 80 days from the charge.")      # another sentence: the answer was not about this one
    assert d.notices()[0]["state"] == "open" and d.now["left"]
    d.answer("right", reason="This one is for business cards")
    d.ask("ask", reason="Business cards")
    assert desk("review_decide", "nerea", **{**decide, "revision": d.now["draft"]["revision"]}, agrees=True)["release"]


def test_if_the_other_article_changes_the_answer_does_not_count(desk):      # criterion 7
    d = New(desk)
    d.answer("right", reason="They are two cards")
    other = Draft(desk, "nerea", kind="article", card="dispute-deadline")
    other.put({"kind": "article", "card": "dispute-deadline"}, answer=f"Up to 100 days from the charge. {SECOND}")
    other.ask("ask", reason="It changes")
    d.ask("ask", reason="Business cards")
    desk("review_decide", "diego", draft=other.id, decision="approve", revision=other.now["draft"]["revision"])
    assert "Answer it below the field" in desk("review_decide", "nerea", status=400, draft=d.id, decision="approve", revision=d.now["draft"]["revision"], agrees=True)["error"]
    assert text(d.notices()[0]["published"]) == "Up to 100 days from the charge." and d.notices()[0]["state"] == "open"


def test_a_text_only_for_a_country_with_its_own_does_not_clash(desk):      # criterion 6
    d = New(desk, "50 € a year.", "teresa", "What does the Faro card cost?", "card-fees", markets=["DE"])
    assert d.notices() == []


# ---- With the AI

@pytest.fixture
def ai(db, desk, monkeypatch):
    """The AI is on, and says of each piece what the test gives. ai.seen has what it was given."""
    for name, value in (("ANTHROPIC_API_KEY", "not-a-key"), ("MODEL_PROVIDER", "anthropic")):
        monkeypatch.setenv(name, value)
    choose(db, "disagree.ai", True)

    class Reader:
        seen, says, fails = [], {}, False

        def __call__(self, engine, model, company, article, pieces):
            self.seen.append((article, pieces))
            if self.fails:
                raise TimeoutError
            return Pairs(pairs=[Pair(piece=p["piece"], **x) for p in pieces for words, x in self.says.items() if words in p["texts"][0]["says"]])
    reader = Reader()
    reader.seen, reader.says = [], {}
    monkeypatch.setattr(disagreements, "ask_model", reader)
    return reader


def said(question, facts, clash, written, published, why="Both say until when. Only the days change."):
    return {"same_question": question, "same_facts": facts, "clash": clash, "written": written, "published": published, "why": why}


def look(d):
    return d.desk("disagree_look", d.who, id=d.id, card=d.piece["card"])["disagree"]


def test_the_ai_says_whether_it_is_the_same_knowledge_with_other_facts(db, desk, ai):      # criterion 14
    ai.says = {PUBLISHED: said(True, False, True, SAID, PUBLISHED)}
    d = New(desk)
    assert look(d)["notices"][0]["answers"][0] == {"id": "version", "text": "Make mine the new version"}
    [x] = d.notices()
    assert (x["found_by"], x["label"], x["why"]) == ("both", "version", "Both say until when. Only the days change.")
    look(d)
    assert len(ai.seen) == 1 and db.one("select count(*) as n from disagreement_look where draft = %s", d.id)["n"] == 1      # the same text is not paid twice
    d.write("You have 80 days from the charge.")
    assert d.notices()[0]["label"] == ""      # what it said was of another text
    look(d)
    assert len(ai.seen) == 2


def test_the_ai_sees_what_has_no_figures_and_code_checks_its_quotes(desk, ai):      # criterion 10
    d = New(desk, "No, there is no way to pay cash in.", "marta", "Can I pay in cash?", "account-fees")
    assert d.notices() == []
    cash = next(p for p in _cards(desk)["article"].values() if p["id"] == "cash-deposit")["answer"]
    sentence = disagreeing.risk.sentences(cash)[0]
    ai.says = {cash: said(False, False, True, "No, there is no way to pay cash in.", "Cash is always welcome.")}
    assert look(d)["notices"] == [] and d.now["left"] == []
    d.write("No, there is no way to pay any cash in.")
    ai.says = {cash: said(False, False, True, "No, there is no way to pay any cash in.", sentence)}
    [x] = look(d)["notices"]
    assert (x["other"], x["label"], x["found_by"], x["blocks"]) == ("cash-deposit", "datum", "ai", True) and desk("get", "marta", id=d.id)["left"]


def test_a_rule_of_the_company_is_not_written_from_here(desk, ai):      # criterion 4: whoever cannot change the other one asks its owner
    rule = "A direct debit can be returned within 56 days of the charge"
    d = New(desk, "Yes, a direct debit can be returned within 30 days.", "marta", "Can I return a receipt?", "account-fees")
    ai.says = {rule: said(True, False, True, "Yes, a direct debit can be returned within 30 days.", rule)}
    [x] = [x for x in look(d)["notices"] if x["kind"] == "policy"]
    assert [a["id"] for a in x["answers"]] == ["published", "right", "ask"] and x["answers"][0]["text"] == "56 days is right"
    other = {"kind": "policy", "other": x["other"]}
    assert d.answer("both", 403, other=other)["error"] == "You cannot change that piece. Ask its owner."
    assert d.answer("ask", other=other)["disagree"]["notices"][0]["state"] == "asked"


def _cards(desk):
    from assistant import loading
    return loading.from_files(BANK)[1]


def test_what_only_repeats_is_said_and_does_not_block(desk, ai):
    d = New(desk, "You have 120 days from the charge.")
    ai.says = {PUBLISHED: said(True, True, False, "You have 120 days from the charge.", PUBLISHED)}
    [x] = look(d)["notices"]
    assert not x["blocks"] and [a["text"] for a in x["answers"]] == ["Use the one that exists"] and desk("get", d.who, id=d.id)["left"] == []
    now = d.answer("published")
    assert now["pieces"] == []


def test_without_the_ai_everything_can_be_written_and_it_is_said_what_was_not_looked_at(db, desk, ai):      # criterion 11
    ai.fails = True
    d = New(desk)
    got = look(d)
    assert got["looked"] == "failed" and [x["found_by"] for x in got["notices"]] == ["code"]
    d.write("You have 120 days from the charge.")
    assert d.now["disagree"]["looked"] is None and d.now["left"] == []
    d.ask("ask", reason="More words")
    assert d.review()["disagreed"] == {"answers": [], "looked": False, "ai": True}
    ai.fails = False
    look(d)
    assert d.review()["disagreed"]["looked"]


def test_the_ai_reads_the_pieces_most_like_it_and_nothing_if_it_is_off(db, desk, ai):
    d = New(desk)
    look(d)
    article, pieces = ai.seen[0]
    assert article[0]["says"] == SAID and any(PUBLISHED in p["texts"][0]["says"] for p in pieces) and 10 <= len(pieces) <= 20 and all(p["kind"] in disagreeing.READ for p in pieces)
    choose(db, "disagree.ai", False)
    d.write("You have 70 days from the charge.")
    assert not look(d)["ai"] and len(ai.seen) == 1


def test_only_whoever_may_write_it_answers(desk):
    d = New(desk)
    d.answer("published", 403, who="karl")
    assert d.answer("published", 409, revision=0)
    assert desk("get", "karl", id=d.id)["disagree"]["notices"][0]["answers"] == []


# ---- The measure

def test_the_measure_counts_what_is_seen_what_is_not_and_the_labels(db, published, monkeypatch):
    cases = measure.check.read(measure.CASES)
    assert len(cases) == 54 and sum("against" in x for x in cases) == 32
    known = _cards(None)
    assert all(any(a in group for group in known.values()) for x in cases for a in x.get("against", []))
    clash = disagreeing.Clash(None, None, "a", "b", "ai", "version")
    real, trap = next(x for x in cases if "against" in x), next(x for x in cases if "against" not in x)
    right = measure.score(real, {("article", real["against"][0]): ("version", clash)})
    assert right["seen"] and right["label"] and not measure.score(real, {})["seen"] and measure.score(trap, {("article", "x"): ("version", clash)})["false"]
    assert measure.summary([right] * 16 + [measure.score(real, {})] * 4 + [measure.score(trap, {})] * 10)["passes"]
    look = measure.look_at(db, real)
    assert [k for k in look.candidates("measured", 10) if k[1] in real["against"]]


def test_a_measure_without_every_answer_says_no_result(monkeypatch, capsys):
    def refuses(*_):
        raise RuntimeError("not allowed")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "none")
    monkeypatch.setattr(disagreements, "compared", refuses)
    monkeypatch.setattr("sys.argv", ["measure_disagreements.py"])
    with pytest.raises(SystemExit, match="54 of 54 articles got no answer.*not allowed"):
        measure.main()
    assert "traps" not in capsys.readouterr().out


def test_what_is_said_in_the_hours_of_a_service_is_read_too():
    card = {"id": "review", "name": "Review", "description": "A person reviews it", "hours": "Answer in 2 working days", "by_market": {"IE": {"hours": "Answer in 4 working days"}}}
    texts = {v.part: v.text for v in disagreeing.views("service", card, {"ES": {}, "IE": {}})}
    assert "2 working days" in texts[""] and "4 working days" in texts["IE"]


def test_every_piece_of_the_measure_reaches_the_ai(db, published):
    for case in (x for x in measure.check.read(measure.CASES) if "against" in x):
        assert {k[1] for k in measure.look_at(db, case).candidates("measured", 10)} & set(case["against"]), case["id"]


def test_the_measure_counts_what_code_finds_alone(db, published):
    case = next(x for x in measure.check.read(measure.CASES) if x["id"] == "f1")
    look = measure.look_at(db, case)
    assert measure.score(case, measure.shown(look))["seen"]
    nothing = {k: ("nothing", None, "") for k in look.candidates("measured", 10)}
    assert measure.score(case, measure.shown(look, nothing))["seen"], "the AI does not take back what code sees"


# ---- When the AI says that both can be true

BOTH = "The published one speaks in general, and this one of business cards."


def test_what_code_sees_stops_nobody_if_the_ai_says_why_both_can_be_true(desk, ai):
    ai.says = {PUBLISHED: said(False, False, False, SAID, PUBLISHED, BOTH)}
    d = New(desk)
    assert d.notices()[0]["blocks"]
    look(d)
    [x] = d.notices()
    assert (x["found_by"], x["label"], x["why"], x["blocks"]) == ("code", "doubt", BOTH, False)
    assert {a["id"] for a in x["answers"]} == {"published", "version", "both", "right", "ask"} and desk("get", d.who, id=d.id)["left"] == []
    d.ask("ask", reason="More words")
    [read] = d.review()["disagreed"]["answers"]      # whoever signs reads it, and nobody has to agree with what no person has said
    assert (read["answer"], read["reason"], read["by"]) == ("doubt", BOTH, None) and "".join(read["published"]) == PUBLISHED


def test_a_doubt_ends_when_the_text_changes(desk, ai):
    ai.says = {PUBLISHED: said(False, False, False, SAID, PUBLISHED, BOTH)}
    d = New(desk)
    look(d)
    d.write("You have 80 days from the charge.")
    assert d.notices()[0]["blocks"]


@pytest.mark.parametrize("says", [{}, {PUBLISHED: said(True, False, True, "It never wrote this.", PUBLISHED)}], ids=["silence", "a wrong quote"])
def test_neither_its_silence_nor_a_wrong_quote_takes_back_what_code_sees(desk, ai, says):
    ai.says = says
    d = New(desk)
    look(d)
    assert [(x["blocks"], x["label"]) for x in d.notices()] == [(True, "")]


# ---- Only in its own department

def test_a_company_can_compare_only_with_the_same_department(db, desk, ai):
    d = New(desk)
    mine = lambda: disagreements.Look(db, db.one("select * from draft where id = %s", d.id))      # noqa: E731
    dep = lambda k: mine().card(*k)["_dep"]      # noqa: E731
    id = d.piece["card"]
    assert len({dep(k) for k in mine().candidates(id, 10)}) > 1
    look(d)
    assert mine().looked(id) == "done"
    choose(db, "disagree.within", "department")
    assert {dep(k) for k in mine().candidates(id, 10)} == {dep(("article", id))}
    assert mine().looked(id) is None, "it has to look again, because it looks somewhere else"
    assert [x["other"] for x in d.notices()] == ["dispute-deadline"], "the other piece is of the same department"


def test_what_another_department_says_is_not_compared_if_the_company_wants(db, desk):
    d = New(desk)
    body = db.one("select body from draft_edit where draft = %s", d.id)["body"]
    edits = {("article", body["id"]): {"before": None, "body": {**body, "_dep": "accounts"}}}
    draft = db.one("select * from draft where id = %s", d.id)
    assert disagreements.Look(db, draft, edits).clashes(body["id"])
    choose(db, "disagree.within", "department")
    assert disagreements.Look(db, draft, edits).clashes(body["id"]) == []


def test_it_starts_on_and_without_a_key_nothing_is_called_and_nothing_fails(db, desk, monkeypatch):
    monkeypatch.setenv("MODEL_PROVIDER", "anthropic")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setattr(disagreements, "ask_model", lambda *_: pytest.fail("nobody has given a key"))
    d = New(desk)
    got = look(d)
    assert got["ai"] and not got["ready"] and [x["found_by"] for x in got["notices"]] == ["code"]
