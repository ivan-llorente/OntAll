"""Changing the settings from their page: who proposes, who signs, what is refused and when it counts. No key."""
import json
import pathlib
import re

import pytest
from test_drafts import FEE
from test_signing import desk, sent  # noqa: F401

from assistant import loading
from assistant.settings import SETTINGS, setting
from desk import api, people, settings

BANK, SHOP = "banco-de-pruebas", "tienda-marejada"
HIGH, COUNTRY, POLICY = "signatures.content.high", "signatures.country", "signatures.policy"


@pytest.fixture
def ask(db, published):
    """What the page can ask: ask("setting_ask", "andres", changes={...}, reason="..."). At the end nothing of it stays."""
    last = {t: db.one(f"select coalesce(max(id), 0) as n from {t}")["n"] for t in ("setting_request", "permission")}
    waiting = [r["id"] for r in db.all("update setting_request set state = 'withdrawn' where state = 'pending' returning id")]

    def call(name, who, status=200, company=BANK, **given):
        got, reply = api.answer(db, name, who, json.dumps({"company": company, **given}))
        assert got == status, reply
        return reply
    yield call
    db.run("delete from setting_request where id > %s", last["setting_request"])
    db.run("delete from permission where id > %s", last["permission"])
    db.run("update setting_request set state = 'pending' where id = any(%s)", waiting)
    db.run("update person set active = true")


def away(db, *names, company=BANK):
    db.run("update person set active = false where company = %s and id = any(%s)", company, list(names))


def propose(ask, changes, who="andres", company=BANK, reason="We have grown"):
    return ask("setting_ask", who, company=company, changes=changes, reason=reason)["pending"][-1]


def change(ask, changes, company=BANK, who="andres", signs="birgit"):
    return ask("setting_decide", signs, company=company, id=propose(ask, changes, who, company)["id"], decision="approve")


def shown(page, key):
    return next(s for g in page["groups"] for s in g["settings"] if s["key"] == key)


def test_the_page_shows_every_setting_once_with_the_one_in_force(ask):
    page = ask("settings_get", "andres")
    assert sorted(s["key"] for g in page["groups"] for s in g["settings"]) == sorted(SETTINGS) and [g["name"] for g in page["groups"]] == ["Signatures", "Tests", "Content over time", "Data"]
    for g in page["groups"]:
        for s in g["settings"]:
            assert [c["value"] for c in s["choices"] if c["now"]] == [SETTINGS[s["key"]].starts] and s["starts"] is None
    assert page["can"] and page["pending"] == []


def test_not_used_yet_is_said_of_those_that_nothing_asks_for():
    root = pathlib.Path(settings.__file__).parent.parent
    code = "".join(f.read_text(encoding="utf-8") for f in [*root.glob("*.py"), *root.glob("assistant/*.py"), *root.glob("desk/*.py")] if f.name != "settings.py")
    asked = set(re.findall(r'setting\([^()]*, "([a-z_.]+)"', code)) | {key for key in SETTINGS if key.startswith("signatures.") and (f'"{key}"' in code or key.startswith("signatures.content.") and 'f"signatures.content.{level}"' in code)}
    assert {key for key, s in SETTINGS.items() if s.used} == asked


# ---- Proposing and signing

def test_a_change_waits_until_another_person_signs_it_and_then_counts_at_once(db, ask):
    asked = propose(ask, {HIGH: 3})
    assert (asked["title"], asked["signers"]["of"], asked["mine"], asked["can"]) == ("High risk change: from «1» to «3»", "Birgit Lang", True, False)
    assert asked["changes"][0]["says"] == "The owner of the piece, the reviewer of the affected country and Risk and compliance will have to sign."
    assert setting(db, BANK, HIGH) == 1 and shown(ask("settings_get", "lena"), HIGH)["waits"] == asked["id"]
    page = ask("setting_decide", "birgit", id=asked["id"], decision="approve")
    assert setting(db, BANK, HIGH) == 3 and page["pending"] == []
    assert shown(page, HIGH)["starts"] == "1" and shown(page, HIGH)["waits"] is None
    last = page["history"][0]
    assert (last["reason"], last["by"], last["signed_by"]) == ("We have grown", "Andrés Vidal", "Birgit Lang") and last["changes"] == [{"key": HIGH, "name": "High risk change", "from": "1", "to": "3", "before": 1, "back": True}]
    assert setting(db, SHOP, HIGH) == 1      # the other company stays as it was


