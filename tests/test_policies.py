"""The editor of policies: whether a change widens or restricts, what would have happened with it, and who says that it is what was wanted. No key."""
import copy
import json
import re

import pytest
from test_signing import dated

from assistant import guard, loading, tracing
from assistant.chat import start
from assistant.knowledge import Company
from assistant.loading import check
from assistant.systems import Systems
from desk import api, drafts, evidence, full_check, policies, replaying, risk, rules, testing

BANK, SHOP = "banco-de-pruebas", "tienda-marejada"
RULE = {"kind": "policy", "card": "one-deferral-a-year"}
LOAN = {"owner": "x", "state": "up to date", "missed_instalments": 0, "deferrals_this_year": 0}
TODAY, TWO = [["loan.deferrals_this_year", "=", 0], ["loan.missed_instalments", "=", 0]], [["loan.deferrals_this_year", "<=", 1], ["loan.missed_instalments", "=", 0]]
SAYS = "At most two instalments per calendar year are deferred, and only with none missed"


@pytest.fixture
def ask(db, published, monkeypatch):
    """The API as anybody of the staff, with drafts that need no test of their texts. At the end everything is as it was."""
    monkeypatch.setattr(testing, "ready", lambda db, draft: {"ok": True, "state": "tested", "reasons": []})
    monkeypatch.setattr(full_check, "ready", lambda *_: {"ok": True, "state": "ok", "reasons": []})
    monkeypatch.setattr(evidence, "question", lambda *_: None)
    last = {t: db.one(f"select coalesce(max(id), 0) as n from {t}")["n"] for t in ("draft", "rule_sound")}

    def call(name, who="birgit", status=200, company=BANK, **given):
        got, reply = api.answer(db, name, who, json.dumps({"company": company, **dated(db, name, given)}))
        assert got == status, reply
        return reply
    yield call
    db.run("delete from rule_sound where id > %s", last["rule_sound"])
    db.run("update release set active = false where draft > %s", last["draft"])
    db.run("delete from release where draft > %s", last["draft"])
    db.run("delete from draft where id > %s", last["draft"])


@pytest.fixture
def past(db, published):
    """Decisions of the last days, taken by the real gate with the data that each test gives."""
    company, keys, before = Company(db, BANK), [], db.all("select id, test from conversation where space = %s", BANK)
    db.run("update conversation set test = true where space = %s", BANK)      # so that only those of the test count
    systems = Systems(db, company)
    if not db.one("select 1 from thing where space = %s", BANK):
        loading.seed(db, BANK)

    def decide(action="defer-instalment", customer=None, confirmed=True, verification="strong", market="PT", parameters=None, days=1, agent=None, test=False, **thing):
        keys.append(start(systems, customer="ines", test=test))
        card = company.cards["action"][action]
        about = {"owner": "x", "name": "Somebody Invented", "market": market, "state": "active", "fraud_alert": False, **(customer or {})}
        state = {"customer": {"x": about}, card["target"]: {"t": {**LOAN, **thing}}, "agent": {"a": {"department": card["_dep"], "market": market, "goodwill_limit": 50}}}
        session = guard.Session(id=keys[-1], customer="x", market=market, language="pt", verification=verification, agent="a" if agent else None)
        d = guard.decide(company, state, session, card, "t", parameters or {}, confirmed)
        id = tracing.save(db, BANK, BANK, keys[-1], {"kind": "decision", "action": action, "target": "t", "parameters": parameters or {}, "result": d["result"], "rule": d["rule"], "to": d["department"], "steps": d["steps"]})
        db.run("update event set at = now() - %s * interval '1 day' where id = %s", days, id)
        db.run("update gate_value set expires = expires - %s * interval '1 day' where event = %s", days, id)
        return id
    decide.db = db
    yield decide
    db.run("delete from conversation where space = %s and not id = any(%s)", BANK, [r["id"] for r in before])
    db.run("update conversation set test = false where id = any(%s)", [r["id"] for r in before if not r["test"]])


def write(ask, who="birgit", status=200, given=RULE, draft=None, **fields):
    now = ask("policy_get", who, **given, **({"draft": draft} if draft else {}))
    return ask("policy_save", who, status, **given, version=now["version"], revision=now["draft"]["revision"] if now["draft"] else 0, fields=fields, **({"draft": now["draft"]["id"]} if now["draft"] else {}))


