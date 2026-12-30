"""Risk, signatures and publishing: who signs what, what reaches customers and when, and the files against the database. No key."""
import collections
import concurrent.futures
import json
import os
import pathlib
import subprocess
import sys

import pytest
from scripted import Scripted
from test_drafts import BANK, FEE, PRICE, SHOP, TOPIC, Draft, everything, own, without

from assistant import loading
from assistant.chat import Conversation, start
from assistant.db import as_jsonb
from assistant.knowledge import Company
from assistant.loading import check
from assistant.settings import setting
from assistant.systems import Systems
from desk import api, drafts, evidence, expiry, full_check, people, replaying, risk, signing, testing


def dates(db, draft):
    """The review dates without which a draft cannot be approved, as the page proposes them."""
    row = db.one("select * from draft where id = %s", draft) if type(draft) is int else None
    if not row or row["state"] != "in_review":
        return {}
    found = expiry.asked(db, row, signing._now(db, row))["pieces"]
    return {f"{x['kind']}/{x['card']}": there for x in found if (there := {p["market"]: p["proposed"] for p in x["places"] if p["needed"]})}


def dated(db, name, given):
    """What the page sends, with those dates if it approves something. The dates themselves are in test_expiry.py."""
    return {"review_by": dates(db, given["draft"]), **given} if name == "review_decide" and given.get("decision") == "approve" else given


@pytest.fixture
def desk(db, published, monkeypatch):
    """What the page can ask, as anybody of the staff, with drafts that need no test. At the end everything is as it was."""
    monkeypatch.setattr(testing, "ready", lambda db, draft: {"ok": True, "state": "tested", "reasons": []})
    monkeypatch.setattr(full_check, "ready", lambda *_: {"ok": True, "state": "ok", "reasons": []})
    monkeypatch.setattr(replaying, "ready", lambda *_: {"ok": True, "way": None, "reasons": []})      # that is in test_policies.py
    monkeypatch.setattr(evidence, "question", lambda *_: None)      # what proves it is asked in test_inbox.py
    last = {t: db.one(f"select coalesce(max(id), 0) as n from {t}")["n"] for t in ("draft", "setting_request")}
    permissions = db.all("select id, until_date, from_date from permission")

    def ask(name, /, who="marta", company=BANK, status=200, **given):
        got, reply = api.answer(db, name if name.startswith(("review", "inbox")) else f"draft_{name}", who, json.dumps({"company": company, **dated(db, name, given)}))
        assert got == status, reply
        return reply
    yield ask
    db.run("delete from permission where not id = any(%s)", [p["id"] for p in permissions])
    for p in permissions:
        db.run("update permission set until_date = %s, from_date = %s where id = %s", p["until_date"], p["from_date"], p["id"])
    db.run("update person set active = true")
    db.run("delete from setting_request where id > %s", last["setting_request"])
    db.run("delete from conversation where release in (select id from release where draft > %s)", last["draft"])
    db.run("update release set active = false where draft > %s", last["draft"])
    db.run("delete from release where draft > %s", last["draft"])
    db.run("delete from draft where id > %s", last["draft"])


def decide(desk, draft, who, decision="approve", status=200, revision=None, **given):
    return desk("review_decide", who, draft.company, status, draft=draft.id, decision=decision, revision=revision if revision is not None else draft.now["draft"]["revision"], **given)


def send(draft, who=None, status=200, reason="It was wrong"):
    return draft.ask("ask", who, status, reason=reason)


def sent(desk, piece=FEE, who="marta", **changes):
    draft = Draft(desk, who, **piece)
    draft.put(piece, **(changes or {"answer": "Ask us in the app."}))
    send(draft)
    return draft


def choose(db, key, value, company=BANK):
    """As if a change of a setting had been signed."""
    request = db.one("insert into setting_request (company, reason, author, state, signed_by, signed_at) values (%s, 'tests', 'andres', 'active', 'birgit', now()) returning id", company)["id"]
    db.run("insert into setting_change values (%s, %s, %s, %s)", request, key, as_jsonb(setting(db, company, key)), as_jsonb(value))


def said(shown):
    return " ".join("".join(line["parts"]) for line in shown["pieces"][0]["changes"][0]["after"])


def state(db, draft):
    return db.one("select state from draft where id = %s", draft.id)["state"]


def article(db, id, release=None):
    return db.one("select body from source_card where release = %s and kind = 'article' and id = %s", release or drafts.active(db, BANK), id)["body"]


# ---- 1. The risk, a row at a time

@pytest.fixture(scope="module")
def bank(db):
    return loading.from_files(BANK)


VOCABULARY = ({"receive": 9, "account": 9, "charged": 4, "changed": 4, "the": 9, "vela": 9, "include": 3, "statement": 5, "statements": 5}, {"vela"})