def test_whoever_asks_never_signs(db, ask):
    asked = propose(ask, {HIGH: 2})
    assert "somebody else signs" in ask("setting_decide", "andres", 403, id=asked["id"], decision="approve")["error"]
    assert "somebody else signs" in ask("setting_decide", "andres", 403, id=asked["id"], decision="reject", reason="No")["error"]
    assert setting(db, BANK, HIGH) == 1


@pytest.mark.parametrize("who", ["lena", "marta", "paula", "claire", "iker"])      # Paula is of Risk only in Portugal, and a setting is of every country
def test_the_others_read_and_change_nothing(db, ask, who):
    page = ask("settings_get", who)
    assert not page["can"]
    for name in ("setting_preview", "setting_ask"):
        assert ask(name, who, 403, changes={HIGH: 2}, reason="Because")["error"] == "You can read the settings. Risk and compliance changes them."
    asked = propose(ask, {HIGH: 2})
    ask("setting_decide", who, 403, id=asked["id"], decision="approve")
    ask("setting_withdraw", who, 403, id=asked["id"])
    assert setting(db, BANK, HIGH) == 1 and not ask("settings_get", who)["pending"][0]["can"]


def test_several_changes_are_signed_or_rejected_together(db, ask):
    asked = propose(ask, {HIGH: 2, "tests.repeat_failure": 10})
    assert asked["title"] == "High risk change: from «1» to «2», and 1 more"
    ask("setting_decide", "birgit", id=asked["id"], decision="reject", reason="Not now")
    assert (setting(db, BANK, HIGH), setting(db, BANK, "tests.repeat_failure")) == (1, 5)
    change(ask, {HIGH: 2, "tests.repeat_failure": 10})
    assert (setting(db, BANK, HIGH), setting(db, BANK, "tests.repeat_failure")) == (2, 10)


def test_one_wrong_change_stops_all_of_them(db, ask):
    for wrong in ({HIGH: 4}, {HIGH: "2"}, {HIGH: True}, {"signatures.other": 2}, {"tests.repeat_failure": 5}):      # not a choice, not a setting, or already so
        for name in ("setting_preview", "setting_ask"):
            assert ask(name, "andres", 400, changes={"review.high": 12, **wrong}, reason="Because")["field"] == "changes"
    for wrong in (None, {}, [HIGH], "x"):
        ask("setting_ask", "andres", 400, changes=wrong, reason="Because")
    assert ask("settings_get", "andres")["pending"] == [] and setting(db, BANK, "review.high") == 6


def test_a_reason_is_compulsory_to_ask_and_to_reject(ask):
    assert ask("setting_ask", "andres", 400, changes={HIGH: 2}, reason="  ")["field"] == "reason"
    asked = propose(ask, {HIGH: 2})
    assert ask("setting_decide", "birgit", 400, id=asked["id"], decision="reject")["field"] == "reason"
    ask("setting_decide", "birgit", 400, id=asked["id"], decision="perhaps")


def test_a_setting_is_only_in_one_change_that_waits(ask):
    propose(ask, {HIGH: 2})
    assert ask("setting_ask", "birgit", 409, changes={HIGH: 3, "review.high": 3}, reason="More")["error"] == "A change of “High risk change” already waits for a signature. Andrés Vidal asked for it."
    propose(ask, {"review.high": 3}, "birgit")
    assert len(ask("settings_get", "andres")["pending"]) == 2


def test_what_is_decided_is_not_decided_again(ask):
    asked = propose(ask, {HIGH: 2})
    ask("setting_withdraw", "andres", id=asked["id"])
    assert ask("setting_decide", "birgit", 409, id=asked["id"], decision="approve")["error"] == "Andrés Vidal has withdrawn it."
    asked = propose(ask, {HIGH: 2})
    ask("setting_decide", "birgit", id=asked["id"], decision="approve")
    assert ask("setting_withdraw", "andres", 409, id=asked["id"])["error"] == "Birgit Lang has already approved it." and ask("setting_decide", "birgit", 409, id=asked["id"], decision="approve")["error"] == "You have already approved it."
    ask("setting_decide", "bea", 400, SHOP, id=asked["id"], decision="approve")      # the other company has no such request