def replay(ask, view, who="birgit", **more):
    return ask("policy_replay", who, **{**RULE, **more}, draft=view["draft"]["id"])


def classify(ask, view, wanted=True, who="birgit"):
    return ask("policy_wanted", who, **RULE, draft=view["draft"]["id"], answers={str(c["n"]): wanted if isinstance(wanted, bool) else wanted(c) for c in view["replay"]["cases"]})


def request(ask, view, who="birgit", status=200):
    now = ask("draft_risk", who, id=view["draft"]["id"])
    return ask("draft_ask", who, status, id=now["id"], revision=now["revision"], reason="Lending asked for it")


# ---- 1: whether it widens or restricts

@pytest.mark.parametrize("was, now, way", [
    (TODAY, TWO, "widens"), (TWO, TODAY, "restricts"), (TODAY, TODAY, "same"), (TODAY, TODAY[:1], "widens"), (TODAY[:1], TODAY, "restricts"),
    ([["a.days", "<=", 56]], [["a.days", "<=", 30]], "restricts"), ([["a.sum", ">=", 5]], [["a.sum", ">=", 1]], "widens"), ([["a.state", "in", ["x", "y"]]], [["a.state", "=", "x"]], "restricts"),
    ([["a.days", "<=", 56], ["a.sum", "<=", 1]], [["a.days", "<=", 30], ["a.sum", "<=", 2]], "mixed"), ([["a.sum", "<=", "a.most"]], [["a.sum", "<=", 5]], "mixed")])
def test_code_says_whether_the_conditions_widen_or_restrict(was, now, way):
    assert rules.compared(was, now) == way


def test_an_action_widens_with_its_level_its_policies_and_its_countries():
    documents, cards = loading.from_files(BANK)
    action = cards["action"]["defer-instalment"]

    def way(market="PT", **change):
        new = {**cards, "action": {**cards["action"], "defer-instalment": {**action, **change}}}
        return rules.way_in(documents, cards, new, "action", "defer-instalment", market)
    assert way() == "same" and way(level="reserved") == "restricts" and way(level="reversible") == "widens" and way(policies=["no-fraud-alert"]) == "widens" and way(policies=[*action["policies"], "active-customer"]) == "restricts"
    assert way(conditions=[], level="reserved") == "mixed" and way(markets=["ES"]) == "restricts" and way("FR", markets=["ES", "FR"]) == "widens" and way(markets=["ES", "PT"]) == "same"


def test_the_page_says_it_in_words_and_whoever_signs_too(ask, past):
    past(deferrals_this_year=1)
    view = write(ask, rule=SAYS, checks=TWO)
    assert view["way"] == "widens" and view["heading"] == "Defer an instalment: deferrals this year, from 0 to at most 1" and view["words"]["now"].startswith("The deferrals this year of the loan are at most 1") and "Autonomy" in view["phases"]
    assert view["fields"]["checks"] == {"now": TWO, "before": TODAY} and not view["reasons"][1:] and "tried first" in view["reasons"][0]
    request(ask, classify(ask, replay(ask, view)))
    shown = ask("review_get", "andres", draft=view["draft"]["id"])["rules"]
    assert shown["way"] == "widens" and "Autonomy" in shown["phases"] and "at most 1" in shown["rules"][0]["after"] and len(shown["rules"][0]["countries"]) == 5 + 1


# ---- 2 and 3: what would have happened

def everybody(past):
    past(), past(deferrals_this_year=1), past(deferrals_this_year=1, missed_instalments=1), past(deferrals_this_year=2), past(customer={"fraud_alert": True}, deferrals_this_year=1), past(state="late"), past(verification="basic"), past(confirmed=False), past(market="FR")
    past("change-limit", parameters={"new_limit": 900}, state="active", maximum_limit=1500, spent_today=0), past("change-limit", parameters={"new_limit": 2000}, state="active", maximum_limit=1500), past("change-limit", state="blocked", maximum_limit=1500)
    past("goodwill-credit", agent=True, parameters={"amount": 20, "why": "x"}, state="open"), past("goodwill-credit", agent=True, parameters={"amount": 80, "why": "x"}, state="open"), past("goodwill-credit", parameters={"amount": 20, "why": "x"}, state="open")


