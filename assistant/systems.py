"""Stands in for the company's systems, with its data in PostgreSQL."""
import uuid

from .db import as_customer, as_jsonb


class Refused(Exception):
    def __init__(self, decision):
        self.decision = decision


class Systems:
    def __init__(self, db, company, space=None):
        self.db, self.company, self.space = db, company, space or company.folder

    def _things(self, c, customer, which=None, lock=False):
        """Read as this customer. Always in the same order, so two actions at once wait for each other and never block."""
        some = "" if which is None else " and (kind, id) in (select * from unnest(%s::text[], %s::text[]))"
        values = () if which is None else ([k for k, _ in which], [i for _, i in which])
        with as_customer(c, self.space, customer):
            rows = c.execute(f"select kind, id, body from thing where true{some} order by kind, id{' for update' if lock else ''}", values).fetchall()
        result = {}
        for r in rows:
            result.setdefault(r["kind"], {})[r["id"]] = r["body"]
        return result

    def _state(self, c, session, action, target, lock=False):
        """Only what the gate needs. Somebody else's things are simply not there."""
        state = {action["target"]: {}, **self._things(c, session.customer, [("customer", session.customer), (action["target"], target)], lock)}
        if session.agent:
            state["agent"] = {session.agent: self.agent(session.agent, c)}
        return state

    def state(self, session, action, target):
        with self.db.tx() as c:
            return self._state(c, session, action, target)

    def customer_things(self, customer):
        with self.db.tx() as c:
            return self._things(c, customer)

    def customers(self):
        return {r["id"]: r["body"] for r in self.db.all("select id, body from thing where space = %s and kind = 'customer' order by id", self.space)}

    def agents(self):
        return {r["id"]: r["body"] for r in self.db.all("select id, body from human_agent where space = %s order by id", self.space)}

    def agent(self, key, c=None):
        sql, values = "select body from human_agent where space = %s and id = %s", (self.space, key)
        row = c.execute(sql, values).fetchone() if c else self.db.one(sql, *values)
        return row and row["body"]

    def run(self, key, session, action, target, parameters, decide):
        """Carries out an action. Data is locked, checked again and changed in one transaction, and the same key runs only once."""
        with self.db.tx() as c:
            new = c.execute("insert into action_done (key, space, conversation, action, target, parameters) values (%s, %s, %s, %s, %s, %s) on conflict do nothing",
                            (key, self.space, session.id, action["id"], target, as_jsonb(parameters))).rowcount
            if not new:
                return c.execute("select result from action_done where key = %s", (key,)).fetchone()["result"]
            state = self._state(c, session, action, target, lock=True)
            decision = decide(state)
            if decision["result"] != "allowed":
                raise Refused(decision)     # undoes the transaction, the key included
            thing = state[action["target"]][target]

            def value(v):
                return parameters[v[1:]] if isinstance(v, str) and v.startswith("$") else v

            for field, change in self.company.effects[action["id"]].items():
                thing[field] = thing.get(field, 0) + value(change["add"]) if isinstance(change, dict) else value(change)
            with as_customer(c, self.space, session.customer):
                c.execute("update thing set body = %s where kind = %s and id = %s", (as_jsonb(thing), action["target"], target))
            now = {k: v for k, v in thing.items() if k != "owner"}
            c.execute("update action_done set result = %s where key = %s", (as_jsonb(now), key))
            return now

    def to_sign(self, key, action, target, parameters):
        self.db.run("insert into to_sign (key, space, action, target, parameters) values (%s, %s, %s, %s, %s) on conflict do nothing",
                    key, self.space, action["id"], target, as_jsonb(parameters))

    def last_reply(self, conversation):
        """What the assistant said last in its own words, with the pieces that it used."""
        row = self.db.one("select body from event where conversation = %s and body->>'kind' = 'reply' and body->>'reply' <> '' order by id desc limit 1", conversation)
        return row and row["body"]

    def save_case(self, conversation, same, package):
        """Returns the case's id, or None if this conversation had already passed the same thing."""
        key = uuid.uuid4().hex[:12]
        new = self.db.run("insert into support_case (id, space, conversation, same, body) values (%s, %s, %s, %s, %s) on conflict do nothing",
                          key, self.space, conversation, same, as_jsonb(package))
        return key if new else None

    def pass_once(self, conversation, same, package, urgent=False):
        """Saves a case unless somebody already has the conversation: with one is enough. Something urgent only stops if that same team already has it as urgent.
        Returns the id of the new case, or None, and the team that has it. Two presses at once take turns."""
        with self.db.tx() as c:
            c.execute("select pg_advisory_xact_lock(7263, hashtext(%s))", (conversation,))
            earlier = [r["body"] for r in c.execute("select body from support_case where conversation = %s order by at desc", (conversation,)).fetchall()]
            has = next((b for b in earlier if not urgent or b["department"] == package["department"] and (b["escalation"] or {}).get("urgent")), None)
            if has:
                return None, has["department"]
            key = uuid.uuid4().hex[:12]
            new = c.execute("insert into support_case (id, space, conversation, same, body) values (%s, %s, %s, %s, %s) on conflict do nothing",
                            (key, self.space, conversation, same, as_jsonb(package))).rowcount
            return key if new else None, package["department"]

    def case(self, key):
        row = self.db.one("select body from support_case where space = %s and id = %s", self.space, key)
        if not row:
            raise ValueError("unknown case")
        return row["body"]

    def cases(self):
        return {r["id"]: r["body"] for r in self.db.all("select id, body from support_case where space = %s order by at desc limit 50", self.space)}

    def log(self, conversation, event):
        return self.db.one("insert into event (space, conversation, body) values (%s, %s, %s) returning id", self.space, conversation, as_jsonb(event))["id"]
