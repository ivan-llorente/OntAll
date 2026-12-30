"""The settings: their starting values, the file of each company and the changes signed in the console. No key."""
import json
import shutil
import sys
import uuid

import psycopg
import pytest

import load
from assistant import loading, settings
from assistant.db import as_jsonb
from assistant.settings import SETTINGS, setting

BANK, SHOP = "banco-alisio", "tienda-marejada"
STARTS = {      # the table of the spec
    "signatures.content.low": 1, "signatures.content.medium": 1, "signatures.content.high": 1, "signatures.country": 1, "signatures.policy": 1,
    "signatures.autonomy": 1, "tests.repeat_failure": 5, "tests.repeat_check": 3, "tests.critical_blocks": True, "tests.hide_reserved": True,
    "rehearsal.starts": "itself", "rehearsal.rounds": 3, "rehearsal.cap": 25,
    "review.high": 6, "review.medium": 12, "review.when_expired": "stop", "unsourced_figure": "same sentence", "disagree.ai": True, "disagree.candidates": 10, "disagree.within": "company", "policies.country_may_tighten": True,
    "due": {"high": 1, "medium": 2, "low": 5}, "trace.keep_values": True, "trace.days": 90}


@pytest.fixture
def files(tmp_path, monkeypatch):
    """A copy of settings.yaml where each test writes: files(company, "key: value")."""
    path = tmp_path / "settings.yaml"
    shutil.copy(loading.FOLDER / "settings.yaml", path)
    monkeypatch.setattr(settings, "FOLDER", tmp_path)

    def write(company, *lines):
        own = "".join(f"    {line}\n" for line in lines)
        path.write_text(path.read_text(encoding="utf-8").replace(f"{company}:\n", f"{company}:\n  settings:\n{own}", 1), encoding="utf-8")
    return write


@pytest.fixture
def ask(db):
    """Writes a request, as the console will: ask(company, {key: value}, state). It is deleted at the end."""
    made = []

    def write(company, changes, state="active", author="andres", signed_by="birgit"):
        signed = state in ("active", "rejected")
        with db.tx() as c:
            request = c.execute("""insert into setting_request (company, reason, author, state, signed_by, signed_at)
                                   values (%s, 'tests', %s, %s, %s, case when %s then now() end) returning id""",
                                (company, author, state, signed_by if signed else None, signed)).fetchone()["id"]
            for key, value in changes.items():
                c.execute("insert into setting_change values (%s, %s, %s, %s)", (request, key, as_jsonb(SETTINGS[key].starts), as_jsonb(value)))
        made.append(request)
        return request
    yield write
    db.run("delete from setting_request where id = any(%s)", made)


@pytest.fixture
def two():
    """Two companies that nobody else uses, so what was signed in this database does not count."""
    return f"test-{uuid.uuid4().hex}", f"test-{uuid.uuid4().hex}"


def same(a, b):
    return json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)     # for Python, 1 and True are equal


def test_each_setting_starts_at_the_value_of_the_table(db, two):
    assert list(SETTINGS) == list(STARTS)
    for key, value in STARTS.items():
        assert same(setting(db, two[0], key), value)


@pytest.mark.parametrize("company", [BANK, SHOP])
def test_the_companies_of_the_repository_change_no_starting_value(company):
    assert all(same(settings.starting(company, key), value) for key, value in STARTS.items())


def test_every_starting_value_is_one_of_its_choices():
    for key, s in SETTINGS.items():
        assert settings.checked(key, s.starts) == s.starts
        assert s.name and all(label for _, label in s.choices)


def test_the_file_wins_over_the_code_and_what_is_signed_over_both(db, files, ask, two):
    path = settings.FOLDER / "settings.yaml"
    path.write_text(path.read_text(encoding="utf-8") + f"{two[0]}:\n", encoding="utf-8")
    files(two[0], "trace.days: 30", "due: {low: 10, high: 2, medium: 5}")
    assert setting(db, two[0], "trace.days") == 30
    assert setting(db, two[0], "due") == {"high": 2, "medium": 5, "low": 10}
    assert setting(db, two[0], "review.high") == 6       # the rest stay as they were
    ask(two[0], {"trace.days": 365})
    assert setting(db, two[0], "trace.days") == 365
    assert settings.starting(two[0], "trace.days") == 30


