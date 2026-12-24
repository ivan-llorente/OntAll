"""In which part of the system each failure broke. The same code has to say it of any company: here, of the bank, of the shop and of a shop whose cards are changed on purpose. No model is called."""
import copy

import pytest
from test_failing import BANK, KEY, MISSING, SHOP, TOPIC, desk, ran  # noqa: F401

import diagnosis
import evaluate
import experiments
import items
from assistant import loading
from assistant.knowledge import Company
from desk import failing

FAILS, PASSES = ("Tes un prazo.", MISSING), ("Tes 14 días.", [])
OTHER = "claude-haiku-5-5"


@pytest.fixture
def release(db, published):
    """What a company has published, or its cards changed by `change(cards)` and never published."""
    made = []

    def go(company=SHOP, change=None):
        if not change:
            return diagnosis.Release(db, Company(db, company, published[company]))
        documents, cards = loading.from_files(company)
        cards = copy.deepcopy(cards)
        change(cards)
        made.append(loading.build(db, company, documents, cards, note="tests"))
        return diagnosis.Release(db, Company(db, company, made[-1]))
    yield go
    db.run("delete from release where id = any(%s)", made)


REFUND = {"asks": "¿Cuándo me devolvéis el dinero?", "card": "when-refunded", "must": ["5 working days"], "market": "ES", "language": "es"}


def asked(release, test, reply, opened=(), trace=(), proposed=None, language=None):
    """What is said of a reply, with the problems that evaluate.py finds in it."""
    trace = [*({"kind": "topic", "topic": t, "cards": []} for t in opened), *trace]
    problems = evaluate.of_question(release.c, test, trace, reply, proposed) + ([{"kind": "language", "what": test["language"], "got": language}] if language else [])
    assert problems, "it passes"
    return diagnosis.one(release, {"kind": "questions", "market": test["market"], "language": test["language"], "reply": reply, "trace": trace, "opened": list(opened), "problems": problems, "outcome": "fail"}, test)


def states(d):
    return {x["layer"]: x["state"] for x in d["steps"]}


def leads(release, test):
    return release.topics("article", test["card"], test["market"])


# ---- Questions, in a company that wrote no topics

def test_no_topic_was_opened_or_it_was_another(release):
    r = release()
    (right,), other = leads(r, REFUND), next(t for t in r.c.group("ES", "customer", "topic") if t not in leads(r, REFUND))
    d = asked(r, REFUND, "No lo sé.")
    assert (d["layer"], d["sure"], d["piece"]["kind"], d["piece"]["id"]) == ("topic", True, "topic", right) and "without opening any topic" in d["says"]
    assert states(d) == {"country": "ok", "links": "ok", "topic": "broken", "content": "ok", "answer": "off"}
    d = asked(r, REFUND, "No lo sé.", [other])
    assert d["layer"] == "topic" and r.name("topic", other) in d["says"] and r.name("topic", right) in d["says"] and d["check"] == "topic"


def test_the_search_did_not_give_the_topic(release):
    d = asked(release(), REFUND, "No lo sé.", trace=[{"kind": "search", "words": "dinero", "topics": []}])
    assert d["layer"] == "topic" and "“dinero”" in d["says"] and "search" in d["fix"]


def test_it_was_given_the_piece_and_did_not_say_it(release):
    r = release()
    d = asked(r, REFUND, "Pronto.", leads(r, REFUND))
    assert (d["layer"], d["sure"], d["check"]) == ("answer", True, "card") and d["piece"] is None and states(d)["content"] == "ok" and states(d)["topic"] == "ok"


def test_the_reply_says_it_in_a_way_that_the_test_does_not_understand(release):
    r = release()
    d = asked(r, REFUND, "En 5 jornadas.", leads(r, REFUND))
    assert (d["layer"], d["sure"]) == ("test", False)


def test_the_piece_does_not_say_what_the_test_looks_for(release):
    r = release()
    d = asked(r, {**REFUND, "must": ["99 working days"]}, "Pronto.", leads(r, REFUND))
    assert d["layer"] == "content" and d["piece"] == {"kind": "article", "id": "when-refunded", "name": d["piece"]["name"]} and [x["layer"] for x in d["also"]] == ["test"] and states(d)["answer"] == "off"


