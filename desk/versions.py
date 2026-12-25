"""What has changed in each piece since customers have it, whether it helped, and going back to an earlier version of it, which is another draft.
Also all the publications of the company. loading.activate() saves the versions."""
import collections
import datetime

from . import drafts, expiry, finding, people, proposing, risk, words
from .content import READER, number, text, title
from .errors import Missing, Mistake, NotAllowed
from .languages import CARD, KIND

# When a version is better or worse than the one before: a proposal, to be calibrated with real runs. Both have to be reached
PHRASES, PERCENT = 3, 15      # of difference, among the phrases asked with both versions
ROWS, PIECES = 30, 100        # publications in a page, and pieces of one of them
REMOVED = "Removed"


# ---- How each version came

def _people_of(db, company, ids):
    """Who wrote and who signed each published draft, with the reason that they gave: {draft: {"wrote", "signed", "reason"}}. With those of the countries that were published with it."""
    names = drafts._names(db, company)
    rows = db.all("""select d.id, d.title, q.reason, (select array_agg(distinct person) from draft_author where draft in (select id from draft where id = d.id or with_draft = d.id and state = 'published')) as wrote,
                     (select array_agg(distinct s.person) from signature s join signature_request r on r.id = s.request join draft x on x.id = r.draft
                      where (x.id = d.id or x.with_draft = d.id and x.state = 'published') and r.ended = 'published' and s.decision = 'approve') as signed
                     from draft d left join signature_request q on q.draft = d.id and q.ended = 'published' where d.id = any(%s)""", list(ids))
    return {r["id"]: {**r, **{k: sorted(names.get(p, p) for p in r[k] or []) for k in ("wrote", "signed")}} for r in rows}


def _who(p, signed):
    """A line that says how a publication came: from a draft, from the files or from the terminal."""
    if p["how"] == "draft":
        d = signed.get(p["draft"])
        return f"Written by {people.listed(d['wrote']) if d['wrote'] else 'the AI'}." + (f" Signed by {people.listed(d['signed'])}." if d["signed"] else "") if d else "From a draft that is no longer there"
    return {"files": "Loaded from the files", "terminal": f"Release {p['release']} published from the terminal", "emergency": p["note"] and f"{p['note']}." or "Restored in an emergency", "restored": f"Release {p['release']} restored from the terminal"}[p["how"]]


def _differs(before, body, markets):
    """What is not the same in two versions, in words. Nothing if they say the same."""
    if not before or not body:
        return []
    if "_dep" not in before:      # one of the texts
        return [] if before == body else ["The words" if isinstance(next(iter(body.values())), list) else "The text"]
    found = [drafts._field_name(f, markets) for f in drafts.differing(before, body, markets)]
    found += ["Department"] if before["_dep"] != body["_dep"] else []
    said = [{k: v for k, v in x.items() if k != "reviewed"} for x in (before, body)]
    return found or (["Something of a country where the company no longer works"] if said[0] != said[1] else [])


# ---- Whether it helped

def _lines(db, company, topics, since):
    """What the assistant read of each topic to choose it, in each publication: {(topic, publication): {market: fingerprint}}. It needs the release: of a deleted one, nothing is known."""
    found = collections.defaultdict(dict)
    for r in db.all("""select p.id as publication, c.id, c.market, c.body, c.concepts from publication p join card c on c.release = p.release and c.assistant = %s and c.kind = 'topic' and c.id = any(%s)
                       where p.company = %s and p.id >= %s""", READER, topics, company, since):
        found[r["id"], r["publication"]][r["market"]] = finding.fingerprint(drafts.Company.map_line(r["id"], {**r["body"], "_concepts": r["concepts"]}))
    return found


