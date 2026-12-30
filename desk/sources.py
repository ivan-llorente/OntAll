"""The documents of the company: what each one says, passage by passage, and how much it weighs. The assistant does not search in them.
What a document says is information, never an order. Nobody but the people of its department says how much it weighs: neither the AI nor whoever loads it."""
import base64
import binascii
import collections
import datetime
import difflib
import hashlib
import re

from assistant.db import as_jsonb
from assistant.loading import FOLDER, check

from . import hiding, people, reading
from .content import made_topics, number, on_published, one_of, own_topics, release_of
from .drafts import ODD
from .errors import Changed, Mistake

WEIGHTS = {"rules": "Rules", "helps": "Helps", "signal": "Signal only"}
AT_A_TIME, TOPICS, TICKETS = 100, 12, 3000      # passages of a page, topics to start with, and passages read to order them
LONGEST = 200                                   # of a name
STATES = ("stopped", "replaced", "expired", "future", "waiting", "in_use")
RAW = FOLDER.parent / "knowledge-raw"           # the invented documents of the example


# ---- How each source is today

# One row for each source, with the version that counts today: the last one whose day has come or, if none has, the first that will
TODAY = """
  select s.*, v.id as version, v.number, v.file_name, v.valid_from, v.valid_until, v.replaces, v.customer_data, v.pages, v.unread, v.notices, v.added, v.by as added_by, current_date as today,
         case when s.state = 'stopped' then 'stopped'
              when exists (select 1 from source_version o join source r on r.id = o.source
                           where o.replaces = s.id and r.state = 'in_use' and r.weight in ('rules', 'helps') and (o.valid_from is null or o.valid_from <= current_date)) then 'replaced'
              when v.valid_until < current_date then 'expired'
              when v.valid_from > current_date then 'future'
              when s.weight is null then 'waiting' else 'in_use' end as standing
  from source s join lateral (select * from source_version x where x.source = s.id
                              order by (x.valid_from is null or x.valid_from <= current_date) desc, case when x.valid_from > current_date then x.valid_from end, x.number desc limit 1) v on true
  where s.company = %s"""


def _all(db, company, on=None):
    """`on`: as they will be that day."""
    today = TODAY.replace("current_date", f"date '{on.isoformat()}'") if on else TODAY
    return db.all(f"{today} order by s.updated desc, s.id desc", company)


def _one(db, company, id):
    row = db.one(f"{TODAY} and s.id = %s", company, id)
    if not row:
        raise Mistake("There is no such source.")
    return row


def material(db, company, id):
    """What may be used of a source to write cards, for whoever turns passages into cards: {weight, standing, passages}.
    `standing` is in_use, or expired, replaced or future, whose passages only count as history or for later. Without a weight there is nothing."""
    s = _one(db, company, id)
    if s["standing"] == "stopped":
        raise Mistake("This source is not used any more.")
    if not s["weight"]:
        raise Mistake("Nobody has said how much this source weighs, so it cannot be used.")
    return {**{k: s[k] for k in ("id", "name", "department", "markets", "language", "internal", "weight", "standing", "version", "valid_from", "valid_until")}, "passages": _passages(db, s["version"])}


def _passages(db, version, begins=0, many=None):
    return db.all("select id, position, kind, text, cells, place, notes, language, hash from passage where source_version = %s and position > %s order by position limit %s", version, begins, many)


# ---- Who

def _may(who, verb, department, markets):
    """In every country where it applies, because it changes what is known of all of them."""
    return all(people.may(who, verb, department=department, market=m) for m in markets or [None])


def _need(who, verb, department, markets):
    for m in markets or [None]:
        people.need(who, verb, department=department, market=m)


def _weighs(who, department, markets):
    return _may(who, "sign_as_owner", department, markets)


def _inside(who, department):
    """Whether they have a permission in that department. One without departments is of all of them."""
    return who.active and any(not p["departments"] or department in p["departments"] for p in who.permissions)


def _reads(who, source):
    return not source["internal"] or _inside(who, source["department"])


# ---- What the page sends

