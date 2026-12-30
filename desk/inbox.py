"""What waits for each person: the proposals to sign, in the order in which they should look at them, what became of those they sent,
and what somebody has to look at without signing anything: published changes, reports and failures of the tests. Nothing here decides on a proposal: that is done in its review, one by one."""
import datetime

from assistant import texts
from assistant.settings import setting

from . import access, autonomy, backends, clashes, conversations, correcting, disagreements, drafts, evidence, expiry, failing, flows, full_check, people, publishing, quality, rehearsals, reviewing, risk, settings, signing, stopping, variants, wording
from .content import number, one_of, text
from .days import in_words, later
from .errors import Changed, Mistake, NotAllowed

GRACE = 2                     # working days overdue until whoever is responsible for the area has to be told
KEPT = 30                     # days that a rejected proposal stays in "Sent back"
WRONG = {"missing": "Information is missing", "not_true": "It is not true", "no_answer": "It does not answer", "not_clear": "It is not clear"}


# ---- When it is due

def _today(db):
    return db.one("select current_date as d")["d"]      # the database's, as for permissions


# ---- Whose it is

def _for(who, at, overdue):
    """Whether it goes in their inbox. A deputy gets it when it is overdue, or if the person they cover cannot sign it. By its address they can always open it."""
    if not at["can"]:
        return False
    free = [n for n in range(1, len(at["needed"]) + 1) if n not in at["signed"] and who.id in at["able"][n - 1]]
    if overdue or any(signing.key_of(people.own(who), at["needed"][n - 1], at["now"]["touched"]) for n in free):
        return True
    covered, decided = {p["deputy_of"] for p in who.permissions if p["deputy_of"]}, {s["person"] for s in at["signed"].values()}
    return any(not (covered & at["able"][n - 1].keys() - decided) for n in free)


def _asked_about(db, company, edits):
    """How many test questions and phrases are about what changes. Until there are figures of real customers."""
    ids = {k: [id for kind, id in edits if kind == k] for k in ("article", "topic")}
    return db.one("""select (select count(*) from phrase where company = %s and state = 'kept' and (article = any(%s) or topic = any(%s)))
                          + (select count(*) from test_item where company = %s and current and state = 'active' and body->>'card' = any(%s)) as n""",
                  company, ids["article"], ids["topic"], company, [id for _, id in edits])["n"]


def _proposal(db, company, who, draft, today):
    """A draft that waits, as a row of the inbox."""
    request, now = signing._request(db, draft["id"]), signing._now(db, draft)
    days = setting(db, company, "due", request["at"])      # those that there were when it was sent
    needed = [r["keys"] for r in db.all("select keys from signature_needed where request = %s order by position", request["id"])]
    able = signing._able(now["staff"], now["authors"], needed, now["touched"])
    signers, can = signing._in_words(db, draft, request, who, now, needed)
    at = {"needed": needed, "able": able, "signed": signing._valid(db, request, able), "now": now, "can": can}
    due, names, by_id = later(request["at"].date(), days[draft["risk"]]), {p.id: p.name for p in now["staff"]}, {p.id: p for p in now["staff"]}
    overdue, tell = today > due, []
    if overdue and today >= later(due, GRACE):      # those who are told do not sign: it only says who can move it
        for n, all_ in enumerate(able, 1):
            if n not in at["signed"]:
                own = [id for id, _ in all_.items() if signing.key_of(people.own(by_id[id]), needed[n - 1], now["touched"])] or list(all_)
                tell += [names.get(by_id[id].responsible, by_id[id].responsible) for id in own if by_id[id].responsible]
    first, asked = next(iter(draft["risk_why"]), None), names.get(request["asked_by"], request["asked_by"])
    return {"id": draft["id"], "title": draft["title"], "risk": draft["risk"], "why": first["text"] if first else "", "by": asked, "ai": draft["origin"] == "ai", "at": request["at"].isoformat(),
            "kinds": sorted({kind for kind, _ in now["edits"]}), "markets": [m for m in now["markets"] if any(m in x[2] or x[0] == texts.KIND for x in now["touched"])], "asked_about": _asked_about(db, company, now["edits"]),
            "again": len(evidence.rejected_before(db, company, now["edits"], draft["id"])), "due": due.isoformat(), "overdue": overdue, "tell": list(dict.fromkeys(tell)),
            "due_says": f"{'Overdue since' if overdue else 'Due'} {in_words(due, today)}", "signers": signers, "mine": _for(who, at, overdue), "sent": who.id == request["asked_by"] or who.id in now["authors"]}


