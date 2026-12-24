"""What a conversation leaves written, so that it can be rebuilt later, and for how long. The figures that the gate looked at go apart from the events,
because they are deleted after some days and the result stays. The staff's page of all this is desk/conversations.py."""
import datetime
import re
import threading
import traceback

from . import autonomy, hours
from .db import as_jsonb
from .settings import setting

IDLE = datetime.timedelta(minutes=30)         # without messages, a conversation has ended
PROMISED = datetime.timedelta(minutes=5)      # after a promise, when it is looked at whether somebody has the case
EVERY = 60                                    # seconds between looking whether something is due
GONE = "•••"                                  # in the place of a figure that has been deleted
FIGURE = re.compile(r"\d(?:[\d.,:/\u00a0\u202f'-]*\d)?")
MESSAGES = ("said", "reply", "shown", "news", "search", "error", "pressed")      # the events with words of the conversation
MANY = 200                                    # conversations that are forgotten in a turn


# ---- What is kept

def apart(event):
    """A decision without its values, and them: [(position, name, value)]. Position 0 is what was asked for, and the rest are the checks, from 1."""
    values = [(0, f"parameter.{k}", v) for k, v in (event.get("parameters") or {}).items() if v is not None]
    values += [(n, k, v) for n, s in enumerate(event.get("steps") or [], 1) for k, v in (s.get("values") or {}).items() if v is not None]
    body = {k: v for k, v in event.items() if k != "parameters"}
    if "steps" in event:
        body["steps"] = [{k: v for k, v in s.items() if k != "values"} for s in event["steps"]]
    return body, values


def save(db, company, space, conversation, event):
    """Writes an event, and returns its number. Everything that happens in a conversation comes through here."""
    if event.get("kind") != "decision":
        return db.one("insert into event (space, conversation, body) values (%s, %s, %s) returning id", space, conversation, as_jsonb(event))["id"]
    body, values = apart(event)
    kept = setting(db, company, "trace.keep_values")
    if not kept:
        return db.one("insert into event (space, conversation, body) values (%s, %s, %s) returning id", space, conversation, as_jsonb({**body, "kept": False}))["id"]
    days = setting(db, company, "trace.days")
    return db.one("""with e as (insert into event (space, conversation, body) values (%s, %s, %s) returning id, at),
                          v as (insert into gate_value (event, position, name, value, expires)
                                select e.id, x.position, x.name, x.value, e.at + %s * interval '1 day' from e, jsonb_to_recordset(%s) x(position smallint, name text, value jsonb))
                     select id from e""", space, conversation, as_jsonb({**body, "kept": True}), days, as_jsonb([{"position": n, "name": k, "value": v} for n, k, v in values]))["id"]


def promised(company, language, text):
    """The team that a text of the chat says that the case has been passed to, or None. It is the approved text of a handover, letter for letter."""
    texts = (company.languages.get("approved_texts") or {}).get("handover") or {}
    text_of = texts.get(language) or texts.get("en")
    return next((d for d in company.cards["department"] if text_of.replace("{department}", company.department(d, language)) == text), None) if text_of else None


def shown(company, language, texts):
    """The events of what a customer has just been shown. texts: [(origin, text)], with origin `model`, `approved_text` or `interface`: who wrote it."""
    for origin, text in texts:
        if text:
            to = promised(company, language, text) if origin == "approved_text" else None
            yield {"at": hours.clock().isoformat(timespec="seconds"), "kind": "shown", "origin": origin, "text": text, "language": language, **({"to": to} if to else {})}


def pieces(db, company, release, cards):
    """The version that each piece had for the customers of that release: [[kind, id, version]], without a version if it was never published. cards: [(kind, id)]."""
    found = {(r["kind"], r["card"]): r["version"] for r in db.all("""select v.kind, v.card, max(v.version) as version from piece_version v
        where v.company = %s and (v.kind, v.card) in (select * from unnest(%s::text[], %s::text[])) and v.publication <= (select max(id) from publication where company = %s and release = %s)
        group by v.kind, v.card""", company, [k for k, _ in cards], [i for _, i in cards], company, release)} if cards else {}
    return [[kind, id, found.get((kind, id))] for kind, id in cards]


def ended(last_at, now=None):
    return (now or hours.clock()) - last_at >= IDLE


# ---- What is looked at later