def test_everything_is_in_the_record(db, ask):
    last = db.one("select coalesce(max(id), 0) as n from record")["n"]
    change(ask, {HIGH: 2})
    ask("setting_withdraw", "andres", id=propose(ask, {HIGH: 3})["id"])
    rows = db.all("select person, what, about_kind from record where id > %s order by id", last)
    assert [(r["person"], r["what"]) for r in rows] == [("andres", "asked for a change of settings"), ("birgit", "signed a change of settings"), ("andres", "asked for a change of settings"), ("andres", "withdrew a change of settings")]


# ---- Going back

def test_going_back_is_one_more_proposal(db, ask):
    change(ask, {HIGH: 3})
    earlier = ask("settings_get", "birgit")["history"][0]["changes"][0]
    assert earlier["back"]
    propose(ask, {HIGH: earlier["before"]}, "birgit")
    assert setting(db, BANK, HIGH) == 3      # it changes nothing by itself
    page = ask("setting_decide", "andres", id=ask("settings_get", "andres")["pending"][0]["id"], decision="approve")
    assert setting(db, BANK, HIGH) == 1 and [r["changes"][0]["back"] for r in page["history"][:2]] == [True, False]


# ---- Enough people

def test_three_signatures_need_three_people_in_every_department(db, ask):
    give = lambda person, key, departments=(): db.run("insert into permission (company, person, key, departments, given_by) values (%s, %s, %s, %s, 'tests')", BANK, person, key, list(departments))  # noqa: E731
    rest = ["accounts", "cards", "customer-care", "payments", "savings", "security"]
    give("marta", "owner", rest); give("luis", "owner", rest); give("andres", "owner", ["lending"]); give("julien", "market")  # noqa: E702
    away(db, "birgit", "joana", "paula", "elena", "karl", "diego")      # one person for all the countries, and one of Risk
    assert ask("setting_preview", "andres", changes={HIGH: 2})["problems"] == []
    away(db, "alba")      # in Lending, Andrés is now the only owner, and also Risk
    says = "In Lending there are only two people who can sign. Three are needed."
    assert ask("setting_preview", "andres", changes={HIGH: 3})["problems"] == [says]
    assert ask("setting_ask", "andres", 400, changes={HIGH: 3}, reason="More eyes")["error"] == says and ask("settings_get", "andres")["pending"] == []


def test_a_country_that_nobody_reviews_is_said(db, ask):
    away(db, "karl", "julien")
    assert ask("setting_preview", "andres", changes={COUNTRY: 2})["problems"] == ["In every department nobody can sign for Germany."]


def test_the_people_are_counted_again_when_it_is_signed(db, ask):
    asked = propose(ask, {COUNTRY: 2})
    away(db, "karl", "julien")
    assert "cannot be approved now" in ask("setting_decide", "birgit", 400, id=asked["id"], decision="approve")["error"] and setting(db, BANK, COUNTRY) == 1


def test_asking_for_fewer_is_always_possible(db, ask):
    change(ask, {COUNTRY: 3})
    away(db, "karl", "julien")
    assert ask("setting_preview", "andres", changes={COUNTRY: 2})["problems"] == []


def test_it_warns_about_whoever_cannot_be_missing(db, ask):
    assert ask("setting_preview", "andres", changes={HIGH: 3})["careful"] is None
    assert ask("setting_preview", "andres", changes={"signatures.autonomy": 2})["careful"] is None      # Risk signs in the place of the only owner of the actions
    away(db, "birgit", "paula")
    assert "Rui Antunes" in ask("setting_preview", "andres", changes={"signatures.autonomy": 2})["careful"]


def test_with_one_person_in_risk_an_owner_signs(db, ask):
    page = ask("settings_get", "bea", company=SHOP)
    assert page["signers"]["of"] == "an owner" and "an owner signs" in page["signers"]["why"]
    asked = propose(ask, {"review.high": 3}, "bea", SHOP)
    ask("setting_decide", "sofia", 403, SHOP, id=asked["id"], decision="approve")
    ask("setting_decide", "olga", company=SHOP, id=asked["id"], decision="approve")
    assert setting(db, SHOP, "review.high") == 3 and setting(db, BANK, "review.high") == 6
    ask("setting_decide", "marta", 403, id=propose(ask, {"review.high": 3})["id"], decision="approve")      # where Risk has two people, an owner does not


