"""Correcting a test without giving the pass away: its conditions, its examples, the saved replies that change and who has to accept it. No real model is called."""
import copy
import json
import pathlib
import re

import pytest
from test_failing import BANK, KEY, SHOP, desk, model, ran, rows  # noqa: F401
from test_failing import FAILS as NO_FIGURE

import evaluate
import experiments
import items
import wording
from desk import api, correcting

FOURTEEN = {"figure": 14, "unit": "day", "words": True}
CARD, TOPIC = "maturity-renewed-by-mistake", "ancla-maturity"
EXAMPLES = [{"text": "Tes catorce días", "good": True}, {"text": "Tes 14 meses", "good": False}, {"text": "Tes 30 días", "good": False}]
OWN = {"must": ["14"], "must_not": []}      # the test that looks only for the number


@pytest.fixture
def ask(db, desk):  # noqa: F811
    """What the page asks for, with the version that it has in front and with what there is to read already read."""
    def go(name, /, who="lena", company=BANK, status=200, **given):
        got, reply = api.answer(db, name, who, json.dumps({"company": company, **given}))
        assert got == status, reply
        return reply
    return go


@pytest.fixture
def loose(db, ask):
    """The test of the 14 days, as it was when it only looked for the number."""
    body = {k: v for k, v in next(x for _, x in items.current(db, BANK) if x["id"] == KEY).items() if k not in ("id", "version")}
    return items.change(db, BANK, KEY, {**body, **OWN}, "somebody")


def form(*must, no=()):
    return {"must": list(must), "must_not": list(no)}


def save(ask, body, who="lena", status=200, read=None, examples=EXAMPLES, **more):
    at = {"item": KEY, "body": body, "examples": examples}
    if read is None:
        got = ask("test_try", who=who, **at)
        read = [r["id"] for k in ("right", "wrong") for r in got["replies"][k]]
    version = more.pop("version", None) or ask("test_get", who=who, item=KEY)["version"]
    return ask("test_save", who=who, status=status, **at, read=read, version=version, **{"why": "It looks only for the number", **more})


def now(db, key=KEY):
    return db.one("select * from test_item where company = %s and id = %s and current", BANK, key)


def draft(db, *people, state="in_review", kind="article", card=CARD):
    """A draft of somebody about a piece."""
    published = db.one("select s.body from source_card s join release r on r.id = s.release where r.active and r.company = %s and s.kind = %s and s.id = %s", BANK, kind, card)["body"]
    id = db.one("insert into draft (company, title, kind, card, author, state) values (%s, 'Another wording', %s, %s, %s, %s) returning id", BANK, kind, card, people[0], state)["id"]
    text = json.dumps(published)
    db.run("insert into draft_edit (draft, kind, card, op, body, before, by) values (%s, %s, %s, 'put', %s, %s, %s)", id, kind, card, text, text, people[0])
    for p in people:
        db.run("insert into draft_author values (%s, %s)", id, p)
    if state == "in_review":
        db.run("update draft set risk = 'low' where id = %s", id)
        request = db.one("insert into signature_request (draft, revision, reason, setting, edits, asked_by) values (%s, 0, 'x', 'signatures.content.low', '{}', %s) returning id", id, people[0])["id"]
        db.run("insert into signature_needed values (%s, 1, '{owner}')", request)
    return id


# ---- The conditions

@pytest.mark.parametrize("text, condition, says", [
    ("Tes catorce días", FOURTEEN, True), ("Tes 14 días", FOURTEEN, True), ("vierzehn Tage", FOURTEEN, True), ("Tes 14 meses", FOURTEEN, False), ("Tes 30 días", FOURTEEN, False), ("14", FOURTEEN, False),
    ("Tes catorce días", {**FOURTEEN, "words": False}, False), ("Tes 14 días", {**FOURTEEN, "words": False}, True), ("catorce", {"figure": 14, "words": True}, True), ("catorce", {"figure": 14, "words": False}, False), ("114", {"figure": 14}, False),
    ("amb Bizum", {"any": ["Bizum", "Wero"]}, True), ("amb PayPal", {"any": ["Bizum", "Wero"]}, False), ("catorce días", {"any": [FOURTEEN, "Bizum"]}, True), ("1.000 €", {"figure": 1000, "unit": "euro"}, True)])
