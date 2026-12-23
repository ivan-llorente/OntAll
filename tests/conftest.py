"""What every test file can use. It needs the database."""
import pathlib
import sys

import pytest

sys.path[:0] = [str(pathlib.Path(__file__).parent), str(pathlib.Path(__file__).parent.parent)]

import items  # noqa: E402
from assistant import loading  # noqa: E402
from assistant.db import Database  # noqa: E402
from assistant.knowledge import Company  # noqa: E402


@pytest.fixture(scope="session")
def db():
    db = Database()
    db.prepare()
    for company in loading.companies():
        items.seed(db, company)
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