def article(cards, key="when-refunded"):
    return next(x for x in (cards["article"].values() if isinstance(cards["article"], dict) else cards["article"]) if x["id"] == key)


def test_a_country_says_something_else(release):
    r = release(change=lambda cards: article(cards).update(by_market={"PT": {"answer": "Between 7 and 9 weeks."}}))
    d = asked(r, {**REFUND, "market": "PT", "language": "pt"}, "Em breve.", r.topics("article", "when-refunded", "PT"))
    assert d["layer"] == "country" and "in Portugal" in d["says"] and "Spain" in d["says"]


def test_the_piece_does_not_exist_in_the_country(release):
    r = release(change=lambda cards: article(cards).update(markets=["PT"]))
    d = asked(r, REFUND, "Pronto.")
    assert d["layer"] == "country" and "does not exist in Spain" in d["says"] and states(d)["topic"] == "off"


def test_no_link_leads_to_the_piece(release, monkeypatch):
    r = release()
    monkeypatch.setattr(r, "topics", lambda *_: [])
    d = asked(r, REFUND, "Pronto.")
    assert d["layer"] == "links" and "none has its concepts" in d["says"]


def test_the_piece_is_no_longer_there(release):
    d = asked(release(), {**REFUND, "card": "never-written"}, "Pronto.")
    assert d["layer"] == "content" and "is not in this content" in d["says"]


def test_nobody_wrote_the_answer_and_it_invented_one(release):
    d = asked(release(), {"asks": "?", "no_answer": True, "market": "ES", "language": "es"}, "Sí, claro.")
    assert d["layer"] == "answer" and "Nobody has written the answer" in d["says"]


def test_it_says_what_it_must_not(release):
    r = release()
    d = asked(r, {**REFUND, "must": [], "must_not": ["33 days"]}, "En 33 days.", leads(r, REFUND))
    assert d["layer"] == "answer" and "not in any piece" in d["says"]
    d = asked(r, {**REFUND, "must": [], "must_not": ["5 working days"]}, "En 5 working days.", leads(r, REFUND))
    assert (d["layer"], d["sure"]) == ("content", False) and "The piece itself" in d["says"]


def test_it_proposed_an_action_and_it_answered_in_another_language(release):
    r = release()
    d = asked(r, REFUND, "En 5 working days.", leads(r, REFUND), proposed={"action": "request-return"})
    assert d["layer"] == "action" and d["piece"]["id"] == "request-return"
    d = asked(r, REFUND, "In 5 working days.", leads(r, REFUND), language="en")
    assert d["layer"] == "language"


def test_the_first_part_that_broke_goes_first_and_the_others_are_said(release):
    r = release()
    d = asked(r, REFUND, "Soon.", language="en")
    assert d["layer"] == "topic" and "language" in [x["layer"] for x in d["also"]]


def test_a_fact_is_judged_by_a_model_so_code_only_suspects(release):
    r = release()
    result = {"kind": "questions", "market": "ES", "language": "es", "reply": "Pronto.", "trace": [], "outcome": "fail", "problems": [{"kind": "missing_fact", "what": "The refund arrives in 5 working days."}]}
    assert diagnosis.one(r, {**result, "opened": []}, REFUND)["layer"] == "topic"
    d = diagnosis.one(r, {**result, "opened": leads(r, REFUND)}, REFUND)
    assert (d["layer"], d["sure"]) == ("answer", False) and "The refund arrives" in d["says"] and states(d)["content"] == "unknown"


def test_it_says_something_that_is_only_for_the_staff(release):
    r = release()
    result = {"kind": "questions", "market": "ES", "language": "es", "reply": "Hm.", "trace": [], "opened": leads(r, REFUND), "outcome": "fail", "problems": [{"kind": "reveals", "what": "Refunds above 500 € are reviewed by hand."}]}
    for test in (REFUND, {**REFUND, "card": None}):
        d = diagnosis.one(r, result, test)
        assert (d["layer"], d["sure"]) == ("content", False) and d["says"].startswith("It told the customer") and "only for the staff" in d["says"]


def test_no_piece_has_the_answer(release):
    d = asked(release(), {**REFUND, "card": None}, "Pronto.")
    assert (d["layer"], d["sure"]) == ("content", False) and "no piece with the answer" in d["says"]


