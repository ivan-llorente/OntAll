"""What to fix today: what signals.py has counted, for whoever decides on it. Quality sees all of it and its owners what is of their department.
The words of the customers are read from their conversation each time, with their data hidden as in its trace: here there is no copy of them."""
import contextlib
import datetime

from assistant import hours
from assistant.db import as_jsonb

from . import conversations, drafts, finding, masking, people, signals, versions
from .content import number, one_of, text, title
from .errors import Changed, Missing, Mistake, NotAllowed

ROWS = 25                                      # groups in a page, and conversations of one of them
LONGEST = 500                                  # letters of a reason or of a note
PHRASES = 10                                   # of customers, that a new article begins with
FEW = 30                                       # conversations: with fewer, a percentage says more than there is
SIGNED = 20                                    # signatures of a person: until there are more, nothing is said of them
DAYS = datetime.timedelta(90)                  # of signatures, and of replies read in each language
GAP = "[Missing: what to answer, and the source that says it]"
SAYS = {"unused": "It is opened a lot and used little", "no_answer": "No answer was found", "unfair": "Possible unfair refusals", "promise": "Handovers that do not arrive",
        "again": "The customer asks again", "fault": "Marked as not right", "confused": "It does not understand"}
FAULTS = {"missing": "information is missing", "not_true": "it is not true", "no_answer": "it does not answer", "not_clear": "it is not clear"}
STATES = {"open": "To look at", "fixing": "Being fixed", "not_problem": "Not a problem"}
VERDICTS = {"solved": ("yes", "no", "unknown"), "said": ("well", "understood", "wrong"), "signature": ("well", "should_not", "unknown")}


# ---- Who sees what

def _quality(who, department=None, market=None):
    return people.may(who, "sign_test", department or None, market or None)


def _sees(who, g):
    """Quality, and whoever is the owner of its department. What has no department is only for Quality."""
    return _quality(who, g["department"], g["market"]) or bool(g["department"]) and people.may(who, "sign_as_owner", g["department"], g["market"] or None)


def _need(who, *verbs):
    if not any(people.somewhere(who, v) for v in verbs):
        raise NotAllowed(people.NO)


def _invented(given):
    value = given.get("invented", False)
    if not isinstance(value, bool):
        raise Mistake(drafts.ODD, "invented")
    return value


def _group(db, company, who, given, c=None):
    sql = "select * from signal_group where company = %s and id = %s" + (" for update" if c else "")
    values = (company, number(given, "id"))
    g = c.execute(sql, values).fetchone() if c else db.one(sql, *values)
    if not g:
        raise Missing("This is not there any more: nothing like it has been seen in the last 7 days.", given["id"], "id")
    if not _sees(who, g):
        raise NotAllowed(people.NO)
    return g


@contextlib.contextmanager
def _deciding(db, company, who, given):
    """The group, locked. If somebody has decided on it since the page read it, nothing is written."""
    with db.tx() as c:
        g = _group(db, company, who, given, c)
        if number(given, "revision") != g["revision"]:
            by = drafts._names(db, company).get(g["by"] or g["assigned_by"], "Somebody")
            raise Changed(f"{by} has decided on it meanwhile. Look at it again.")
        yield c, g


# ---- In words

def _phrases(db, pairs):
    """What customers wrote, with their data hidden: {number of the conversation: (text, whether something was hidden)}. pairs: [(conversation, event)]."""
    asked = {n: e for n, e in pairs if e}
    rows = {r["number"]: r for r in db.all("select * from conversation where number = any(%s)", list(asked))}
    events = {r["id"]: r for r in db.all("select id, conversation, at, body from event where id = any(%s) and body->>'kind' = 'said'", list(asked.values()))}
    named = {space: conversations.customers_named(db, space, {w for n, r in rows.items() if r["space"] == space and asked[n] in events for w in masking.words(events[asked[n]]["body"]["text"])}) for space in {r["space"] for r in rows.values()}}
    found = {}
    for n, row in rows.items():
        e = events.get(asked[n])
        if e and e["conversation"] == row["id"]:
            hidden = conversations._mask(db, row, [e], conversations._values(db, row["id"]), named=named[row["space"]]).text(e["body"]["text"])
            found[n] = (hidden, hidden != e["body"]["text"])
    return found