def test_with_the_rules_as_they_are_nothing_changes(db, past):
    everybody(past)
    documents, cards = drafts._cards(db, drafts.active(db, BANK))
    every = {("action", id): {"before": a, "body": a, "op": "put"} for id, a in cards["action"].items()} | {("policy", id): {"before": p, "body": p, "op": "put"} for id, p in cards["policy"].items()}
    found = replaying.replayed(db, BANK, documents, cards, copy.deepcopy(cards), every)
    assert found["figures"] == {"total": 15, "same": 15, "allowed": 0, "refused": 0, "other": 0, "unknown": 0} and not found["cases"]


def test_a_wider_rule_says_which_decisions_change_one_by_one(ask, past):
    everybody(past)
    view = replay(ask, write(ask, rule=SAYS, checks=TWO))
    r = view["replay"]
    assert {k: r[k] for k in ("total", "same", "allowed", "refused", "other", "unknown")} == {"total": 9, "same": 8, "allowed": 1, "refused": 0, "other": 0, "unknown": 0} and r["few"]
    real, invented = [c for c in r["cases"] if c["real"]], [c for c in r["cases"] if not c["real"]]
    assert len(real) == 1 and real[0]["situation"].startswith("Defer an instalment, in Portugal: deferrals this year 1") and "missed instalments 0" in real[0]["situation"] and real[0]["before"]["result"] == "denied" and "cannot defer another" in real[0]["before"]["text"]
    assert len(invented) == 1 and invented[0]["situation"].startswith("Defer an instalment, in Germany: deferrals this year 1,") and "Invented" not in json.dumps(real) and "Somebody" not in json.dumps(view, ensure_ascii=False)
    assert real[0]["reference"] and not next(c for c in ask("policy_get", "luis", **RULE, draft=view["draft"]["id"])["replay"]["cases"] if c["real"])["reference"], "only whoever reads conversations gets the number of one"
    back = replay(ask, write(ask, draft=view["draft"]["id"], rule="Instalments are never deferred twice in a calendar year, and only with none missed", checks=[*TODAY, ["customer.state", "=", "active"]]))
    assert back["way"] == "restricts" and back["replay"]["allowed"] == 0 and back["ready"]


def test_what_is_not_kept_cannot_be_checked_and_is_not_supposed(ask, db, past):
    gone, reached = past(deferrals_this_year=1), past(deferrals_this_year=1)
    past(deferrals_this_year=1, test=True), past(deferrals_this_year=1, days=95)
    view = replay(ask, write(ask, rule=SAYS, checks=TWO))
    assert (view["replay"]["total"], view["replay"]["allowed"], view["replay"]["unknown"]) == (2, 2, 0)
    db.run("delete from gate_value where event = %s", gone)
    db.run("delete from gate_value where event = %s and name = 'loan.missed_instalments'", reached)      # as before those that were not reached were kept
    view = replay(ask, view)
    assert (view["replay"]["total"], view["replay"]["allowed"], view["replay"]["unknown"]) == (2, 0, 2)
    db.run("update gate_value set expires = now() where event = %s", past(deferrals_this_year=1))
    assert replay(ask, view)["replay"]["unknown"] == 3
    never = write(ask, draft=view["draft"]["id"], checks=[*TWO, ["customer.state", "=", "active"]])      # nobody looked at it in those decisions
    past(deferrals_this_year=0)
    r = replay(ask, never)["replay"]
    assert r["unknown"] == 4 and r["same"] == r["allowed"] == 0


def test_each_thing_that_somebody_tries_counts_once(ask, db, past):
    first = past(confirmed=False, deferrals_this_year=0)
    second = past(deferrals_this_year=0)
    db.run("update event set conversation = (select conversation from event where id = %s) where id = %s", first, second)
    assert replay(ask, write(ask, rule=SAYS, checks=TWO))["replay"]["total"] == 1


def test_with_many_changes_the_sample_has_all_the_situations(ask, past):
    for _ in range(25):
        past(deferrals_this_year=1)
    past(deferrals_this_year=1, market="IT")
    r = replay(ask, write(ask, rule=SAYS, checks=TWO))["replay"]
    assert r["allowed"] == 26 and len(r["cases"]) == 20 and not r["few"] and sum("Italy" in c["situation"] for c in r["cases"]) == 1 and all(c["real"] for c in r["cases"])


# ---- 4: whether the three forms say the same