def _results(db, company, lines):
    """What was asked with those lines in front, whatever the release: {(topic, market, line): [phrases of a run]}, the last run first. Errors say nothing."""
    keys = {(topic, market, line) for (topic, _), all_ in lines.items() for market, line in all_.items()}
    if not keys:
        return {}
    rows = db.all("""select r.run, r.phrase, r.text, r.opened, r.expected, r.error, s.market, s.line, f.model, f.code, f.started from finding_seen s
                     join finding_run f on f.id = s.run join finding_result r on r.run = s.run and r.expected = s.topic join phrase p on p.id = r.phrase and p.market = s.market
                     where f.company = %s and s.topic = any(%s) and s.line = any(%s) and r.error is null""", company, list({k[0] for k in keys}), list({k[2] for k in keys}))
    asked = {}
    for r in rows:
        one = asked.setdefault((r["expected"], r["market"], r["line"], r["run"], r["phrase"]), {**{k: r[k] for k in ("run", "phrase", "text", "model", "code", "started")}, "right": 0, "n": 0})
        one["right"] += finding.verdict(r) == "right"
        one["n"] += 1
    found = collections.defaultdict(list)
    for (*key, _, _), one in sorted(asked.items(), key=lambda x: -x[0][3]):
        found[tuple(key)].append({**one, "right": one["right"] * 2 > one["n"]})      # one asked several times counts once, by what happened most
    return found


def compared(before, after):
    """better, worse or same, from the results of the same phrases with two versions: {phrase: whether it was right}. Nothing if there are none."""
    both = before.keys() & after.keys()
    if not both:
        return None
    was, now = (sum(x[k] for k in both) for x in (before, after))
    clear = abs(now - was) >= PHRASES and abs(now - was) * 100 >= PERCENT * len(both)
    return {"state": "same" if not clear else "better" if now > was else "worse", "before": was, "after": now, "n": len(both)}


def _pair(results, topic, before, after):
    """The comparison of two versions with the same phrases, model and program: the last one that there is."""
    sides = []
    for lines in (before, after):
        groups = collections.defaultdict(dict)
        for market, line in lines.items():
            if before.get(market) != after.get(market):      # where the line is the same, it is the same version for the assistant
                for r in results.get((topic, market, line), []):
                    if r["code"]:      # without the version of the program, it cannot be compared with anything
                        groups[r["model"], r["code"]].setdefault((r["phrase"], r["text"]), r)
        sides.append(groups)
    found = []
    for key in sides[0].keys() & sides[1].keys():
        got = compared(*({k: r["right"] for k, r in side[key].items()} for side in sides))
        if got:
            found.append((max(r["run"] for r in sides[1][key].values()), {**got, "model": key[0]}))
    return max(found, key=lambda x: x[0])[1] if found else None


def _measured(db, company, kind, rows, own):
    """For each version, its topic's last result, `found`, and whether it did better than the one before, `helped`."""
    def topic_of(body):
        return None if not body else body["id"] if kind == "topic" or kind == "concept" and not own else drafts._topic_of(body) if kind == "article" else None
    topics = [topic_of(r["body"]) for r in rows]
    there = [r["id"] for r in db.all("select id from publication where company = %s and id >= coalesce((select max(id) from publication where company = %s and id < %s), 0) order by id", company, company, rows[0]["publication"])]
    lines = _lines(db, company, list({t for t in topics if t}), there[0]) if any(topics) else {}
    results, measured = _results(db, company, lines), []
    for n, (r, topic) in enumerate(zip(rows, topics, strict=True)):
        ends = rows[n + 1]["publication"] if n + 1 < len(rows) else None
        life = [p for p in there if p >= r["publication"] and (ends is None or p < ends)]      # its topic may have changed while this version was in use
        mine = [x for key in {(topic, m, line) for p in life for m, line in lines.get((topic, p), {}).items()} for x in results.get(key, [])] if topic else []
        last = max((x["run"] for x in mine), default=None)
        run = [x for x in mine if x["run"] == last]
        found = {"right": sum(x["right"] for x in run), "n": len(run), "model": run[0]["model"], "at": run[0]["started"].isoformat()} if run else None
        helped = {"state": "start", "why": None}
        if n:
            before, after = lines.get((topic, there[there.index(r["publication"]) - 1]), {}), lines.get((topic, r["publication"]), {})
            pair = _pair(results, topic, before, after) if topic and rows[n - 1]["body"] else None
            why = ("It was not there before." if not rows[n - 1]["body"] else "It was removed." if not r["body"]
                   else "This kind of change is not measured with phrases." if not topic else "It does not change what the assistant reads to choose a topic." if before and before == after
                   else "The same phrases have not been asked with both versions, the same model and the same program.")
            helped = {**pair, "why": None} if pair else {"state": "unknown", "why": why}
        measured.append((found, helped))
    return measured