def _known(says, g):
    """The figure. What is seen, never why."""
    f, n = g["facts"], g["affected"]
    who = f"{n:,} customer{'' if n == 1 else 's'}"
    if g["kind"] == "unused":
        return f"{who}. {f.get('opened', 0):,} conversations opened it, and in {f.get('used', 0):,} of them the reply rested on it."
    if g["kind"] == "no_answer":
        return f"{who} passed to a person, because there was no answer."
    if g["kind"] == "unfair":
        return f"{who}. A rule refused it, and later a person could do it. Rule: {says.rule(f['rule'])}."
    if g["kind"] == "promise":
        return f"{who} read that their case had been passed, and there is no record that it arrived."
    if g["kind"] == "again":
        return f"{who} asked about it again after an answer, of {f.get('answered', 0):,} conversations with one."
    if g["kind"] == "fault":
        kinds = sorted(((v, FAULTS.get(k[6:], k[6:].replace("_", " "))) for k, v in f.items() if k.startswith("fault:")), reverse=True)
        return f"{who}. " + ". ".join(f"{v} {'said' if v > 1 else 'says'} that {k}" for v, k in kinds) + "."
    return f"{who}. It opened this topic and the reply rested on another one" + (f", mostly “{says.piece('topic', f['instead'])}”." if f.get("instead") else ".")


def _about(says, g):
    """The piece, as a name: {kind, id, name}, or nothing."""
    first = next(iter(g["pieces"]), None)
    if g["kind"] == "unfair":
        first = g["pieces"][-1]
    return first and {**first, "name": says.piece(first["kind"], first["id"])}


def _row(db, says, who, g, phrases, names, markets, cards):
    about, card = _about(says, g), None
    for p in g["pieces"]:
        card = card or p["kind"] in drafts.EDITED and cards.get(p["kind"], {}).get(p["id"]) and p
    phrase, _ = phrases.get(next(iter(g["conversations"]), None), (None, False))
    can = bool(card) and drafts.may_change(who, card["kind"], cards[card["kind"]][card["id"]]["_dep"], markets)
    return {"id": g["id"], "kind": g["kind"], "says": SAYS[g["kind"]], "about": about, "phrase": phrase, "country": says.country(g["market"]) if g["market"] else "The country is not known", "languages": [says.language(x) for x in g["languages"]],
            "known": _known(says, g), "affected": g["affected"], "conversations": len(g["conversations"]), "department": says.team(g["department"]), "state": g["state"], "revision": g["revision"], "back": g["back"], "fixed": g["since"] and g["since"].isoformat(), "divided": g["divided"],
            "assigned": names.get(g["assigned"], g["assigned"]), "mine": g["assigned"] == who.id, "by": names.get(g["by"], g["by"]), "reason": g["reason"], "at": g["at"] and g["at"].isoformat(), "draft": g["draft"], "invented": g["invented"],
            "piece": card if can else None, "reads": conversations._readers(who, g["market"] or None), "proposes": g["kind"] == "no_answer" and people.somewhere(who, "propose")}


def _page(db, company):
    release = drafts.active(db, company)
    documents, cards = drafts._cards(db, release)
    return conversations.Says(db, company, release, None), drafts._names(db, company), documents["company"]["markets"], cards


# ---- The list

def list_(db, company, who, given):
    """The groups that this person sees, the ones with more customers first."""
    _need(who, "sign_test", "sign_as_owner", "sign_language")
    invented, state, page = _invented(given), one_of(given, "state", STATES, drafts.ODD) or "open", number(given, "page")
    run = db.one("select at from signal_run where company = %s and invented = %s", company, invented)
    if not run and not signals.state(db, company, invented):
        signals.later(db, company, invented)
    rows = [g for g in db.all("select * from signal_group where company = %s and invented = %s and (affected > 0 or state = 'fixing') order by affected desc, id", company, invented) if _sees(who, g)]
    chosen = [g for g in rows if g["state"] == state]
    shown = chosen[page * ROWS:(page + 1) * ROWS]
    says, names, markets, cards = _page(db, company)
    phrases = _phrases(db, [(g["conversations"][0], g["events"][0]) for g in shown if g["conversations"]])
    return {"groups": [_row(db, says, who, g, phrases, names, markets, cards) for g in shown], "total": len(chosen), "size": ROWS, "totals": {s: sum(g["state"] == s for g in rows) for s in STATES}, "states": STATES,
            "at": run and run["at"].isoformat(), "working": signals.state(db, company, invented), "invented": signals.any_invented(db, company), "quality": people.somewhere(who, "sign_test"), "owner": people.somewhere(who, "sign_as_owner"),
            "language": people.somewhere(who, "sign_language")}