def test_a_condition_written_in_the_console(text, condition, says):
    assert wording.says(text, condition) is says


@pytest.mark.parametrize("wrong", [
    {}, {"figure": True}, {"figure": "14"}, {"figure": -1}, {"figure": 14, "unit": "moon"}, {"figure": 14, "words": 1}, {"figure": 14, "more": 1}, {"any": []}, {"any": [{"any": ["a"]}]}, {"any": "ab"}, "", "  ", "a|", "·", 7, None, ["a"]])
def test_a_condition_that_makes_no_sense_is_not_taken(ask, wrong):
    ask("test_try", status=400, item=KEY, body=form(wrong), examples=[])


@pytest.mark.parametrize("was, body, changes", [
    (["14"], form(FOURTEEN), False), (["14 days"], form(FOURTEEN), False), (["14 days"], form({"figure": 14}), False), (["14 days"], form({"figure": 30, "unit": "day"}), True), (["14 days"], form({"figure": 14, "unit": "month"}), True),
    (["14 days"], form({"any": [FOURTEEN, {"figure": 30, "unit": "day"}]}), True), (["14 days"], form(), True), (["14 days"], form(FOURTEEN, "Bizum"), True), (["mediator"], form({"any": ["mediator", "Ombudsman"]}), False), (["Bizum"], form("Wero"), True),
    (["10|ten|dix"], form({"any": ["10", "dix", "dieci"]}), False), (["14 days"], form(FOURTEEN, no=["30 days"]), False), (["17:00"], form("17:30"), True)])
def test_what_is_the_form_and_what_is_the_fact(was, body, changes):
    assert correcting.changes_fact({"must": was, "must_not": []}, body) is changes


def test_no_longer_refusing_something_changes_the_fact():
    assert correcting.changes_fact({"must": ["19 %"], "must_not": ["26 %"]}, form("19 %")) and not correcting.changes_fact({"must": ["19 %"], "must_not": ["26 %"]}, form("19 %", no=["26 %", "28 %"]))


def test_wrong_replies_are_made_from_the_good_one_in_every_language(db):
    said = wording.check.read(wording.FOLDER / "units.yaml")["said"]
    for language, units in said.items():
        assert set(units) == set(correcting._units())
        for unit, (one, many) in units.items():
            assert (1, unit) in wording.figures(f"1 {one}") and (3, unit) in wording.figures(f"3 {many}"), (language, unit)
            made = wording.mistaken(f"xx 3 {many}.", {"figure": 3, "unit": unit}, language)
            assert len(made) == 2 and not any(wording.says(x, {"figure": 3, "unit": unit}) for x in made)
    assert wording.mistaken("Tes catorce días", FOURTEEN, "gl") == ["Tes 30 días", "Tes 14 meses"]
    assert wording.mistaken("Tes 14 (catorce) días, só catorce días.", FOURTEEN, "gl")[0] == "Tes 30 días, só 30 días."


# ---- Saving

def test_the_fourteen_days(db, ask, loose, ran):  # noqa: F811
    n = ran((KEY, [("Tes catorce días", [{"kind": "missing", "what": "14"}])]))
    page = ask("test_get", item=KEY, experiment=n)
    assert page["conditions"]["must"] == ["14"] and page["began"]["reply"] == "Tes catorce días" and not page["began"]["passes"]
    got = ask("test_try", item=KEY, experiment=n, body=form(FOURTEEN), examples=EXAMPLES)
    assert [x["passes"] for x in got["examples"]] == [True, False, False] and got["stops"] is None and got["began"]["passes"] and got["changes"] == "form" and not got["another"]
    assert got["says"] == ["Accepts 14 in figures or in words, in the language of the reply, followed by «days»."]
    assert save(ask, form(FOURTEEN))["saved"] == "now"
    row = now(db)
    assert (row["version"], row["body"]["must"], row["examples"], row["by"], row["changes"]) == (loose + 1, [FOURTEEN], EXAMPLES, "lena", "form")
    assert db.one("select what, person from record where about_kind = 'test' order by id desc limit 1") == {"what": "corrected a test", "person": "lena"}