def _content(given):
    """The document: a file, in base64, or a text that somebody pasted. Returns what was read, the bytes and the name of the file."""
    if given.get("text") is not None:
        read = reading.read_text(given["text"])
        return read, given["text"].encode("utf-8", "replace"), None
    name = given.get("file_name")
    reading.kind_of(name)
    content = given.get("content")
    if not isinstance(content, str):
        raise Mistake("Choose a file, or paste a text.", "file")
    if len(content) > reading.BYTES * 4 / 3 + 4:
        raise Mistake("This file is too big: 20 MB at most.", "file")
    try:
        content = base64.b64decode(content, validate=True)
    except binascii.Error:
        raise Mistake(ODD, "file") from None
    return reading.read(name, content), content, name


def _listed(given, name):
    value = given.get(name, [])
    if not isinstance(value, list) or len(value) > 200 or not all(isinstance(x, str) and len(x) <= 500 for x in value):
        raise Mistake(ODD, name)
    return [x for x in value if x.strip()]


def _hidden(c, given, read):
    """Takes customers' data out of what was read. `kept`: what the person says that is not a customer's, only if it may be. `hide`: what they saw and the program did not."""
    c_names = [c.info["name"], *(d["name"] for d in c.cards["department"].values()), *(m["name"] for m in c.info["markets"].values()),
               *(r["name"] for r in c.db.all("select body->>'name' as name from source_card where release = %s and kind in ('product', 'service', 'action')", c.release))]
    found, kept = hiding.find(read["passages"], c_names, _listed(given, "hide")), set(_listed(given, "kept"))
    for f in found:
        f["kept"] = f["may_keep"] and f["value"] in kept
        if f["kind"] == "other" and not f["times"] and not f["kept"]:
            raise Mistake(f"“{f['value']}” is not in the document. Write it as it is there.", "hide")
    out = [f for f in found if not f["kept"]]
    return found, out, hiding.hide(read["passages"], out) if out else read["passages"]


def _date(given, name):
    value = given.get(name)
    if value in (None, ""):
        return None
    try:
        return datetime.date.fromisoformat(value)
    except (TypeError, ValueError):
        raise Mistake("This date is not valid.", name) from None


def _dates(given):
    begins, ends = _date(given, "valid_from"), _date(given, "valid_until")
    if begins and ends and ends < begins:
        raise Mistake("It cannot stop being valid before it begins.", "valid_until")
    return begins, ends


def _details(c, given):
    """What a person says of a source. Nothing is taken for granted: what is missing is asked for."""
    name = given.get("name")
    if not isinstance(name, str) or not (name := reading.tidy(name).replace("\n", " ")):
        raise Mistake("Give it a name.", "name")
    if len(name) > LONGEST:
        raise Mistake(f"The name is too long: {LONGEST} letters at most.", "name")
    if given.get("department") not in c.cards["department"]:
        raise Mistake("Say which department it belongs to.", "department")
    markets = given.get("markets")
    if markets != "all" and (not isinstance(markets, list) or not markets or not all(isinstance(m, str) and m in c.info["markets"] for m in markets)):
        raise Mistake("Say in which countries it applies.", "markets")
    markets = [] if markets == "all" else [m for m in c.info["markets"] if m in markets]
    if given.get("language") not in c.languages["languages"]:
        raise Mistake("Say in which language it is.", "language")
    if not isinstance(given.get("internal"), bool):
        raise Mistake("Say whether it has internal content.", "internal")
    return {"name": name, "department": given["department"], "markets": markets, "language": given["language"], "internal": given["internal"]}


def _weight(given, needed):
    value = one_of(given, "weight", WEIGHTS, "Choose how much it weighs.")
    if needed and not value:
        raise Mistake("Choose how much it weighs.", "weight")
    return value


def _fits(weight, customer_data, replaces):
    if customer_data and weight not in (None, "signal"):
        raise Mistake("This document has customers' data. It can only be a signal.", "weight")
    if replaces and weight == "signal":
        raise Mistake("A signal proves nothing, so it cannot replace another source.", "replaces")


# ---- Reading, adding and changing

def _already(db, company, sha):
    return db.one("select s.id, s.name, v.number from source_version v join source s on s.id = v.source where s.company = %s and v.sha256 = %s", company, sha)


def _company(db, company):
    row = db.one("select id from release where company = %s and active", company)
    if not row:
        raise ValueError(f"{company} is not loaded. Run: uv run python load.py")
    return release_of(db, company, row["id"])