def again(db, company, who, given):
    """On request. If nothing has happened since the last time, nothing is counted."""
    _need(who, "sign_test", "sign_as_owner")
    signals.later(db, company, _invented(given))
    return {}


# ---- One group

def get(db, company, who, given):
    g, page = _group(db, company, who, given), number(given, "page")
    says, names, markets, cards = _page(db, company)
    pairs = list(zip(g["conversations"], g["events"], strict=True))
    shown = pairs[page * ROWS:(page + 1) * ROWS]
    phrases = _phrases(db, [*shown, *pairs[:1]])
    rows = {r["number"]: r for r in db.all("select number, last_at, session->>'market' as market, session->>'language' as language from conversation where number = any(%s)", [n for n, _ in shown])}
    able = [p for p in people.staff(db, company) if p.active and _sees(p, g)]
    alive = db.all(f"select id, title from draft where company = %s and state in {drafts.ALIVE} order by updated desc limit 100", company)
    topics = cards["topic"] or cards["concept"]
    return {**_row(db, says, who, g, phrases, names, markets, cards), "states": STATES,
            "examples": [{"number": n, "phrase": phrases.get(n, (None, 0))[0], "at": rows[n]["last_at"].isoformat(), "country": says.country(rows[n]["market"]), "language": says.language(rows[n]["language"]), "reads": conversations._readers(who, rows[n]["market"])} for n, _ in shown if n in rows],
            "size": ROWS, "people": [{"id": p.id, "name": p.name} for p in able], "drafts": alive, "assigned_id": g["assigned"],
            "topics": sorted(({"id": k, "name": t["name"], "ours": t["_dep"] == g["department"]} for k, t in topics.items() if people.may(who, "propose", t["_dep"], kind="article")), key=lambda x: (not x["ours"], x["name"])) if g["kind"] == "no_answer" else []}


def _said(given, name, needed=None):
    value = given.get(name, "")
    if not isinstance(value, str) or "\0" in value:
        raise Mistake(drafts.ODD, name)
    if needed and not value.strip():
        raise Mistake(needed, name)
    if len(value.strip()) > LONGEST:
        raise Mistake(f"It is too long: {LONGEST} letters at most.", name)
    return value.strip()


def _state(c, g, who, state, reason="", draft=None):
    c.execute("update signal_group set state = %s, by = %s, reason = %s, at = %s, draft = %s, affected_then = affected, back = false, revision = revision + 1 where id = %s", (state, who.id, reason, hours.clock(), draft, g["id"]))


def set_(db, company, who, given):
    """It is not a problem, with why; it is already being fixed, with the draft; or it has to be looked at again."""
    state = one_of(given, "state", STATES, drafts.ODD)
    reason = _said(given, "reason", "Say why it is not a problem." if state == "not_problem" else None)
    draft = number(given, "draft") if state == "fixing" else None
    if state == "fixing" and not db.one(f"select 1 from draft where company = %s and id = %s and state in {drafts.ALIVE}", company, draft):
        raise Mistake("Choose the draft where it is being fixed.", "draft")
    with _deciding(db, company, who, given) as (c, g):
        if not state or state == g["state"] and state != "fixing":
            raise Mistake(drafts.ODD, "state")
        _state(c, g, who, state, reason, draft)
        people.note(c, company, who, {"not_problem": "said that something seen in the conversations is not a problem", "fixing": "said where something seen in the conversations is being fixed", "open": "brought back something seen in the conversations"}[state],
                    "signal", g["id"], {"why": reason, "draft": draft, "customers": g["affected"]})
    return get(db, company, who, {"id": g["id"]})


def assign(db, company, who, given):
    """Somebody who sees it takes it, or gives it to another one. They find it in their inbox."""
    to = text(given, "person", needed=False)
    with _deciding(db, company, who, given) as (c, g):
        if to and not any(p.id == to and p.active and _sees(p, g) for p in people.staff(db, company)):
            raise Mistake("That person does not see it: it is of another department.", "person")
        _assign(c, g, who, to)
        people.note(c, company, who, "assigned something seen in the conversations" if to else "left something seen in the conversations without anybody", "signal", g["id"], {"to": to})
    return get(db, company, who, {"id": g["id"]})