@pytest.mark.parametrize("body, examples", [
    (form(FOURTEEN), EXAMPLES[:2]), (form(FOURTEEN), EXAMPLES[1:]), (form(FOURTEEN), []), (form({"any": ["14", "catorce"]}), EXAMPLES), (form({**FOURTEEN, "words": False}), EXAMPLES), (form(FOURTEEN), [*EXAMPLES, {"text": "Tes 14 días", "good": False}])])
def test_it_is_not_saved_if_a_bad_example_passes_or_a_good_one_fails(db, ask, loose, body, examples):
    save(ask, body, status=400, examples=examples)
    assert now(db)["version"] == loose


def test_what_the_page_sends_is_checked(db, ask, loose):
    for more in ({"why": " "}, {"why": 3}, {"version": 999}, {"examples": [{"text": "a@b.com", "good": True}, *EXAMPLES]}, {"examples": [*EXAMPLES, {"text": "tes  CATORCE días", "good": False}]}):
        save(ask, form(FOURTEEN), status=409 if "version" in more else 400, read=[], **more)
    ask("test_save", who="uxia", status=403, item=KEY, body=form(FOURTEEN), examples=EXAMPLES, version=loose, why="x", read=[])
    ask("test_save", who="nuria", status=403, item=KEY, body=form(FOURTEEN), examples=EXAMPLES, version=loose, why="x", read=[])      # the owner changes the fact, not the form
    assert now(db)["version"] == loose


def test_only_what_changes_when_checked_again_is_shown(db, ask, loose, ran):  # noqa: F811
    wrong, topic = [{"kind": "missing", "what": "14"}], [{"kind": "missing", "what": "14"}, {"kind": "wrong_topic", "what": TOPIC, "got": ["another"]}]
    language = [{"kind": "missing", "what": "14"}, {"kind": "language", "what": "gl", "got": "es"}]
    n = ran((KEY, [("Tes catorce días", wrong), ("Tes un prazo", wrong), ("Tes 14 días", []), ("Tes 14 meses", []), ("Tienes catorce días", language)]))
    other = ran((KEY, [("Tes catorce días", topic)], [{"kind": "topic", "topic": "another"}]))
    got = ask("test_try", item=KEY, body=form(FOURTEEN), examples=EXAMPLES)["replies"]
    assert [(r["experiment"], r["attempt"]) for r in got["right"]] == [(n, 1)] and [(r["experiment"], r["attempt"]) for r in got["wrong"]] == [(n, 4)]
    # the same, judged one by one with all that a test checks
    was, c, changed = now(db)["body"], correcting._about(db, BANK, "questions", now(db)["body"])["c"], set()
    for r in db.all("select * from experiment_result where experiment = any(%s) and item = %s", [n, other], KEY):
        before, after = (bool(evaluate.checked_again(c, "questions", b, r)) for b in (was, {**was, **form(FOURTEEN)}))
        if before != after:
            changed.add((r["experiment"], r["attempt"]))
    assert changed == {(n, 1), (n, 4)}


def test_they_have_to_be_read_before_saving(db, ask, loose, ran):  # noqa: F811
    ran((KEY, [("Tes catorce días", [{"kind": "missing", "what": "14"}])]))
    for read in ([], ["1-0-1"], "all"):
        assert "Read them" in save(ask, form(FOURTEEN), status=400, read=read)["error"]
    assert now(db)["version"] == loose
    save(ask, form(FOURTEEN))
    assert now(db)["version"] == loose + 1