def _looked(given):
    """The program does not find every name, so somebody has to look before anything is saved."""
    if given.get("looked") is not True:
        raise Mistake("Look at the passages first, and say that no customer's data is left.", "looked")


def source_read(db, company, who, given):
    """What a document says, before saving it. It writes nothing, and it does not call the model."""
    if not people.somewhere(who, "add_source"):
        people.need(who, "add_source")
    c, source = _company(db, company), _one(db, company, number(given, "source")) if given.get("source") else None
    if source:
        _need_version(who, source)
    read, content, name = _content(given)
    if already := _already(db, company, hashlib.sha256(content).hexdigest()):
        return {"already": already}
    found, out, passages = _hidden(c, given, read)
    whole = "\n".join(p["text"] for p in passages)
    result = {"kind": reading.KINDS[read["kind"]], "pages": read["pages"], "unread": read["unread"], "notices": read["notices"], "total": len(passages), "passages": passages[:AT_A_TIME],
              "found": found, "customer_data": bool(out),
              "says": {"name": (hiding.hide([{"text": read["title"], "place": {}, "cells": None}], out)[0]["text"] if read["title"] else _called(name, out))[:LONGEST],
                       "language": reading.language_of(whole, c.languages["languages"]), "markets": reading.countries_in(whole, {k: m["name"] for k, m in c.info["markets"].items()}),
                       "dates": reading.dates_in(passages), "internal": sum(bool(re.search(r"\binternal(?:ly)?\b", p["text"], re.I)) for p in passages)}}
    if source:
        last = db.one("select id, number from source_version where source = %s order by number desc limit 1", source["id"])
        result["changes"] = {"with": last["number"], **_told(compare(_passages(db, last["id"]), _hashed(passages, source["language"], c)))}
    return result


def _called(file_name, out):
    """A name for a document that has no title. That of the file may say who it is about."""
    if not file_name or hiding.named(file_name, out):
        return ""
    words = re.sub(r"[-_]+", " ", file_name.rpartition(".")[0]).strip()
    return words[:1].upper() + words[1:]


def _hashed(passages, language, c):
    known = c.languages["languages"]
    for p in passages:
        said = next((v for h, v in p["cells"] or [] if h.casefold() in ("language", "lang") and v in known), None)
        long = len(p["text"].split()) >= 8 and p["kind"] != "row"
        p["language"] = said or (reading.language_of(p["text"], known, 4) if long else None) or language
        p["hash"] = hashlib.sha256(" ".join(p["text"].split()).encode()).hexdigest()[:32]
    return passages


def _save(tx, c, source, number_, by, read, content, name, out, passages, dates, replaces, language):
    """The file and its passages, inside the caller's transaction."""
    version = tx.execute("""insert into source_version (source, number, file_name, sha256, valid_from, valid_until, replaces, customer_data, pages, unread, notices, bytes, by)
                            values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) returning id""",
                         (source, number_, f"document.{read['kind']}" if name and out and hiding.named(name, out) else name, hashlib.sha256(content).hexdigest(), *dates, replaces, bool(out),
                          read["pages"], read["unread"], read["notices"], len(content), by)).fetchone()["id"]
    if not out:
        tx.execute("insert into source_file values (%s, %s)", (version, content))
    with tx.cursor() as cur:
        cur.executemany("insert into passage (source_version, position, kind, text, cells, place, notes, language, hash) values (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
                        [(version, p["position"], p["kind"], p["text"], p["cells"] and as_jsonb(p["cells"]), as_jsonb(p["place"]), p["notes"], p["language"], p["hash"]) for p in _hashed(passages, language, c)])


def _alone(tx, company):
    tx.execute("select pg_advisory_xact_lock(7266, hashtext(%s))", (company,))      # the same file twice at once is loaded once


