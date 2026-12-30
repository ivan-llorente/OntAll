"""What every test file can use. It needs the database."""
import datetime
import pathlib
import sys

import pytest

sys.path[:0] = [str(pathlib.Path(__file__).parent), str(pathlib.Path(__file__).parent.parent)]

import apart  # noqa: E402

apart.begin()

from assistant import loading  # noqa: E402

# Those that somebody has brought from documents of their own (bring.py) are not for the tests. Before the other modules take the function
_all, _brought = loading.companies, {p.parent.name for p in loading.FOLDER.glob("*/.gitignore")}
loading.companies = lambda: [c for c in _all() if c not in _brought]

import items  # noqa: E402
import load  # noqa: E402
from assistant import hours  # noqa: E402
from assistant.db import Database  # noqa: E402
from assistant.knowledge import Company  # noqa: E402
from desk import rehearsals  # noqa: E402


NOON = datetime.datetime(2026, 12, 16, 11, tzinfo=datetime.UTC)      # a Wednesday, with every team at work


@pytest.fixture(autouse=True)
def now(monkeypatch):
    """The hour of the tests, so that they do not depend on when they run. now("2026-12-23T23:00+01:00") puts another one."""
    def put(moment):
        monkeypatch.setattr(hours, "clock", lambda: datetime.datetime.fromisoformat(moment) if isinstance(moment, str) else moment)
    put(NOON)
    return put


@pytest.fixture(autouse=True)
def without_invented_customers(request, monkeypatch):
    """They ask before any draft is signed. Only their own tests have them."""
    if request.module.__name__ != "test_rehearsals":
        monkeypatch.setattr(rehearsals, "_off", lambda *_: True)


@pytest.fixture(scope="session")
def db():
    db = Database()
    db.prepare()
    for company in loading.companies():
        load.bring(db, company)
    yield db
    db.close()


@pytest.fixture(scope="session")
def companies(db):
    """Releases of their own that are never published, so the tests do not touch what is in use."""
    result = {}
    try:
        for name in loading.companies():
            result[name] = Company(db, name, loading.build(db, name, *loading.from_files(name), note="tests"))
        yield result
    finally:
        db.run("delete from release where id = any(%s)", [c.release for c in result.values()])


@pytest.fixture
def published(db):
    """The active release of each company, with what its files say: if it is missing, or somebody has changed it from the console, they are loaded. At the end, everything is as it was."""
    names, before = loading.companies(), [r["id"] for r in db.all("select id from release")]
    last = db.one("select coalesce(max(id), 0) as n from publication")["n"]
    was = db.all("select id, company, activated, origin from release where active and company = any(%s)", names)
    try:
        ready = {r["company"]: r["id"] for r in was if r["origin"] == "files"}
        yield {**ready, **{name: loading.load(db, name, "tests", replace=True) for name in names if name not in ready}}
    finally:
        with db.tx() as c:
            c.execute("update release set active = false where active and company = any(%s)", (names,))
            for r in was:
                c.execute("update release set active = true, activated = %s where id = %s", (r["activated"], r["id"]))
        db.run("delete from publication where id > %s and company = any(%s)", last, names)      # with the versions that they began
        db.run("delete from release where company = any(%s) and not id = any(%s)", names, before)