# ---- The versions of a piece

def _piece(given):
    kind = text(given, "kind")
    if kind not in (*drafts.check.PLURAL, "department", KIND):
        raise Mistake("There is no such kind of piece.", "kind")
    return kind, text(given, "card")


def _rows(db, company, kind, id):
    rows = db.all("""select v.*, p.how, p.note from piece_version v join publication p on p.id = v.publication
                     where v.company = %s and v.kind = %s and v.card = %s order by v.version""", company, kind, id)
    if not rows:
        raise Missing("There is no such piece, and there has never been one.", id, "card")
    return rows


def _one(rows, given, name="version"):
    n = number(given, name)
    row = next((r for r in rows if r["version"] == n), None)
    if not row:
        raise Mistake(f"There is no version {n} of this piece.", name)
    return row


def _back(cards, version, now):
    """The card that a draft would have to go back to a version, in what there is now. Nothing if its department is gone and there is no other to put it in."""
    body = dict(version)
    if body["_dep"] not in cards["department"] or body.get("topic") and cards["topic"] and body["topic"] not in cards["topic"] and now:      # where it is kept cannot be corrected in the draft
        if not now:
            return None
        body = {k: v for k, v in {**body, "_dep": now["_dep"], "topic": now.get("topic")}.items() if v is not None}
    if now and "reviewed" in now:
        body["reviewed"] = now["reviewed"]      # it takes the date of the day when it is signed
    return body


def _may(who, kind, body, now, markets):
    """Whether they may propose all that going back changes. Raises NotAllowed."""
    changes = drafts.differing(now, body, markets)
    for card in [body, *([now] if now and now["_dep"] != body["_dep"] else [])]:
        drafts._allowed(who, kind, card, changes, markets)


def _can(who, kind, body, now, markets):
    try:
        _may(who, kind, body, now, markets)
        return True
    except NotAllowed:
        return False


def _organised(db, company, kind, id):
    """Where a piece went if it was joined to another, and where it came from if another was split: [{"says", "to": {"kind", "id", "name"}}]. Only what was published."""
    found = []
    for s in db.all("""select s.kind, s.body from draft_step s join draft d on d.id = s.draft where d.company = %s and d.state = 'published' and s.kind in ('split', 'join')
                       and (s.body->>'gone' = %s or s.body->>'made' = %s) order by s.id desc""", company, id, id) if kind == "article" else []:
        to = s["body"]["into"] if s["kind"] == "join" else s["body"]["from"]
        found.append({"says": f"{'Joined to' if s['kind'] == 'join' else 'It came from splitting'} “{to['name']}”.", "to": to})
    return found