def source_add(db, company, who, given):
    """Saves a document as a new source or, with `source`, as another version of one. What is saved no longer has customers' data."""
    if given.get("source"):
        return _add_version(db, company, who, given)
    c = _company(db, company)
    details = _details(c, given)
    _looked(given)
    _need(who, "add_source", details["department"], details["markets"])
    owner = _weighs(who, details["department"], details["markets"])
    weight = _weight(given, owner)
    if weight and not owner:
        _need(who, "sign_as_owner", details["department"], details["markets"])
    dates, replaces = _dates(given), _replaced(db, company, who, given)
    read, content, name = _content(given)
    found, out, passages = _hidden(c, given, read)
    _nameless(c, details["name"], out)
    _fits(weight, bool(out), replaces)
    with db.tx() as tx:
        _alone(tx, company)
        if already := _already(db, company, hashlib.sha256(content).hexdigest()):
            return {"already": already}
        id = tx.execute("insert into source (company, department, name, kind, weight, markets, language, internal, by) values (%s, %s, %s, %s, %s, %s, %s, %s, %s) returning id",
                        (company, details["department"], details["name"], read["kind"], weight, details["markets"], details["language"], details["internal"], who.id)).fetchone()["id"]
        _save(tx, c, id, 1, who.id, read, content, name, out, passages, dates, replaces, details["language"])
        people.note(tx, company, who, "added a source", "source", id, {"weight": weight, "passages": len(passages), **_noted(found)})
    return {"id": id}


def _noted(found):
    """For the record: how much was hidden and what a person said that is not a customer's. Never the data."""
    count = lambda kept: dict(collections.Counter(f["kind"] for f in found if f["kept"] is kept))  # noqa: E731
    return {k: v for k, v in (("hidden", count(False)), ("not_a_customers", count(True))) if v}


def _nameless(c, name, out):
    if hiding.find([{"kind": "paragraph", "text": name, "place": {}, "cells": None}], [c.info["name"]]) or any(hiding.named(name, [f]) for f in out if f["kind"] == "name"):
        raise Mistake("The name has a customer's data. Call it another way.", "name")


def _replaced(db, company, who, given):
    """The source that this one replaces. It will stop counting, so it takes the same permission there."""
    if not given.get("replaces"):
        return None
    other = _one(db, company, number(given, "replaces"))
    if not _weighs(who, other["department"], other["markets"]):
        raise Mistake(f"“{other['name']}” belongs to another department or country: only its owner can replace it.", "replaces")
    return other["id"]


def _need_version(who, source):
    """A new version has the weight that the source had. So whoever cannot give it cannot add one, once it has it."""
    _need(who, "add_source", source["department"], source["markets"])
    if source["weight"] and not _weighs(who, source["department"], source["markets"]):
        raise Mistake("Somebody of its department has said how much this source weighs, so only they can add a version. You can add the document as another source.")


def _add_version(db, company, who, given):
    c, source = _company(db, company), _one(db, company, number(given, "source"))
    _need_version(who, source)
    _looked(given)
    dates = _dates(given)
    read, content, name = _content(given)
    found, out, passages = _hidden(c, given, read)
    if out and source["weight"] not in (None, "signal"):
        raise Mistake(f"This version has customers' data, and the source is “{WEIGHTS[source['weight']]}”. Add it as another source, that will only be a signal.")
    with db.tx() as tx:
        _alone(tx, company)
        if already := _already(db, company, hashlib.sha256(content).hexdigest()):
            return {"already": already}
        _revised(tx, source, given, kind=read["kind"])
        last = tx.execute("select number, replaces from source_version where source = %s order by number desc limit 1", (source["id"],)).fetchone()
        _save(tx, c, source["id"], last["number"] + 1, who.id, read, content, name, out, passages, dates, last["replaces"], source["language"])
        _copied(tx, source["id"])
        people.note(tx, company, who, "added a version of a source", "source", source["id"], {"number": last["number"] + 1, "passages": len(passages), **_noted(found)})
    return {"id": source["id"]}


def _copied(c, source):
    """What was understood of a passage, and what somebody decided about it, goes on in another version if its words are the same."""
    pairs = """select distinct on (n.id) n.id as new, o.id as old from passage n join source_version v on v.id = n.source_version join source_version w on w.source = v.source and w.number < v.number
               join passage o on o.source_version = w.id and o.hash = n.hash {} where v.source = %s and v.number = (select max(number) from source_version where source = v.source) order by n.id, w.number desc"""
    c.execute(f"""insert into passage_read (passage, extraction, key, knowledge, why, kinds, topics, concepts, markets, unsaid, internal, valid_from, valid_until, subject, at)
                  select x.new, r.extraction, r.key, r.knowledge, r.why, r.kinds, r.topics, r.concepts, r.markets, r.unsaid, r.internal, r.valid_from, r.valid_until, r.subject, r.at
                  from ({pairs.format('join passage_read k on k.passage = o.id')}) x join passage_read r on r.passage = x.old on conflict do nothing""", (source,))
    c.execute(f"""insert into loose_passage (passage, subject, decision, asked_to, draft, by, at) select x.new, r.subject, r.decision, r.asked_to, r.draft, r.by, r.at
                  from ({pairs.format('join loose_passage k on k.passage = o.id')}) x join loose_passage r on r.passage = x.old on conflict do nothing""", (source,))


