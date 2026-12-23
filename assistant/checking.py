"""Looks again at the changes that nobody confirmed, until it is known how they ended. What there is to do is in the database, so a server that starts goes on with it."""
import datetime
import threading
import traceback

from . import changes, tracing
from .db import as_jsonb
from .guard import Gate, Session, package
from .knowledge import as_json
from .systems import CHECKS, SURE, Systems, as_wanted

EVERY = 1       # seconds between looking whether something is due


def look(db, company_of):
    """Takes one change that is due, and reads it again. Returns whether there was one. Several servers can do it at once: each change is taken by one."""
    row = db.one("""update action_done a set state = 'unknown', next_check = now() + interval '1 minute'
        from conversation c join release r on r.id = c.release
        where c.id = a.conversation and a.key = (select key from action_done where state in ('asking', 'unknown') and next_check <= now()
                                                 and exists (select 1 from conversation where id = action_done.conversation) order by next_check limit 1 for update skip locked)
        returning a.*, c.session, c.release, r.company, extract(epoch from now() - a.at)::float as since""")
    if not row:
        return False
    company, session = company_of(row["company"], row["release"]), Session(**row["session"])
    systems = Systems(db, company, row["space"])
    action = company.group(session.market, session.assistant, "action").get(row["action"]) or company.cards["action"][row["action"]]
    action = {**action, "id": row["action"]}
    try:
        thing, made = systems.outside.read(row["key"], session.customer, action["target"], row["target"])
        state = "done" if as_wanted(thing, made, row["wanted"]) else "failed" if row["since"] >= SURE else None
    except Exception:       # it does not answer to this either
        traceback.print_exc()
        thing, state = {}, None
    if state:
        now = {k: v for k, v in thing.items() if k != "owner"}
        tell(db, company, session, row, action, state, now)
    elif row["since"] >= CHECKS[-1]:
        tell(db, company, session, row, action, None)
    else:       # the next moment that has not gone by: a server that was stopped does not make up for the ones it missed
        db.run("update action_done set next_check = at + %s * interval '1 second' where key = %s and state = 'unknown'", next(s for s in CHECKS if s > row["since"]), row["key"])
    return True


def tell(db, company, session, row, action, state, thing=None):
    """How it ended, or that a person takes it: noted, told in the chat and to the model, all together or not at all."""
    words, systems = changes.Words(company, "en" if session.agent else session.language), Systems(db, company, row["space"])
    notices = []
    if state:
        text = changes.ended(words, action, state, thing, row["parameters"], (row["seen"] or {}).get("now"))
        says = f"It is now known that the action {action['id']} on {row['target']} {'was' if state == 'done' else 'was not'} done, and the chat told them: {text!r}."
    else:
        text = words.fixed("never_known")
        case = package(company, session, action["_dep"], "unconfirmed", f"{action['name']} on {row['target']} was asked for and the system never confirmed it. Check whether it was done before doing it again.",
                       {"action": action["id"], "result": "unknown", "rule": "unconfirmed"}, row["target"], [text])
        key = systems.save_case(row["conversation"], as_json([action["_dep"], "unconfirmed", row["target"], action["id"], row["key"]]), case)
        if key:
            systems.log(row["conversation"], {"kind": "handover", "case": key, "to": action["_dep"], "reason": "unconfirmed"})
        if not session.agent:
            notices = [x for x in Gate(company, systems, session, {}, None).passed(action["_dep"]) if x]
        says = f"It is still not known whether the action {action['id']} on {row['target']} was done, and a person will check it. The chat told them: {text!r}."
    with db.tx() as c:
        done = c.execute("""update action_done set state = coalesce(%s, state), result = coalesce(%s, result), checked_at = now(), next_check = null
                            where key = %s and state = 'unknown' and next_check is not null returning checked_at""", (state, as_jsonb(thing) if state else None, row["key"])).fetchone()
        if not done:        # another server has just told it
            return
        body = {"at": datetime.datetime.now().isoformat(timespec="seconds"), "kind": "news", "state": state or "unknown", "action": action["id"], "target": row["target"], "text": text, "notices": notices,
                "read": changes.hour(company.folder, session.market, done["checked_at"]) if state else None, "language": words.language}
        for event in [body, *(() if session.agent else tracing.shown(company, words.language, [("approved_text", x) for x in (text, *notices)]))]:
            c.execute("insert into event (space, conversation, body) values (%s, %s, %s)", (row["space"], row["conversation"], as_jsonb(event)))
        c.execute("update conversation set aside = aside || %s where id = %s", (as_jsonb([{"says": says}]), row["conversation"]))


def news(db, conversation, after=0):
    """What the page has not shown yet, and whether to go on asking."""
    if after is not None and (isinstance(after, bool) or not isinstance(after, int)):
        raise ValueError("that is not the number of a piece of news")
    if db.one("select 1 from conversation where id = %s and session->>'kind' = 'representative'", conversation):
        return {"news": [], "checking": False}      # whoever writes now is not the customer who asked for the change
    going_on = Systems.checking_in(db, conversation)       # asked first: what ends meanwhile is asked for again
    rows = db.all("select id, body from event where conversation = %s and id > %s and body->>'kind' = 'news' order by id", conversation, after or 0)
    return {"news": [{"id": r["id"], "at": r["body"]["read"], **{k: r["body"][k] for k in ("state", "text", "notices", "language")}} for r in rows], "checking": going_on}


def begin(db, company_of, stop=None):
    """In the background, while the server is open."""
    stop = stop or threading.Event()

    def go():
        while not stop.wait(EVERY):
            try:
                while look(db, company_of):
                    pass
            except Exception:       # the database may be down for a moment
                traceback.print_exc()

    threading.Thread(target=go, daemon=True, name="checking").start()
    return stop
