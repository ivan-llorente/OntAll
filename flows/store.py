"""Where the cases of the flows are kept, and what they can read of the customers of the company."""
import contextlib
import uuid

from assistant.db import as_customer, as_jsonb

from .planning import Case


class Store:
    def __init__(self, db, company):
        self.db, self.company = db, company

    def create(self, flow, market, started_by, by, customer, verification, facts, took_part):
        id = uuid.uuid4().hex[:12]
        self.db.run("insert into flow_case (id, company, flow, market, started_by, by, customer, verification, facts, took_part) values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                    id, self.company, flow, market, started_by, by, customer, verification, as_jsonb(facts), took_part)
        return id

    @contextlib.contextmanager
    def open(self, id):
        """A case that nobody else can change meanwhile. What is changed in it is saved at the end, or nothing is if something fails."""
        with self.db.tx() as c:
            row = c.execute("select * from flow_case where company = %s and id = %s for no key update", (self.company, id)).fetchone()
            if not row:
                raise LookupError(id)
            work = Open(c, row)
            yield work
            case = work.case
            c.execute("update flow_case set market = %s, customer = %s, verification = %s, facts = %s, took_part = %s, state = %s, now = %s, changed = clock_timestamp() where id = %s",
                      (case.market, case.customer, case.verification, as_jsonb(case.facts), case.took_part, work.state, as_jsonb(work.now), id))

    def get(self, id):
        """(the row of a case, what has happened in it, what the systems did), or None."""
        row = self.db.one("select * from flow_case where company = %s and id = %s", self.company, id)
        return row and (row, self.db.all("select * from flow_step where case_id = %s order by id", id), self.db.all("select * from flow_effect where case_id = %s order by at, key", id))

    def all(self):
        return self.db.all("select * from flow_case where company = %s order by changed desc limit 100", self.company)

    def overdue(self):
        return [r["id"] for r in self.db.all("select id from flow_case where company = %s and state = 'waiting' and (now->>'until')::timestamptz <= now()", self.company)]

    def effect(self, key, case, operation, told):
        self.db.run("insert into flow_effect (key, case_id, operation, told) values (%s, %s, %s, %s) on conflict do nothing", key, case, operation, as_jsonb(told))

    def change_customer(self, case, more):
        """What a simulated system leaves changed in the customer of a case. The assistant reads the same, so it counts there too."""
        self.db.run("update thing t set body = t.body || %s from flow_case c where c.company = %s and c.id = %s and t.space = c.company and t.kind = 'customer' and t.id = c.customer", as_jsonb(more), self.company, case)

    def customers(self):
        return {r["id"]: r["body"] for r in self.db.all("select id, body from thing where space = %s and kind = 'customer' order by id", self.company)}

    def world(self, customer):
        """Everything of a customer, read as them: the database does not show anything of the others."""
        if customer is None:
            return {}
        with self.db.tx() as c, as_customer(c, self.company, customer):
            rows = c.execute("select kind, id, body from thing order by kind, id").fetchall()
        found = {}
        for r in rows:
            found.setdefault(r["kind"], {})[r["id"]] = r["body"]
        return found


class Open:
    """A case while it is being changed. `now`: what it waits for."""

    def __init__(self, c, row):
        self.c, self.state, self.now, self.started_by = c, row["state"], row["now"], row["started_by"]
        self.case = Case(row["id"], row["flow"], row["market"], row["facts"], row["customer"], row["verification"], row["took_part"])

    def note(self, actor, says, by=None, action=None):
        self.c.execute("insert into flow_step (case_id, actor, by, action, says, at) values (%s, %s, %s, %s, %s, clock_timestamp())", (self.case.id, actor, by, action, says))