def _revised(tx, source, given, **changes):
    """Changes the row, if nobody has since the page was read."""
    fields = "".join(f", {k} = %s" for k in changes)
    if not tx.execute(f"update source set revision = revision + 1, updated = now(){fields} where id = %s and revision = %s", (*changes.values(), source["id"], number(given, "revision"))).rowcount:
        raise Changed("Somebody changed this source meanwhile. Reload to see it as it is now.")


def source_set(db, company, who, given):
    """Corrects what was said of a source, or gives it a weight. The dates are those of one version."""
    from . import updating      # it reads the pieces, and they read the sources
    c, source = _company(db, company), _one(db, company, number(given, "id"))
    before = (source["department"], source["markets"])
    changes, said = {}, []
    if "name" in given:
        details = _details(c, given)
        for place in (before, (details["department"], details["markets"])):
            _need(who, "add_source", *place)
            if source["weight"]:
                _need(who, "sign_as_owner", *place)      # it is already used with these countries and dates
        _nameless(c, details["name"], [])
        changes.update({k: v for k, v in details.items() if v != source[k]})
        said.append("corrected a source")
    if "weight" in given:
        _need(who, "sign_as_owner", changes.get("department", source["department"]), changes.get("markets", source["markets"]))
        _need(who, "sign_as_owner", *before)
        weight = _weight(given, True)
        if weight != source["weight"]:
            changes["weight"] = weight
            said.append("said how much a source weighs")
    versions = db.all("select id, customer_data, replaces from source_version where source = %s", source["id"])
    _fits(changes.get("weight", source["weight"]), any(v["customer_data"] for v in versions), any(v["replaces"] for v in versions))
    dates = _dates(given) if "name" in given else None
    if not said:
        raise Mistake(ODD)
    alone = updating.without_rule(db, company, source) if source["weight"] == "rules" and changes.get("weight", "rules") != "rules" else []
    with db.tx() as tx:
        _revised(tx, source, given, **changes)
        updating.lose(tx, company, alone, source["id"], "weight")
        if dates:
            version = number(given, "version")
            if version not in {v["id"] for v in versions}:
                raise Mistake(ODD, "version")
            tx.execute("update source_version set valid_from = %s, valid_until = %s where id = %s", (*dates, version))
        for what in said:
            people.note(tx, company, who, what, "source", source["id"], {"before": {k: source[k] for k in changes}, "after": changes, **({"valid": dates} if dates else {})})
    return {}


def source_use(db, company, who, given):
    """Stops using a source, or uses it again. Whoever may add it can stop it, but only who says its weight can bring it back."""
    source, use = _one(db, company, number(given, "id")), given.get("use")
    if not isinstance(use, bool):
        raise Mistake(ODD)
    _need(who, "sign_as_owner" if use and source["weight"] else "add_source", source["department"], source["markets"])
    with db.tx() as tx:
        _revised(tx, source, given, state="in_use" if use else "stopped")
        people.note(tx, company, who, "used a source again" if use else "stopped using a source", "source", source["id"])
    return {}


# ---- Two versions of a document

def compare(before, now):
    """What happened to each passage: {same, changed: [(before, now)], new, removed}. One that only moved is the same."""
    waiting = collections.defaultdict(collections.deque)
    for p in before:
        waiting[p["hash"]].append(p)
    same, left = [], []
    for p in now:
        if waiting[p["hash"]]:
            same.append((waiting[p["hash"]].popleft(), p))
        else:
            left.append(p)
    gone = sorted((p for group in waiting.values() for p in group), key=lambda p: p["position"])
    changed, new, at = [], [], 0
    for p in left:      # the most alike of those that are near: the order of a document changes little
        near = [(n, _alike(o, p)) for n, o in enumerate(gone[at:at + 30], at) if o is not None and o["kind"] == p["kind"]]
        n, much = max(near, key=lambda x: x[1], default=(None, 0))
        if much < .6:
            new.append(p)
            continue
        changed.append((gone[n], p))
        gone[n] = None
        while at < len(gone) and gone[at] is None:
            at += 1
    return {"same": same, "changed": changed, "new": new, "removed": [p for p in gone if p is not None]}