def _settings(db, company, who, markets, today):
    """The changes of settings that wait, as rows of the inbox. They are the rules with which everything else is signed, so they go with the high risk."""
    for r in settings.pending(db, company, who, people.staff(db, company)):
        due = later(r["at"].date(), setting(db, company, "due", r["at"])["high"])
        yield {"id": r["id"], "what": "setting", "title": r["title"], "risk": "high", "why": "it changes a rule of the console", "by": r["by"], "ai": False, "at": r["at"].isoformat(), "kinds": ["setting"], "markets": list(markets),
               "asked_about": 0, "again": 0, "due": due.isoformat(), "overdue": today > due, "tell": [], "due_says": f"{'Overdue since' if today > due else 'Due'} {in_words(due, today)}",
               "signers": [{"who": ["You" if name == who.name else name for name in r["signers"]["names"]], "signed": None}], "mine": r["can"], "sent": r["mine"]}


def _autonomy(db, company, who, today):
    """The plans of what the chat does by itself that wait for a signature, as rows of the inbox. They say how far an action goes without a person, so they go with the high risk."""
    for r in autonomy.pending(db, company, who):
        due = later(r["at_"].date(), setting(db, company, "due", r["at_"])["high"])
        yield {"id": r["id"], "what": "autonomy", "action": r["action"], "market": r["market"], "title": r["title"], "risk": "high", "why": "it says what the chat does by itself", "by": r["by"], "ai": False, "at": r["at"], "kinds": ["autonomy"], "markets": [r["market"]],
               "asked_about": 0, "again": 0, "due": due.isoformat(), "overdue": today > due, "tell": [], "due_says": f"{'Overdue since' if today > due else 'Due'} {in_words(due, today)}",
               "signers": [*({"who": [name], "signed": name} for name in r["signed"]), *({"who": x, "signed": None} for x in r["waits_for"])], "mine": r["can"], "sent": r["mine"]}


def _stops(db, company, who, today):
    """What somebody asks for about something that is stopped. Customers are without an answer meanwhile, so it is for today."""
    for r in stopping.waiting(db, company, who):
        day = r["at"][:10]
        yield {"id": r["id"], "what": "stop_request", "title": r["piece"]["name"], "asks": r["says"], "risk": "high", "why": "it is stopped, and customers are passed to a person", "by": r["by"], "ai": False, "at": r["at"], "kinds": r["kinds"], "markets": r["markets"],
               "request": r, "asked_about": 0, "again": 0, "due": day, "overdue": day < today.isoformat(), "tell": [], "due_says": f"{'Overdue since' if day < today.isoformat() else 'Due'} {in_words(datetime.date.fromisoformat(day), today)}",
               "signers": [{"who": r["signers"], "signed": None}], "mine": r["can"], "sent": r["mine"]}


# ---- The order, and what decided it

ORDER = [("overdue", lambda r: not r["overdue"]), ("risk", lambda r: -risk.LEVELS.index(r["risk"])), ("due", lambda r: r["due"]), ("asked_about", lambda r: -r["asked_about"]), ("at", lambda r: r["at"]), ("id", lambda r: r["id"])]


def ordered(rows):
    """Overdue first, then by risk, by due date and by how many questions there are about it. `here` says, in words, what put each one before the next one."""
    rows = sorted(rows, key=lambda r: [key(r) for _, key in ORDER])
    for r, below in zip(rows, [*rows[1:], *([None] if rows else [])], strict=True):
        what = next((name for name, key in ORDER if below and key(r) != key(below)), "overdue" if r["overdue"] else "risk")
        r["here"] = {"overdue": r["due_says"], "due": r["due_says"], "asked_about": f"{r['asked_about']} test question{'' if r['asked_about'] == 1 else 's'} and phrases about it"}.get(what) or (
            "It was sent before" if what in ("at", "id") else f"{r['risk'].capitalize()} risk: {r['why']}")
    return rows


