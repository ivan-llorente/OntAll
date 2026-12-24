"""The second signature of what a human agent may not do alone. Each one is for one action, one thing, some values and some minutes, and is used once. The gate decides whether it is needed, and still checks all the rest.
When it is asked for, a mark of everything that the customer has is kept. If anything of it has changed when it is signed, it no longer counts. Who may sign is looked at before, in desk/second.py."""
import hashlib
import json

from . import hours

MINUTES = 30      # that a request lasts, if the action does not say another thing


def marks(things):
    """A mark of each thing of a customer: {"kind/id": mark}."""
    return {f"{kind}/{id}": hashlib.sha256(json.dumps(thing, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest() for kind, group in things.items() for id, thing in group.items()}


def moved(before, things):
    """What is not as it was: [(kind, id, "new", "gone" or "changed")]."""
    now = marks(things)
    return [(*key.split("/", 1), "new" if key not in before else "gone" if key not in now else "changed") for key in sorted({*before, *now}) if before.get(key) != now.get(key)]


def locked(c, wanted, action, target, parameters, things):
    """The signature that somebody gives now, as the gate wants it, or None if it does not count: it has to be for exactly that, in time, of another person, in a case that whoever asked still has, and with all the data of the customer as they were.
    wanted: {id, by}. `things`: all that the customer has, locked."""
    row = wanted and c.execute("""select g.* from second_signature g join support_case s on s.id = g.case_id where g.id = %s and g.action = %s and g.target = %s and g.state = 'asked' and g.expires > %s and g.asked_by <> %s
                                  and s.closed is null and s.assigned = g.asked_by for update of g""", (wanted["id"], action, target, hours.clock(), wanted["by"])).fetchone()
    return {"id": row["id"], "by": wanted["by"]} if row and row["parameters"] == parameters and not moved(row["fingerprint"], things) else None


def use(c, given, key):
    c.execute("update second_signature set state = 'signed', signed_by = %s, decided_at = %s, key = %s where id = %s", (given["by"], hours.clock(), key, given["id"]))


def give_back(c, key):
    """Nothing was asked of the system with it. The data changed at that very moment, so the next look says that it no longer counts."""
    c.execute("update second_signature set state = 'asked', signed_by = null, decided_at = null, key = null where key = %s", (key,))


def over(c, id, state, why="", by=None):
    """Ends a request that was not signed. What the customer confirmed in the chat can be asked for again; what they said by telephone begins again. Returns whether it was still waiting."""
    row = c.execute("update second_signature set state = %s, why = %s, signed_by = %s, decided_at = %s where id = %s and state in ('asked', 'more') returning prepared", (state, why, by, hours.clock(), id)).fetchone()
    if row:
        c.execute("update case_action set state = case when by_phone then 'unsigned' else 'confirmed' end, ended = now() where id = %s and state in ('to_second', 'running')", (row["prepared"],))
    return bool(row)


def withdraw(c, case, why):
    """Those of a case that nobody has signed."""
    for r in c.execute("select id from second_signature where case_id = %s and state in ('asked', 'more')", (case,)).fetchall():
        over(c, r["id"], "withdrawn", why)