def test_a_figure_that_is_only_in_the_text_is_pointed_out(ask):
    view = write(ask, rule="At most three instalments per calendar year are deferred, and only with none missed", checks=TWO)
    assert any("three" in n["text"] and not n["ok"] for n in view["notes"])
    assert all(n["ok"] for n in write(ask, draft=view["draft"]["id"], rule=SAYS)["notes"])
    assert not [n for n in ask("policy_get", **RULE, draft=0)["notes"] if not n["ok"]]


@pytest.mark.parametrize("text, terms", [("At most two a year are deferred", ["a year"]), ("At most two in a calendar year", []), ("Two in the last 12 months, each year counted apart", []), ("With an income above 1,000 €", ["income"]), ("With a net income above 1,000 € recently paid", ["recently"])])
def test_a_term_that_two_people_understand_in_two_ways_asks_for_its_definition(text, terms):
    assert [x["term"] for x in rules.undefined({"rule": text})] == terms


def test_it_cannot_be_sent_with_a_term_without_a_definition(ask):
    view = write(ask, rule="At most one instalment a year, and only with none missed", checks=[*TODAY, ["customer.state", "=", "active"]])
    assert view["way"] == "restricts" and not view["ready"] and "calendar year or the last twelve months" in view["reasons"][0]
    assert "calendar year" in request(ask, view, status=400)["error"]


# ---- 5: a widening with something that was not wanted

def test_a_wider_rule_is_only_sent_when_every_case_is_what_was_wanted(ask, past):
    past(deferrals_this_year=1), past(deferrals_this_year=1, market="IT")
    view = write(ask, rule=SAYS, checks=TWO)
    assert "tried first" in request(ask, view, status=400)["error"]
    view = replay(ask, view)
    assert view["reasons"] == ["3 are still to be classified."] and request(ask, view, status=400)
    view = classify(ask, view, lambda c: "Italy" not in c["situation"])
    assert view["reasons"] == ["1 case should not change."] and "should not change" in request(ask, view, status=400)["error"]
    assert ask("policy_get", "andres", **RULE, draft=view["draft"]["id"])["reasons"] == ["Whoever writes it has not finished with the cases that change."]
    left = ask("draft_risk", "andres", id=view["draft"]["id"])["left"]
    assert not any("should not change" in x for x in left) and any("has not finished" in x for x in left)
    assert classify(ask, view)["ready"]
    request(ask, view)


def test_an_edit_keeps_the_answers_of_what_changes_in_the_same_way(ask, past):
    past(deferrals_this_year=1), past(deferrals_this_year=2)
    view = classify(ask, replay(ask, write(ask, rule=SAYS, checks=TWO)))
    assert view["ready"]
    view = write(ask, draft=view["draft"]["id"], rule=SAYS.replace("two", "three"), checks=[["loan.deferrals_this_year", "<=", 2], TODAY[1]])
    assert view["replay"]["old"] and not view["ready"]
    view = replay(ask, view)
    said = {re.search(r"deferrals this year (\d)", c["situation"])[1]: c["wanted"] for c in view["replay"]["cases"] if c["real"]}
    assert said == {"1": True, "2": None}
    view = write(ask, draft=view["draft"]["id"], if_fails="This loan has no more deferrals this year. A loan manager can look at options with you.")
    assert view["replay"]["old"]


# ---- 6: whoever signs does not see the answers before giving theirs