def list_(db, company, who, given):
    """All the versions of a piece, the last one first."""
    people.need(who, "read")
    kind, id = _piece(given)
    rows = _rows(db, company, kind, id)
    documents, cards = drafts._cards(db, drafts.active(db, company))
    markets, last, t = documents["company"]["markets"], rows[-1], drafts.texts_of(db, company, drafts.active(db, company))
    now, signed = last["body"], _people_of(db, company, {r["draft"] for r in rows if r["draft"]})
    result, dates = [], expiry.by_version(db, company, kind, id)
    for n, (r, (found, helped)) in enumerate(zip(rows, _measured(db, company, kind, rows, bool(cards["topic"])), strict=True)):
        before, d = rows[n - 1]["body"] if n else None, signed.get(r["draft"])
        back = None if not r["body"] or r is last else (r["body"] if now else None) if kind == KIND else _back(cards, r["body"], now)
        equal = bool(back and now) and not _differs(now, back, markets)
        can = bool(back) and not equal and (drafts.may_write(who, id, documents) and not t.wrong(id, back[id]) if kind == KIND else _can(who, kind, back, now, markets))
        result.append({"version": r["version"], "at": r["at"].isoformat(), "release": r["release"], "draft": r["draft"], "who": _who(r, signed), "asked": proposing.history(db, r["draft"], kind, id, r["body"]) if r["draft"] else [], "removed": not r["body"], "in_use": r is last and bool(r["body"]),
                       "what": [REMOVED] if not r["body"] else ["First version"] if not n else ["It is added again"] if not before else _differs(before, r["body"], markets),
                       "reason": d["reason"] if d else r["note"] or None, "found": found, "helped": helped, "same": equal, "back": can,
                       "review": [{**x, "country": markets[x["market"]]["name"] if x["market"] in markets else None} for x in dates.get(r["version"], [])]})
    shown = next(r["body"] for r in reversed(rows) if r["body"])
    return {"kind": kind, "id": id, "name": t.named(id) if kind == KIND else title(kind, shown), "department": cards["department"].get(last["department"], {}).get("name", last["department"]), "removed": not now, "control": people.somewhere(who, "export"), "organised": _organised(db, company, kind, id), "versions": result[::-1]}


def compare(db, company, who, given):
    """Two versions of a piece, before and after, and what that means in each country."""
    people.need(who, "read")
    kind, id = _piece(given)
    rows = _rows(db, company, kind, id)
    a, b = (_one(rows, given, name)["body"] for name in ("from", "to"))
    documents, cards = drafts._cards(db, drafts.active(db, company))
    markets, changes = documents["company"]["markets"], []
    for f in drafts.differing(a, b, markets):
        if not (a and b) and f.startswith(drafts.OWN) and not drafts.parts(a or b, markets)[f]["own"]:
            continue      # it begins or stops existing, which is said below for each country
        before, after = drafts._two(documents, cards, kind, f, a, b)
        changes.append({"name": drafts.part_name(documents, cards, kind, f), "before": before, "after": after})
    if a and b and a.get("_dep") != b.get("_dep"):
        names = [cards["department"].get(x["_dep"], {}).get("name", x["_dep"]) for x in (a, b)]
        changes.append({"name": "Department", "before": ["", names[0]], "after": ["", names[1]]})
    touched = risk.affected(a, b, markets) if kind != KIND else ()
    return {"changes": changes, "countries": [] if kind == KIND else [{"id": m, "name": x["name"], "state": ("changes" if was and now else "added" if now else "gone") if m in touched else "same" if now else "none"}
                                              for m, x in markets.items() for was, now in [(risk.in_market(a, m), risk.in_market(b, m))]]}


def restore(db, company, who, given):
    """A draft with the text of an earlier version. Nothing is published: it is tested and signed as any other change."""
    kind, id = _piece(given)
    rows = _rows(db, company, kind, id)
    version = _one(rows, given)
    if not version["body"]:
        raise Mistake("In that version it was removed, so it has no text to go back to.", "version")
    if kind == KIND:
        return {"id": words.put(db, company, who, {"path": id, "value": version["body"][id]})["draft"], "kind": KIND, "card": CARD}
    documents, cards = drafts._cards(db, drafts.active(db, company))
    now, markets = drafts.plain(cards[kind].get(id)), documents["company"]["markets"]
    body = _back(cards, version["body"], now)
    if not body:
        raise Mistake("Its department no longer exists, so there is nowhere to put it.", "version")
    if now and not _differs(now, body, markets):
        raise Mistake(f"What customers get now already says the same as version {version['version']}.", "version")
    _may(who, kind, body, now, markets)
    with db.tx() as c:
        draft = drafts._create(c, db, company, who, f"Back to version {version['version']}: {title(kind, body)}", kind, id, version["version"])
        drafts._save(c, who, draft, kind, id, "put", body, now)
    return {"id": draft["id"], "kind": kind, "card": id}


