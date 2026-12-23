"""The connection to PostgreSQL."""
import asyncio
import builtins
import contextlib
import functools
import json
import os
import pathlib

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool
from strands.storage import Storage

URL = "postgresql://assistant:assistant@localhost:5433/assistant"   # the one in docker-compose.yml


def as_jsonb(value):
    return Jsonb(value, dumps=functools.partial(json.dumps, ensure_ascii=False, default=str, allow_nan=False))


class Database:
    def __init__(self, url=None):
        self.pool = ConnectionPool(url or os.environ.get("DATABASE_URL") or URL, min_size=1, max_size=10, timeout=10,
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

    def prepare(self):
        with self.tx() as c:
            c.execute("select pg_advisory_xact_lock(7261)")     # two processes starting at once take turns
            c.execute(pathlib.Path(__file__).with_name("schema.sql").read_text(encoding="utf-8"))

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