def of(bank, kind, before, body, how="same sentence", source="A document"):
    def whole(card):
        return card and {"id": "x", "_dep": "cards", **({"source": source} if source else {}), **card}
    count, names = VOCABULARY
    return risk.of_edit(kind, whole(before), whole(body), bank[0], (collections.Counter(count), names), how)


def level(*given, **named):
    return of(*given, **named)[0][0]


def test_only_the_figure_counts_not_how_it_is_written(bank):
    was = {"answer": "The most is 1,500 € a day."}
    assert of(bank, "article", was, {"answer": "The most is 1.500 € a day."}) == [("medium", "it changes the answer")]
    assert of(bank, "article", was, {"answer": "The most is €1500 a day."})[0][0] == "medium"
    assert of(bank, "article", was, {"answer": "The most is 1,200 € a day."})[0] == ("high", "it changes 1,500 € to 1,200 €")


@pytest.mark.parametrize("before, after, says", [
    ("Within 14 days.", "Within 14 months.", "it changes 14 days to 14 months"), ("Within 14 days.", "Within fourteen days.", None), ("Within 14 working days.", "Within 14 days.", "it changes 14 working days to 14 days"),
    ("It costs 2 %.", "It costs.", "it removes 2 %"), ("Soon.", "On 3 March.", "it adds 3 and March"), ("Until Friday.", "Until Monday.", "it changes Friday to Monday"),
    ("May I pay? Yes.", "Can I pay? Yes.", None), ("In May.", "In June.", "it changes May to June"), ("First 5 days, then 9.", "First 9 days, then 5.", "it"), ("Two people sign.", "Three people sign.", "it changes Two to Three"),
    ("One of them.", "Any of them.", None), ("One day.", "Two days.", "it changes One day to Two days")])
def test_a_figure_or_a_date_that_changes_is_high(bank, before, after, says):
    found = of(bank, "article", {"answer": before}, {"answer": after})
    assert found[0][0] == ("high" if says else "medium") and (not says or found[0][1].startswith(says)), found


@pytest.mark.parametrize("before, after, typo", [
    ("You recieve the money.", "You receive the money.", True), ("Your acount.", "Your account.", True), ("You are charged.", "You are changed.", False), ("They exclude it.", "They include it.", False),
    ("You can pay.", "You cannot pay.", False), ("It is with you.", "It is without you.", False), ("The Vella account.", "The Vela account.", False), ("You recieve 5 €.", "You receive 6 €.", False),
    ("You recieve it.", "You receive it now.", False), ("The statment.", "The statement.", True), ("The statment, now.", "The statement now.", False), ("Zorblex here.", "Zorblix here.", False)])
def test_code_decides_what_is_only_a_typo(bank, before, after, typo):
    found = of(bank, "article", {"answer": before}, {"answer": after})
    assert (found == [("low", "only a typo")]) == typo, found


@pytest.mark.parametrize("kind, before, after, wanted", [
    ("topic", {"name": "Fees", "covers": "What it costs"}, {"name": "Prices", "covers": "What it costs"}, "low"), ("topic", {"name": "Fees", "concepts": ["fee"]}, {"name": "Fees", "concepts": ["card"]}, "low"),
    ("article", {"questions": ["How?"]}, {"questions": ["How?", "Why?"]}, "low"), ("article", {"questions": ["How?"], "topic": "a"}, {"questions": ["How?"], "topic": "b"}, "low"),
    ("article", {"answer": "Ask."}, {"answer": "Write to us."}, "medium"), ("reason", {"say": "It was late."}, {"say": "It was early."}, "medium"), ("service", {"hours": "All day"}, {"hours": "In the morning"}, "medium"),
    ("procedure", {"steps": ["Look"]}, {"steps": ["Look", "Call"]}, "medium"), ("article", None, {"questions": ["How?"], "answer": "Ask."}, "medium"), ("article", {"questions": ["How?"], "answer": "Ask."}, None, "medium"),
    ("product", {"terms": {"fee": "free"}}, {"terms": {"fee": "not free"}}, "high"), ("article", {"answer": "Ask."}, {"answer": "Ask.", "markets": ["ES"]}, "high"), ("article", {"answer": "Ask.", "markets": ["ES"]}, {"answer": "Ask."}, "high"),
    ("policy", {"rule": "a", "if_fails": "No."}, {"rule": "a", "if_fails": "Sorry, no."}, "high"), ("action", {"level": "read"}, {"level": "sensitive"}, "high"), ("escalation", {"name": "Anger"}, {"name": "Rage"}, "high"),
    ("concept", {"data": ["owner"], "internal_data": ["owner"]}, {"data": ["owner"]}, "high"), ("concept", {"definition": "Money"}, {"definition": "Cash"}, "medium"),
    ("topic", {"covers": "Cards"}, {"covers": "Cards up to 50 €"}, "high")])