def _assign(c, g, who, to):
    c.execute("update signal_group set assigned = %s, assigned_by = %s, assigned_at = %s, revision = revision + 1 where id = %s", (to, who.id if to else None, hours.clock() if to else None, g["id"]))


def split(db, company, who, given):
    """Takes some conversations to a group of their own, because they are about something else. Those that come later go with the ones that they look like."""
    asked = given.get("conversations")
    if not isinstance(asked, list) or not asked or not all(isinstance(n, int) and not isinstance(n, bool) for n in asked):
        raise Mistake("Choose the conversations that are about something else.", "conversations")
    with _deciding(db, company, who, given) as (c, g):
        pairs = list(zip(g["conversations"], g["events"], strict=True))
        out, rest = [p for p in pairs if p[0] in asked], [p for p in pairs if p[0] not in asked]
        if len(out) != len(set(asked)) or not rest:
            raise Mistake("Leave at least one conversation in the group." if not rest else "One of them is not in the group any more.", "conversations")
        words = _words_of(db, [n for n, _ in out]) if g["kind"] == "no_answer" else []
        new = c.execute("""insert into signal_group (company, invented, kind, market, department, mark, words, pieces, languages, conversations, events, facts, divided, since) values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, true, %s) returning id""",
                        (company, g["invented"], g["kind"], g["market"], g["department"], g["mark"], words, as_jsonb(g["pieces"]), g["languages"], [n for n, _ in out], [e for _, e in out], as_jsonb(g["facts"]), g["since"])).fetchone()["id"]
        c.execute("update signal_group set conversations = %s, events = %s, revision = revision + 1 where id = %s", ([n for n, _ in rest], [e for _, e in rest], g["id"]))
        c.execute("""update signal_group g set affected = x.n, languages = x.languages from (select g.id, count(distinct coalesce(v.session->>'customer', '#' || v.number)) as n, array_agg(distinct v.session->>'language') as languages
                     from signal_group g join conversation v on v.number = any(g.conversations) where g.id = any(%s) group by g.id) x where x.id = g.id""", ([g["id"], new],))
        people.note(c, company, who, "split something seen in the conversations", "signal", g["id"], {"new": new, "conversations": len(out)})
    return {"id": new}


def _words_of(db, numbers):
    """What the summaries of those cases share."""
    said = [r["summary"] or "" for r in db.all("select s.body->>'summary_en' as summary from support_case s join conversation c on c.id = s.conversation where c.number = any(%s) and s.body->>'reason' = 'no_answer'", numbers)]
    generic, *words = drafts._words(db, [signals.GENERIC, *said])
    return sorted(signals.common([{"words": w - generic} for w in words]))


# ---- Fixing it

def draft(db, company, who, given):
    """A draft with the piece of the group, which is being fixed from now on."""
    with _deciding(db, company, who, given) as (c, g):
        says, names, markets, cards = _page(db, company)
        piece = _row(db, says, who, g, {}, names, markets, cards)["piece"]
        if not piece:
            raise NotAllowed(people.NO)
        last = db.one("select coalesce(max(id), 0) as n from draft")["n"]
        opened = drafts.open_(db, company, who, {"kind": piece["kind"], "card": piece["id"]})["id"]
        c.execute("update draft set origin = 'signal' where id = %s and id > %s and author = %s", (opened, last, who.id))      # not if they already had one with this piece
        _state(c, g, who, "fixing", draft=opened)
        people.note(c, company, who, "opened a draft from what is seen in the conversations", "draft", opened, {"signal": g["id"]})
    return {"id": opened, "kind": piece["kind"], "card": piece["id"]}