# ---- What is not a signature

def _changes(db, company, who):
    """What was published with somebody else's signature and is theirs too."""
    for r in publishing.to_look_at(db, company, who):
        edits = drafts._edits(db, r["id"])
        documents = drafts._cards(db, r["release"] or drafts.active(db, company))[0]
        touched = signing._touched(edits, documents["company"]["markets"], drafts.texts_of(db, company, r["release"] or drafts.active(db, company)))
        yield {"what": "change", "draft": r["id"], "title": r["title"], "risk": r["risk"], "keys": r["keys"], "at": r["at"].isoformat(), "reason": r["reason"], "kinds": sorted({k for k, *_ in touched}),
               "markets": [m for m in documents["company"]["markets"] if any(m in x[2] for x in touched)], "can_draft": bool(_to_change(who, edits, documents))}


def _to_change(who, edits, documents):
    """The first of its pieces that they may change and that is still there."""
    return next(((kind, id) for (kind, id), e in edits.items() if e["body"] and kind in drafts.EDITED and drafts.may_change(who, kind, e["body"]["_dep"], documents["company"]["markets"])), None)


def _because(cards, who, incident, department, markets, kind=None, *, staff, holds=people.holds):
    """Why this person looks at it, for the page, or nothing if they do not."""
    why = reviewing.Reviewing(cards, staff).of(incident, department, markets, kind, holds).get(who.id)
    return why and why.shown()


def _from_anywhere(person, key, department, market, kind):
    """A visitor may not have said their country: whoever reviews any of them gets it."""
    return person.active and any(p["key"] == key for p in person.permissions) if key == "market" else people.holds(person, key, department, market, kind)


def _theirs(who, card, kind, market, harm, cards, staff):
    """Why a report is theirs, or nothing. The cards say who looks at it. If it can do harm now, whoever is on call always does too."""
    dep = card and card["_dep"]
    if harm and any(p["key"] == "on_call" for p in who.permissions) and people.may(who, "stop", dep, market, kind or None):
        return reviewing.Why("on_call", people.NAMES["on_call"], rule="It can do harm now, so whoever is on call always gets it").shown()
    return _because(cards, who, "wrong-reply", dep, [market] if market else [], kind or None, staff=staff, holds=people.holds if market else _from_anywhere)


def _reports(db, company, who):
    """What customers and human agents say is wrong in a reply, together if it is about the same piece, country and fault."""
    documents, cards = drafts._cards(db, drafts.active(db, company))
    rows = db.all("""select r.*, coalesce(x->>'kind', '') as piece, coalesce(x->>'id', '') as card from fault_report r left join lateral jsonb_array_elements(r.cards) x on true
                     where r.company = %s and r.state = 'open' and not exists (select 1 from fault_decision where report = r.id and kind = coalesce(x->>'kind', '') and card = coalesce(x->>'id', '')) order by r.id""", company)
    groups, staff, because = {}, people.staff(db, company), {}
    for r in rows:
        card = cards.get(r["piece"], {}).get(r["card"])
        why = _theirs(who, card, r["piece"], r["market"], r["harm"], cards, staff)
        if why or not card and r["piece"] and people.somewhere(who, "sign_as_owner"):      # its piece is no longer there: any owner can close it
            because.setdefault((r["piece"], r["card"], r["market"] or "", r["kind"]), why)
            groups.setdefault((r["piece"], r["card"], r["market"] or "", r["kind"]), {})[r["id"]] = r
    for (kind, id, market, fault), all_ in groups.items():
        all_ = list(all_.values())
        card = cards.get(kind, {}).get(id)
        notes, sees = [r for r in all_ if r["note"]], people.may(who, "see_conversation", card and card["_dep"], market or None)
        shown = [r["note"] for r in notes if sees or r["from_kind"] == "care"]      # those of customers are their own words
        yield {"what": "report", "kind": kind, "card": id, "market": market, "fault": fault, "reports": [r["id"] for r in all_], "title": signing.title(kind, card) if card else "A piece that is no longer there" if id else "The reply used no piece",
               "says": WRONG.get(fault, fault), "country": documents["company"]["markets"].get(market, {}).get("name", market) or None, "n": len(all_), "at": all_[-1]["at"].isoformat(), "kinds": [kind] if kind else [], "markets": [market] if market else [],
               "notes": shown[-3:], "hidden": len(notes) - len(shown), "care": sum(r["from_kind"] == "care" for r in all_), "harm": any(r["harm"] for r in all_), "because": because[kind, id, market, fault],
               "can_draft": bool(card) and kind in drafts.EDITED and drafts.may_change(who, kind, card["_dep"], documents["company"]["markets"])}