def test_each_row_of_the_table(bank, kind, before, after, wanted):
    assert level(bank, kind, before, after) == wanted


def test_a_sentence_without_a_source_goes_up_a_level(bank):
    was, now = {"answer": "You must call us. It is free."}, {"answer": "You must call us today. It is free."}
    assert level(bank, "article", was, now) == "medium" and of(bank, "article", was, now, source=None)[0] == ("high", "“You must call us today.” has no source")
    other = {"answer": "You must call us. It costs nothing."}
    assert level(bank, "article", was, other, source=None) == "medium" and level(bank, "article", was, other, "always", None) == "high" and level(bank, "article", was, now, "never", None) == "medium"
    proves = [{"where": "Doc", "proves": "It is free"}]
    assert level(bank, "article", {**was, "source": proves}, {**now, "source": proves}) == "high"      # that source is about another sentence
    theirs = {"answer": "Ask.", "by_market": {"PT": {"answer": "You must write."}}}
    assert of(bank, "article", {"answer": "Ask.", "by_market": {"PT": {"answer": "Write."}}}, theirs)[0][0] == "high"      # the common source does not prove what a country says by itself


def test_the_reasons_read_well(bank):
    assert of(bank, "reason", {"say": "It was late."}, {"say": "It was early."}) == [("medium", "it changes what the customer is told")]
    assert of(bank, "reason", {"internal": "Call."}, {"internal": "Write."}) == [("medium", "it changes the text only for the staff")]


def test_the_reason_says_the_country(bank):
    was = {"answer": "It costs 5 €.", "by_market": {"PT": {"answer": "It costs 7 €.", "source": "Doc"}}}
    assert of(bank, "article", was, {**was, "by_market": {"PT": {"answer": "It costs 8 €.", "source": "Doc"}}})[0] == ("high", "in Portugal, it changes 7 € to 8 €")


def test_only_the_countries_where_the_text_changes_are_affected(bank):
    markets, was = bank[0]["company"]["markets"], {"answer": "A", "by_market": {"PT": {"answer": "B"}}}
    assert risk.affected(was, {**was, "answer": "C"}, markets) == [m for m in markets if m != "PT"]
    assert risk.affected(was, {**was, "by_market": {"PT": {"answer": "C"}}}, markets) == ["PT"] and risk.affected(None, {"answer": "A", "markets": ["ES"]}, markets) == ["ES"]


def test_a_real_draft_gives_its_reasons(db, desk):
    draft = Draft(desk, **TOPIC)
    draft.put(TOPIC, covers="What an account costs")
    now = desk("risk", id=draft.id)
    assert now["risk"] == "low" and now["why"][0]["text"] == "it changes the description of a topic" and now["left"] == [] and now["signers"][0]["who"] == ["Luis Otero"]
    draft.put(FEE, answer="You need 700 € a month.")
    assert desk("risk", id=draft.id)["risk"] == "high"


def test_something_that_gets_worse_is_not_low(db, desk):
    draft = Draft(desk, **TOPIC)
    draft.put(TOPIC, covers="What an account costs")
    row = db.one("select * from draft where id = %s", draft.id)
    assert risk.of_draft(db, row, losses=0)["risk"] == "low" and risk.of_draft(db, row, losses=2)["risk"] == "medium"


def test_a_person_can_raise_the_risk_but_not_lower_it(db, desk):
    draft = Draft(desk, **TOPIC)
    draft.put(TOPIC, covers="What an account costs")
    desk("raise_risk", "luis", status=400, id=draft.id, risk="high", reason=" ")
    desk("raise_risk", "claire", status=403, id=draft.id, risk="high", reason="I am worried")
    now = desk("raise_risk", "luis", id=draft.id, risk="high", reason="A judge has just spoken")
    assert now["risk"] == "high" and now["why"][0]["by"] == "Luis Otero" and now["raise"] == []
    desk("raise_risk", "luis", status=400, id=draft.id, risk="medium", reason="It was nothing")
    draft.put(TOPIC, covers="What it costs")
    assert desk("risk", id=draft.id)["risk"] == "high"


def test_raising_it_while_it_waits_asks_for_the_signatures_of_that_risk(db, desk):
    choose(db, "signatures.content.high", 2)
    draft = sent(desk, TOPIC, covers="What an account costs")
    assert len(desk("risk", id=draft.id)["signers"]) == 1
    assert [s["keys"] for s in desk("raise_risk", "andres", id=draft.id, risk="high", reason="It matters")["signers"]] == [["owner"], ["market"]]
    assert decide(desk, draft, "luis")["release"] is None and decide(desk, draft, "elena")["release"]


# ---- 2, 3, 14 and 15. Who signs