def test_old_replies_are_not_checked(db, ask, loose, ran):  # noqa: F811
    n = ran((KEY, [("Tes catorce días", [{"kind": "missing", "what": "14"}])]))
    db.run("update experiment set started = now() - interval '91 days' where id = %s", n)
    assert ask("test_try", item=KEY, body=form(FOURTEEN), examples=EXAMPLES)["replies"] == {"right": [], "wrong": [], "checked": 0}


def test_it_says_when_the_reply_that_began_it_does_not_pass_either(ask, loose, ran):  # noqa: F811
    n = ran((KEY, [NO_FIGURE]))
    began = ask("test_try", item=KEY, experiment=n, body=form(FOURTEEN), examples=EXAMPLES)["began"]
    assert not began["passes"] and began["why"] == ["missing 14 days"] and began["only_words"]


# ---- Who accepts it

@pytest.mark.parametrize("state", ["open", "returned", "in_review", "scheduled"])
def test_whoever_is_in_a_draft_of_the_topic_does_not_save_alone(db, ask, loose, state):
    draft(db, "lena", state=state)
    got = save(ask, form(FOURTEEN))
    assert got["saved"] == "waits" and now(db)["version"] == loose and got["drafting"] == "Another wording" and "Lena Weber" not in got["waits"]["who"] and got["waits"]["who"]
    ask("test_sign", item=KEY, version=loose + 1, decision="accept", status=403)
    ask("test_sign", who="marta", item=KEY, version=loose + 1, decision="accept", status=403)      # another department
    (row,) = [r for r in ask("inbox_list", who="nuria")["look"] if r["what"] == "test"]
    assert row["item"] == KEY and row["changes"] == "form" and not [r for r in ask("inbox_list", who="marta")["look"] if r["what"] == "test"]
    ask("test_sign", who="nuria", item=KEY, version=loose + 1, decision="accept")
    assert (now(db)["version"], now(db)["signed_by"], now(db)["state"]) == (loose + 1, "nuria", "active")
    ask("test_sign", who="luis", item=KEY, version=loose + 1, decision="accept", status=409)


@pytest.mark.parametrize("piece, waits", [(("topic", TOPIC), True), (("article", "vela-price"), False)])
def test_only_a_draft_of_that_topic_counts(db, ask, loose, piece, waits):
    draft(db, "lena", kind=piece[0], card=piece[1])
    assert save(ask, form(FOURTEEN))["saved"] == ("waits" if waits else "now")


def test_a_draft_that_is_over_does_not_count(db, ask, loose):
    draft(db, "lena", state="published")
    assert save(ask, form(FOURTEEN))["saved"] == "now"


def test_two_people_of_the_same_draft_do_not_accept_each_other(db, ask, loose):
    draft(db, "lena", "nuria")
    assert "Nuria Vega" not in save(ask, form(FOURTEEN))["waits"]["who"]
    ask("test_sign", who="nuria", item=KEY, version=loose + 1, decision="accept", status=403)
    ask("test_sign", who="luis", item=KEY, version=loose + 1, decision="accept")


def test_another_person_of_quality_goes_before_the_owner(db, ask, loose):
    db.run("insert into permission (company, person, key, given_by) values (%s, 'uxia', 'quality', 'test')", BANK)
    draft(db, "lena")
    assert save(ask, form(FOURTEEN))["waits"]["who"] == ["Uxía Castro"]


THIRTY = {"figure": 30, "unit": "day", "words": True}
LONGER = [{"text": "Tes 30 días", "good": True}, {"text": "Tes 14 días", "good": False}, {"text": "Tes 30 meses", "good": False}]


