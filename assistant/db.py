"""The connection to PostgreSQL."""
import asyncio
import builtins
import contextlib
import functools
import json
import os
import pathlib
import urllib.parse

import yoyo
from psycopg.conninfo import conninfo_to_dict
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool
from strands.storage import Storage

URL = "postgresql://assistant:assistant@localhost:5433/assistant"   # the one in docker-compose.yml
MIGRATIONS = pathlib.Path(__file__).resolve().parent.parent / "migrations"


def as_jsonb(value):
    return Jsonb(value, dumps=functools.partial(json.dumps, ensure_ascii=False, default=str, allow_nan=False))


class Database:
    def __init__(self, url=None):
        self.url = url or os.environ.get("DATABASE_URL") or URL
        self.pool = ConnectionPool(self.url, min_size=1, max_size=10, timeout=10,
                                   kwargs={"row_factory": dict_row}, open=True)

    def tx(self):
        """A transaction: everything inside is saved together, or nothing is."""
        return self.pool.connection()

    def all(self, sql, *values):
        with self.tx() as c:
            return c.execute(sql, values).fetchall()

    def one(self, sql, *values):
        with self.tx() as c:
            return c.execute(sql, values).fetchone()

    def run(self, sql, *values):
        with self.tx() as c:
            return c.execute(sql, values).rowcount

    @contextlib.contextmanager
    def _yoyo(self):
        """The tool that runs the migrations. It wants the address written in its own way."""
        parts = {k: urllib.parse.quote(str(v), safe="") for k, v in conninfo_to_dict(self.url).items()}
        login = ":".join(parts.pop(k) for k in ("user", "password") if k in parts)
        place = parts.pop("host", "") + (f":{parts.pop('port')}" if "port" in parts else "")
        name, rest = parts.pop("dbname", ""), "&".join(f"{k}={v}" for k, v in parts.items())
        with self.tx() as c:
            c.execute("select pg_advisory_xact_lock(7261)")     # two processes starting at once take turns
            backend = yoyo.get_backend(f"postgresql+psycopg://{login}{'@' if login else ''}{place}/{name}{'?' if rest else ''}{rest}")
            try:
                yield backend, yoyo.read_migrations(str(MIGRATIONS))
            finally:
                backend.connection.close()

    def prepare(self):
        """Runs the migrations that this database does not have yet. If one fails, it leaves no trace and the program does not start."""
        with self._yoyo() as (backend, migrations):
            pending = backend.to_apply(migrations)
            if pending:
                with backend.lock():
                    backend.apply_migrations(pending)
                print(f"Database updated: {', '.join(m.id for m in pending)}")

    def migrations(self):
        with self._yoyo() as (backend, migrations):
            return [(m.id, backend.is_applied(m)) for m in migrations]

    def close(self):
        self.pool.close()


@contextlib.contextmanager
def as_customer(connection, space, customer):
    """Inside, the database only shows and changes what belongs to this customer."""
    connection.execute("select set_config('app.space', %s, true), set_config('app.customer', %s, true)", (space, customer))
    connection.execute("set local role assistant_customer")
    yield
    connection.execute("reset role")    # after an error the transaction is undone, and the role with it


class Snapshots(Storage):
    """Where Strands keeps each conversation, instead of its own files."""

    def __init__(self, db):
        self.db = db

    async def write(self, key, data):
        await asyncio.to_thread(self.db.run, "insert into snapshot values (%s, %s) on conflict (key) do update set data = excluded.data", key, data)

    async def read(self, key):
        row = await asyncio.to_thread(self.db.one, "select data from snapshot where key = %s", key)
        return bytes(row["data"]) if row else None

    async def delete(self, key):
        await asyncio.to_thread(self.db.run, "delete from snapshot where key = %s", key)

    async def list(self, query) -> builtins.list[str]:
        rows = await asyncio.to_thread(self.db.all, 'select key from snapshot where starts_with(key, %s) order by key collate "C"', query)
        return [r["key"] for r in rows]