def test_whoever_signs_classifies_a_sample_before_seeing_the_answers(ask, db, past):
    for m in ("PT", "IT", "ES", "DE", "IE"):
        past(deferrals_this_year=1, market=m), past(deferrals_this_year=1, market=m, confirmed=False)
    view = classify(ask, replay(ask, write(ask, rule=SAYS, checks=TWO)))
    draft = view["draft"]["id"]
    request(ask, view)
    now = ask("review_get", "andres", draft=draft)
    cases = now["rules"]["replay"]["cases"]
    assert now["can"] and now["rules"]["waits"] and len(cases) == 5 == len(now["rules"]["sample"]) and not any({"wanted", "by", "mine"} & c.keys() for c in cases)
    for name, given in (("policy_get", {**RULE, "draft": draft}), ("review_get", {"draft": draft}), ("draft_risk", {"id": draft}), ("draft_get", {"id": draft})):
        assert not re.search(r'"wanted": (true|false)', json.dumps(ask(name, "andres", **given))), name
    assert "Classify first" in ask("review_decide", "andres", 400, draft=draft, decision="approve", revision=now["draft"]["revision"])["error"]
    ask("review_classify", "birgit", 403, draft=draft, answers={"1": True})
    ask("review_classify", "luis", 403, draft=draft, answers={"1": True})
    for wrong in ({}, {"1": True}, {"x": True}, {str(n): "yes" for n in now["rules"]["sample"]}, None):
        ask("review_classify", "andres", 400, draft=draft, answers=wrong)
    given = {str(n): n != now["rules"]["sample"][0] for n in now["rules"]["sample"]}
    after = ask("review_classify", "andres", draft=draft, answers=given)["rules"]
    assert not after["waits"] and all("wanted" in c for c in after["replay"]["cases"]) and [c["n"] for c in after["replay"]["cases"] if "mine" in c and c["mine"] != c["wanted"]] == [now["rules"]["sample"][0]]
    ask("review_classify", "andres", 409, draft=draft, answers=given)
    done = ask("review_decide", "andres", draft=draft, decision="approve", revision=now["draft"]["revision"])
    assert done["release"] and loading.cards_of(db, drafts.active(db, BANK))[1]["policy"]["one-deferral-a-year"]["checks"] == TWO
    assert done["rules"]["way"] == "widens", "once it is published, it still says what it changed"


# ---- 7: what is published is the same in the files

def test_what_is_published_passes_the_check_and_goes_to_the_files(ask, db, past, tmp_path):
    past(deferrals_this_year=1)
    view = classify(ask, replay(ask, write(ask, rule=SAYS, checks=TWO)))
    request(ask, view)
    shown = ask("review_get", "andres", draft=view["draft"]["id"])
    ask("review_classify", "andres", draft=view["draft"]["id"], answers={str(n): True for n in shown["rules"]["sample"]})
    ask("review_decide", "andres", draft=view["draft"]["id"], decision="approve", revision=shown["draft"]["revision"])
    documents, cards = loading.cards_of(db, drafts.active(db, BANK))
    assert not loading.check_all(documents, cards)
    loading.export(db, BANK, tmp_path)
    said = next(p for path in tmp_path.rglob("*.yaml") for p in ((check.read(path) or {}).get("policies") or [] if isinstance(check.read(path), dict) else []) if p["id"] == "one-deferral-a-year")
    assert said["checks"] == TWO and said["rule"] == SAYS
    state = {"customer": {"x": {"owner": "x", "market": "PT", "state": "active", "fraud_alert": False}}, "loan": {"t": {**LOAN, "deferrals_this_year": 1}}}
    case = {"action": "defer-instalment", "target": "t", "customer": "x", "parameter": {}, "confirmed": True, "verification": "strong", "language": "pt"}
    assert check.gate(documents["model"], cards, state, case)[0] == "allowed"


# ---- 8: only with data that exist

@pytest.mark.parametrize("checks", [[["loan.nothing", "=", 0]], [["card.state", "=", "active"]], [["agent.goodwill_limit", "<=", 3]], [["loan.deferrals_this_year", "<", 2]], [["loan.deferrals_this_year", "in", [1]]], [["loan.deferrals_this_year", "<=", "two"]], [["loan.deferrals_this_year", "<=", True]],
                                    [["loan.deferrals_this_year", "<=", float("inf")]], [["loan.state", "=", "sold"]], [["customer.fraud_alert", "=", "no"]], [["customer.name", "=", "loan.state"]], [["loan.state", "=", []]], [["loan.state", "=", {"$": 1}]], ["loan.state"], [["__class__.x", "=", 1]], [], "x", None])
def test_a_policy_with_something_that_does_not_exist_is_not_written(ask, db, checks):
    write(ask, status=400, checks=checks)
    assert not db.one("select 1 from draft_edit where kind = 'policy' and body->'checks' = %s::jsonb", json.dumps(checks, default=str).replace("Infinity", "0"))


def test_what_is_not_of_a_rule_is_not_written(ask):
    for fields in ({"hands_over_to": "cards"}, {"only": "agent"}, {"rule": ""}, {"if_fails": " "}, {"rule": 3}, {"markets": ["ES"]}):
        write(ask, status=400, **fields)
    write(ask, status=400, given={"kind": "action", "card": "defer-instalment"}, who="diego", level="free")
    write(ask, status=400, given={"kind": "action", "card": "defer-instalment"}, who="diego", policies=["nothing"])
    write(ask, status=400, given={"kind": "action", "card": "defer-instalment"}, who="diego", effect="x")
    ask("policy_get", status=400, kind="article", card="x"), ask("policy_get", status=400, kind="policy", card="x"), ask("policy_get", status=400, **RULE, market="XX"), ask("policy_get", status=400, kind="action", card="defer-instalment", market="FR")