def _clashes(db, company, who):
    """Where two documents do not agree, for whoever looks at it: what somebody has asked them, and where a source with less weight was chosen."""
    c, names, staff = clashes._company(db, company), drafts._names(db, company), people.staff(db, company)
    for k in db.all("""select k.* from clash k where k.company = %s and (k.state = 'asked' or k.state = 'settled' and k.lighter and k.by <> %s
                       and not exists (select 1 from clash_seen where clash = k.id and person = %s and revision = k.revision)) order by k.at desc limit 100""", company, who.id, who.id):
        if why := clashes.looks(c, k, staff).get(who.id):
            x = clashes.view(c, who, k, names, staff=staff)
            yield {"what": "clash", "clash": k["id"], "topic": k["topic"], "title": k["question"], "at": x["at"], "asks": k["state"] == "asked", "lighter": k["lighter"], "by": x["by"], "because": why.shown(), "says": x["says"], "document": x["document"],
                   "full": x, "kinds": sorted({p["kind"] for p in x["pieces"]}), "markets": k["subject"].get("countries") or [], "can_draft": False}


def _lost(db, company, who):
    """Published sentences that no document proves any more, for whoever looks at them. What has changed since is not one."""
    staff = people.staff(db, company)
    documents, cards = drafts._cards(db, drafts.active(db, company))
    markets = documents["company"]["markets"]
    for r in db.all("select l.*, s.name as document from proof_lost l left join source s on s.id = l.source where l.company = %s and l.decision is null and l.since <= current_date order by l.id desc", company):
        card = cards[r["kind"]].get(r["card"])
        where = [r["market"]] if r["market"] else []
        if card and any(r["text"] in t for t in wording.texts_in(clashes.value_at(card, r["field"], r["market"]))) and (why := _because(cards, who, "lost-proof", card["_dep"], where, r["kind"], staff=staff)):
            yield {"what": "lost", "lost": r["id"], "kind": r["kind"], "card": r["card"], "title": signing.title(r["kind"], card), "text": r["text"], "why": r["why"], "document": r["document"], "at": r["created"].isoformat(), "kinds": [r["kind"]], "because": why,
                   "country": markets[r["market"]]["name"] if r["market"] in markets else None, "markets": where or card.get("markets", list(markets)), "can_draft": r["kind"] in drafts.EDITED and drafts.may_change(who, r["kind"], card["_dep"], markets)}


def _late(db, company, who):
    """What was signed for a day and could not be published on it, for its owners."""
    for d in db.all("""select d.*, q.stuck, q.ended_at from draft d join lateral (select * from signature_request where draft = d.id order by id desc limit 1) q on true
                       where d.company = %s and d.state = 'returned' and d.publish_on is not null and q.ended_by = %s and q.stuck <> '' order by q.ended_at desc""", company, publishing.PROGRAM):
        now = signing._now(db, d)
        if signing.key_of(who, ["owner"], now["touched"]) or who.id in now["authors"]:
            yield {"what": "late", "draft": d["id"], "title": d["title"], "on": d["publish_on"].isoformat(), "why": d["stuck"], "at": d["ended_at"].isoformat(), "kinds": sorted({k for k, *_ in now["touched"]}),
                   "markets": [m for m in now["markets"] if any(m in x[2] for x in now["touched"])], "can_draft": False}


def _questions(db, company, who):
    """What a reviewer of a language does not understand of an original, for whoever may sign another one. Once the original changes, there is nothing to answer."""
    t, names = drafts.texts_of(db, company, drafts.active(db, company)), drafts._names(db, company)
    for r in db.all("select * from text_question where company = %s and answer is null order by id", company):
        address = f"{r['text']}.{t.original}"
        if address in t.flat and texts.print_of(t.flat[address]) == r["original"] and people.may(who, "sign_as_owner", t.department(address), None, texts.KIND):
            yield {"what": "question", "question": r["id"], "text": r["text"], "title": t.called(address), "original": t.flat[address], "note": r["note"], "by": names.get(r["by"], r["by"]), "language": t.names.get(r["language"], r["language"]),
                   "at": r["at"].isoformat(), "kinds": [texts.KIND], "markets": [], "can_draft": False}