def test_whoever_edited_cannot_sign_even_if_nothing_of_theirs_is_left(db, desk):
    draft = Draft(desk, **FEE)
    draft.put(FEE, who="luis", answer="Mine.")
    draft.ask("undo", "luis", **FEE)
    draft.put(FEE, answer="Ask us in the app.")
    assert "Luis" in " ".join(desk("risk", id=draft.id)["left"]) or "Nobody else can sign for Accounts" in " ".join(desk("risk", id=draft.id)["left"])
    db.run("insert into permission (company, person, key, departments, given_by) values (%s, 'alba', 'owner', '{accounts}', 'tests')", BANK)
    send(draft)
    assert decide(desk, draft, "luis", status=403)["error"] == "You have edited this draft, so somebody else signs it."
    assert decide(desk, draft, "marta", status=403) and state(db, draft) == "in_review"
    assert decide(desk, draft, "alba")["release"] == drafts.active(db, BANK)


def test_one_owner_publishes_a_high_risk_change(db, desk, published):
    draft = sent(desk, FEE, answer="You need 900 € a month.")
    assert desk("review_get", "luis", draft=draft.id)["risk"] == "high"
    for who in ("nuria", "elena", "andres", "lena"):      # another department, a country, Risk and Quality
        decide(desk, draft, who, status=403)
    assert drafts.active(db, BANK) == published[BANK]
    done = decide(desk, draft, "luis")
    assert done["release"] == drafts.active(db, BANK) != published[BANK] and done["draft"]["state"] == "published" and article(db, "avoid-vela-fee")["answer"] == "You need 900 € a month."
    assert db.one("select origin, parent, note, draft, active from release where id = %s", done["release"]) == {"origin": "draft", "parent": published[BANK], "note": done["draft"]["title"], "draft": draft.id, "active": True}
    said = [r["what"] for r in db.all("select what from record where about_kind = 'draft' and about_id = %s order by id", str(draft.id))]
    assert said[-3:] == ["asked for a signature", "signed a change", "published a change"]


def test_three_signatures_are_three_people(db, desk, published):
    choose(db, "signatures.content.high", 3)
    db.run("insert into permission (company, person, key, given_by) values (%s, 'luis', 'market', 'tests'), (%s, 'luis', 'risk', 'tests')", BANK, BANK)
    draft = sent(desk, FEE, answer="You need 900 € a month.")
    assert decide(desk, draft, "luis")["release"] is None      # he could sign in the three places, and takes one
    decide(desk, draft, "luis", status=409)
    seen = desk("review_get", "elena", draft=draft.id)
    assert seen["can"] and seen["decided"] == [] and all("signed" not in s for s in seen["signers"])      # she does not see what the others have decided
    assert decide(desk, draft, "elena")["release"] is None and drafts.active(db, BANK) == published[BANK]
    assert decide(desk, draft, "andres")["release"] == drafts.active(db, BANK)
    assert [r["as_key"] for r in db.all("select as_key from signature s join signature_request q on q.id = s.request where q.draft = %s order by position", draft.id)] == ["owner", "market", "risk"]


def test_somebody_with_two_keys_leaves_the_place_that_only_they_do_not_need(db, desk):
    choose(db, "signatures.content.high", 2)
    db.run("insert into permission (company, person, key, given_by) values (%s, 'luis', 'market', 'tests')", BANK)
    db.run("update permission set until_date = current_date - 1, from_date = current_date - 9 where key = 'market' and person <> 'luis' and company = %s", BANK)
    db.run("insert into permission (company, person, key, departments, given_by) values (%s, 'alba', 'owner', '{accounts}', 'tests')", BANK)
    draft = sent(desk)
    assert decide(desk, draft, "luis")["release"] is None
    assert db.one("select as_key from signature s join signature_request q on q.id = s.request where q.draft = %s", draft.id)["as_key"] == "market"      # nobody else could
    assert decide(desk, draft, "alba")["release"]


def test_what_was_sent_keeps_the_number_of_signatures_that_it_began_with(db, desk):
    first = sent(desk, FEE, answer="You need 900 € a month.")
    choose(db, "signatures.content.high", 2)
    second = sent(desk, PRICE, answer="Six euros.")
    assert len(desk("risk", id=second.id)["signers"]) == 2 and decide(desk, first, "luis")["release"]
    assert decide(desk, second, "luis")["release"] is None and state(db, second) == "in_review"


def test_a_country_signs_its_own_text(db, desk):
    was = Draft(desk, "paula", **PRICE)
    was.put(PRICE, by_market=own(was.body(**PRICE), PT={"answer": "Nine euros."}))
    send(was)
    assert desk("risk", id=was.id)["signers"][0]["who"] == ["Joana Pires"]
    decide(desk, was, "luis", status=403)
    decide(desk, was, "elena", status=403)
    assert decide(desk, was, "joana")["release"]


