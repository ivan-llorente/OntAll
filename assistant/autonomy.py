"""What the chat does by itself in each country. Like a stop, it is not in the release and it is read again before each action.
The level of an action says the most that the chat may do. Autonomy only takes away from it: nothing (off), collecting the data for a person, the same with what the chat would have done noted apart (shadow),
or doing it for a part of the customers, which are always the same ones."""
import hashlib

from .db import as_jsonb

OFF, PERSON, SHADOW, CHAT = STATES = ("off", "person", "shadow", "chat")


def row(c, company, action, market):
    """The autonomy of an action in a country, as it is now. What nobody has decided is off. `c`: a transaction or the database."""
    found = c.execute("select * from autonomy where company = %s and action = %s and market = %s", (company, action, market)).fetchone()
    return found or {"company": company, "action": action, "market": market, "state": OFF, "share": 100, "reason": "Nobody has decided yet what the chat does with it.", "plan": None, "phase": None, "since": None, "by": None}


def place(customer, action, market):
    """Where a customer falls among all of them, from 0 to just under 100. It depends on nothing else, so it is the same in every conversation, and whoever is in the first 5 is also in the first 25."""
    return int.from_bytes(hashlib.sha256(f"{customer}|{action}|{market}".encode()).digest()[:8]) / 2**64 * 100


def inside(customer, action, market, share):
    return place(customer, action, market) < share


def of(row, customer, action, market):
    """What the gate needs of it: whether there is anything in that country, and whether the chat does it for this customer."""
    return {"on": row["state"] != OFF, "chat": row["state"] == CHAT and inside(customer, action, market, row["share"])}


# ---- Shadow: what the chat would have done, beside what the person did

WAITING = """select p.*, exists (select 1 from support_case s where s.conversation = p.conversation and not s.waiting and s.closed is null and s.kind <> 'complaint') as going,
                    exists (select 1 from support_case s where s.conversation = p.conversation and not s.waiting and s.closed is not null and s.closed > p.at and s.kind <> 'complaint') as closed
             from shadow_proposal p where p.outcome is null and (%s::text is null or p.conversation = %s) order by p.id for update of p skip locked"""
# What the person did in the case, with its page or with their own assistant. What was only prepared, or refused to them, was not done
DID = """select a.target, a.action, a.parameters from case_action a join support_case s on s.id = a.case_id where s.conversation = %(conversation)s and a.at >= %(at)s and a.state in ('done', 'failed', 'unknown', 'to_sign', 'declined')
         union all select d.target, d.action, d.parameters from action_done d join conversation v on v.id = d.conversation join support_case s on s.id = v.case_id where s.conversation = %(conversation)s and d.at >= %(at)s"""


def _alike(proposed, done):
    """Whether two actions are the same: "same", or "not_comparable" if only what somebody worded is different, because code cannot tell whether it says the same. Nothing if they are not."""
    def plain(v):
        return " ".join(v.split()).casefold() if isinstance(v, str) else v
    differ = [k for k in {**proposed, **done} if plain(proposed.get(k)) != plain(done.get(k))]
    return "same" if not differ else "not_comparable" if all(isinstance(proposed.get(k), str) and isinstance(done.get(k), str) for k in differ) else None


def settle(c, conversation=None, last=False):
    """Compares the proposals whose case is over, or that the person has already done. `last`: the data are about to be deleted, so what cannot be compared now never will be."""
    for p in c.execute(WAITING, (conversation, conversation)).fetchall():
        found = {_alike(p["parameters"], d["parameters"]) for d in c.execute(DID, p).fetchall() if (d["action"], d["target"]) == (p["action"], p["target"])}
        outcome = "same" if "same" in found else ("not_comparable" if "not_comparable" in found else "different") if p["closed"] and not p["going"] else "not_comparable" if last else None
        if outcome:
            c.execute("update shadow_proposal set outcome = %s, settled = now() where id = %s", (outcome, p["id"]))


def forget(c, conversation):
    """Before the data of a conversation are deleted: what came of its proposals stays, without what they said."""
    settle(c, conversation, last=True)
    c.execute("update shadow_proposal set parameters = %s where conversation = %s", (as_jsonb({}), conversation))