def test_without_anybody_to_sign_it_cannot_be_asked_for(db, ask):
    away(db, "olga", "tomas", company=SHOP)
    assert "Nobody else can sign it" in ask("setting_ask", "bea", 400, SHOP, changes={"review.high": 3}, reason="Sooner")["error"]


# ---- When it counts

def test_changing_the_settings_always_needs_one_signature(db, ask):
    change(ask, {HIGH: 3, POLICY: 3})
    change(ask, {HIGH: 1}, who="birgit", signs="andres")
    assert setting(db, BANK, HIGH) == 1


def test_what_waits_keeps_the_earlier_rule(db, desk, ask):  # noqa: F811
    first = sent(desk, FEE)
    change(ask, {f"signatures.content.{level}": 2 for level in ("low", "medium", "high")})
    count = lambda draft: db.one("select count(*) as n from signature_needed n join signature_request r on r.id = n.request where r.draft = %s and r.ended is null", draft.id)["n"]  # noqa: E731
    assert count(first) == 1
    first.ask("withdraw", "marta")
    first.ask("ask", "marta", reason="Again")
    assert count(first) == 2


def test_another_release_leaves_the_settings_as_they_are(db, ask):
    change(ask, {"review.medium": 24}, SHOP, "bea", "olga")
    loading.load(db, SHOP, "tests", replace=True)
    assert setting(db, SHOP, "review.medium") == 24


def test_if_the_starting_value_changes_meanwhile_it_is_asked_for_again(db, ask, monkeypatch):
    asked = propose(ask, {"trace.days": 365})
    monkeypatch.setattr(settings.rules, "of_file", lambda company: {"trace.days": 30})
    assert "is now «30», not «90»" in ask("setting_decide", "birgit", 409, id=asked["id"], decision="approve")["error"]


def test_what_deletes_data_is_confirmed_with_the_number(db, ask, monkeypatch):
    monkeypatch.setattr(settings, "_deletes", lambda db, company, key, was, value: 412 if key == "trace.days" and value < was else None)
    asked = propose(ask, {"trace.days": 30})
    text = "Values older than 30 days will be deleted: 412 decisions. They cannot be recovered."
    assert text in asked["changes"][0]["says"]
    assert ask("setting_decide", "birgit", id=asked["id"], decision="approve") == {"sure": text} and setting(db, BANK, "trace.days") == 90
    ask("setting_decide", "birgit", id=asked["id"], decision="approve", sure=True)
    assert setting(db, BANK, "trace.days") == 30


def test_every_choice_says_what_it_does(db):
    staff = people.staff(db, BANK)
    for key, s in SETTINGS.items():
        for value, _ in s.choices:
            assert re.fullmatch(r"[A-Z].+\.", settings._effect(key, s.starts, value, staff))


# ---- In the inbox

def test_it_waits_in_the_inbox_of_whoever_signs(ask):
    asked = propose(ask, {HIGH: 2})
    row = next(r for r in ask("inbox_list", "birgit")["sign"] if r.get("what") == "setting")
    assert (row["id"], row["title"], row["by"], row["signers"]) == (asked["id"], asked["title"], "Andrés Vidal", [{"who": ["You"], "signed": None}])
    of = lambda who, tab, **filters: [r["id"] for r in ask("inbox_list", who, **filters)[tab] if r.get("what") == "setting"]  # noqa: E731
    assert of("andres", "sent") == of("birgit", "sign", kind="setting") == of("birgit", "sign", market="PT") == [asked["id"]] and of("marta", "sign") == of("birgit", "sign", kind="article") == []
    ask("setting_decide", "birgit", id=asked["id"], decision="reject", reason="Too slow")
    back = next(r for r in ask("inbox_list", "andres")["back"] if r.get("what") == "setting")
    assert (back["reason"], back["by"], of("birgit", "sign")) == ("Too slow", "Birgit Lang", [])