def policy(db, desk, change, who="birgit", id="product-maximum"):
    """Policies are not written in the console yet: this is as if they were."""
    draft = db.one("insert into draft (company, title, kind, card, author, revision) values (%s, 'A rule', 'policy', %s, %s, 1) returning id", BANK, id, who)["id"]
    before = drafts.plain(loading.cards_of(db, drafts.active(db, BANK))[1]["policy"][id])
    db.run("insert into draft_edit (draft, kind, card, op, body, before, by) values (%s, 'policy', %s, 'put', %s, %s, %s)", draft, id, as_jsonb({**before, **change}), as_jsonb(before), who)
    db.run("insert into draft_author values (%s, %s)", draft, who)

    class One:
        company, now = BANK, {"draft": {"revision": 1}}
    One.id = draft
    return One


def test_risk_signs_a_policy_and_an_owner_cannot(db, desk):
    wider = policy(db, desk, {"checks": []})
    assert desk("ask", "birgit", id=wider.id, revision=1, reason="More freedom")["signers"][0]["who"] == ["Andrés Vidal"]
    decide(desk, wider, "teresa", status=403)      # the owner of Cards
    decide(desk, wider, "paula", status=403)       # Risk only in Portugal
    assert decide(desk, wider, "andres")["release"] == drafts.active(db, BANK)
    assert loading.cards_of(db, drafts.active(db, BANK))[1]["policy"]["product-maximum"]["checks"] == []


def test_a_policy_made_stricter_in_one_country_is_signed_there(db, desk):
    rule = ["parameter.new_limit", "<=", "card.maximum_limit"]
    stricter = policy(db, desk, {"by_market": {"PT": {"checks": [rule, ["card.state", "=", "active"]]}}})
    assert desk("ask", "birgit", id=stricter.id, revision=1, reason="A local law")["signers"][0]["keys"] == ["market"]
    looser = policy(db, desk, {"by_market": {"PT": {"checks": [["card.state", "=", "active"]]}}})
    assert desk("risk", "birgit", id=looser.id)["signers"][0]["keys"] == ["risk"]
    choose(db, "policies.country_may_tighten", False)
    assert desk("risk", "birgit", id=policy(db, desk, {"by_market": {"PT": {"checks": [rule, ["card.state", "=", "active"]]}}}).id)["signers"][0]["keys"] == ["risk"]


def test_a_policy_sets_who_signs_all_the_draft(db, desk):
    mixed = policy(db, desk, {"checks": []})
    card = drafts.plain(loading.cards_of(db, drafts.active(db, BANK))[1]["article"]["avoid-vela-fee"])
    db.run("insert into draft_edit (draft, kind, card, op, body, before, by) values (%s, 'article', 'avoid-vela-fee', 'put', %s, %s, 'birgit')", mixed.id, as_jsonb({**card, "answer": "Ask."}), as_jsonb(card))
    assert [s["keys"] for s in desk("risk", "birgit", id=mixed.id)["signers"]] == [["risk"]]


def test_with_two_departments_an_owner_of_either_signs_and_the_other_is_told(db, desk):
    draft = Draft(desk, "lena", **FEE)
    draft.put(FEE, answer="Ask us in the app.")
    saving = next(a for a in loading.cards_of(db, drafts.active(db, BANK))[1]["article"].values() if a["_dep"] == "savings")
    draft.put({"kind": "article", "card": saving["id"]}, answer="Ask us too.")
    assert {"Marta Ríos", "Nuria Vega", "Luis Otero"} == set(send(draft)["signers"][0]["who"])
    decide(desk, draft, "nuria")
    assert "marta" in {r["person"] for r in db.all("select person from change_told where draft = %s", draft.id)}


# ---- 13. Nobody left

def test_it_is_not_sent_if_only_the_author_could_sign(db, desk):
    db.run("update person set active = false where company = %s and id = 'luis'", BANK)
    draft = Draft(desk, **FEE)
    draft.put(FEE, answer="Ask us in the app.")
    says = "Nobody else can sign for Accounts. Ask the access administrator for another person."
    assert desk("risk", id=draft.id)["left"] == [says] and says in send(draft, status=400)["error"] and state(db, draft) == "open"


def test_two_signatures_need_two_people(db, desk):
    choose(db, "signatures.content.high", 2)
    db.run("update permission set until_date = current_date - 1, from_date = current_date - 9 where key = 'market' and company = %s", BANK)
    draft = Draft(desk, **FEE)
    draft.put(FEE, answer="Ask us in the app.")
    now = desk("risk", id=draft.id)      # nobody reviews the countries: the owner covers them, and there is only one more
    assert now["covers"] and [s["keys"] for s in now["signers"]] == [["owner"], ["owner"]] and now["left"][0].startswith("Nobody else can sign for Accounts")
    db.run("insert into permission (company, person, key, departments, given_by) values (%s, 'alba', 'owner', '{accounts}', 'tests')", BANK)
    send(draft)
    assert decide(desk, draft, "luis")["release"] is None and decide(desk, draft, "alba")["release"]