def _alike(a, b):
    """From 0 to 1. The headings of a row are left aside: they are the same in all of them, and so is its first value in the row that it was."""
    a, b = ([v for _, v in p["cells"]] if p["cells"] else p["text"] for p in (a, b))
    first = isinstance(a, list) and isinstance(b, list) and a[:1] == b[:1] and bool(a)
    a, b = (" ".join(x) if isinstance(x, list) else x for x in (a, b))
    m = difflib.SequenceMatcher(None, a, b, autojunk=False) if max(len(a), len(b)) < 2000 else difflib.SequenceMatcher(None, a.split(), b.split(), autojunk=False)
    much = m.ratio() if m.quick_ratio() >= .5 else 0
    return min(1, much + .1 * first)


def _told(changes):
    """For the page: how many of each, and the first ones."""
    short = lambda p: {"position": p["position"], "text": p["text"], "place": p["place"]}  # noqa: E731
    return {**{k: len(v) for k, v in changes.items()}, "first": {"changed": [[short(a), short(b)] for a, b in changes["changed"][:20]], **{k: [short(p) for p in changes[k][:20]] for k in ("new", "removed")}}}


# ---- The pages

def _row(c, who, s):
    named = c.info["markets"]
    return {"id": s["id"], "name": s["name"], "department": s["department"], "weight": s["weight"], "standing": s["standing"], "kind": reading.KINDS[s["kind"]], "pages": s["pages"], "reads": _reads(who, s),
            "internal": s["internal"], "language": c.languages["languages"].get(s["language"], s["language"]), "markets": [named[m]["name"] if m in named else m for m in s["markets"]], "updated": s["updated"].isoformat()}


CAME_OUT = """select distinct s.id as source, e.kind, e.card, d.id as draft, d.kind = 'topic' and d.origin = 'ai' as ai, d.card as topic, d.state from evidence e join draft d on d.id = e.draft
              join passage p on p.id = any(e.passages) join source_version v on v.id = p.source_version join source s on s.id = v.source
              where s.company = %s and d.state in ('open', 'returned', 'in_review', 'scheduled', 'published') and e.card <> '' and (%s::bigint is null or s.id = %s) order by e.kind, e.card, d.id desc"""


def _came_out(c, source=None):
    """The pieces that rest on some passage of each source, the last draft of each one: {source: {(kind, id): row}}."""
    found = {}
    for r in c.db.all(CAME_OUT, c.folder, source, source):
        found.setdefault(r["source"], {}).setdefault((r["kind"], r["card"]), r)
    return found


def source_list(c, who, given):
    """The sources, the departments with what the person may do in each, and the topics to start with."""
    rows, counted = _all(c.db, c.folder), {r["v"]: r["n"] for r in c.db.all("""select p.source_version as v, count(*) as n from passage p join source_version v on v.id = p.source_version
                                                                              join source s on s.id = v.source where s.company = %s group by 1""", c.folder)}
    came = {k: len(x) for k, x in _came_out(c).items()}
    mine = [d for d in c.cards["department"] if any(d in p["departments"] for p in who.permissions)]
    return {"sources": [{**_row(c, who, s), "passages": counted.get(s["version"], 0), "pieces": came.get(s["id"], 0)} for s in rows],
            "departments": [{"id": k, "name": d["name"]} for k, d in c.cards["department"].items() if check.attends(d)], "department": mine[0] if mine else None,
            "add": people.somewhere(who, "add_source"), "start": _start(c, rows)}


