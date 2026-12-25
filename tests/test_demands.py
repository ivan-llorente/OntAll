"""The demands of the company on the work that is built: which version holds on a day, who reads them, the search, and bringing them from a file. No key."""
import datetime

import pytest

from desk import api, demands, people
from desk.errors import Mistake, NotAllowed
from demands import files
from demands.demand import Area, Demand, Refused, Text, Version, check

BANK, SHOP, TRY = "banco-alisio", "tienda-marejada", "demands-tests"
DAY = datetime.date(2026, 12, 25)
LEGAL = Area("legal", "Legal", "Ann")


def day(text):
    return datetime.date.fromisoformat(text)


def text(since="2026-10-01", title="Say why"):
    return Text(title, "Say it.", "They ask.", "Always.", day(since))


def demand(*versions, **more):
    return Demand("one", LEGAL, versions, **more)


# ---- The rules

def test_a_version_holds_until_the_day_of_the_next_one():
    first, second = Version(1, text(), day("2026-10-01")), Version(2, text("2027-01-01"), DAY)
    d = demand(first, second)
    assert (d.shown(DAY), d.coming(DAY), d.standing(DAY)) == (first, second, "in_force")
    assert (d.shown(day("2027-01-01")), d.coming(day("2027-01-01"))) == (second, None)


def test_one_that_has_not_begun_says_so_and_a_draft_is_nothing_to_read():
    coming, draft = Version(1, text("2027-01-01"), DAY), Version(2, text(), DAY, draft=True)
    assert demand(coming, draft).standing(DAY) == "coming" and demand(coming, draft).shown(DAY) is coming
    assert demand(draft).shown(DAY) is None


def test_it_is_retired_from_its_day_and_not_before():
    d = demand(Version(1, text(), DAY), retired_on=DAY)
    assert (d.standing(DAY - datetime.timedelta(1)), d.standing(DAY)) == ("in_force", "retired")


def test_a_change_is_said_for_a_few_days_and_the_first_version_is_no_change():
    first, second = Version(1, text(), day("2026-10-01")), Version(2, text("2026-12-20"), day("2026-12-18"))
    assert demand(first).changed(day("2026-10-01")) is None
    assert demand(first, second).changed(DAY) == day("2026-12-20")
    assert demand(first, second).changed(day("2026-12-28")) is None


def test_a_file_adds_a_version_writes_over_a_draft_and_never_touches_what_somebody_approved():
    first = Version(1, text(), DAY)
    assert demand(first).rewritten(text(), False, DAY) is None
    assert demand(first).rewritten(text(title="Another"), False, DAY).number == 2
    assert demand(Version(1, text(), DAY, draft=True)).rewritten(text(), False, DAY).number == 1
    with pytest.raises(Refused, match="somebody has approved it"):
        demand(Version(1, text(), DAY, approved_by="ann", approved=DAY)).rewritten(text(title="Another"), False, DAY)


@pytest.mark.parametrize("wrong", [{"replaced_by": "two"}, {"retired_on": DAY, "replaced_by": "one"}, {"retired_on": DAY, "replaced_by": "nobody"}])
def test_only_another_published_demand_takes_the_place_of_a_retired_one(wrong):
    with pytest.raises(Refused):
        check([demand(Version(1, text(), DAY), **wrong)])


# ---- The file

GOOD = {"id": "one", "area": "legal", "title": "Say why", "asks": "Say it.", "why": "They ask.", "applies_when": "Always.", "since": day("2026-10-01")}


@pytest.mark.parametrize("wrong", [{"since": "soon"}, {"why": ""}, {"area": "nobody"}, {"aproved_by": "ann"}, {"draft": "no"}])
def test_what_is_not_well_written_does_not_come_in(wrong):
    with pytest.raises(Refused):
        files.read({"areas": [{"id": "legal", "name": "Legal"}], "demands": [{**GOOD, **wrong}]})


def test_a_field_that_is_missing_or_a_demand_written_twice_is_said():
    areas = [{"id": "legal", "name": "Legal"}]
    with pytest.raises(Refused, match="why"):
        files.read({"areas": areas, "demands": [{k: v for k, v in GOOD.items() if k != "why"}]})
    with pytest.raises(Refused, match="twice"):
        files.read({"areas": areas, "demands": [GOOD, GOOD]})


# ---- What is kept, and what each one reads

@pytest.fixture
def bank(db, monkeypatch):
    """Brings the demands of a file to a company of the tests' own, and asks for them on a day."""
    monkeypatch.setattr(people, "clock", lambda: DAY)
    now = {"file": demands.read(BANK, "demands")}
    monkeypatch.setattr(demands, "read", lambda company, name, missing=None: now["file"])

    class Bank:
        def bring(self, change=lambda every: None):
            now["file"] = {**now["file"], "demands": [dict(d) for d in now["file"]["demands"]]}
            change({d["id"]: d for d in now["file"]["demands"]})
            return demands.seed(db, TRY)

        def ask(self, name, **given):
            return demands.CALLS[f"demand_{name}"](db, TRY, people.employee(db, TRY, "jon", "Jon"), given)
    clean = "delete from demand_version where company = %s", "delete from demand where company = %s", "delete from demand_area where company = %s"
    for sql in clean:
        db.run(sql, TRY)
    yield Bank()
    for sql in clean:
        db.run(sql, TRY)