# ---- Who, and where

def test_only_whoever_may_propose_it_writes_it(ask, past):
    for who in ("carmen", "claire", "iker", "uxia"):
        write(ask, who, 403, checks=TWO)
    write(ask, "birgit", 403, given={"kind": "action", "card": "defer-instalment"}, level="reserved")
    write(ask, "joana", 403, checks=TWO)
    view = write(ask, "birgit", checks=TWO)
    for name in ("policy_replay", "policy_wanted"):
        ask(name, "diego", 403, **RULE, draft=view["draft"]["id"], answers={"1": True})
    ask("policy_get", None, 403, **RULE)
    old = {**RULE, "version": view["version"], "revision": 0, "draft": view["draft"]["id"], "fields": {"checks": TODAY}}
    ask("policy_save", "birgit", 409, **old), ask("policy_save", "birgit", 409, **{**old, "version": 99, "revision": view["draft"]["revision"]})
    ask("policy_replay", "birgit", 400, **RULE, draft=999999), ask("policy_wanted", "birgit", 409, **RULE, draft=view["draft"]["id"], answers={"1": True})


def test_a_country_adds_a_requirement_of_its_own(ask, db, past):
    past(deferrals_this_year=0, market="PT"), past(deferrals_this_year=0, market="ES")
    here = {**RULE, "market": "PT"}
    view = write(ask, "joana", given=here, rule="At most one instalment per calendar year is deferred, only with none missed and with the customer active", checks=[*TODAY, ["customer.state", "=", "active"]])
    body = db.one("select body from draft_edit where draft = %s", view["draft"]["id"])["body"]
    assert body["checks"] == TODAY and body["by_market"]["PT"]["checks"][-1] == ["customer.state", "=", "active"] and view["way"] == "restricts" and "Portugal" in ask("draft_get", "joana", id=view["draft"]["id"])["draft"]["title"]
    r = ask("policy_replay", "joana", **here, draft=view["draft"]["id"])["replay"]
    assert (r["same"], r["unknown"]) == (1, 1), "in Spain nothing changes, and in Portugal nobody had looked at that datum"
    assert request(ask, view, "joana")["state"] == "in_review"
    ask("policy_get", "birgit", **RULE)


def test_a_rule_says_where_it_comes_from(ask, db):
    view = write(ask, rule=SAYS, checks=TWO, source="Lending handbook, page 4")
    body = lambda: db.one("select body from draft_edit where draft = %s", view["draft"]["id"])["body"]  # noqa: E731
    assert body()["source"] == "Lending handbook, page 4" and not ask("draft_risk", id=view["draft"]["id"])["unproved"]
    write(ask, draft=view["draft"]["id"], source=[{"where": "Lending handbook", "proves": SAYS}, {"where": "Minutes of the board"}])
    assert len(body()["source"]) == 2
    write(ask, draft=view["draft"]["id"], source="")
    assert "source" not in body()
    write(ask, status=400, draft=view["draft"]["id"], source=[{"proves": "x"}])


def test_an_action_has_the_same_editor(ask, past):
    past(deferrals_this_year=0), past(state="late", deferrals_this_year=0)
    action = {"kind": "action", "card": "defer-instalment"}
    view = write(ask, "diego", given=action, conditions=[["loan.state", "in", ["up to date", "late"]]], say_if_not="Instalments can only be deferred on a loan that is being paid.")
    assert view["way"] == "widens" and view["fields"]["level"]["now"] == "sensitive" and {p["id"] for p in view["policies"]} > {"one-deferral-a-year"}
    view = ask("policy_replay", "diego", **action, draft=view["draft"]["id"])
    assert view["replay"]["allowed"] == 1
    view = write(ask, "diego", given=action, draft=view["draft"]["id"], level="reversible", conditions=[["loan.state", "=", "up to date"]], say_if_not="Instalments can only be deferred on a loan that is up to date.")
    view = ask("policy_replay", "diego", **action, draft=view["draft"]["id"])
    assert view["way"] == "widens" and view["replay"]["total"] == 2
    bare = write(ask, "diego", given=action, draft=view["draft"]["id"], conditions=[])
    assert bare["fields"]["say_if_not"]["now"] is None
    write(ask, "diego", 400, given=action, draft=view["draft"]["id"], conditions=[["loan.state", "=", "up to date"]])