def _start(c, rows, every=False):
    """The topics that customers ask about most, by the phrases kept for each one and the tickets that name something it is about. `every`: also those that nobody has asked about, at the end."""
    own = own_topics(c)
    topics = c.db.all("select id, department, body->>'name' as name, body->'concepts' as concepts from source_card where release = %s and kind = 'topic'", c.release) if own else \
        [{"id": k, "department": r["department"], "name": r["body"]["name"], "concepts": [k]} for k, r in made_topics(c).items()]
    phrases = {r["topic"]: r["n"] for r in c.db.all("select topic, count(*) as n from phrase where company = %s and state = 'kept' group by 1", c.folder)}
    signals = [s["version"] for s in rows if s["standing"] == "in_use" and s["weight"] == "signal"]
    tickets = [r["text"].casefold() for r in c.db.all("select text from passage where source_version = any(%s) and kind in ('row', 'message') order by id desc limit %s", signals, TICKETS)]
    named = {}
    for concept, words in c.languages["words"].items():
        said = re.compile(rf"\b(?:{'|'.join(re.escape(w.casefold()) for w in sorted({w for group in words.values() for w in group}))})\b")
        named[concept] = {n for n, t in enumerate(tickets) if said.search(t)}
    found = [{"id": t["id"], "department": t["department"], "name": t["name"], "phrases": phrases.get(t["id"], 0), "tickets": len(set().union(*(named.get(x, set()) for x in t["concepts"] or [])))} for t in topics]
    return sorted((t for t in found if every or t["phrases"] or t["tickets"]), key=lambda t: (-t["phrases"] - t["tickets"], t["name"]))


def source_form(c, who, given):
    """What the form to add a source needs, only with what this person may choose. `owner`: where they also say its weight."""
    found = [{"id": k, "name": d["name"], "markets": [m for m in c.info["markets"] if people.may(who, "add_source", department=k, market=m)], "all": people.may(who, "add_source", department=k),
              "owner": [m for m in c.info["markets"] if _weighs(who, k, [m])], "owner_of_all": _weighs(who, k, [])} for k, d in c.cards["department"].items()]
    found = [d for d in found if d["markets"]]
    if not found:
        people.need(who, "add_source")
    return {"departments": found, "markets": {k: m["name"] for k, m in c.info["markets"].items()}, "languages": c.languages["languages"],
            "replaceable": [{"id": s["id"], "name": s["name"]} for s in _all(c.db, c.folder) if s["state"] == "in_use" and _weighs(who, s["department"], s["markets"])]}


def source_get(c, who, given):
    """A source, its versions and the passages of one of them, a page at a time."""
    s = _one(c.db, c.folder, number(given, "id"))
    adds, weighs = _may(who, "add_source", s["department"], s["markets"]), _weighs(who, s["department"], s["markets"])
    result = {**_row(c, who, s), "revision": s["revision"], "department_name": c.cards["department"].get(s["department"], {"name": s["department"]})["name"], "department": s["department"], "market_ids": s["markets"], "language_id": s["language"],
              "may": {"version": adds and (weighs or not s["weight"]), "correct": adds and (weighs or not s["weight"]), "weigh": weighs, "stop": adds and s["state"] == "in_use", "again": s["state"] == "stopped" and (weighs if s["weight"] else adds)}}
    if not _reads(who, s):
        return {k: result[k] for k in ("id", "name", "weight", "standing", "department_name", "reads", "may")}
    names = {r["id"]: r["name"] for r in c.db.all("select id, name from person where company = %s", c.folder)}
    versions = c.db.all("""select v.id, v.number, v.file_name, v.valid_from, v.valid_until, v.replaces, r.name as replaces_name, v.customer_data, v.pages, v.unread, v.notices, v.added, v.by, v.bytes,
                           (select count(*) from passage where source_version = v.id) as passages from source_version v left join source r on r.id = v.replaces where v.source = %s order by v.number desc""", s["id"])
    asked = given.get("version")
    shown = next((v for v in versions if v["number"] == asked), None) if asked else next(v for v in versions if v["id"] == s["version"])
    if not shown:
        raise Mistake("There is no such version.")
    before = next((v for v in versions if v["number"] == shown["number"] - 1), None)
    begins = number(given, "after")
    passages = _passages(c.db, shown["id"], begins, AT_A_TIME)
    outside = {n for p in passages for n in p["notes"]} - {p["position"] for p in passages}
    calls = c.db.all("select position, text from passage where source_version = %s and position = any(%s)", shown["id"], list(outside | {n for p in passages for n in p["notes"]}))
    by_new = c.db.one("select s.id, s.name from source_version v join source s on s.id = v.source where v.replaces = %s and s.state = 'in_use' order by v.id desc limit 1", s["id"])
    dated, came = {"valid_from", "valid_until"}, _came_out(c, s["id"]).get(s["id"], {})
    topics = {r["id"]: r["name"] for r in c.db.all("select id, body->>'name' as name from source_card where release = %s and kind in ('topic', 'concept') order by kind", c.release)}
    return {**result, "pieces": len(came), "topics": [{"id": t, "name": topics.get(t, t)} for t in dict.fromkeys(r["topic"] for r in came.values() if r["ai"])], "customer_data": any(v["customer_data"] for v in versions), "replaced_by": by_new if s["standing"] == "replaced" else None, "counts": s["number"],
            "versions": [{**{k: v[k] for k in ("id", "number", "file_name", "replaces", "replaces_name", "customer_data", "pages", "unread", "notices", "bytes", "passages")},
                          **{k: v[k] and v[k].isoformat() for k in dated}, "added": v["added"].isoformat(), "by": names.get(v["by"], v["by"])} for v in versions],
            "shown": shown["number"], "passages": passages, "notes": {p["position"]: p["text"] for p in calls}, "after": passages[-1]["position"] if passages and passages[-1]["position"] < shown["passages"] else None,
            "changes": {"with": before["number"], **_told(compare(_passages(c.db, before["id"]), _passages(c.db, shown["id"])))} if before and not begins else None}