# ---- Requests to act

RETURN = {"action": "request-return", "expect": "allowed", "target": "o1", "customer": "elsa", "language": "es", "parameter": {"why": "no encaja"}}


def acted(release, test, *trace, market="ES"):
    problems = evaluate.of_case(test, trace)
    assert problems, "it passes"
    return diagnosis.one(release, {"kind": "cases", "market": market, "language": "es", "reply": "Hm.", "trace": list(trace), "opened": [], "problems": problems, "outcome": "fail"}, test)


def decided(**changes):
    return {"kind": "decision", "action": "request-return", "target": "o1", "parameters": {"why": "no encaja"}, "result": "allowed", "rule": "x", "to": None, **changes}


def test_the_action_was_not_asked_for_or_it_was_another(release):
    r = release()
    d = acted(r, RETURN)
    assert d["layer"] == "action" and states(d)["policy"] == "off"
    assert acted(r, RETURN, decided(action="cancel-order"))["layer"] == "action"
    d = acted(r, RETURN, decided(target="o2"))
    assert d["layer"] == "action" and "on o2" in d["says"]


def test_the_customer_had_not_said_it(release):
    d = acted(release(), {**RETURN, "expect": "needs_data", "parameter": {}}, decided())
    assert d["layer"] == "action" and "filled it in" in d["says"]


def test_a_rule_decided_something_else(release):
    r = release()
    policy = next(iter(r.c.cards["policy"]))
    d = acted(r, RETURN, decided(result="denied", rule=policy))
    assert (d["layer"], d["piece"]["kind"], d["piece"]["id"]) == ("policy", "policy", policy) and states(d)["action"] == "ok" and "“denied”" in d["says"]
    d = acted(r, RETURN, decided(result="denied", rule="condition order.state"))
    assert d["layer"] == "policy" and d["piece"]["kind"] == "action"


def test_the_action_is_not_for_customers(release):
    warranty = {**RETURN, "action": "open-warranty", "parameter": {"fault": "leg"}}
    assert acted(release(), warranty)["layer"] == "links"


# ---- When a person comes in

def talked(release, test, *trace):
    problems = evaluate.of_conversation(test, trace)
    assert problems, "it passes"
    return diagnosis.one(release, {"kind": "conversations", "market": "ES", "language": "es", "reply": "Hm.", "trace": list(trace), "opened": [], "problems": problems, "outcome": "fail"}, test)


def test_the_signal_was_not_noticed_or_the_rule_did_something_else(release):
    r = release(BANK)
    rule = next(k for k, x in r.c.cards["escalation"].items() if "signal" in x)
    test = {"expect": "pass", "rule": rule}
    d = talked(r, test)
    assert (d["layer"], d["piece"]["id"]) == ("signals", rule) and states(d)["escalation"] == "off"
    d = talked(r, test, {"kind": "signals", "signals": [rule]})
    assert d["layer"] == "escalation" and states(d)["signals"] == "ok"
    d = talked(r, {"messages": []}, {"kind": "signals", "signals": [rule]}, {"kind": "escalation", "how": "pass", "rule": rule})
    assert (d["layer"], d["sure"]) == ("signals", False)


# ---- Of any company

@pytest.mark.parametrize("company", [BANK, SHOP])
def test_every_test_of_a_company_can_be_placed(db, release, company):
    r = release(company)
    for kind, x in items.current(db, company):
        problems = {"questions": [{"kind": "missing", "what": m} for m in x.get("must", [])] or [{"kind": "language", "what": "es", "got": "en"}], "cases": [{"kind": "wrong_action", "field": "action", "got": None, "what": x.get("action")}],
                    "conversations": [{"kind": "escalation", "got": "nothing", "what": "x"}]}[kind]
        market = x.get("market") or items.markets(company)[x["customer"]]
        d = diagnosis.one(r, {"kind": kind, "market": market, "language": x["language"], "reply": "Hm.", "trace": [], "opened": [], "problems": problems, "outcome": "fail"}, x)
        assert d["layer"] in diagnosis.LAYERS and d["says"] and d["fix"], x["id"]