def test_a_new_fact_is_of_the_owner_with_its_source_and_another_owner(db, ask, loose):
    save(ask, form(THIRTY), status=403, examples=LONGER, source="Terms")
    assert "comes from" in save(ask, form(THIRTY), who="nuria", status=400, examples=LONGER)["error"]
    got = save(ask, form(THIRTY), who="nuria", examples=LONGER, source="Terms of the deposit, 4.2")
    assert got["saved"] == "waits" and got["waits"]["who"] == ["Luis Otero"] and got["waits"]["source"] == "Terms of the deposit, 4.2" and now(db)["version"] == loose
    ask("test_sign", item=KEY, version=loose + 1, decision="accept", status=403)
    ask("test_sign", who="luis", item=KEY, version=loose + 1, decision="accept")
    assert (now(db)["body"]["must"], now(db)["signed_by"], now(db)["source"]) == ([THIRTY], "luis", "Terms of the deposit, 4.2")


def test_without_another_owner_quality_accepts_a_new_fact(db, ask, loose):
    db.run("update person set active = false where company = %s and id = 'luis'", BANK)
    assert save(ask, form(THIRTY), who="nuria", examples=LONGER, source="Terms")["waits"]["who"] == ["Lena Weber"]
    ask("test_sign", item=KEY, version=loose + 1, decision="accept")


def test_what_waits_can_be_refused_or_taken_back(db, ask, loose):
    draft(db, "lena")
    save(ask, form(FOURTEEN))
    save(ask, form(FOURTEEN), who="nuria", status=403)
    ask("test_sign", who="nuria", item=KEY, version=loose + 1, decision="refuse", status=400)
    ask("test_sign", who="nuria", item=KEY, version=loose + 1, decision="refuse", why="Not clear")
    (row,) = [r for r in ask("inbox_list")["look"] if r["what"] == "test"]
    assert row["refused"] == "Not clear" and now(db)["version"] == loose
    save(ask, form(FOURTEEN))
    assert not [r for r in ask("inbox_list")["look"] if r["what"] == "test"]
    ask("test_sign", who="nuria", item=KEY, version=loose + 2, decision="take_back", status=403)
    ask("test_sign", item=KEY, version=loose + 2, decision="take_back")
    save(ask, form(FOURTEEN))
    save(ask, form({"figure": 14, "words": True}, no=["14 meses", "30 días"]))      # another in its place
    assert [r["state"] for r in db.all("select state from test_item where company = %s and id = %s and version > %s order by version", BANK, KEY, loose)] == ["refused", "dropped", "dropped", "proposed"]


def test_a_new_version_ends_the_one_that_waited(db, ask, loose):
    draft(db, "lena")
    save(ask, form(FOURTEEN))
    items.change(db, BANK, KEY, now(db)["body"], "somebody")
    ask("test_sign", who="nuria", item=KEY, version=loose + 1, decision="accept", status=409)
    items.seed(db, BANK)      # and loading the files again breaks nothing
    assert now(db)["version"] == loose + 2


# ---- What does not change

def test_earlier_experiments_keep_their_result_and_their_test(db, ask, loose, ran):  # noqa: F811
    n = ran((KEY, [("Tes catorce días", [{"kind": "missing", "what": "14"}])]))
    before = experiments.report(db, n)
    save(ask, form(FOURTEEN))
    ask("test_retire", item=KEY, version=loose + 1, why="Ambiguous")
    assert experiments.report(db, n) == before and before["results"][0]["item_version"] == loose
    assert db.one("select body from test_item where id = %s and version = %s", KEY, loose)["body"]["must"] == ["14"]


def test_nothing_changes_the_outcome_of_a_result(db, ask, loose, ran):  # noqa: F811
    ran((KEY, [("Tes catorce días", [{"kind": "missing", "what": "14"}])]))
    before = db.all("select * from experiment_result order by experiment, position, attempt")
    save(ask, form(FOURTEEN))
    for name in correcting.CALLS:      # whatever the page sends about a result
        api.answer(db, name, "lena", json.dumps({"company": BANK, "item": KEY, "outcome": "pass", "problems": [], "version": loose + 1, "why": "x", "body": form(FOURTEEN), "examples": EXAMPLES}))
    assert db.all("select * from experiment_result order by experiment, position, attempt") == before
    root = pathlib.Path(__file__).parent.parent
    writes = [m for f in [*root.glob("*.py"), *root.glob("desk/*.py"), *root.glob("assistant/*.py")] for m in re.findall(r"update experiment_result\b.{0,20}set ([^\"]*?) from", f.read_text(encoding="utf-8"), re.S)]
    assert writes == ["item = %s, market = %s, card = %s"]      # which test an old one belongs to, and nothing else


