"""Stands in for the company's systems, with its data in PostgreSQL.
A change is asked for and then read again. What is read decides whether it was done: an answer is not enough, and there may be none."""
import time
import uuid

from . import autonomy, deadlines, exceptions, hours, signatures, stops, tracing
from .db import as_customer, as_jsonb

STILL = {"result": "denied", "rule": "still_checking", "say": "An earlier change is still being checked, so this cannot be repeated yet.", "department": None}
CHECKS = [5, 30, 120, *range(600, 3601, 600)]     # seconds after asking at which something unconfirmed is read again. After the last one, a person takes it
SURE = 120      # until then, reading the old value does not prove that the change is not on its way
WAIT = 10       # seconds that an action waits for another one on the same thing
LOST = 30       # an action on its way for longer than this lost its server


WARNINGS = 5    # urgent warnings from one browser in an hour, without signing in. After that, they are asked to telephone


class Refused(Exception):
    def __init__(self, decision):
        self.decision = decision


class NoAnswer(Exception):
    """The system did not answer. It may have made the change or not."""


class Simulated:
    """The company's system. A real one would have the same two calls: `ask` for a change with a key, and `read` how things are."""
    MODES = ("answers", "refuses", "silent_done", "silent_not_done")      # how it behaves when it is asked. Only the test pages choose it

    def __init__(self, db, space):
        self.db, self.space, self.mode = db, space, "answers"

    def ask(self, key, customer, kind, id, changes, read):
        """Makes the change once for each key: "done", "refused", or "changed" if things are no longer as they were `read`. It may also not answer."""
        if self.mode == "refuses":
            return "refused"
        if self.mode == "silent_not_done":
            raise NoAnswer
        with self.db.tx() as c:
            with as_customer(c, self.space, customer):
                now = {(r["kind"], r["id"]): r["body"] for r in c.execute("select kind, id, body from thing where (kind, id) in (select * from unnest(%s::text[], %s::text[])) order by kind, id for update",
                                                                         ([k for k, _ in read], [i for _, i in read])).fetchall()}
            if now != read:
                return "changed"
            if c.execute("insert into system_change (key) values (%s) on conflict do nothing", (key,)).rowcount:
                thing = now[kind, id]
                for field, change in changes.items():
                    thing[field] = thing.get(field, 0) + change["add"] if isinstance(change, dict) else change
                with as_customer(c, self.space, customer):
                    c.execute("update thing set body = %s where kind = %s and id = %s", (as_jsonb(thing), kind, id))
        if self.mode == "silent_done":
            raise NoAnswer
        return "done"

    def read(self, key, customer, kind, id):
        """How the thing is now, and whether the system has carried out the request with that key."""
        with self.db.tx() as c:
            with as_customer(c, self.space, customer):
                row = c.execute("select body from thing where kind = %s and id = %s", (kind, id)).fetchone()
            made = c.execute("select 1 from system_change where key = %s", (key,)).fetchone()
        return row["body"] if row else {}, bool(made)


def as_wanted(thing, made, wanted):
    """Whether what was read is what was asked for. For a sum, what there is does not tell: other movements may have come in, so the system's word by key counts."""
    fixed = {f: v for f, v in wanted.items() if not isinstance(v, dict)}
    return all(thing.get(f) == v for f, v in fixed.items()) and (made or bool(fixed) and len(fixed) == len(wanted))