@pytest.mark.parametrize("state", ["pending", "rejected", "withdrawn"])
def test_only_a_signed_change_counts(db, ask, two, state):
    ask(two[0], {"signatures.content.high": 2})
    ask(two[0], {"signatures.content.high": 3}, state)
    assert setting(db, two[0], "signatures.content.high") == 2


def test_a_signed_change_counts_at_once_with_all_that_goes_in_it(db, ask, two):
    request = ask(two[0], {"signatures.policy": 2, "trace.keep_values": False}, "pending")
    assert (setting(db, two[0], "signatures.policy"), setting(db, two[0], "trace.keep_values")) == (1, True)
    db.run("update setting_request set state = 'active', signed_by = 'birgit', signed_at = now() where id = %s", request)
    assert (setting(db, two[0], "signatures.policy"), setting(db, two[0], "trace.keep_values")) == (2, False)
    ask(two[0], {"signatures.policy": 1})      # going back is one more change
    assert (setting(db, two[0], "signatures.policy"), setting(db, two[0], "trace.keep_values")) == (1, False)


def test_changing_one_company_does_not_change_the_other(db, ask, two):
    ask(two[0], {"tests.repeat_failure": 10})
    assert (setting(db, two[0], "tests.repeat_failure"), setting(db, two[1], "tests.repeat_failure")) == (10, 5)


def test_another_release_does_not_change_the_settings(db, published, ask):
    ask(SHOP, {"review.medium": 24})
    loading.load(db, SHOP, "tests", replace=True)
    assert setting(db, SHOP, "review.medium") == 24


@pytest.mark.parametrize("key, value", [
    ("signatures.content.low", 4), ("signatures.content.low", True), ("signatures.content.low", 1.0), ("signatures.content.low", "1"), ("signatures.content.low", None),
    ("trace.keep_values", 1), ("review.when_expired", "The chat stops using it"), ("due", {"high": 1}), ("due", [1, 2, 5]), ("trace.day", 30)])
def test_what_is_not_a_choice_is_refused(key, value):
    with pytest.raises(ValueError, match=key):
        settings.checked(key, value)


def test_an_unknown_setting_is_never_worth_anything(db):
    with pytest.raises(ValueError, match="There is no setting signatures.content"):
        setting(db, BANK, "signatures.content")


@pytest.mark.parametrize("line, says", [
    ("trace.days: 45", "trace.days cannot be 45. It can be: 30; 90; 365"), ("trace.day: 30", "no setting trace.day"), ("- trace.days", "as key: value")])
def test_load_stops_at_a_wrong_line_of_the_file_and_loads_nothing(db, files, monkeypatch, line, says):
    files(SHOP, line)
    before = db.one("select max(id) as last from release")
    for arguments in ([], [SHOP], [SHOP, "--draft"]):       # alone, it stops before loading the bank
        monkeypatch.setattr(sys, "argv", ["load.py", *arguments])
        with pytest.raises(SystemExit) as stop:
            load.main()
        assert says in str(stop.value) and SHOP in str(stop.value)
    assert db.one("select max(id) as last from release") == before


def test_nobody_can_change_the_starting_values_by_using_them(db, two):
    setting(db, two[0], "due")["high"] = 99
    assert setting(db, two[0], "due")["high"] == 1


def test_the_database_refuses_a_change_signed_by_its_author_or_by_nobody(db, ask, two):
    with pytest.raises(psycopg.errors.CheckViolation):
        ask(two[0], {"trace.days": 30}, author="birgit")
    with pytest.raises(psycopg.errors.CheckViolation):
        ask(two[0], {"trace.days": 30}, signed_by=None)