# ---- What stops it from being sent

def test_it_says_what_is_left(db, desk, monkeypatch):
    draft = Draft(desk, **FEE)
    assert "Nothing has been changed yet." in send(draft, status=400)["error"]
    draft.put(FEE, answer="It costs [Missing: the price].")
    assert "A fact is missing" in send(draft, status=400)["error"]
    draft.put(FEE, answer="Ask us.")
    assert send(draft, status=400, reason="  ")["field"] == "reason"
    monkeypatch.setattr(testing, "ready", lambda db, draft: {"ok": False, "state": "untested", "reasons": ["The draft has not been tested."]})
    assert "has not been tested" in send(draft, status=400)["error"]
    monkeypatch.undo()
    assert "has not been tested" in send(draft, status=400)["error"]      # the real one says it too
    send(draft, "luis", status=403)      # he has not written it


# ---- 4 and 12. While it waits

def test_an_edit_withdraws_the_request(db, desk):
    draft = sent(desk, FEE, answer="Ask us. It is free.")
    before = draft.now["draft"]["revision"]
    assert desk("get", id=draft.id)["piece"]["can"]["common"] is False and desk("get", id=draft.id, edit=True)["piece"]["can"]["common"] is True
    draft.put(FEE, who="luis", answer="Ask us. It costs nothing.")
    assert state(db, draft) == "open" and db.one("select ended, ended_by from signature_request where draft = %s", draft.id) == {"ended": "withdrawn", "ended_by": "luis"}
    late = decide(desk, draft, "diego", status=409, revision=before)
    assert late["error"] == "Your decision was not saved. Revision 2 changed sentence 2 while you were deciding. Your notes are still here."
    decide(desk, draft, "luis", status=409)
    assert drafts.active(db, BANK) == db.one("select id from release where company = %s and active", BANK)["id"]


def test_the_author_can_withdraw_it(db, desk):
    draft = sent(desk)
    desk("withdraw", "luis", status=403, id=draft.id)
    assert desk("withdraw", id=draft.id)["state"] == "open"
    assert "has withdrawn the request" in decide(desk, draft, "luis", status=409)["error"]
    send(draft)
    assert decide(desk, draft, "luis")["release"]


@pytest.mark.parametrize("decision, ends", [("send_back", "returned"), ("reject", "rejected")])
def test_sending_back_and_rejecting_need_a_reason(db, desk, published, decision, ends):
    draft = sent(desk)
    assert decide(desk, draft, "luis", decision, status=400)["field"] == "reason" and decide(desk, draft, "luis", decision, status=400, reason=" \n ")
    assert state(db, draft) == "in_review"
    decide(desk, draft, "luis", decision, reason="The source is missing")
    assert state(db, draft) == ends and drafts.active(db, BANK) == published[BANK] and desk("risk", id=draft.id)["last"]["why"] == "The source is missing"
    if ends == "returned":
        send(draft)
        assert decide(desk, draft, "luis")["release"]
    else:
        send(draft, status=400)


def test_an_earlier_approval_does_not_count_for_a_new_request(db, desk):
    choose(db, "signatures.content.high", 2)
    draft = sent(desk)
    decide(desk, draft, "luis")
    desk("withdraw", id=draft.id)
    send(draft)
    assert decide(desk, draft, "elena")["release"] is None


# ---- 5, 6, 7, 8 and 9. Publishing

def test_two_people_at_once_publish_once(db, desk):
    db.run("insert into permission (company, person, key, departments, given_by) values (%s, 'alba', 'owner', '{accounts}', 'tests')", BANK)
    draft, before = sent(desk), db.one("select count(*) as n from release")["n"]
    given = json.dumps({"company": BANK, "draft": draft.id, "revision": 1, "decision": "approve", "review_by": dates(db, draft.id)})
    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        replies = list(pool.map(lambda who: api.answer(db, "review_decide", who, given), ["luis", "alba"]))
    assert sorted(r[0] for r in replies) == [200, 409] and db.one("select count(*) as n from release")["n"] == before + 1
    assert next(r[1]["error"] for r in replies if r[0] == 409) in ("Luis Otero has already decided: it is published.", "Alba Rey has already decided: it is published.")


def test_two_drafts_from_the_same_release_are_both_published(db, desk):
    first, second = sent(desk), sent(desk, PRICE, "lena", questions=["What does Vela cost?"])
    decide(desk, first, "luis")
    decide(desk, second, "luis")
    assert article(db, "avoid-vela-fee")["answer"] == "Ask us in the app." and article(db, "vela-price")["questions"] == ["What does Vela cost?"]


