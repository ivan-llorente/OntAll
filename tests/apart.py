"""The companies that only the tests have, and a database for them. begin() has to run before anything of the program is imported."""
import atexit
import os
import pathlib
import shutil
import tempfile
import uuid

import psycopg

ROOT = pathlib.Path(__file__).parent.parent


def with_those_of_the_tests():
    """A folder with what is in knowledge/ and the companies of tests/knowledge/, which the program never loads. They prove that the common model knows nothing of the bank."""
    root = pathlib.Path(tempfile.mkdtemp(prefix="knowledge-"))
    atexit.register(shutil.rmtree, root, ignore_errors=True)
    for name in ("knowledge", "knowledge-raw"):
        (root / name).mkdir()
        for path in [*(ROOT / name).iterdir(), *(ROOT / "tests" / name).glob("*")]:
            if path.name != "__pycache__":
                (root / name / path.name).symlink_to(path)
    return str(root / "knowledge")


def a_database_of_its_own():
    """Where these tests run: a new database in the same server, which goes away at the end. So they never touch what somebody has in theirs, and the companies of the tests do not appear in the web."""
    url, name = os.environ.get("DATABASE_URL") or "postgresql://assistant:assistant@localhost:5433/assistant", f"tests_{uuid.uuid4().hex[:8]}"
    def run(what):
        with psycopg.connect(url, autocommit=True, connect_timeout=5) as c:
            c.execute(what)
    run(f"create database {name}")
    atexit.register(run, f"drop database if exists {name} with (force)")
    return psycopg.conninfo.make_conninfo(url, dbname=name)


def begin():
    """From here on, the program reads the companies of the tests too, and writes in a database that goes away."""
    os.environ["KNOWLEDGE"], os.environ["DATABASE_URL"] = with_those_of_the_tests(), a_database_of_its_own()