CALLS = {"source_list": on_published(source_list), "source_form": on_published(source_form), "source_get": on_published(source_get),
         "source_read": source_read, "source_add": source_add, "source_set": source_set, "source_use": source_use}


# ---- The invented documents of the example

def examples(db, folder, company=None):
    """Loads the documents of knowledge-raw/<folder>, described in its sources.yaml, as somebody without a department would: without a weight. Returns how many came in.
    `company`: where they go, if it is not the one of that folder."""
    folder, company = RAW / folder, company or folder
    if not (folder / "sources.yaml").is_file():
        return 0
    c = _company(db, company)
    return sum(from_disk(db, c, file.rpartition("/")[2], (folder / "documents" / file).read_bytes(), {k: v for k, v in said.items() if k != "weight"}, "load.py")[1] == "new" for file, said in check.read(folder / "sources.yaml").items())


def from_disk(db, c, file_name, content, said, by):
    """Saves a document of the disk, described as in sources.yaml: its id, and whether it is new, already there or another version of the one with that name.
    `weight` only if a person has said it. With customers' data it can only be a signal, and without a weight it waits for one. `kept`: what is not a customer's."""
    company, read = c.folder, reading.read(file_name, content)
    details, dates = _details(c, {"markets": "all", "language": "en", "internal": False, **said}), tuple(said.get(k) for k in ("valid_from", "valid_until"))
    _, out, passages = _hidden(c, {"kept": said.get("kept", [])}, read)
    weight = said.get("weight") and ("signal" if out else said["weight"])
    with db.tx() as tx:
        _alone(tx, company)
        if already := _already(db, company, hashlib.sha256(content).hexdigest()):
            return already["id"], "there"
        old = tx.execute("select id, weight from source where company = %s and name = %s and by = %s and state = 'in_use' order by id desc limit 1", (company, details["name"], by)).fetchone() if by != "load.py" else None
        if old and (not out or old["weight"] in (None, "signal")):
            last = tx.execute("select number, replaces from source_version where source = %s order by number desc limit 1", (old["id"],)).fetchone()
            _save(tx, c, old["id"], last["number"] + 1, by, read, content, file_name, out, passages, dates, last["replaces"], details["language"])
            _copied(tx, old["id"])
            tx.execute("update source set revision = revision + 1, updated = now() where id = %s", (old["id"],))
            return old["id"], "version"
        id = tx.execute("insert into source (company, department, name, kind, weight, markets, language, internal, by) values (%s, %s, %s, %s, %s, %s, %s, %s, %s) returning id",
                        (company, details["department"], details["name"], read["kind"], weight, details["markets"], details["language"], details["internal"], by)).fetchone()["id"]
        _save(tx, c, id, 1, by, read, content, file_name, out, passages, dates, None, details["language"])
    return id, "new"