# ---- What the page asks for

def _fits(row, given):
    return all(not given[name] or given[name] in row[of] for name, of in (("market", "markets"), ("kind", "kinds"))) and given["risk"] in (None, row.get("risk"))


def _back(db, company, who, today):
    """Their proposals that somebody sent back or rejected."""
    names = {p.id: p.name for p in people.staff(db, company)}
    for d in db.all("""select d.*, q.id as request, q.ended_by, q.ended_at, q.stuck from draft d join lateral (select * from signature_request where draft = d.id order by id desc limit 1) q on true
                       where d.company = %s and (q.asked_by = %s or exists (select 1 from draft_author where draft = d.id and person = %s))
                       and (d.state = 'returned' or d.state = 'rejected' and q.ended_at::date > %s) order by q.ended_at desc limit 100""", company, who.id, who.id, today - datetime.timedelta(KEPT)):
        if d["state"] == "returned" and full_check.last_hint(db, d["id"]):      # it came back later, with a hint
            continue
        said = db.one("select reason from signature where request = %s and decision <> 'approve' order by id desc limit 1", d["request"])
        edits = drafts._edits(db, d["id"])
        markets = drafts._cards(db, drafts.active(db, company))[0]["company"]["markets"]
        yield {"id": d["id"], "title": d["title"], "risk": d["risk"], "state": d["state"], "by": names.get(d["ended_by"], d["ended_by"]), "reason": said["reason"] if said else d["stuck"], "at": d["ended_at"].isoformat(),
               "kinds": sorted({k for k, _ in edits}), "markets": [m for m in markets if any(m in x[2] for x in signing._touched(edits, markets, drafts.texts_of(db, company, drafts.active(db, company))))]}


def _back_settings(db, company, who, markets, today):
    """The changes of settings of this person that somebody rejected."""
    return [{**r, "what": "setting", "risk": "high", "state": "rejected", "kinds": ["setting"], "markets": list(markets)} for r in settings.rejected(db, company, who, today - datetime.timedelta(KEPT))]


def _back_autonomy(db, company, who, today):
    """The plans of autonomy of this person that somebody rejected."""
    return [{**r, "what": "autonomy", "risk": "high", "state": "rejected", "kinds": ["autonomy"], "markets": [r["market"]]} for r in autonomy.rejected(db, company, who, today - datetime.timedelta(KEPT))]


