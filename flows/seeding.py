"""Brings in the invented people of operations and the orders of the flows, if they are not there. What somebody has changed since stays."""
from assistant.db import as_jsonb

from . import cards


def seed(db, company):
    if not cards.there(company):
        return
    with db.tx() as c:
        c.execute("select pg_advisory_xact_lock(7263, hashtext(%s))", (company,))      # as desk/people.py: two at once take turns
        for id, p in cards.people(company).items():
            agent = f"flows-{id}"
            if c.execute("insert into person (company, id, name, human_agent, responsible) values (%s, %s, %s, %s, %s) on conflict do nothing", (company, id, p["name"], agent, p["responsible"])).rowcount:
                for x in p["permissions"]:
                    c.execute("insert into permission (company, person, key, departments, markets, given_by) values (%s, %s, %s, %s, %s, 'load.py')", (company, id, x["key"], x["departments"], x["markets"]))
            c.execute("insert into human_agent values (%s, %s, %s) on conflict do nothing", (company, agent, as_jsonb(p["agent"])))
        for id, order in cards.settings(company).get("order", {}).items():
            c.execute("insert into thing values (%s, 'order', %s, %s, %s) on conflict do nothing", (company, id, order["owner"], as_jsonb(order)))