def test_two_drafts_on_the_same_piece_have_to_be_settled(db, desk):
    first, second = sent(desk), sent(desk, FEE, "lena", questions=["How do I pay nothing for Vela?"])
    decide(desk, first, "luis")
    active = drafts.active(db, BANK)
    assert "the published version has changed since you began" in decide(desk, second, "luis", status=400)["error"]
    assert state(db, second) == "in_review" and drafts.active(db, BANK) == active and "has changed" in desk("review_get", "luis", draft=second.id)["request"]["stuck"]
    assert not db.all("select 1 from signature s join signature_request q on q.id = s.request where q.draft = %s", second.id)      # it was not saved either
    second.ask("settle", "lena", **FEE, keep="mine")
    send(second, "lena")
    decide(desk, second, "luis")
    assert article(db, "avoid-vela-fee")["answer"] == "Ask us in the app." and article(db, "avoid-vela-fee")["questions"] == ["How do I pay nothing for Vela?"]


def test_a_signature_does_not_count_if_the_permission_ends_before(db, desk, published):
    choose(db, "signatures.content.high", 2)
    db.run("insert into permission (company, person, key, departments, given_by) values (%s, 'alba', 'owner', '{accounts}', 'tests')", BANK)
    draft = sent(desk)
    decide(desk, draft, "luis")
    db.run("update permission set until_date = current_date - 1, from_date = current_date - 9 where person = 'luis' and company = %s", BANK)
    assert decide(desk, draft, "elena")["release"] is None and drafts.active(db, BANK) == published[BANK]
    assert decide(desk, draft, "alba")["release"] == drafts.active(db, BANK)


def test_nothing_is_left_of_a_publication_that_fails(db, desk, published, monkeypatch):
    draft, before = sent(desk), db.all("select id, active from release order by id")

    def fails(c, company, release):
        raise RuntimeError("the disk is full")
    monkeypatch.setattr(loading, "activate", fails)
    decide(desk, draft, "luis", status=500)
    monkeypatch.undo()
    assert db.all("select id, active from release order by id") == before and state(db, draft) == "in_review"
    assert "something failed" in desk("review_get", "luis", draft=draft.id)["request"]["stuck"]


# ---- 10. Open conversations

def test_an_open_chat_ends_with_the_content_it_began_with(db, desk, published):
    was = start(Systems(db, Company(db, BANK)), "lucia")
    draft = sent(desk)
    release = decide(desk, draft, "luis")["release"]
    now = start(Systems(db, Company(db, BANK)), "lucia")
    try:
        with Conversation(db, was, Scripted("ok")) as old, Conversation(db, now, Scripted("ok")) as new:
            assert (old.systems.company.release, new.systems.company.release) == (published[BANK], release)
    finally:
        db.run("delete from conversation where id = any(%s)", [was, now])


def test_only_what_was_signed_changes_and_it_is_reviewed_today(db, desk, published):
    was = everything(db, published[BANK])
    now = everything(db, decide(desk, sent(desk), "luis")["release"])
    assert now[0] == was[0] and {k for k in was[1].keys() | now[1].keys() if was[1].get(k) != now[1].get(k)} == {("article", "avoid-vela-fee")}
    a, b = was[1]["article", "avoid-vela-fee"], now[1]["article", "avoid-vela-fee"]
    assert without(a, "answer", "reviewed", "markets") == without(b, "answer", "reviewed", "markets") and sorted(a["markets"]) == sorted(b["markets"]) and b["reviewed"] == str(db.one("select current_date as d")["d"])


# ---- 11. The files and the database

def test_what_is_exported_is_what_is_published(db, desk, tmp_path):
    decide(desk, sent(desk), "luis")
    for company in (BANK, SHOP):
        folder = tmp_path / company
        loading.export(db, company, folder)
        cards, errors = check.load(folder)
        assert not errors and cards == loading.cards_of(db, drafts.active(db, company))[1]
        with pytest.raises(ValueError, match="not an empty folder"):
            loading.export(db, company, folder)


def test_the_files_do_not_undo_what_was_published(db, desk, tmp_path, monkeypatch):
    release = decide(desk, sent(desk), "luis")["release"]
    with pytest.raises(loading.Edited, match=rf"\(release {release}\)\. Loading the files would undo 1 change:\n  article avoid-vela-fee"):
        loading.load(db, BANK)
    assert drafts.active(db, BANK) == release
    documents, _ = loading.from_files(BANK)
    cards = loading.cards_of(db, release)[1]
    with monkeypatch.context() as m:      # with the files that came out of --export, there is nothing to undo
        m.setattr(loading, "from_files", lambda company: (documents, cards))
        assert loading.load(db, BANK, "tests") == drafts.active(db, BANK) != release
        assert loading.undone(db, BANK, cards)[1] == []
    with db.tx() as c:
        loading.activate(c, BANK, release)
    assert loading.load(db, BANK, "tests", replace=True) == drafts.active(db, BANK) and article(db, "avoid-vela-fee")["answer"] != "Ask us in the app."


