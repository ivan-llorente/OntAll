"""Keeps what people decided about each version of a service, and gives the flows the cards that were signed."""
from assistant.db import as_jsonb

from . import contract


class Store:
    def __init__(self, db, company):
        self.db, self.company = db, company

    def all(self, backend):
        return self.db.all("select * from backend_version where company = %s and backend = %s order by place", self.company, backend)

    def next(self, backend):
        """The version that the service has ready and has not arrived yet, or None."""
        there = {r["version"] for r in self.all(backend)}
        return next((v for v in contract.all_of(self.company).get(backend, []) if v not in there), None)

    def arrive(self, backend):
        """The next version runs from now on. It begins with what people had decided about the one before."""
        version = self.next(backend)
        if version:
            last = (self.all(backend) or [{"answers": {}, "products": {}}])[-1]
            self.db.run("insert into backend_version (company, backend, version, answers, products) values (%s, %s, %s, %s, %s) on conflict do nothing", self.company, backend, version, as_jsonb(last["answers"]), as_jsonb(last["products"]))
        return version

    def change(self, backend, version, by, work):
        """`work(row)` gives {column: value} with the row held, so two people at once take turns. Nothing is changed in one that is not waiting."""
        with self.db.tx() as c:
            c.execute("select pg_advisory_xact_lock(7264, hashtext(%s))", (self.company,))
            row = c.execute("select * from backend_version where company = %s and backend = %s and version = %s", (self.company, backend, version)).fetchone()
            new = work(c, row)
            c.execute("update backend_version set answers = %s, products = %s, written_by = %s where company = %s and backend = %s and version = %s",
                      (as_jsonb(new["answers"]), as_jsonb(new["products"]), list(dict.fromkeys([*row["written_by"], by])), self.company, backend, version))

    def sign(self, backend, version, by, work):
        """`work(row)` gives the cards, or refuses. The ones of the earlier version stop counting at the same moment."""
        with self.db.tx() as c:
            c.execute("select pg_advisory_xact_lock(7264, hashtext(%s))", (self.company,))
            row = c.execute("select * from backend_version where company = %s and backend = %s and version = %s", (self.company, backend, version)).fetchone()
            cards = work(c, row)
            c.execute("update backend_version set state = 'replaced' where company = %s and backend = %s and state = 'signed'", (self.company, backend))
            c.execute("update backend_version set state = 'signed', cards = %s, signed_by = %s, signed_at = now() where company = %s and backend = %s and version = %s", (as_jsonb(cards), by, self.company, backend, version))

    def signed(self):
        """The versions whose cards count."""
        return self.db.all("select * from backend_version where company = %s and state = 'signed' order by backend", self.company)

    def running(self):
        """{operation: (what it answers, whether it only reads)} of the version that each service runs now, which may be later than the one that somebody signed."""
        found = {}
        for r in self.db.all("select distinct on (backend) backend, version from backend_version where company = %s order by backend, place desc", self.company):
            found |= operations(contract.read(self.company, r["backend"], r["version"]))
        return found


def operations(c):
    asked = {q["query"] for q in c.domain["queries"]}
    return {f"{c.id}.{o['id']}": (o, key in asked) for key, o in c.operations.items()}


def seed(db, company):
    """The first version of each invented service, if none has arrived."""
    store = Store(db, company)
    for backend in contract.all_of(company):
        if not store.all(backend):
            store.arrive(backend)