def propose(db, company, who, given):
    """An article that nobody has written: with what customers asked, and a gap where the answer goes. Its owner gets it, to say which source has it."""
    topic, question = text(given, "topic"), finding._phrase(_said(given, "question", "Write the question that the article answers, in English."))
    with _deciding(db, company, who, given) as (c, g):
        if g["kind"] != "no_answer":
            raise Mistake("There is already a piece about this. Change it instead.")
        if g["state"] == "fixing":
            raise Mistake("It is already being fixed.")
        pairs = list(zip(g["conversations"], g["events"], strict=True))[:PHRASES * 5]
        says = _phrases(db, pairs)
        of = {r["number"]: r for r in db.all("select number, session->>'market' as market, session->>'language' as language from conversation where number = any(%s)", [n for n, _ in pairs])}
        made = drafts.new(db, company, who, {"kind": "article", "topic": topic, "name": question})
        row = c.execute("select * from draft where id = %s for update", (made["id"],)).fetchone()
        body = c.execute("select body from draft_edit where draft = %s and kind = 'article' and card = %s", (made["id"], made["card"])).fetchone()["body"]
        drafts._save(c, who, row, "article", made["card"], "put", {**body, "answer": GAP})
        c.execute("update draft set origin = 'signal' where id = %s", (made["id"],))
        kept = 0
        for n, (words, hidden) in says.items():      # one where something had to be hidden is somebody's
            words = drafts.clean(words)
            if hidden or not words or len(words) > finding.LONGEST or finding.personal(words) or not of[n]["market"] or kept >= PHRASES:
                continue
            kept += c.execute("insert into phrase (company, topic, article, market, language, text, origin, state, by) values (%s, %s, %s, %s, %s, %s, 'person', 'kept', %s) on conflict do nothing", (company, topic, made["card"], of[n]["market"], of[n]["language"], words, who.id)).rowcount
        owner = _owner(db, company, body["_dep"])
        _state(c, g, who, "fixing", draft=made["id"])
        if owner:
            _assign(c, g, who, owner.id)
        people.note(c, company, who, "proposed an article from what customers ask", "draft", made["id"], {"signal": g["id"], "phrases": kept, "owner": owner and owner.id})
    return {**made, "phrases": kept, "owner": owner and owner.name}


def _owner(db, company, department):
    from .failing import _best      # it needs this package loaded
    return _best(people.staff(db, company), "sign_as_owner", "departments", department, None, "article")


def waiting(db, company, who):
    """What somebody has given to this person, as rows of the inbox."""
    rows = [g for g in db.all("select * from signal_group where company = %s and assigned = %s and state <> 'not_problem' and (affected > 0 or state = 'fixing') order by affected desc, id", company, who.id) if _sees(who, g)]
    if not rows:
        return
    says, names, markets, cards = _page(db, company)
    phrases = _phrases(db, [(g["conversations"][0], g["events"][0]) for g in rows if g["conversations"]])
    for g in rows:
        r = _row(db, says, who, g, phrases, names, markets, cards)
        missing = g["draft"] and db.one("select 1 from draft_edit where draft = %s and kind = 'article' and body->>'answer' = %s", g["draft"], GAP)
        yield {"what": "signal", "signal": g["id"], "title": r["phrase"] and f"“{r['phrase']}”" or r["about"] and r["about"]["name"] or r["says"], "says": r["says"], "known": r["known"], "by": names.get(g["assigned_by"], g["assigned_by"]), "self": g["assigned_by"] == who.id,
               "at": g["assigned_at"].isoformat(), "draft": g["draft"], "source": bool(missing), "invented": g["invented"], "kinds": sorted({p["kind"] for p in g["pieces"] if p["kind"] in drafts.check.PLURAL}), "markets": [g["market"]] if g["market"] else list(markets), "can_draft": False}


# ---- Conversations solved without a person, and what somebody reads of them