def check_promises(db, now=None, space=None):
    """Compares each promise with the cases that there are. One that nobody has not received is written down as such, and nothing else is done. Returns how many were looked at."""
    now = now or hours.clock()
    return db.run("""insert into promise_check (event, team, arrived, "case", at)
        select e.id, e.body->>'to', s.id is not null, s.id, %s from event e
        left join lateral (select id from support_case where conversation = e.conversation and not waiting and body->>'department' = e.body->>'to' order by at desc limit 1) s on true
        where e.body->>'kind' = 'shown' and e.body ? 'to' and e.at <= %s and (%s::text is null or e.space = %s) and not exists (select 1 from promise_check where event = e.id)
        on conflict do nothing""", now, now - PROMISED, space, space)


def _without(text, values):
    for value in values:
        text = re.sub(re.escape(value), GONE, text, flags=re.IGNORECASE)
    return FIGURE.sub(GONE, text)


def _emptied(value, values):
    """The same, whatever it has inside: every text without its figures."""
    if isinstance(value, str):
        return _without(value, values)
    if isinstance(value, list):
        return [_emptied(x, values) for x in value]
    if isinstance(value, dict):
        return {k: _emptied(v, values) for k, v in value.items()}
    return None if isinstance(value, (int, float)) and not isinstance(value, bool) else value


TEXTS = {"text", "reply", "first", "results", "notices", "words", "error"}      # of those events, what somebody wrote. The rest says what happened


def _scrub(c, key, values):
    """Takes the values, and any figure, out of the messages of a conversation."""
    values = sorted((v for v in values if len(v.strip()) > 1), key=len, reverse=True)
    for r in c.execute("select id, body from event where conversation = %s and body->>'kind' = any(%s)", (key, list(MESSAGES))).fetchall():
        body = {k: _emptied(v, values) if k in TEXTS else v for k, v in r["body"].items()}
        if body != r["body"]:
            c.execute("update event set body = %s where id = %s", (as_jsonb(body), r["id"]))
    for r in c.execute("select id, note from fault_report where conversation = %s and note <> ''", (key,)).fetchall():
        c.execute("update fault_report set note = %s where id = %s", (_without(r["note"], values), r["id"]))


def forget(c, key):
    """Deletes what a conversation keeps of its customer: the values, what the assistant remembers of it and the figures of its messages. What was decided and done stays.
    `complaint` is not touched: what a customer complains of is kept letter for letter."""
    autonomy.forget(c, key)
    values = {r["value"] for r in c.execute("""select g.value #>> '{}' as value from gate_value g join event e on e.id = g.event where e.conversation = %s and jsonb_typeof(g.value) = 'string' and g.name like 'parameter.%%'
        union select text from should_hide where conversation = %s
        union select p.value from action_done a, jsonb_each_text(a.parameters) p where a.conversation = %s and jsonb_typeof(a.parameters->p.key) = 'string'
        union select p.value from to_sign t, jsonb_each_text(t.parameters) p where starts_with(t.key, %s) and jsonb_typeof(t.parameters->p.key) = 'string'""", (key, key, key, f"{key}:")).fetchall()}
    contacts = c.execute("select body->'contact' as contact from support_case where conversation = %s and jsonb_typeof(body->'contact') = 'object'", (key,)).fetchall()
    values |= {v for r in contacts for v in r["contact"].values() if isinstance(v, str)}
    _scrub(c, key, values)
    c.execute("delete from gate_value where event in (select id from event where conversation = %s)", (key,))
    c.execute("delete from snapshot where starts_with(key, %s)", (f"session/{key}/",))
    c.execute("update action_done set parameters = '{}', wanted = '{}', seen = null, result = null where conversation = %s", (key,))
    c.execute("update to_sign set parameters = '{}' where starts_with(key, %s)", (f"{key}:",))
    c.execute("""update support_case set body = body || jsonb_build_object('original_words', '', 'customer_note', null, 'explained', null, 'contact', null, 'already_said', '[]'::jsonb,
                 'summary_en', 'The details were deleted, because the time that they are kept has passed.') where conversation = %s and body->>'reason' <> 'complaint'""", (key,))
    c.execute("update support_case set body = body || jsonb_build_object('customer_note', null, 'explained', null, 'contact', null) where conversation = %s and body->>'reason' = 'complaint'", (key,))
    # What the person who had the case wrote, and what the AI wrote for them. That there was a message, an action or an answer stays
    of = "case_id in (select id from support_case where conversation = %s)"
    for r in c.execute(f"select id, text, translated, reason from case_message where {of}", (key,)).fetchall():
        c.execute("update case_message set text = %s, translated = %s, reason = %s, sources = '[]' where id = %s", (*(r[x] and _without(r[x], values) for x in ("text", "translated", "reason")), r["id"]))
    c.execute(f"update case_action set parameters = '{{}}', seen = null, note = '' where {of}", (key,))
    c.execute(f"update case_help set result = null where {of}", (key,))
    c.execute(f"update exception_request set parameters = '{{}}', other = null, reason = '', note = '' where {of}", (key,))
    c.execute("delete from event_text where event in (select id from event where conversation = %s)", (key,))
    c.execute("update support_case set outcome = case when outcome is not null then '' end, reply = null where conversation = %s and (outcome is not null or reply is not null)", (key,))
    c.execute("delete from should_hide where conversation = %s", (key,))
    c.execute("""update conversation set forgotten = now(), pending = null, aside = '[]',
                 session = session || '{"last_words": "", "unseen": [], "heard": 0}' where id = %s""", (key,))