def test_a_withdrawn_question_does_not_run_and_is_still_seen(db, ask, ran):  # noqa: F811
    n, version = ran((KEY, [NO_FIGURE])), now(db)["version"]
    ask("test_retire", item=KEY, version=version, why=" ", status=400)
    ask("test_retire", who="nuria", item=KEY, version=version, why="x", status=403)
    assert ask("test_retire", item=KEY, version=version, why="It can be read in two ways")["state"] == "retired"
    assert KEY not in {x["id"] for _, x, _ in evaluate.everything(db, BANK)}
    assert experiments.report(db, n)["results"][0]["asked"] == ask("test_get", item=KEY)["asked"] and not ask("failure_get", experiment=n, item=KEY)["test"]["active"]
    save(ask, form(FOURTEEN), status=400, read=[])
    items.seed(db, BANK)      # the files still have it, and do not bring it back
    assert now(db)["state"] == "retired" and {"item": KEY, "state": "retired"}.items() <= next(t for t in ask("test_list")["tests"] if t["item"] == KEY).items()


def test_withdrawing_also_needs_another_if_they_are_in_a_draft(db, ask):
    draft(db, "lena")
    version = now(db)["version"]
    assert ask("test_retire", item=KEY, version=version, why="Ambiguous")["saved"] == "waits" and now(db)["state"] == "active"
    ask("test_sign", who="nuria", item=KEY, version=version + 1, decision="accept")
    assert now(db)["state"] == "retired"


# ---- A new question

NEW = {"asks": "Canto tempo teño para dicir que non quero renovar?", "market": "ES", "language": "gl", "card": CARD, "body": form(FOURTEEN), "examples": EXAMPLES}


def test_a_new_question_runs_once_somebody_else_accepts_it(db, ask):
    got = ask("test_new", **NEW)
    key = got["item"]
    assert key == f"{KEY}-2" and got["saved"] == "waits" and got["state"] == "proposed" and key not in {x["id"] for _, x in items.current(db, BANK)}
    ask("test_sign", item=key, version=1, decision="accept", status=403)
    assert ask("test_get", who="nuria", item=key)["waits"]["can"]
    ask("test_sign", who="nuria", item=key, version=1, decision="accept")
    kind, x = next((k, x) for k, x in items.current(db, BANK) if x["id"] == key)
    assert kind == "questions" and evaluate.of_question(correcting._about(db, BANK, kind, x)["c"], x, [{"kind": "topic", "topic": TOPIC}], "Tes catorce días", None) == []
    assert db.one("select 1 from phrase where company = %s and text = %s and state = 'kept'", BANK, NEW["asks"])
    db.run("delete from phrase where company = %s and text = %s", BANK, NEW["asks"])
    ask("test_new", status=400, **{**NEW, "asks": NEW["asks"].upper()})
    items.seed(db, BANK)
    assert key in {x["id"] for _, x in items.current(db, BANK)}


@pytest.mark.parametrize("change", [{"asks": ""}, {"asks": "x" * 301}, {"asks": "Son ana@example.com"}, {"market": "XX"}, {"market": None}, {"language": "xx"}, {"card": None}, {"card": "nothing"}, {"examples": EXAMPLES[:1]}, {"body": form("días")}])
def test_a_new_question_is_checked(ask, change):
    ask("test_new", status=400, **{**NEW, **change})


def test_only_quality_writes_questions(ask):
    ask("test_new", who="nuria", status=403, **NEW)


