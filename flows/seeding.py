"""Brings in the invented people of operations and the orders or the charges of the flows, if they are not there. What somebody has changed since stays.
Somebody who already uses the console has no name here: they only get what a rule of the flows reads of them."""
from assistant.db import as_jsonb

from . import cards


def seed(db, company):
    if not cards.there(company):
        return
    with db.tx() as c:
        c.execute("select pg_advisory_xact_lock(7263, hashtext(%s))", (company,))      # as desk/people.py: two at once take turns
        for id, p in cards.people(company).items():
            if "name" not in p:
                c.execute("update human_agent a set body = %s || a.body from person p where p.company = %s and p.id = %s and a.space = p.company and a.id = p.human_agent", (as_jsonb(p["agent"]), company, id))
                continue
            agent = f"flows-{id}"
            if c.execute("insert into person (company, id, name, human_agent, responsible) values (%s, %s, %s, %s, %s) on conflict do nothing", (company, id, p["name"], agent, p["responsible"])).rowcount:
                for x in p["permissions"]:
                    c.execute("insert into permission (company, person, key, departments, markets, given_by) values (%s, %s, %s, %s, %s, 'load.py')", (company, id, x["key"], x["departments"], x["markets"]))
            c.execute("insert into human_agent values (%s, %s, %s) on conflict do nothing", (company, agent, as_jsonb(p["agent"])))
        for id, more in cards.settings(company).get("customers", {}).items():
            c.execute("update thing set body = %s || body where space = %s and kind = 'customer' and id = %s", (as_jsonb(more), company, id))
        for kind, group in cards.settings(company).get("things", {}).items():
            for id, thing in group.items():
                c.execute("insert into thing values (%s, %s, %s, %s, %s) on conflict do nothing", (company, kind, id, thing["owner"], as_jsonb(thing)))