def list_(db, company, who, given):
    """The tabs of the inbox. The filters choose rows in all of them; `totals` are without filters."""
    people.need(who, "read")
    today = _today(db)
    info = drafts._cards(db, drafts.active(db, company))[0]["company"]
    asked = {"market": one_of(given, "market", info["markets"], "There is no such country."), "kind": one_of(given, "kind", [*evidence.check.PLURAL, texts.KIND, "setting", "autonomy"], "There is no such kind of piece."), "risk": one_of(given, "risk", risk.LEVELS, "There is no such risk.")}
    waiting = [_proposal(db, company, who, d, today) for d in db.all("select * from draft where company = %s and state = 'in_review' order by id", company)] + list(_settings(db, company, who, info["markets"], today)) + list(_autonomy(db, company, who, today)) + list(_stops(db, company, who, today))
    tabs = {"sign": [r for r in waiting if r["mine"]], "sent": [r for r in waiting if r["sent"]], "back": sorted([*_back(db, company, who, today), *full_check.returned(db, company, who), *_back_settings(db, company, who, info["markets"], today), *_back_autonomy(db, company, who, today), *stopping.rejected(db, company, who)], key=lambda r: r["at"], reverse=True),
            "expiring": expiry.soon(db, company, who), "look": list(stopping.to_look_at(db, company, who)) + list(access.waiting(db, company, who)) + list(expiry.notices(db, company, who)) + list(_late(db, company, who)) + list(rehearsals.not_sent(db, company, who)) + list(rehearsals.for_owner(db, company, who)) + list(flows.stuck(db, company, who)) + list(backends.arrived(db, company, who)) + list(_clashes(db, company, who)) + list(disagreements.for_owner(db, company, who)) + list(_lost(db, company, who)) + sorted(_reports(db, company, who), key=lambda r: (not r["harm"], -r["n"])) + list(_questions(db, company, who)) + list(_changes(db, company, who)) + list(full_check.waiting(db, company, who)) + list(failing.waiting(db, company, who)) + list(correcting.waiting(db, company, who)) + list(conversations.findings(db, company, who)) + list(quality.waiting(db, company, who)) + list(variants.waiting(db, company, who, later, today))}
    chosen = {name: [r for r in rows if _fits(r, asked)] for name, rows in tabs.items()}
    chosen |= {name: ordered(chosen[name]) for name in ("sign", "sent")}
    return {**chosen, "totals": {name: len(rows) for name, rows in tabs.items()}, "markets": {k: m["name"] for k, m in info["markets"].items()}, "review": expiry.about(db, company), "kinds": sorted({k for rows in tabs.values() for r in rows for k in r["kinds"]}),
            "risks": {level: sum(r["risk"] == level for r in tabs["sign"]) for level in reversed(risk.LEVELS)}, "away": sorted(p.name for p in people.staff(db, company) if any(x["deputy_of"] == who.id for x in p.permissions)),
            "signs": any(people.somewhere(who, verb) for verb in ("sign_as_owner", "sign_as_market", "sign_as_risk", "sign_as_actions", "sign_language", "sign_restore"))}


def _group(db, company, who, given):
    """The reports that the page shows as one, as they are now."""
    asked = [text(given, name) if given.get(name) != "" else "" for name in ("kind", "card", "market", "fault")]      # empty if the reply used no piece, or if nobody knows the country
    found = next((g for g in _reports(db, company, who) if [g["kind"], g["card"], g["market"], g["fault"]] == asked), None)
    if found:
        return found
    last = db.one("""select f.by from fault_decision f join fault_report r on r.id = f.report where r.company = %s and f.kind = %s and f.card = %s and coalesce(r.market, '') = %s and r.kind = %s order by f.at desc limit 1""", company, *asked)
    if last:
        raise Changed(f"{'You have' if last['by'] == who.id else drafts._names(db, company).get(last['by'], 'Somebody') + ' has'} already decided on it.")
    raise Mistake("There is nothing for you to look at there.")


def _settle(db, company, who, group, decision, reason="", draft=None):
    """The same decision for all the reports of the group. The ones that arrive later are looked at again."""
    with db.tx() as c:
        done = [r["report"] for id in group["reports"] for r in c.execute("""insert into fault_decision (report, kind, card, decision, draft, reason, by) values (%s, %s, %s, %s, %s, %s, %s)
                on conflict do nothing returning report""", (id, group["kind"], group["card"], decision, draft, reason, who.id)).fetchall()]
        if not done:
            raise Changed("Somebody has already decided on it.")
        c.execute("""update fault_report r set state = 'closed' where id = any(%s)
                     and (select count(*) from fault_decision where report = r.id) >= greatest(1, (select count(distinct (x->>'kind', x->>'id')) from jsonb_array_elements(r.cards) x))""", (done,))
        about = ("draft", draft) if draft else ("report", done[0])
        people.note(c, company, who, "opened a draft from a report" if draft else "decided that a report changes nothing", *about, {"reports": done, "kind": group["kind"], "card": group["card"], **({"why": reason} if reason else {})})


def _lost_one(db, company, who, given):
    found = next((r for r in _lost(db, company, who) if r["lost"] == number(given, "lost")), None)
    if not found:
        raise Changed("Somebody has already decided on it.")
    return found


def _decided(db, company, who, lost, decision, reason="", draft=None):
    with db.tx() as c:
        if not c.execute("update proof_lost set decision = %s, reason = %s, draft = %s, by = %s, at = now() where id = %s and decision is null", (decision, reason, draft, who.id, lost["lost"])).rowcount:
            raise Changed("Somebody has already decided on it.")
        people.note(c, company, who, "opened a draft, because a sentence lost its proof" if draft else "left a sentence that lost its proof as it is", *(("draft", draft) if draft else (lost["kind"], lost["card"])), {"text": lost["text"], **({"why": reason} if reason else {})})


