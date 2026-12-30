"""When there are people in a team, and deadlines in working days. No key."""
import copy
import datetime
import zoneinfo

import pytest

from assistant import hours, loading
from assistant.knowledge import Company
from assistant.loading import FOLDER, check

BANK, SPAIN = "banco-de-pruebas", zoneinfo.ZoneInfo("Europe/Madrid")


def at(text, zone=SPAIN):
    return datetime.datetime.fromisoformat(text).replace(tzinfo=zone)


@pytest.fixture
def when(companies):
    def ask(text, department="savings", market="ES", zone=SPAIN):
        w = hours.when(companies[BANK], department, market, at(text, zone))
        there = w.get("until") or w.get("opens")
        return w["open"], there and there.astimezone(zone).strftime("%a %d %b %H:%M"), w.get("days")
    return ask


def test_at_night_it_opens_the_next_working_day(when):
    assert when("2026-12-23T23:00") == (False, "Thu 24 Dec 09:00", 1)
    assert when("2026-12-25T12:00") == (False, "Mon 28 Dec 09:00", 3)      # a public holiday and then a weekend
    assert when("2026-12-23T08:59") == (False, "Wed 23 Dec 09:00", 0)
    assert when("2026-12-23T09:00") == (True, "Wed 23 Dec 18:00", None)
    assert when("2026-12-23T18:00")[0] is False      # the last minute is not one more


def test_the_day_that_the_hour_changes(when, companies):
    assert when("2026-03-27T19:00") == (False, "Mon 30 Mar 09:00", 3) and when("2026-10-23T19:00") == (False, "Mon 26 Oct 09:00", 3)
    company = companies[BANK]
    before, after = (hours.when(company, "savings", "ES", at(x)) for x in ("2026-03-27T08:00", "2026-03-30T08:00"))
    assert (before["opens"].hour, after["opens"].hour) == (8, 7)      # nine there is not the same moment
    before, after = (hours.when(company, "savings", "ES", at(x)) for x in ("2026-10-23T08:00", "2026-10-26T08:00"))
    assert (before["opens"].hour, after["opens"].hour) == (7, 8)
    # from the evening before, the night lasts an hour less and an hour more
    for day, length in (("2026-03-28", 23), ("2026-10-24", 25)):
        noon = at(f"{day}T12:00").astimezone(datetime.UTC)
        opens = hours._moment(datetime.date.fromisoformat(day) + datetime.timedelta(1), 12 * 60, SPAIN)
        assert (opens - noon) == datetime.timedelta(hours=length)


def test_each_country_has_its_own_clock_and_holidays(when):
    assert when("2026-12-08T10:00")[0] is False                                   # only a holiday in some countries
    assert when("2026-12-08T10:00", market="DE", zone=zoneinfo.ZoneInfo("Europe/Berlin"))[0] is True
    assert when("2026-12-16T17:30", market="PT")[0] is True and when("2026-12-16T18:30", market="PT")[0] is True and when("2026-12-16T18:30")[0] is False       # an hour less in Lisbon


def test_a_team_that_never_closes(companies):
    company = companies[BANK]
    assert hours.when(company, "security", "ES", at("2026-12-25T03:00")) == {"open": True, "always": True, "until": None, "zone": None}
    assert hours.when(company, "security", None, at("2026-12-25T03:00"))["open"] and hours.when(company, "savings", None, at("2026-12-16T12:00")) == {"open": None}
    assert hours.there(company, "ES", at("2026-12-25T03:00")) == ["security"]


def test_what_is_not_known_is_not_guessed(companies, monkeypatch):
    company = companies[BANK]
    assert hours.when(company, "savings", "ES", at("2031-06-04T12:00")) == {"open": None}       # nobody has written the holidays of that year
    assert hours.when(company, "security", "ES", at("2031-06-04T12:00"))["open"]                # and for this team they do not matter
    assert hours.after("ES", datetime.date(2027, 12, 30), 5, "working_days") is None
    monkeypatch.setattr(hours, "zone", lambda company, market: None)
    assert hours.when(company, "savings", "ES", at("2026-12-16T12:00")) == {"open": None}


def test_deadlines():
    day = datetime.date
    assert hours.after("ES", day(2026, 12, 23), 15, "working_days") == day(2027, 1, 18)      # without 25 December, 1 and 6 January
    assert hours.after("ES", day(2027, 1, 31), 1, "months") == day(2027, 2, 28) and hours.after("ES", day(2028, 2, 29), 1, "years") == day(2029, 2, 28)
    assert hours.after("ES", day(2026, 12, 23), 15, "days") == day(2027, 1, 7)


def test_the_sentence_is_written_from_the_hours(companies):
    week = {"days": check.DAYS[:5], "from": "9:00", "to": "18:00"}
    assert check.hours_text([week]) == "Working days, 9:00 to 18:00 local time"
    assert companies[BANK].group("ES", "customer", "department")["savings"]["human_hours"] == check.hours_text([week])
    assert check.hours_text([{**week, "days": ["sat", "mon"]}]) == "Monday and Saturday, 9:00 to 18:00 local time, except public holidays"
    assert check.hours_text([{"days": check.DAYS, "from": "0:00", "to": "24:00", "holidays": True}]) == "24 hours"
    assert not check.always_open([{"days": check.DAYS, "from": "0:00", "to": "24:00"}])


@pytest.mark.parametrize("wrong", [[], "9 to 18", [{"days": ["mon"], "from": "18:00", "to": "9:00"}], [{"days": ["lunes"], "from": "9:00", "to": "18:00"}], [{"days": ["mon"], "from": "9", "to": "18:00"}],
                                   [{"days": ["mon", "mon"], "from": "9:00", "to": "18:00"}], [{"days": ["mon"], "from": "9:00", "to": "25:00"}], [{"days": ["mon"], "from": "9:00", "to": "18:00", "until": 3}]])
def test_wrong_hours_are_not_loaded(wrong):
    documents, cards = loading.from_files(BANK)
    cards["department"]["savings"]["opening"] = wrong
    assert any("savings" in e and "opening" in e for e in loading.check_all(documents, cards))


def test_every_country_has_its_holidays_and_its_zone(companies):
    for path in (FOLDER / "holidays").glob("*.yaml"):
        for market, days in check.read(path).items():
            assert len(days) >= 7 and len(set(days)) == len(days) and all(d.year == int(path.stem) for d in days), (path, market)
    for name, company in companies.items():
        for market in company.info["markets"]:
            assert hours.zone(name, market) and hours.Holidays(market).known(datetime.date(2026, 1, 1)) and hours.Holidays(market).known(datetime.date(2027, 1, 1))


def test_cards_from_before_have_no_hours(db):
    documents, cards = loading.from_files(BANK)
    del documents["model"]["types"]["department"]["fields"]["opening"]
    documents["model"]["types"]["department"]["optional"].remove("opening")
    old = copy.deepcopy(cards)
    old["department"] = {k: {f: v for f, v in d.items() if f != "roles"} for k, d in old["department"].items() if check.attends(d)}
    for kind in ("incident", "role", "review"):
        old[kind] = {}
    for d in old["department"].values():
        d["human_hours"] = check.hours_text(d.pop("opening"))
        for own in d.get("by_market", {}).values():
            if "opening" in own:
                own["human_hours"] = check.hours_text(own.pop("opening"))
    release = loading.build(db, BANK, documents, old, note="tests")
    try:
        assert hours.when(Company(db, BANK, release), "savings", "ES", at("2026-12-16T12:00")) == {"open": None}
    finally:
        db.run("delete from release where id = %s", release)
