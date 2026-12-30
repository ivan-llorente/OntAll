"""What the program comes with: one invented bank, with a team of Cards and another of Lending. The other companies are only of the tests. No database and no key."""
import collections
import pathlib

import apart
import pytest

from assistant import loading

KNOWLEDGE, BANK = apart.ROOT / "knowledge", "banco-alisio"
TEAMS = {"cards", "lending"}


@pytest.fixture(scope="module")
def cards():
    cards, problems = loading.check.load(KNOWLEDGE / BANK)
    assert not problems
    return cards


@pytest.fixture(scope="module")
def staff():
    return loading.read(BANK, "people")


def test_there_is_one_company():
    assert [p.parent.name for p in KNOWLEDGE.glob("*/company.yaml") if not (p.parent / ".gitignore").exists()] == [BANK]
    assert [p.name for p in (apart.ROOT / "knowledge-raw").iterdir() if p.is_dir()] == [BANK]
    assert set(loading.check.read(KNOWLEDGE / "settings.yaml")) == {BANK}


def test_it_has_two_teams_and_nothing_names_another(cards, staff):
    assert set(cards["department"]) == TEAMS
    assert {p["department"] for p in staff.values() if "department" in p} == TEAMS
    assert {d for p in staff.values() for x in p["permissions"] for d in x.get("departments", [])} <= TEAMS
    assert {a["department"] for a in loading.read(BANK, "state")["agent"].values()} == TEAMS
    assert {p.name for p in (apart.ROOT / "knowledge-raw" / BANK / "documents").iterdir()} == TEAMS


def test_each_team_can_sign_and_attend_without_anybody_signing_their_own(staff):
    can = collections.defaultdict(set)
    for id, p in staff.items():
        for x in p["permissions"]:
            for d in x.get("departments", TEAMS):
                can[x["key"], d].add(id)
    for team in TEAMS:
        assert len(can["owner", team]) >= 2 and len(can["care", team]) >= 2, team


def test_there_are_two_that_decide_for_the_whole_bank(staff):
    """One prepares and the other signs. The one who gives permissions does nothing else."""
    assert len([p for p in staff.values() if any(x["key"] == "risk" and "departments" not in x for x in p["permissions"])]) == 2
    assert [{x["key"] for x in p["permissions"]} for p in staff.values() if any(x["key"] == "access" for x in p["permissions"])] == [{"access"}]


def test_the_other_companies_are_only_of_the_tests():
    here = {p.name for p in pathlib.Path(apart.ROOT / "tests" / "knowledge").iterdir()}
    assert here == {"banco-de-pruebas", "tienda-marejada"} and here < set(loading.companies())