def test_the_command_says_it_and_goes_on_with_the_others(db, desk):
    decide(desk, sent(desk), "luis")
    before = db.all("select id from release")

    def run(*given):
        return subprocess.run([sys.executable, "load.py", *given], cwd=pathlib.Path(__file__).parent.parent, capture_output=True, text=True, timeout=60, env={**os.environ, "DATABASE_URL": db.url})
    all_ = run()
    assert all_.returncode == 1 and "would undo 1 change" in all_.stderr and "--replace" in all_.stderr
    assert {r["company"] for r in db.all("select company from release where not id = any(%s)", [r["id"] for r in before])} == {"banco-alisio", SHOP}
    assert run("--replace").returncode == 1 and run(BANK, "--replace").returncode == 0


# ---- 16. Those who are told, and what each one sees

def test_the_others_are_told(db, desk):
    draft = sent(desk, FEE, answer="You need 900 € a month.")
    decide(desk, draft, "luis")
    told = {r["person"] for r in db.all("select person from change_told where draft = %s", draft.id)}
    assert told == {"elena", "julien", "andres", "birgit"}      # neither who wrote it, nor who signed it, nor Portugal and Germany, that have their own answer
    look = desk("inbox_list", "elena")["look"]
    assert [x for x in look if x.get("draft") == draft.id] and desk("review_history", "elena", kind="article", card="avoid-vela-fee")["changes"][0]["look"]
    shown = desk("review_get", "elena", draft=draft.id)
    assert shown["look"] and "900" in said(shown) and [d["by"] for d in shown["decided"]] == ["Luis Otero"]
    desk("review_seen", "elena", draft=draft.id)
    assert draft.id not in [x.get("draft") for x in desk("inbox_list", "elena")["look"]]
    desk("review_seen", "elena", status=400, draft=draft.id)
    desk("review_seen", "joana", status=400, draft=draft.id)


def test_each_one_finds_what_waits_for_them(db, desk):
    draft = sent(desk)

    def waits(who):
        return draft.id in [x["id"] for x in desk("inbox_list", who)["sign"]]
    assert waits("luis") and not any(map(waits, ("marta", "nuria", "elena", "andres", "claire")))
    decide(desk, draft, "luis")
    assert not waits("luis")


def test_what_whoever_signs_sees(db, desk):
    draft = sent(desk, PRICE, answer="Six euros.")
    shown, piece = desk("review_get", "luis", draft=draft.id), None
    piece = shown["pieces"][0]
    assert shown["can"] and shown["request"]["reason"] == "It was wrong" and piece["name"] and piece["department"] == "Accounts"
    assert said(shown) == "Six euros." and {c["id"]: c["state"] for c in piece["countries"]}["PT"] == ("same" if "PT" in article(db, "vela-price").get("by_market", {}) else "changes")
    assert desk("review_get", "marta", draft=draft.id)["can"] is False and desk("review_get", "marta", draft=draft.id)["author"]
    desk("review_get", "luis", status=400, draft=10**8)


def test_a_draft_of_another_company_does_not_exist(db, desk):
    draft = sent(desk)
    for name, given in (("risk", {"id": draft.id}), ("ask", {"id": draft.id, "revision": 1, "reason": "x"}), ("withdraw", {"id": draft.id}), ("raise_risk", {"id": draft.id, "risk": "high", "reason": "x"}),
                        ("review_get", {"draft": draft.id}), ("review_decide", {"draft": draft.id, "revision": 1, "decision": "approve"}), ("review_seen", {"draft": draft.id})):
        desk(name, "olga", SHOP, 400, **given)
    for odd in ("7", None, True, [draft.id]):
        desk("review_get", "luis", status=400, draft=odd)
        desk("review_decide", "luis", status=400, draft=odd, decision="approve", revision=1)
    desk("review_decide", "luis", status=400, draft=draft.id, decision="sign", revision=1)


def test_the_shop_works_the_same(db, desk):
    a = next(iter(loading.cards_of(db, drafts.active(db, SHOP))[1]["article"]))
    piece = {"kind": "article", "card": a}
    draft = Draft(desk, "olga", SHOP, **piece)
    draft.put(piece, answer="Ask us.")
    send(draft)
    assert decide(desk, draft, "tomas")["release"] == drafts.active(db, SHOP)


def test_positions_are_filled_by_different_people():
    assert signing._fits([["a"], ["a", "b"]]) and not signing._fits([["a"], ["a"]]) and not signing._fits([["a", "b"]] * 3) and signing._fits([])


def test_the_staff_is_read_as_each_person(db, published):
    assert {p.id: p for p in people.staff(db, BANK)} == {p.id: people.person(db, BANK, p.id) for p in people.staff(db, BANK)}