# ---- All the publications

def _day(given, name):
    value = text(given, name, needed=False)
    try:
        return value and datetime.date.fromisoformat(value)
    except ValueError:
        raise Mistake("That is not a date.", name) from None


def history(db, company, who, given):
    """What has reached customers and when, the last one first, by department, person and date."""
    people.need(who, "read")
    page, department, person = number(given, "page"), text(given, "department", needed=False), text(given, "person", needed=False)
    since, until = _day(given, "from"), _day(given, "to")
    if since and until and since > until:
        raise Mistake("The first date is after the last one.", "from")
    values = {"company": company, "department": department, "person": person, "since": since, "until": until}
    rows = db.all("""select p.*, count(*) over () as total, (select count(*) from piece_version v where v.publication = p.id and (%s::text is null or v.department = %s)) as pieces from publication p
                     where p.company = %s and (%s::text is null or exists (select 1 from piece_version v where v.publication = p.id and v.department = %s))
                       and (%s::text is null or exists (select 1 from draft_author a where a.draft = p.draft and a.person = %s)
                            or exists (select 1 from signature_request q join signature s on s.request = q.id where q.draft = p.draft and q.ended = 'published' and s.decision = 'approve' and s.person = %s))
                       and (%s::date is null or p.at::date >= %s) and (%s::date is null or p.at::date <= %s)
                     order by p.id desc limit %s offset %s""", department, department, company, department, department, person, person, person, since, since, until, until, ROWS, page * ROWS)
    signed = _people_of(db, company, {r["draft"] for r in rows if r["draft"]})
    active = drafts.active(db, company)
    last = db.one("select max(id) as id from publication where company = %s", company)["id"]
    departments = drafts._cards(db, active)[1]["department"]
    return {"publications": [{"id": r["id"], "at": r["at"].isoformat(), "release": r["release"], "draft": r["draft"], "in_use": r["id"] == last, "who": _who(r, signed), "title": signed[r["draft"]]["title"] if r["draft"] in signed else r["note"] or None,
                              "reason": signed[r["draft"]]["reason"] if r["draft"] in signed else None, "pieces": r["pieces"]} for r in rows],
            "total": rows[0]["total"] if rows else 0, "size": ROWS, "filtered": any(v for k, v in values.items() if k != "company"),
            "departments": [{"id": k, "name": d["name"]} for k, d in departments.items()], "people": [{"id": k, "name": n} for k, n in sorted(drafts._names(db, company).items(), key=lambda x: x[1])]}


def pieces(db, company, who, given):
    """The pieces that a publication changed."""
    people.need(who, "read")
    id, department = number(given, "publication"), text(given, "department", needed=False)
    if not db.one("select 1 from publication where company = %s and id = %s", company, id):
        raise Mistake("There is no such publication.", "publication")
    rows = db.all("""select v.kind, v.card, v.version, v.body, count(*) over () as total, b.body as before from piece_version v
                     left join piece_version b on (b.company, b.kind, b.card, b.version) = (v.company, v.kind, v.card, v.version - 1)
                     where v.publication = %s and (%s::text is null or v.department = %s) order by v.version = 1, v.kind, v.card limit %s offset %s""", id, department, department, PIECES, number(given, "page") * PIECES)
    markets, t = drafts._cards(db, drafts.active(db, company))[0]["company"]["markets"], drafts.texts_of(db, company, drafts.active(db, company))
    return {"total": rows[0]["total"] if rows else 0, "size": PIECES, "pieces": [
        {"kind": r["kind"], "id": r["card"], "name": t.named(r["card"]) if r["kind"] == KIND else title(r["kind"], r["body"] or r["before"]), "version": r["version"],
         "what": [REMOVED] if not r["body"] else ["First version"] if r["version"] == 1 else ["It is added again"] if not r["before"] else _differs(r["before"], r["body"], markets)} for r in rows]}


CALLS = {"version_list": list_, "version_compare": compare, "version_restore": restore, "history_list": history, "history_pieces": pieces}