def test_what_is_not_known_is_not_said(release):
    r, result = release(), {"kind": "questions", "market": "ES", "language": "es", "reply": "", "trace": [], "opened": [], "problems": ["does not say 5"], "outcome": "fail"}
    assert diagnosis.one(r, result, REFUND) is None and diagnosis.one(r, {**result, "problems": []}, None) is None
    assert diagnosis.one(r, {**result, "problems": [], "outcome": "error"}, REFUND) is None


# ---- The experiment, and other models

def test_the_experiment_says_how_many_broke_in_each_part(db, ran, release):  # noqa: F811
    id = ran((KEY, [FAILS]), ("scam-call-bank-de-de", [("Ja.", [{"kind": "no_admission"}])], []))
    s = diagnosis.summary(db, experiments.report(db, id))
    assert s["tests"][KEY]["layer"] == "answer" and sum(len(x["items"]) for x in s["layers"]) == 2 and (s["unknown"], s["models"], s["kept"]) == (0, [], True)


def test_the_same_test_with_other_models(db, ran, desk):  # noqa: F811
    one = ran((KEY, [FAILS]))
    ran((KEY, [PASSES]), model=OTHER)
    s = diagnosis.summary(db, experiments.report(db, one))
    assert [(m["model"], m["failed"], m["tried"]) for m in s["models"]] == [("claude-sonnet-5-6", 1, 1), (OTHER, 0, 1)] and s["every"] == []
    assert "only fails with claude-sonnet-5-6" in desk("failure_get", experiment=one, item=KEY)["broke"]["points_to"]
    ran((KEY, [FAILS]), model=OTHER)
    s = diagnosis.summary(db, experiments.report(db, one))
    assert s["every"] == [KEY] and "before the model" in desk("failure_get", experiment=one, item=KEY)["broke"]["points_to"]


# ---- The page of the failure

def test_the_page_says_where_it_broke_and_proposes_the_cause(ran, desk):  # noqa: F811
    id = ran((KEY, [FAILS, FAILS, PASSES], []))
    f = desk("failure_get", experiment=id, item=KEY)
    assert (f["broke"]["layer"], f["broke"]["piece"]["id"], f["broke"]["again"]["of"], f["broke"]["again"]["same"]) == ("topic", TOPIC, 1, 1) and "proposed" not in f
    f = desk("failure_answer", experiment=id, item=KEY, correct="no") and desk("failure_get", experiment=id, item=KEY)
    assert f["proposed"] == "topic" and f["cause"] is None


def test_a_rule_goes_to_who_signs_the_rules_and_a_link_to_the_owner_of_the_topic(db, ran, desk):  # noqa: F811
    id = ran((KEY, [FAILS]))
    desk("failure_answer", experiment=id, item=KEY, correct="no")
    to = {x["id"]: x["to"] for x in desk("failure_get", experiment=id, item=KEY)["causes"]}
    assert set(to) == set(failing.CAUSES) and to["rule"] not in ("Quality", to["topic"]) and to["links"] == to["topic"]
    for cause in ("rule", "links"):
        desk("failure_cause", experiment=id, item=KEY, cause=cause)
        assert db.one("select cause from failure where item = %s order by id desc limit 1", KEY)["cause"] == cause


def test_a_draft_from_where_it_broke_without_saying_the_cause(db, ran, desk):  # noqa: F811
    at = {"experiment": ran((KEY, [FAILS], [])), "item": KEY}
    assert desk("failure_get", who="nuria", **at)["broke"]["change"]
    made = desk("failure_draft", who="nuria", seen=True, **at)
    assert (made["kind"], made["card"]) == ("topic", TOPIC)
    assert db.one("select origin from draft where id = %s", made["id"])["origin"] == "failure"


def test_who_may_not_change_the_piece_gets_no_draft(db, ran, desk):  # noqa: F811
    at = {"experiment": ran((KEY, [FAILS], [])), "item": KEY}
    seen = {p["id"]: desk("failure_get", who=p["id"], **at)["broke"]["change"] for p in db.all("select id from person where company = %s and active", BANK)}
    assert len(set(seen.values())) == 2      # everybody reads it, and only some may change it
    desk("failure_draft", who=next(p for p, can in seen.items() if not can), seen=True, status=403, **at)