def test_where_a_new_question_begins(db, ask):
    start = ask("test_get", new=True, topic=TOPIC)
    assert start["start"]["topic"] == TOPIC and any(c["topic"] == TOPIC for c in start["cards"]) and start["may"]
    start = ask("test_get", new=True, item=KEY)["start"]
    assert (start["card"], start["market"], start["language"]) == (CARD, "ES", "gl")
    release = db.one("select id from release where company = %s and active", BANK)["id"]
    db.run("insert into conversation (id, space, release, session) values ('t-15', %s, %s, %s)", BANK, release, json.dumps({"market": "DE", "language": "de"}))
    db.run("insert into event (space, conversation, body) values (%s, 't-15', %s)", BANK, json.dumps({"kind": "said", "text": "Wie lange?"}))
    try:
        start = ask("test_get", new=True, conversation="t-15")["start"]
        assert (start["asks"], start["market"], start["language"]) == ("Wie lange?", "DE", "de")
        ask("test_get", who="nuria", new=True, conversation="t-15", status=403)
        ask("test_get", who="olga", company=SHOP, new=True, conversation="t-15", status=400)
    finally:
        db.run("delete from event where conversation = 't-15'")
        db.run("delete from conversation where id = 't-15'")


# ---- The AI, the small company and the test of the tests

def proposes(monkeypatch, form_):
    monkeypatch.setattr(correcting, "_asks", lambda model, prompt, given, shape: shape.model_validate(form_))


def test_the_ai_proposes_and_code_checks(db, ask, loose, monkeypatch):
    at = {"item": KEY, "body": OWN, "examples": EXAMPLES}
    proposes(monkeypatch, {"must": [{"figure": 14, "unit": "day"}, {"figure": 99, "unit": "day"}]})
    assert ask("test_propose", **at) == {"conditions": form(FOURTEEN)} and now(db)["version"] == loose      # 99 is not in the card
    proposes(monkeypatch, {"must": [{"words": ["prazo"]}]})
    ask("test_propose", status=400, **at)      # it does not look for the same
    ask("test_propose", who="nuria", status=403, **at)
    monkeypatch.delenv("ANTHROPIC_API_KEY")
    assert "is not set" in ask("test_propose", status=400, **at)["error"]


def test_the_small_company_opens_and_its_owners_do_the_work_of_quality(db, ask):
    tests = ask("test_list", who="olga", company=SHOP)
    assert tests["write"] and len(tests["tests"]) >= 5
    for t in tests["tests"]:
        ask("test_get", who="olga", company=SHOP, item=t["item"])
    page = ask("test_get", who="olga", company=SHOP, item="when-refunded-es-es")
    five = {"figure": 5, "unit": "working day", "words": True}
    got = ask("test_save", who="olga", company=SHOP, item="when-refunded-es-es", body=form(five), version=page["version"], why="x", read=[],
              examples=[{"text": "En cinco días hábiles", "good": True}, {"text": "En 5 días", "good": False}, {"text": "En 10 días hábiles", "good": False}])
    assert got["saved"] == "now"
    ask("test_get", who="olga", company=SHOP, new=True)


def test_every_test_opens(db, ask):
    for t in ask("test_list")["tests"]:
        page = ask("test_get", item=t["item"])
        assert page["item"] == t["item"] and (page["kind"] == "questions") == bool(page["conditions"]["must"] or page["conditions"]["must_not"] or page["may"]["form"])
        body = now(db, t["item"])["body"]
        assert not correcting.changes_fact(copy.deepcopy(body), {k: [correcting._condition(x) for x in page["conditions"][k]] for k in ("must", "must_not")}) or page["kind"] != "questions"
    ask("test_get", item="nothing", status=400)


def test_the_test_of_the_tests(db):
    """The examples that people saved with each test, with the program as it is now."""
    for r in db.all("select company, id, body, examples from test_item where current and state = 'active' and examples <> '[]'"):
        assert all(x["right"] for x in correcting.tried(r["body"], r["examples"])), (r["company"], r["id"])