def _week():
    now = hours.clock()
    return (now - datetime.timedelta(now.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)


def _figure(r):
    """12 of 27 cases, or 61 %. Nothing that is not known is a zero."""
    if r["n"]:
        return {"state": "known", "text": f"{r['solved']} of {r['n']} case{'' if r['n'] == 1 else 's'}" if r["n"] < FEW else f"{round(r['solved'] * 100 / r['n'])} % solved"}
    return {"state": "soon", "text": "Too soon to know"} if r["soon"] else {"state": "none", "text": "No data"}


def solved(db, company, who, given):
    """By country and language, with a sample of those that seem to have gone well."""
    _need(who, "sign_test")
    invented = _invented(given)
    space = company + (conversations.INVENTED if invented else "")
    run = db.one("select * from signal_run where company = %s and invented = %s", company, invented)
    says, _, markets, _ = _page(db, company)
    rows = [r for r in (run["figures"]["solved"] if run else []) if _quality(who, None, r["market"])]
    read = db.all("""select c.session->>'market' as market, c.session->>'language' as language, r.verdict, count(*) as n, count(*) filter (where r.at >= %s) as week from reading r join conversation c on c.number = r.conversation
                     where r.what = 'solved' and c.space = %s and r.at >= %s group by 1, 2, 3""", _week(), space, hours.clock() - 2 * signals.WEEK)
    result = []
    for r in rows:
        mine = {x["verdict"]: x for x in read if (x["market"], x["language"]) == (r["market"], r["language"])}
        left = max(0, signals.SAMPLE - sum(x["week"] for x in mine.values()))
        gone = {x["conversation"] for x in db.all("select conversation from reading where what = 'solved' and conversation = any(%s)", r["sample"])} if r["sample"] else ()
        result.append({"market": r["market"], "country": says.country(r["market"]), "language": says.language(r["language"]), **_figure(r), "soon": r["soon"], "last": r["last"],
                       "read": sum(x["n"] for x in mine.values()), "yes": mine.get("yes", {}).get("n", 0), "unknown": mine.get("unknown", {}).get("n", 0), "sample": [n for n in r["sample"] if n not in gone][:left]})
    firsts = {r["number"]: r["event"] for r in db.all("select c.number, min(e.id) as event from conversation c join event e on e.conversation = c.id where c.number = any(%s) and e.body->>'kind' = 'said' group by 1", [n for r in result for n in r["sample"]])}
    phrases = _phrases(db, list(firsts.items()))
    for r in result:
        r["sample"] = [{"number": n, "phrase": phrases.get(n, (None, 0))[0]} for n in r["sample"]]
    return {"rows": result, "visitors": run["figures"]["visitors"] if run else 0, "at": run and run["at"].isoformat(), "signatures": None if invented else _signatures(db, company, who)}


def said(db, company, who, given):
    """Whether it is well said in each language: the replies for whoever reviews it, and for Quality what they have said."""
    _need(who, "sign_test", "sign_language")
    invented = _invented(given)
    space = company + (conversations.INVENTED if invented else "")
    says, _, markets, _ = _page(db, company)
    run = db.one("select figures from signal_run where company = %s and invented = %s", company, invented)
    pool = run["figures"]["said"] if run else {}
    read = db.all("""select c.session->>'language' as language, r.verdict, count(*) as n, count(*) filter (where r.at >= %s) as week from reading r join conversation c on c.number = r.conversation
                     where r.what = 'said' and c.space = %s and r.at >= %s group by 1, 2""", _week(), space, hours.clock() - DAYS)
    result = []
    for x in dict.fromkeys(y for m in markets.values() for y in m["languages"]):
        mine = {r["verdict"]: r for r in read if r["language"] == x}
        row = {"id": x, "language": says.language(x), **{v: mine.get(v, {}).get("n", 0) for v in VERDICTS["said"]}, "reads": any(people.may(who, "sign_language", market=m, language=x) for m in markets), "replies": []}
        if row["reads"]:
            numbers = signals.pick([n for m, all_ in pool.get(x, {}).items() if people.may(who, "sign_language", market=m, language=x) for n in all_], hours.clock())
            gone = {r["conversation"] for r in db.all("select conversation from reading where what = 'said' and conversation = any(%s)", numbers)}
            row["replies"] = [r for n in numbers if n not in gone for r in [_replies(db, n)] if r["texts"]][:max(0, signals.SAMPLE - sum(r["week"] for r in mine.values()))]
        if row["reads"] or people.somewhere(who, "sign_test"):
            result.append(row)
    return {"languages": result, "days": DAYS.days}


def _replies(db, n):
    """What the model wrote in a conversation, with the data hidden."""
    row = db.one("select * from conversation where number = %s", n)
    events = conversations._events(db, row["id"]) if row else []
    mask = row and conversations._mask(db, row, events, conversations._values(db, row["id"]))
    return {"number": n, "texts": [mask.text(e["body"]["text"]) for e in events if e["body"]["kind"] == "shown" and e["body"]["origin"] == "model"]}


# What a person signs or approves: (who, when they opened it, when they decided, whether they approved). The exceptions of a supervisor are read in the page of the shift (`excepting.quick`); second signatures (28) add theirs here
SIGNATURES = """select s.id, s.person, s.at, s.opened, s.decision = 'approve' as approved, d.id as draft, d.title from signature s join signature_request q on q.id = s.request join draft d on d.id = q.draft
                where d.company = %s and s.at >= %s order by s.id"""


def _signatures(db, company, who):
    """How long people take, only of those who have signed enough. A short time does not say that it was wrong: that is why some are read."""
    rows, names, by = db.all(SIGNATURES, company, hours.clock() - DAYS), drafts._names(db, company), {}
    for r in rows:
        by.setdefault(r["person"], []).append(r)
    found = []
    for person, all_ in by.items():
        took = sorted((r["at"] - r["opened"]).total_seconds() for r in all_ if r["opened"])
        if len(all_) > SIGNED and took:
            found.append({"name": names.get(person, person), "n": len(all_), "seconds": round(took[len(took) // 2] if len(took) % 2 else (took[len(took) // 2 - 1] + took[len(took) // 2]) / 2), "approved": round(sum(r["approved"] for r in all_) * 100 / len(all_))})
    read = db.all("select r.signature, r.verdict, r.at from reading r join signature s on s.id = r.signature join signature_request q on q.id = s.request join draft d on d.id = q.draft where d.company = %s", company)
    done = {r["signature"] for r in read}
    left = max(0, signals.SAMPLE - sum(r["at"] >= _week() for r in read))
    by_id = {r["id"]: r for r in rows if r["person"] != who.id}
    sample = [by_id[n] for n in signals.pick([n for n in by_id if n not in done], hours.clock())[:left]]
    return {"people": sorted(found, key=lambda x: x["seconds"]), "least": SIGNED, "days": DAYS.days, "read": {v: sum(r["verdict"] == v for r in read) for v in VERDICTS["signature"]},
            "sample": [{"id": r["id"], "title": r["title"], "draft": r["draft"], "by": names.get(r["person"], r["person"]), "approved": r["approved"], "at": r["at"].isoformat(), "seconds": r["opened"] and round((r["at"] - r["opened"]).total_seconds())} for r in sample]}


def read(db, company, who, given):
    """What somebody thinks after reading one of the sample. Each one is read once."""
    what = one_of(given, "what", VERDICTS, drafts.ODD)
    if not what:
        raise Mistake(drafts.ODD, "what")
    verdict, note = one_of(given, "verdict", VERDICTS[what], drafts.ODD), _said(given, "note")
    if not verdict:
        raise Mistake("Choose an answer.", "verdict")
    id = number(given, "of")
    if what == "signature":
        _need(who, "sign_test")
        found = db.one("select s.person from signature s join signature_request q on q.id = s.request join draft d on d.id = q.draft where d.company = %s and s.id = %s", company, id)
        if not found:
            raise Mistake("There is no such signature.", "of")
        if found["person"] == who.id:
            raise NotAllowed("It is yours: somebody else has to read it.")
    else:
        row = db.one("select session->>'market' as market, session->>'language' as language from conversation where number = %s and space in (%s, %s) and not test", id, company, company + conversations.INVENTED)
        if not row:
            raise Mistake("There is no such conversation.", "of")
        if not (_quality(who, None, row["market"]) if what == "solved" else people.may(who, "sign_language", market=row["market"], language=row["language"])):
            raise NotAllowed(people.NO)
    with db.tx() as c:
        if not c.execute(f"insert into reading (what, {'signature' if what == 'signature' else 'conversation'}, by, verdict, note, at) values (%s, %s, %s, %s, %s, %s) on conflict do nothing", (what, id, who.id, verdict, note, hours.clock())).rowcount:
            raise Changed("Somebody has already read it.")
        people.note(c, company, who, {"solved": "read whether a conversation was solved", "said": "read how a reply is said", "signature": "read whether a signature was well decided"}[what], "signature" if what == "signature" else "conversation", id, {"verdict": verdict})
    return {}


# ---- After publishing

def effect(db, company, who, given):
    """What happened with a piece in the 14 days before its version in use and in the 14 days after."""
    people.need(who, "read")
    kind, id = versions._piece(given)
    last = versions._rows(db, company, kind, id)[-1]
    if kind not in ("article", "topic", "product", "reason") or last["version"] == 1 or not last["body"]:
        return {"sides": None}
    before, after = signals.around(db, company, kind, id, last["at"])
    return {"sides": [before, after], "version": last["version"], "at": last["at"].isoformat(), "whole": after["days"] >= signals.AROUND.days}


CALLS = {"quality_list": list_, "quality_again": again, "quality_get": get, "quality_set": set_, "quality_assign": assign, "quality_split": split, "quality_draft": draft, "quality_propose": propose,
         "quality_solved": solved, "quality_said": said, "quality_read": read, "quality_effect": effect}