def ids(found):
    return {a["name"]: [d["id"] for d in a["demands"]] for a in found["areas"]}


def test_the_demands_of_each_area_are_together(bank):
    bank.bring()
    found = ids(bank.ask("list"))
    assert found["Data Protection"] == ["a-date-to-delete", "invented-customers-in-tests"]
    assert (len(found), sum(map(len, found.values()))) == (4, 6)


def test_a_word_finds_the_demand_that_has_it_and_marks_it(bank):
    bank.bring()
    found = bank.ask("list", words="notices")
    assert ids(found) == {"Security": ["no-card-number-in-notices"]}
    assert found["areas"][0]["demands"][0]["title"][1] == "notice"
    assert bank.ask("list", words="countdown")["areas"][0]["demands"][0]["where"][1] == "countdown"      # it is not in the title, so it says where
    assert ids(bank.ask("list", words="trust & safety")) == {"Trust & Safety": ["nobody-is-hurried"]}
    for typed in ("nothing-like-this", "the", "'); drop"):
        assert not bank.ask("list", words=typed)["areas"]


def test_a_retired_one_is_found_by_its_name_with_its_day(bank):
    bank.bring()
    found = bank.ask("list", words="A notice shows at most the last four figures of a card")
    assert [(d["id"], d["standing"], d["retired_on"]) for d in found["retired"]] == [("last-four-figures-in-notices", "retired", "14 October")]
    assert "last-four-figures-in-notices" not in str(ids(bank.ask("list")))


def test_nobody_reads_a_draft_or_is_told_that_it_exists(bank):
    bank.bring()
    assert "offers-say-why" not in str(bank.ask("list")) and "offers-say-why" not in str(bank.ask("list", words="offer"))
    with pytest.raises(Mistake) as draft:
        bank.ask("get", id="offers-say-why")
    with pytest.raises(Mistake) as nothing:
        bank.ask("get", id="nothing")
    assert str(draft.value) == str(nothing.value) == "There is no such demand."


def test_a_demand_says_what_it_asks_why_when_and_who_answers(bank):
    bank.bring()
    d = bank.ask("get", id="no-offers-after-a-no")
    assert d["title"] == "A customer who has said no to personal offers gets none" and "same offers as everybody else" in d["asks"]
    assert "what a customer pays" in d["applies_when"] and "Saying no" in d["why"]
    assert (d["area"], d["version"], d["since"]) == ({"name": "Legal", "ask": "Irene Campos"}, 1, "2 November")
    assert (d["approved"], d["approved_by"]) == (False, None)
    assert bank.ask("get", id="nobody-is-hurried")["area"]["ask"] is None


def test_an_old_link_leads_to_the_one_that_replaces_it(bank):
    bank.bring()
    d = bank.ask("get", id="last-four-figures-in-notices")
    assert (d["standing"], d["retired_on"], d["replaced_by"]["id"]) == ("retired", "14 October", "no-card-number-in-notices")


def test_one_that_somebody_has_approved_says_who(db, bank):
    bank.bring()
    db.run("update demand_version set approved_by = 'ann', approved_at = '2026-12-01' where company = %s and demand = 'nobody-is-hurried'", TRY)
    d = bank.ask("get", id="nobody-is-hurried")
    assert (d["approved"], d["approved_by"], d["approved_on"]) == (True, "ann", "1 December")
    with pytest.raises(ValueError, match="somebody has approved it"):
        bank.bring(lambda every: every["nobody-is-hurried"].update(asks="Something else."))
    assert bank.ask("get", id="nobody-is-hurried")["asks"].startswith("Use no countdown")


def test_bringing_the_same_file_again_changes_nothing_and_another_text_is_another_version(db, bank):
    assert bank.bring() == 8 and bank.bring() == 0
    assert bank.bring(lambda every: every["a-date-to-delete"].update(asks="Say when.", since=DAY)) == 1
    d = bank.ask("get", id="a-date-to-delete")
    assert (d["version"], d["asks"], d["changed"]) == (2, "Say when.", "today")
    assert db.one("select asks from demand_version where company = %s and demand = 'a-date-to-delete' and version = 1", TRY)["asks"].startswith("Say, before")
    assert bank.bring(lambda every: every["offers-say-why"].update(draft=False)) == 1      # the draft is published, and there was no other version
    assert bank.ask("get", id="offers-say-why")["version"] == 1


def test_a_file_with_something_wrong_changes_nothing(bank):
    bank.bring()
    before = bank.ask("list")
    with pytest.raises(ValueError):
        bank.bring(lambda every: (every["a-date-to-delete"].update(title="Another"), every["last-four-figures-in-notices"].update(replaced_by="offers-say-why")))
    assert bank.ask("list") == before


def test_a_company_without_demands_says_it(db):
    found = demands.CALLS["demand_list"](db, SHOP, people.employee(db, SHOP, "jon", "Jon"), {})
    assert found["none"] and not found["areas"]


def test_everybody_who_works_there_may_ask_and_somebody_suspended_may_not(db):
    assert set(demands.CALLS) <= api.EVERYBODY
    gone = people.Person(BANK, "ann", "Ann", False, None, None, ())
    for call in demands.CALLS.values():
        with pytest.raises(NotAllowed):
            call(db, BANK, gone, {"id": "nobody-is-hurried"})