def draft(db, company, who, given):
    """Opens a draft with the piece that a report or a published change is about."""
    last = db.one("select coalesce(max(id), 0) as n from draft")["n"]
    if one_of(given, "what", ["change", "report", "lost", "finding"], drafts.ODD) == "lost":
        lost = _lost_one(db, company, who, given)
        opened = drafts.open_(db, company, who, {"kind": lost["kind"], "card": lost["card"]})["id"]
        _decided(db, company, who, lost, "draft", draft=opened)
        return {"id": opened, "kind": lost["kind"], "card": lost["card"]}
    if given.get("what") == "finding":
        found = next((r for r in conversations.findings(db, company, who) if r["finding"] == number(given, "finding")), None)
        if not found:
            raise Changed("Somebody has already answered it.")
        if not found["can_draft"]:
            raise NotAllowed(people.NO)
        opened = drafts.open_(db, company, who, {"kind": found["kind"], "card": found["card"]})["id"]
        conversations.answer_finding(db, company, who, given, f"Draft {opened} was opened.")
        return {"id": opened, "kind": found["kind"], "card": found["card"]}
    if given.get("what") == "report":
        group = _group(db, company, who, given)
        opened = drafts.open_(db, company, who, {"kind": group["kind"], "card": group["card"]})["id"]
        _settle(db, company, who, group, "draft", draft=opened)
        db.run("update draft set origin = 'report' where id = %s and id > %s and author = %s", opened, last, who.id)      # not if they already had one with this piece
        return {"id": opened, "kind": group["kind"], "card": group["card"]}
    row = signing._row(db, company, given, "draft")
    if row["id"] not in [r["id"] for r in publishing.to_look_at(db, company, who)]:
        raise Mistake("There is nothing for you to look at in this change.")
    piece = _to_change(who, drafts._edits(db, row["id"]), drafts._cards(db, drafts.active(db, company))[0])
    if not piece:
        raise NotAllowed(people.NO)
    opened = drafts.open_(db, company, who, {"kind": piece[0], "card": piece[1]})["id"]
    publishing.seen(db, company, who, {"draft": row["id"]})
    return {"id": opened, "kind": piece[0], "card": piece[1]}


def nothing(db, company, who, given):
    """Nothing to change, and why. Of a clash, only that they have seen it."""
    what = one_of(given, "what", ["change", "report", "lost", "clash", "question", "finding"], drafts.ODD)
    reason = signing._said(given, "reason", what != "clash" and "Say why there is nothing to change.")
    if what == "clash":
        found = next((r for r in _clashes(db, company, who) if r["clash"] == number(given, "clash") and r["lighter"]), None)
        if not found:
            raise Changed("There is nothing for you to look at there any more.")
        with db.tx() as c:
            c.execute("""insert into clash_seen (clash, person, revision) select id, %s, revision from clash where id = %s on conflict (clash, person) do update set revision = excluded.revision, at = now()""", (who.id, found["clash"]))
            people.note(c, company, who, "looked at an answer that took the source with less weight", "clash", found["clash"], {"why": reason} if reason else None)
    elif what == "lost":
        _decided(db, company, who, _lost_one(db, company, who, given), "nothing", reason)
    elif what == "finding":
        conversations.answer_finding(db, company, who, given, reason)
    elif what == "question":
        if given.get("question") not in [r["question"] for r in _questions(db, company, who)]:
            raise Changed("Somebody has already answered it, or the original has changed.")
        with db.tx() as c:
            if not c.execute("update text_question set answer = %s, answered_by = %s, answered_at = now() where id = %s and answer is null", (reason, who.id, given["question"])).rowcount:
                raise Changed("Somebody has already answered it.")
            people.note(c, company, who, "answered a question about a text", "question", given["question"], {"why": reason})
    elif what == "report":
        _settle(db, company, who, _group(db, company, who, given), "nothing", reason)
    else:
        publishing.seen(db, company, who, {"draft": given.get("draft"), "reason": reason})
    return {}


CALLS = {"inbox_list": list_, "inbox_draft": draft, "inbox_nothing": nothing}