def expire(db, now=None, space=None):
    """Deletes what has been kept for as long as the company says. Returns how many conversations were forgotten."""
    now, n = now or hours.clock(), 0
    for company in [r["company"] for r in db.all("select distinct company from release")]:
        days = datetime.timedelta(setting(db, company, "trace.days"))
        rows = db.all("""select c.id from conversation c join release r on r.id = c.release where r.company = %s and c.forgotten is null and c.last_at <= %s and (%s::text is null or c.space = %s)
                         and not exists (select 1 from action_done a where a.conversation = c.id and a.state in ('asking', 'unknown') and a.next_check is not null) order by c.last_at limit %s""", company, now - days, space, space, MANY)
        for r in rows:
            with db.tx() as c:
                if c.execute("select 1 from conversation where id = %s and forgotten is null and last_at <= %s and (busy_until is null or busy_until < now()) for update skip locked", (r["id"], now - days)).fetchone():
                    forget(c, r["id"])
                    n += 1
    with db.tx() as c:      # a conversation that goes on for longer than that keeps only what is recent. What somebody was called is also in its messages
        gone = c.execute("""delete from gate_value g using event e where e.id = g.event and g.expires <= %s and (%s::text is null or e.space = %s)
                            returning e.conversation, g.position, g.value""", (now, space, space)).fetchall()
        for key in {r["conversation"] for r in gone if r["position"] == 0 and isinstance(r["value"], str)}:
            _scrub(c, key, {r["value"] for r in gone if r["conversation"] == key and r["position"] == 0 and isinstance(r["value"], str)})
    return n


def kept(db, company, days=None):
    """How many decisions have values. With `days`, how many of them are older than that."""
    return db.one("""select count(distinct g.event) as n from gate_value g join event e on e.id = g.event join conversation c on c.id = e.conversation join release r on r.id = c.release
                     where r.company = %s and (%s::int is null or e.at <= now() - %s * interval '1 day')""", company, days, days)["n"]


def shorten(c, company, days):
    """Fewer days are kept from now on, also of what there already is. What is over is deleted at once."""
    of = "using event e, conversation v, release r where e.id = g.event and v.id = e.conversation and r.id = v.release and r.company = %s"
    c.execute(f"delete from gate_value g {of} and e.at <= now() - %s * interval '1 day'", (company, days))
    c.execute(f"update gate_value g set expires = least(g.expires, e.at + %s * interval '1 day') {of.replace('using', 'from')}", (days, company))


def drop(c, company):
    """Nothing is kept any more, and what there is, is deleted."""
    c.execute("delete from gate_value g using event e, conversation v, release r where e.id = g.event and v.id = e.conversation and r.id = v.release and r.company = %s", (company,))


def begin(db, stop=None):
    """In the background, while the server is open. What there is to do is in the database, so nothing is lost if it was closed."""
    stop = stop or threading.Event()

    def go():
        while True:
            try:
                check_promises(db)
                expire(db)
                with db.tx() as c:
                    autonomy.settle(c)
            except Exception:       # the database may be down for a moment
                traceback.print_exc()
            if stop.wait(EVERY):
                return

    threading.Thread(target=go, daemon=True, name="tracing").start()
    return stop