def test_a_common_rule_says_which_countries_keep_theirs(ask, db):
    rule = {"kind": "policy", "card": "return-window"}
    view = write(lambda *a, **k: ask(*a, company=SHOP, **k), "bea", given=rule, rule="Items are returned within 20 days of delivery", checks=[["order.days_since_delivery", "<=", 20]], if_fails="More than 20 days have passed since delivery.")
    assert view["way"] == "restricts" and [m["name"] for m in view["not_touched"][0]["markets"]] == ["Portugal"]
    assert ask("policy_list", "bea", company=SHOP)["policies"][0]["own"] == ["Portugal"]


# ---- How it sounds

def test_the_model_only_says_how_a_refusal_sounds(ask, db, monkeypatch):
    ask("policy_sound", "claire", 403, **RULE)
    monkeypatch.setattr(policies, "provider", lambda: {"provider": "anthropic", "model": "none", "ready": False, "key": "ANTHROPIC_API_KEY"})
    assert "is not set" in ask("policy_sound", status=400, **RULE)["error"]
    monkeypatch.setattr(policies, "provider", lambda: {"provider": "anthropic", "model": "claude-x", "ready": True, "key": "ANTHROPIC_API_KEY"})
    monkeypatch.setattr(policies.evaluate, "cost", lambda *_: 0.02)
    asked = []

    class Agent:
        def __init__(self, **given):
            asked.append(given["system_prompt"])

        def __call__(self, text, **_):
            asked.append(text)
            return type("Reply", (), {"structured_output": policies.Sounds(replies=[{"language": "pt", "text": "Este empréstimo não pode adiar mais prestações."}, {"language": "xx", "text": "?"}, {"language": "gl", "text": "Este préstamo non pode aprazar outra cota."}])})
    monkeypatch.setattr(policies, "Agent", Agent)
    monkeypatch.setattr(policies.evaluate, "Counted", lambda _: type("Model", (), {"__call__": lambda self: None, "total": lambda self: {}})())
    view = ask("policy_sound", **RULE)
    assert {s["language"] for s in view["sounds"]} == {"Portuguese", "Galician"} and view["cost"] == pytest.approx(0.02) and "Defer an instalment" in asked[0] and '"pt"' in asked[1]
    first = next(s for s in view["sounds"] if s["language"] == "Galician")
    ask("policy_sounds_right", "birgit", 403, **RULE, sound=first["id"])
    assert next(s for s in ask("policy_sounds_right", "uxia", **RULE, sound=first["id"])["sounds"] if s["id"] == first["id"])["by"]
    ask("policy_sounds_right", "uxia", 409, **RULE, sound=first["id"])
    assert not write(ask, if_fails="This loan cannot defer more instalments now.")["sounds"], "what was heard is of another text"


def test_every_rule_of_every_company_opens(ask, db):
    for company, who in ((BANK, "birgit"), (SHOP, "bea")):
        all_ = ask("policy_list", who, company=company)
        for kind, rows in (("policy", all_["policies"]), ("action", all_["actions"])):
            assert rows
            for r in rows:
                view = ask("policy_get", who, company=company, kind=kind, card=r["id"])
                assert view["data"] and not view["undefined"] and all(c[0] in view["data"] for c in view["fields"][rules.CHECKS[kind]]["now"])


def test_the_trace_does_not_show_what_was_not_reached(db, past):
    from desk import conversations
    id = past(deferrals_this_year=1, missed_instalments=3)
    values = db.all("select event, position, name, value from gate_value where event = %s", id)
    e = db.one("select id, at, body from event where id = %s", id)
    says = type("Says", (), {"datum": lambda self, x: x, "value": lambda self, a, n, v: str(v), "check": lambda self, a, s: s["check"]})()
    shown = [v for c in conversations._checks(says, e, values)["checks"] for v in c["values"]]
    assert "loan.deferrals_this_year: 1" in shown and not any("missed" in x for x in shown) and any(v["name"] == "loan.missed_instalments" and v["value"] == 3 for v in values) and not any("name" in v["name"].split(".")[1] or v["value"] == "x" for v in values)
    assert risk.stricter(TWO, TODAY)