class Systems:
    def __init__(self, db, company, space=None, stopped=None):
        """`stopped`: whether what is stopped, and the autonomy of each country, count here. If it is not said, only where customers are: a test asks for what the content says."""
        self.db, self.company, self.space = db, company, space or company.folder
        self.heeds = self.space == company.folder if stopped is None else stopped
        self.outside = Simulated(db, self.space)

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
        if self.heeds:      # the last thing that is read, once whatever was changing the same data has finished
            state["stop"] = stops.of(self.stops(c), "action", action["id"], session.market)
            if not session.agent:
                state["autonomy"] = autonomy.row(c, self.company.folder, action["id"], session.market)
        return state

    def stops(self, c=None):
        """What is stopped now, for a conversation with this release."""
        return stops.active((lambda *a: c.execute(a[0], a[1:]).fetchall()) if c else self.db.all, self.company.folder, self.company.release) if self.heeds else []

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

    def run(self, key, session, action, target, parameters, decide, seen=None, exception=None, signature=None):
        """Carries out an action: decides with the data locked, writes down that it is on its way, asks for the change and reads it again.
        The same key runs only once, and actions on the same thing take turns. `exception`: the number of the one that was authorised for it. `signature`: the second one, {id, by}, if somebody gives it now. Returns the state, and the thing as it was read."""
        until = time.monotonic() + WAIT
        while True:
            row, read = self._begin(key, session, action, target, parameters, decide, seen, exception, signature)
            if row and row["state"] != "asking":      # it had already run
                return {"state": row["state"], "now": row["result"], "checked_at": row["checked_at"]}
            if not row:
                try:
                    answer = self.outside.ask(key, session.customer, action["target"], target, self.changes(action, parameters), read)
                except Exception:       # a system that breaks says as little as one that does not answer
                    return self._not_known(key)
                if answer != "changed":
                    return self.settle(key, session.customer, action["target"], target, answer == "refused")
                with self.db.tx() as c:     # nothing was done: decide again with the new data
                    if c.execute("delete from action_done where key = %s and state = 'asking'", (key,)).rowcount:
                        exceptions.give_back(c, key)
                        signatures.give_back(c, key)
            if time.monotonic() > until:
                raise Refused(STILL)
            time.sleep(0.02)

    def changes(self, action, parameters):
        """What the action leaves written, with the values that it was asked with."""
        def value(v):
            return parameters[v[1:]] if isinstance(v, str) and v.startswith("$") else v
        return {f: {"add": value(v["add"])} if isinstance(v, dict) else value(v) for f, v in self.company.effects[action["id"]].items()}

    def _begin(self, key, session, action, target, parameters, decide, seen, exception=None, signature=None):
        """Writes the action down as on its way and returns what was read to decide it, or returns the action that has to end first."""
        with self.db.tx() as c:
            every = self._things(c, session.customer, lock=True) if signature else {}      # first, so that everything is always locked in the same order
            state = self._state(c, session, action, target, lock=True)
            before = c.execute("select * from action_done where key = %s", (key,)).fetchone() or c.execute(
                "select * from action_done where space = %s and target = %s and state = 'asking' limit 1", (self.space, target)).fetchone()
            if before:
                return before, None
            state["exception"] = exceptions.locked(c, exception, action["id"], target, parameters)
            state["signed"] = signatures.locked(c, signature, action["id"], target, parameters, every)
            decision = decide(state)
            if decision["result"] == "allowed" and self.not_known(action["id"], target, session.agent, c):
                decision = STILL
            if decision["result"] != "allowed":
                raise Refused(decision)
            if state["exception"]:
                exceptions.use(c, state["exception"], key)
            if state["signed"]:
                signatures.use(c, state["signed"], key)
            c.execute("""insert into action_done (key, space, conversation, action, target, parameters, state, wanted, seen, next_check)
                         values (%s, %s, %s, %s, %s, %s, 'asking', %s, %s, now() + %s * interval '1 second')""",
                      (key, self.space, session.id, action["id"], target, as_jsonb(parameters), as_jsonb(self.changes(action, parameters)), as_jsonb({"now": seen}), LOST))
            return None, {(kind, id): thing for kind, group in {**state, **every}.items() if kind not in ("agent", "stop", "autonomy", "exception", "signed") for id, thing in group.items()}

    def settle(self, key, customer, kind, target, refused=False):
        """Reads the data again, and only that says how it ended."""
        try:
            thing, made = self.outside.read(key, customer, kind, target)
        except Exception:
            return self._not_known(key)
        wanted = self.db.one("select wanted from action_done where key = %s", key)["wanted"]
        now, state = {k: v for k, v in thing.items() if k != "owner"}, "done" if as_wanted(thing, made, wanted) and not refused else "failed"
        return self._noted("state = %s, result = %s, checked_at = now(), next_check = null", key, state, as_jsonb(now))

    def _not_known(self, key):
        return self._noted("state = 'unknown', next_check = at + %s * interval '1 second'", key, CHECKS[0])

    def _noted(self, what, key, *values):
        """Only what is still on its way: if this server took too long, whoever looks again may have settled it."""
        self.db.run(f"update action_done set {what} where key = %s and state = 'asking'", *values, key)
        row = self.db.one("select state, result, checked_at from action_done where key = %s", key)
        return {"state": row["state"], "now": row["result"], "checked_at": row["checked_at"]}

    def not_known(self, action, target, agent=None, c=None):
        """Whether an earlier change of the same kind on the same thing is still not known. Once a person has it, their own assistant may repeat it, and if that works it is over."""
        sql = """select 1 from action_done a where space = %s and action = %s and target = %s and state = 'unknown' and (next_check is not null or not %s)
                 and not exists (select 1 from action_done b where b.space = a.space and b.action = a.action and b.target = a.target and b.state = 'done' and b.at > a.at) limit 1"""
        values = (self.space, action, target, bool(agent))
        return bool(c.execute(sql, values).fetchone() if c else self.db.one(sql, *values))

    def checking(self, conversation):
        return self.checking_in(self.db, conversation)

    @staticmethod
    def checking_in(db, conversation):
        """Whether something of this conversation is still being read again."""
        return bool(db.one("select 1 from action_done where conversation = %s and state in ('asking', 'unknown') and next_check is not null limit 1", conversation))

    def to_sign(self, key, action, target, parameters):
        self.db.run("insert into to_sign (key, space, action, target, parameters) values (%s, %s, %s, %s, %s) on conflict do nothing",
                    key, self.space, action["id"], target, as_jsonb(parameters))

    def propose(self, session, action, target, parameters):
        """In shadow, what the chat would have asked for. Only the last thing that they wanted for each target counts, until it is compared. Nobody of the conversation gets it."""
        self.db.run("""insert into shadow_proposal (space, conversation, action, market, target, parameters) values (%s, %s, %s, %s, %s, %s)
                       on conflict (conversation, action, target) do update set parameters = excluded.parameters, at = now() where shadow_proposal.outcome is null""",
                    self.space, session.id, action["id"], session.market, target, as_jsonb(parameters))

    def last_event(self, conversation):
        return self.db.one("select coalesce(max(id), 0) as id from event where conversation = %s", conversation)["id"]

    def last_reply(self, conversation, after=0):
        """What the assistant said last in its own words, with the pieces that it used."""
        row = self.db.one("select body from event where conversation = %s and id > %s and body->>'kind' = 'reply' and body->>'reply' <> '' order by id desc limit 1", conversation, after)
        return row and row["body"]

    def save_case(self, conversation, same, package, waiting=False):
        """Returns the case's id, or None if this conversation had already passed the same thing. `waiting`: the customer has to send it, and the same one may be shown again until then."""
        key, package = uuid.uuid4().hex[:12], self._reachable(package, conversation)
        with self.db.tx() as c:
            row = c.execute("""insert into support_case (id, space, conversation, same, body, waiting) values (%s, %s, %s, %s, %s, %s)
                               on conflict (conversation, same) do update set body = excluded.body, waiting = excluded.waiting, at = now() where support_case.waiting returning id""",
                            (key, self.space, conversation, same, as_jsonb(package), waiting)).fetchone()
            if row and not waiting:
                deadlines.start(c, self.company, row["id"])
        return row and row["id"]

    def waiting(self, conversation, id):
        """A request that the customer has not sent, or None."""
        row = self.db.one("select body from support_case where space = %s and conversation = %s and id = %s and waiting", self.space, conversation, id)
        return row and row["body"]

    def explain(self, conversation, id, text):
        """What the assistant had told them, as they are going to see it in the request."""
        self.db.run("update support_case set body = jsonb_set(body, '{explained}', %s) where conversation = %s and id = %s and waiting", as_jsonb(text), conversation, id)

    def forget_waiting(self, conversation):
        return self.db.run("delete from support_case where conversation = %s and waiting", conversation)

    def send_case(self, conversation, id, change):
        """The customer sends a request. A second press changes nothing. `change(body)` returns the body with what they chose.
        Returns the case that somebody has, with whether it is this one, or None if there is no such request."""
        with self.db.tx() as c:
            c.execute("select pg_advisory_xact_lock(7263, hashtext(%s))", (conversation,))
            row = c.execute("select id, body, waiting from support_case where space = %s and conversation = %s and id = %s for update", (self.space, conversation, id)).fetchone()
            if not row or row["body"]["reason"] == "complaint":
                return None
            if row["waiting"] and row["body"]["reason"] == "customer_asks" and (has := self._had(c, conversation)):
                c.execute("delete from support_case where id = %s", (id,))
                return {**has, "new": False, "mine": False}
            body = change(row["body"], row["waiting"])
            c.execute("update support_case set body = %s, waiting = false, at = case when waiting then now() else at end where id = %s", (as_jsonb(self._reachable(body, conversation, c)), id))
            if row["waiting"]:
                deadlines.start(c, self.company, id)
            return {"id": id, "body": body, "new": row["waiting"], "mine": True}

    @staticmethod
    def _had(c, conversation):
        """The last case that somebody has of this conversation, if it is not closed. A complaint is apart: another team reviews it, and nobody has taken the rest."""
        return c.execute("select id, body from support_case where conversation = %s and not waiting and closed is null and body->>'reason' <> 'complaint' order by at desc limit 1", (conversation,)).fetchone()

    def had(self, conversation):
        with self.db.tx() as c:
            return self._had(c, conversation)

    def prepare_once(self, conversation, same, package):
        """A request to a person that the customer will send. If somebody already has the conversation, it is not needed. If there is one for that team waiting, it is that one.
        Returns (id, None), or (None, the team that has it)."""
        with self.db.tx() as c:
            c.execute("select pg_advisory_xact_lock(7263, hashtext(%s))", (conversation,))
            if has := self._had(c, conversation):
                return None, has["body"]["department"]
            row = c.execute("select id from support_case where conversation = %s and waiting and body->>'department' = %s order by at desc limit 1", (conversation, package["department"])).fetchone()
            if not row:
                row = c.execute("insert into support_case (id, space, conversation, same, body, waiting) values (%s, %s, %s, %s, %s, true) returning id",
                                (uuid.uuid4().hex[:12], self.space, conversation, same, as_jsonb(self._reachable(package, conversation, c)))).fetchone()
            return row["id"], None

    def pass_once(self, conversation, same, package, urgent=False):
        """Saves a case unless somebody already has the conversation: with one is enough. Something urgent only stops if that same team already has it as urgent.
        Returns the id of the new case, or None, and the team that has it. Two presses at once take turns."""
        with self.db.tx() as c:
            c.execute("select pg_advisory_xact_lock(7263, hashtext(%s))", (conversation,))
            package = self._reachable(package, conversation, c)
            earlier = [r["body"] for r in c.execute("select body from support_case where conversation = %s and not waiting and closed is null and body->>'reason' <> 'complaint' order by at desc", (conversation,)).fetchall()]
            has = next((b for b in earlier if not urgent or b["department"] == package["department"] and (b["escalation"] or {}).get("urgent")), None)
            if has:
                return None, has["department"]
            key = uuid.uuid4().hex[:12]
            new = c.execute("insert into support_case (id, space, conversation, same, body) values (%s, %s, %s, %s, %s) on conflict do nothing",
                            (key, self.space, conversation, same, as_jsonb(package))).rowcount
            if new:
                deadlines.start(c, self.company, key)
            return key if new else None, package["department"]

    def new_case(self, c, conversation, same, package, earlier):
        """The case of the team that goes on with another one, inside the caller's transaction. It has the same term, because the customer waits for the same answer."""
        new = c.execute("""insert into support_case (id, space, conversation, same, body, due, answer_by, hurry, passed_from) select %s, %s, %s, %s, %s, due, answer_by, hurry, id from support_case where id = %s returning id, answer_by""",
                        (uuid.uuid4().hex[:12], self.space, conversation, same, as_jsonb(self._reachable(package, conversation, c)), earlier)).fetchone()
        if not new["answer_by"]:
            deadlines.start(c, self.company, new["id"])
        return new["id"]

    def answer_by(self, id):
        """When a case has to be answered, for the customer: {at, zone}, or None. That of a complaint is told with it."""
        row = self.db.one("select answer_by, body->>'market' as market from support_case where id = %s and not waiting and kind = 'request'", id)
        where = row and row["answer_by"] and row["market"] and hours.zone(self.company.folder, row["market"])
        return {"at": row["answer_by"].isoformat(), "zone": where.key} if where else None

    def contact(self, conversation, c=None):
        """The name and telephone that whoever is not identified left for the cases of this conversation."""
        sql = "select body->'contact' as contact from support_case where conversation = %s and jsonb_typeof(body->'contact') = 'object' order by at desc limit 1"
        row = c.execute(sql, (conversation,)).fetchone() if c else self.db.one(sql, conversation)
        return row and row["contact"]

    def _reachable(self, package, conversation, c=None):
        """The case, with the telephone that whoever is not identified had already left."""
        return {**package, "contact": package["contact"] or self.contact(conversation, c)} if package["verification"] == "none" else package

    def leave_contact(self, conversation, contact):
        """It is only kept in the cases, and goes with them. Returns how many there are."""
        return self.db.run("update support_case set body = jsonb_set(body, '{contact}', %s) where space = %s and conversation = %s", as_jsonb(contact), self.space, conversation)

    def warn(self, browser, conversation):
        """Counts an urgent warning from somebody who has not signed in. Returns its number, or None if there have been too many. Two at once take turns."""
        with self.db.tx() as c:
            c.execute("select pg_advisory_xact_lock(7264, hashtext(%s))", (browser,))
            if c.execute("select count(*) as n from urgent_warning where space = %s and browser = %s and at > now() - interval '1 hour'", (self.space, browser)).fetchone()["n"] >= WARNINGS:
                return None
            return c.execute("insert into urgent_warning (space, browser, conversation) values (%s, %s, %s) returning id", (self.space, browser, conversation)).fetchone()["id"]

    def case(self, key):
        """One that somebody of the staff may open: not a request that the customer has not sent."""
        row = self.db.one("select body from support_case where space = %s and id = %s and not waiting", self.space, key)
        if not row:
            raise ValueError("unknown case")
        return row["body"]

    def cases(self):
        return {r["id"]: r["body"] for r in self.db.all("select id, body from support_case where space = %s and not waiting order by at desc limit 50", self.space)}

    def log(self, conversation, event):
        return tracing.save(self.db, self.company.folder, self.space, conversation, event)
