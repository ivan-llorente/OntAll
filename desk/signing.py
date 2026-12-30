"""Asking for a signature and giving it. Who signs depends on what changes, and how many people, on the settings. Nobody signs a draft that they have edited."""
from assistant import variants
from assistant.db import as_jsonb
from assistant.settings import setting

from . import disagreements, drafts, evidence, expiry, full_check, people, proposing, publishing, rehearsals, replaying, risk, scheduled, stopping, suggestions, testing
from .content import number, one_of, title
from .errors import Changed, Mistake, NotAllowed
from .languages import KIND
from .wording import OWN, texts_in, the

# Who gives each signature, in order. A setting says how many of them are asked for
CONTENT = [["owner"], ["market"], ["risk"]]
COUNTRY = [["market"], ["owner"], ["risk"]]
POLICY = [["risk"], ["actions", "owner"], ["market"]]
STRICTER = [["market"], ["risk"], ["owner"]]
WORDS = [["owner"], ["risk"], ["owner", "risk"]]      # words of customers, originals and what is said in an emergency
AUTONOMY = [["actions"], ["risk"], ["market"]]      # a plan of what the chat does by itself. They sign it in desk/autonomy.py
TRANSLATED = [["language_reviewer"], ["owner"], ["risk"]]
DECISIONS = {"approve": "signed a change", "send_back": "sent back a change", "reject": "rejected a change"}
NOTHING = "nothing"      # the answer "Nothing sufficient"
DONE = {"published": "It is published.", "returned": "It was sent back.", "rejected": "It was rejected.", "withdrawn": "The request was withdrawn."}
SAYS = {"published": "has already decided: it is published", "returned": "has already decided: it was sent back", "rejected": "has already decided: it was rejected", "withdrawn": "has withdrawn the request"}


# ---- Who has to sign, and who can

def _own_text(e, markets):
    """The only country whose own text changes, if that is all that changes, or nothing."""
    parts = drafts.differing(e["before"], e["body"], markets) if e["before"] and e["body"] else [""]
    if len(parts) != 1 or not parts[0].startswith(OWN):
        return None
    was, now = (drafts.parts(x, markets)[parts[0]] for x in (e["before"], e["body"]))
    return parts[0].removeprefix(OWN) if was["exists"] == now["exists"] else None


def _only_stricter(kind, e, market):
    """A policy that asks for more in that country than it did, and at least for what it asks everywhere. Its words may change, to say so; to whom it is passed, or for whom it is, may not."""
    if kind != "policy":
        return False
    was, now, common = (risk.in_market(x, market) for x in (e["before"], e["body"], {k: v for k, v in e["body"].items() if k != "by_market"}))
    rest = [{k: v for k, v in x.items() if k not in ("checks", "source", "rule", "if_fails")} for x in (was, now)]
    return rest[0] == rest[1] and risk.stricter(was["checks"], now["checks"]) and risk.as_strict(common["checks"], now["checks"])


def _writes_it_natively(staff, authors, languages):
    return bool(authors) and all(people.may(p, "sign_language", language=x) for p in staff if p.id in authors for x in languages)


def in_order(order, n, staff):
    """The permissions of each of the first `n` who sign, and whether an owner covers for the countries because nobody here reviews them."""
    needed = [list(keys) for keys in order[:n]]
    covers = not any(people.somewhere(p, "sign_as_market") for p in staff) and ["market"] in needed
    return [["owner"] if covers and keys == ["market"] else keys for keys in needed], covers


def positions(db, company, edits, level, markets, staff, touched=(), authors=()):
    """The setting that decides, and the permissions of each one who has to sign: {"setting", "needed": [["owner"], ...], "covers"}.
    `unreviewed`: a text that no reviewer of its language has written or can sign, so it is marked."""
    if any(kind == KIND for kind, _ in edits):
        key, languages = f"signatures.content.{level}", {x[3] for x in touched if x[3]}
        reads = bool(languages) and any(p.active and p.id not in authors and key_of(p, ["language_reviewer"], touched) for p in staff)
        return {"setting": key, "needed": [list(keys) for keys in (TRANSLATED if reads else WORDS)[:setting(db, company, key)]], "covers": False,
                "unreviewed": bool(languages) and not reads and not _writes_it_natively(staff, authors, languages)}
    rules = {k: e for k, e in edits.items() if risk.rules(k[0], e)}
    where = {_own_text(e, markets) for e in edits.values()}
    only = next(iter(where)) if len(where) == 1 else None
    if rules:
        strict = only and len(rules) == len(edits) and all(_only_stricter(kind, e, only) for (kind, _), e in rules.items()) and setting(db, company, "policies.country_may_tighten")
        key, order = ("signatures.country", STRICTER) if strict else ("signatures.policy", POLICY)
    else:
        key, order = ("signatures.country", COUNTRY) if only else (f"signatures.content.{level}", CONTENT)
    needed, covers = in_order(order, setting(db, company, key), staff)
    return {"setting": key, "needed": needed, "covers": covers, "unreviewed": False}


def _touched(edits, markets, texts):
    """What each edit is about, to see who may sign it: (kind, department, the countries where it changes something, the language that somebody has to review, if any).
    `texts`: what says it of the words and the fixed texts, drafts.texts_of."""
    def departments(kind, e):
        """The one of the piece and, if an article changes topic, those of both topics: the owner of any of them may sign it, and the others are told."""
        both, topics = [x for x in (e["before"], e["body"]) if x], texts.cards["topic"]
        found = [both[-1]["_dep"]]
        if kind == "article" and len(both) == 2 and both[0].get("topic") != both[1].get("topic"):
            found += [t["_dep"] for x in both if (t := (edits.get(("topic", x["topic"])) or {}).get("body") or topics.get(x["topic"]))]
        return dict.fromkeys(found)
    return [x for (kind, _), e in edits.items() for x in (texts.touched(e["body"]) if kind == KIND else [(kind, dep, risk.affected(e["before"], e["body"], markets), None) for dep in departments(kind, e)])]


def key_of(person, keys, touched):
    """With which of these permissions they may sign that, or nothing. An owner, for the pieces of one of its departments; a reviewer,
    for what changes in one of its countries; Risk and the owner of actions, for all of it."""
    def may(key, kind, dep, where):
        return all(people.may(person, f"sign_as_{key}", dep, m, kind) for m in where or [None])
    for key in keys:
        if key == "owner":
            fine = any(all(may(key, *x[:3]) for x in touched if x[1] == dep) for dep in {x[1] for x in touched})
        elif key == "market":
            fine = any(all(may(key, kind, dep, [m]) for kind, dep, where, _ in touched if m in where) for m in {m for x in touched for m in x[2]})
        elif key == "language_reviewer":
            fine = all(x[3] and people.may(person, "sign_language", language=x[3]) for x in touched)
        else:
            fine = all(may(key, *x[:3]) for x in touched)
        if fine:
            return key
    return None


def for_autonomy(n, staff, authors, touched, needed=None):
    """Who signs each position of a plan of autonomy: (needed, [{person: with which permission}]). Risk signs in the place of the owner of the action if there is nobody else. `needed`: what was asked for in its day."""
    needed = needed or in_order(AUTONOMY, n, staff)[0]
    able = _able(staff, authors, needed, touched)
    if needed[0] == ["actions"] and not able[0]:
        needed = [["risk"], *needed[1:]]
        able = _able(staff, authors, needed, touched)
    return needed, able


def _fits(groups, taken=()):
    """Whether each group can give a different person."""
    return not groups or any(_fits(groups[1:], (*taken, p)) for p in groups[0] if p not in taken)


def _able(staff, authors, needed, touched):
    """For each position, who can fill it: [{person id: with which permission}]."""
    return [{p.id: key for p in staff if p.active and p.id not in authors and (key := key_of(p, keys, touched))} for keys in needed]


def _missing(able, needed, touched, documents, cards):
    """Why there is nobody to sign, or nothing."""
    n = next((n for n in range(len(able)) if not _fits([list(x) for x in able[:n + 1]])), None)
    if n is None:
        return None
    info, key = documents["company"], needed[n][0]
    where = {"owner": people.listed(list(dict.fromkeys(cards["department"][dep]["name"] for _, dep, *_ in touched))),
             "market": people.listed([info["markets"][m]["name"] for m in info["markets"] if any(m in x[2] for x in touched)] or ["any country"])}.get(key)
    return f"Nobody else can sign {f'for {where}' if where else 'as Risk and compliance' if key == 'risk' else 'as a reviewer of the language' if key == 'language_reviewer' else 'as owner of actions'}. Ask the access administrator for another person."


# ---- A draft and its request

def _row(db, company, given, name="id"):
    id = given.get(name)
    row = db.one("select * from draft where company = %s and id = %s", company, id) if isinstance(id, int) and not isinstance(id, bool) else None
    if not row:
        raise Mistake("There is no such draft.", name)
    return row


def _request(db, draft):
    """The last one, whether it waits or not."""
    return db.one("select * from signature_request where draft = %s order by id desc limit 1", draft)


def _test(db, draft, edits):
    """What the test of these texts says, or nothing if there is none."""
    last = testing._last(db, draft["id"], testing.fingerprint(edits)) if edits else None
    return testing.report(db, last["id"]) if last else None


def _now(db, draft):
    """All that decides who signs a draft."""
    release, edits, staff = drafts.active(db, draft["company"]), drafts._edits(db, draft["id"]), people.staff(db, draft["company"])
    documents, published = drafts._cards(db, release)
    markets = documents["company"]["markets"]
    texts, steps = drafts.texts_of(db, draft["company"], release), drafts.steps(db, draft["id"])
    return {"edits": edits, "staff": staff, "documents": documents, "cards": drafts._with(published, edits), "markets": markets, "touched": _touched(edits, markets, texts), "texts": texts, "authors": drafts.authors(db, draft["id"]), "steps": steps,
            "together": {k: [edits[x]["before"] for x in keys if edits[x]["before"]] for _, keys in risk.groups(steps, edits) for k in keys}}


def _plan(db, draft, reader=None):
    """The risk, who would sign and what is left before asking for it. `reader`: for whom it is, because only whoever writes a rule reads how its cases were classified."""
    now = _now(db, draft)
    test = _test(db, draft, now["edits"])
    level = risk.of_draft(db, draft, now["edits"], test["losses"] if test else 0)
    if not now["edits"]:
        return {**now, **level, "test": None, "setting": None, "needed": [], "covers": False, "unreviewed": False, "able": [], "left": ["Nothing has been changed yet."]}
    who = positions(db, draft["company"], now["edits"], level["risk"], now["markets"], now["staff"], now["touched"], now["authors"])
    able = _able(now["staff"], now["authors"], who["needed"], now["touched"])
    left = drafts.signable(db, draft["id"])["reasons"] + testing.ready(db, draft["id"])["reasons"] + full_check.ready(db, draft, now["edits"], level["risk"])["reasons"]
    left += replaying.ready(db, draft, now["edits"], not reader or reader.id in now["authors"])["reasons"]
    left += rehearsals.ready(db, draft, now["edits"])["reasons"]
    lacks = _missing(able, who["needed"], now["touched"], now["documents"], now["cards"])
    return {**now, **level, **who, "test": test, "able": able, "left": left + ([lacks] if lacks else [])}


def signed(c, db, draft):
    """The last request of a signed draft and those whose signatures count today. Raises Mistake if one of them does not any more."""
    request, now = _request(db, draft["id"]), _now(db, draft)
    needed = [r["keys"] for r in c.execute("select keys from signature_needed where request = %s order by position", (request["id"],)).fetchall()]
    found = _valid(db, request, _able(now["staff"], now["authors"], needed, now["touched"]), c)
    if len(found) < len(needed):
        raise Mistake("Somebody who signed it could not sign it today, so it needs another signature.")
    return request, [s["person"] for s in found.values()]


def _in_words(db, draft, request, who, now, needed=None):
    """The positions as the page shows them. Whoever can still decide does not see what the others have decided."""
    names = {p.id: p.name for p in now["staff"]}
    needed = needed if needed is not None else [r["keys"] for r in db.all("select keys from signature_needed where request = %s order by position", request["id"])]
    able = _able(now["staff"], now["authors"], needed, now["touched"])
    signed = _valid(db, request, able) if request else {}
    can = bool(request and not request["ended"]) and who.id not in {s["person"] for s in signed.values()} and any(who.id in able[n - 1] for n in range(1, len(needed) + 1) if n not in signed)
    return [{"keys": keys, "who": ["You" if id == who.id else names[id] for id in sorted(able[n], key=lambda id: (id != who.id, names[id]))],
             **({} if can or not request else {"signed": names.get(signed[n + 1]["person"]) if n + 1 in signed else None})} for n, keys in enumerate(needed)], can


def _valid(db, request, able, c=None):
    """The approvals that count now, by position: those of somebody who could still sign it."""
    sql = "select * from signature where request = %s and decision = 'approve' order by id"
    rows = c.execute(sql, (request["id"],)).fetchall() if c else db.all(sql, request["id"])
    return {s["position"]: s for s in rows if request["ended"] or s["person"] in able[s["position"] - 1]}


def get_risk(db, company, who, given):
    """What the draft's page says about its signature: the risk and why, who signs, what is left, and what became of the last request."""
    people.need(who, "read")
    draft = _row(db, company, given)
    request, state = _request(db, draft["id"]), draft["state"]
    plan = _plan(db, draft, who) if state in drafts.OPEN else None
    now = plan or _now(db, draft)
    names = {p.id: p.name for p in now["staff"]}
    shown = plan or {"risk": draft["risk"], "calculated": None, "why": draft["risk_why"], "covers": False, "unreviewed": False, "left": [], "setting": request and request["setting"]}
    signers = _in_words(db, draft, None, who, now, plan["needed"])[0] if plan else _in_words(db, draft, request, who, now)[0] if request else []
    return {"id": draft["id"], "revision": draft["revision"], "state": state, "pieces": len(now["edits"]), "risk": shown["risk"], "why": _named(shown["why"], names), "covers": shown["covers"], "unreviewed": shown["unreviewed"], "left": shown["left"], "signers": signers,
            "ask": state in drafts.OPEN and drafts.may_ask(who, draft, now["authors"]), "on": _on(draft), "together": together(db, draft, who, now["authors"]), "originals": originals(db, draft, now) if plan else [], "withdraw": state in drafts.WAITING and drafts.may_ask(who, draft, now["authors"]),
            "raise": [x for x in risk.LEVELS[1:] if risk.LEVELS.index(x) > risk.LEVELS.index(shown["risk"] or "low")] if (*drafts.OPEN, "in_review").count(state) and _may_raise(who) and now["edits"] else [],
            "unproved": _unproved(plan), "again": _again(db, company, now["edits"], draft["id"], names) if plan else [],
            "reason": draft["reason"], "last": _last(db, request, names), "check": bool(plan and plan["edits"]), "hint": full_check.last_hint(db, draft["id"]) if state == "returned" else None}


def _unproved(plan):
    """What will stop whoever signs from approving it, said to whoever writes before they send it."""
    asked = evidence.question(plan["documents"], plan["cards"], plan["edits"], plan["together"]) if plan and plan["risk"] == "high" else None
    return {"where": asked["where"], "text": asked["text"]} if asked and not asked["sources"] else None


def _again(db, company, edits, draft, names):
    return [{**r, "ended_by": names.get(r["ended_by"], r["ended_by"]), "ended_at": r["ended_at"].isoformat()} for r in evidence.rejected_before(db, company, edits, draft)]


def _on(draft):
    """The day on which it is published, for the page."""
    return draft["publish_on"] and draft["publish_on"].isoformat()


def _named(why, names):
    return [{**w, **({"by": names.get(w["by"], w["by"])} if "by" in w else {})} for w in why]


def _last(db, request, names):
    """What became of a request, for whoever sent it."""
    if not request:
        return None
    said = db.one("select person, reason from signature where request = %s and decision <> 'approve' order by id desc limit 1", request["id"])
    return {"by": names.get(request["asked_by"], request["asked_by"]), "at": request["at"].isoformat(), "reason": request["reason"], "stuck": request["stuck"], "ended": request["ended"],
            "ended_by": names.get(request["ended_by"], request["ended_by"]), "ended_at": request["ended_at"] and request["ended_at"].isoformat(), "says": DONE.get(request["ended"]), "why": said["reason"] if said else request["stuck"]}


def _said(given, name, needed):
    """A reason that somebody writes."""
    value = given.get(name)
    if value is not None and not isinstance(value, str):
        raise Mistake(drafts.ODD, name)
    value = drafts.clean(value or "", one_line=False)
    if needed and not value:
        raise Mistake(needed, name)
    return value


# ---- A country and its original, together

def _only_countries(e, markets):
    """The countries whose own text changes, if nothing of the common one does, or none."""
    parts = drafts.differing(e["before"], e["body"], markets) if e["before"] and e["body"] else [""]
    return [f.removeprefix(OWN) for f in parts] if all(f.startswith(OWN) for f in parts) else []


def originals(db, draft, now):
    """The drafts that wait to be published and change an original for which this one changes what a country says: it can wait for them. [{"id", "title"}]."""
    mine = {k: x for k, e in now["edits"].items() if (x := _only_countries(e, now["markets"]))}
    rows = db.all("""select d.id, d.title, e.kind, e.card, e.before, e.body from draft d join draft_edit e on e.draft = d.id
                     where d.company = %s and d.id <> %s and d.state = any(%s) and d.with_draft is null and e.kind || ' ' || e.card = any(%s) order by d.id""", draft["company"], draft["id"], list(drafts.WAITING), [" ".join(k) for k in mine])
    return list({r["id"]: {"id": r["id"], "title": r["title"]} for r in rows if r["before"] and r["body"] and not _only_countries(r, now["markets"])
                 and any(variants.touched(r["before"], r["body"], variants.own(r["before"], m)) for m in mine[r["kind"], r["card"]])}.values())


def together(db, draft, who, authors):
    """With which drafts it is published, or was: {"original": the one that changes the original, or nothing, "others", "alone": whether this person can stop waiting for them}."""
    first = draft["with_draft"] or draft["id"]
    rows = db.all("select id, title, state from draft where (id = %s or with_draft = %s) and id <> %s order by id", first, first, draft["id"])
    waits = [r for r in rows if r["state"] == "in_review"]
    alone = not draft["with_draft"] and draft["state"] == "scheduled" and bool(waits) and (who.id in authors or bool(db.one("""select 1 from signature s join signature_request q on q.id = s.request
        where q.draft = %s and q.ended is null and s.person = %s and s.decision = 'approve'""", draft["id"], who.id)))
    return {"original": draft["with_draft"], "others": rows, "alone": alone} if rows else None


def alone(db, company, who, given):
    """The change of an original does not wait any more for the countries that have not been signed. Each of them goes on by itself."""
    row = _row(db, company, given)
    with db.tx() as c:
        draft = publishing.locked(c, row["id"])[0]
        found = together(db, draft, who, drafts.authors(db, draft["id"]))
        if not found or not found["alone"]:
            raise NotAllowed("Only somebody who has written or signed this change can publish it alone, while it waits for others.")
        c.execute("update draft set with_draft = null where with_draft = %s and state = 'in_review'", (draft["id"],))
        people.note(c, company, who, "stopped waiting for the countries", "draft", draft["id"], {"drafts": [r["id"] for r in found["others"] if r["state"] == "in_review"]})
    scheduled.due(db)
    return get_risk(db, company, who, {"id": row["id"]})


def ask(db, company, who, given, tried=False):
    """Sends the draft to whoever can sign it. From here on, any edit withdraws it. `with`: the draft of the original with which it has to be published.
    If the invented customers have not finished, they ask first, and the request goes out by itself at the end. `tried`: it comes from there."""
    reason, first = _said(given, "reason", "Say why you make this change. Whoever signs will read it."), None
    with drafts._editing(db, company, given) as (c, draft):
        if draft["state"] in drafts.WAITING:
            raise Mistake("It is already waiting for a signature." if draft["state"] == "in_review" else "It is already signed.")
        plan = _plan(db, draft)
        if not drafts.may_ask(who, draft, plan["authors"]):
            raise NotAllowed("Only somebody who has written this draft can ask for its signature.")
        if plan["left"]:
            raise Mistake("It cannot be sent yet. " + " ".join(plan["left"][:3]))
        if (closed := drafts.unopened(db, draft, who, plan["edits"])) and given.get("sure") is not True:
            return {"unopened": len(closed), "of": len(plan["edits"])}
        original = number(given, "with") or None
        if original:
            c.execute("select 1 from draft where id = %s for update", (original,))
            if original not in [r["id"] for r in originals(db, draft, plan)]:
                raise Changed("The change of the original does not wait to be published any more. Look at it again.")
        if not rehearsals.complete(db, draft, plan["edits"]):
            if tried:
                raise Mistake(rehearsals.FULL)
            first = draft
        else:
            _send(c, db, company, who, draft, plan, reason, original)
    if first:      # out of the transaction, because the run writes about this draft
        rehearsals.begin(db, first, who, "full", {"reason": reason, **({"with": original} if original else {})})
        return {**get_risk(db, company, who, {"id": first["id"]}), "tries": True}
    return get_risk(db, company, who, {"id": draft["id"]})


def _send(c, db, company, who, draft, plan, reason, original):
    """Inside the transaction: it waits for a signature from here on."""
    c.execute("update draft set state = 'in_review', reason = %s, risk = %s, risk_why = %s, with_draft = %s where id = %s", (reason, plan["risk"], as_jsonb(plan["why"]), original, draft["id"]))
    edits = [{"kind": kind, "card": id, "op": e["op"], "body": e["body"]} for (kind, id), e in plan["edits"].items()]
    request = c.execute("insert into signature_request (draft, revision, reason, setting, edits, asked_by) values (%s, %s, %s, %s, %s, %s) returning id",
                        (draft["id"], draft["revision"], reason, plan["setting"], as_jsonb(edits), who.id)).fetchone()["id"]
    _need(c, request, plan["needed"])
    replaying.sent_with(c, draft["id"], request, plan["edits"], plan["cards"], db)
    rehearsals.sent_with(c, db, draft, request, plan["edits"])
    people.note(c, company, who, "asked for a signature", "draft", draft["id"], {"request": request, "revision": draft["revision"], "risk": plan["risk"], "signatures": len(plan["needed"])})


def _need(c, request, needed, first=1):
    for n, keys in enumerate(needed, first):
        c.execute("insert into signature_needed values (%s, %s, %s)", (request, n, keys))


def withdraw(db, company, who, given):
    """Whoever sent it takes it back, to go on writing."""
    row = _row(db, company, given)
    if not drafts.may_ask(who, row, drafts.authors(db, row["id"])):
        raise NotAllowed("Only somebody who has written this draft can withdraw it.")
    with db.tx() as c:
        c.execute("select 1 from draft where id = %s for update", (row["id"],))
        if not drafts.end_request(c, row["id"], who):
            raise Changed("It is not waiting for a signature any more. Look at it again.")
        c.execute("update draft set state = 'open' where id = %s", (row["id"],))
        people.note(c, company, who, "withdrew a request for a signature", "draft", row["id"])
    return get_risk(db, company, who, {"id": row["id"]})


def _may_raise(who):
    return any(people.somewhere(who, verb) for verb in ("propose", "sign_as_owner", "sign_as_market", "sign_as_risk", "sign_as_actions"))


def raise_risk(db, company, who, given):
    """A person sees more risk than code does. Nobody can lower it. If it is waiting and that asks for more signatures, they are added."""
    level, why = one_of(given, "risk", risk.LEVELS, drafts.ODD), _said(given, "reason", "Say why the risk is higher.")
    if not _may_raise(who):
        raise NotAllowed(people.NO)
    if not level:
        raise Mistake(drafts.ODD, "risk")
    _row(db, company, given)
    with db.tx() as c:
        draft = c.execute("select * from draft where id = %s for update", (given["id"],)).fetchone()
        if draft["state"] in drafts.CLOSED:
            raise Mistake(drafts.CLOSED[draft["state"]])
        if draft["state"] == "scheduled":
            raise Mistake("It is already signed. Withdraw it if something is wrong.")
        waits = draft["state"] == "in_review"
        now = draft["risk"] if waits else _plan(db, draft)["risk"]
        if risk.LEVELS.index(level) <= risk.LEVELS.index(now):
            raise Mistake(f"Its risk is already {now}. It can only go up.", "risk")
        c.execute("update draft set risk_raised = %s, risk_raised_by = %s, risk_raised_why = %s where id = %s", (level, who.id, why, draft["id"]))
        if waits:
            reasons = [{"level": level, "text": f"raised by a person: {why}", "by": who.id}, *draft["risk_why"]]
            c.execute("update draft set risk = %s, risk_why = %s where id = %s", (level, as_jsonb(reasons), draft["id"]))
            at, request = _now(db, draft), _request(db, draft["id"])
            has = [r["keys"] for r in db.all("select keys from signature_needed where request = %s order by position", request["id"])]
            asked = positions(db, company, at["edits"], level, at["markets"], at["staff"], at["touched"], at["authors"])
            needed = asked["needed"]
            if asked["setting"] != request["setting"] and len(needed) > len(has):      # what the same setting says now does not touch what was sent
                lacks = _missing(_able(at["staff"], at["authors"], needed, at["touched"]), needed, at["touched"], at["documents"], at["cards"])
                if lacks:
                    raise Mistake(f"With that risk, {len(needed)} people have to sign. {lacks}")
                _need(c, request["id"], needed[len(has):], len(has) + 1)
        people.note(c, company, who, "raised the risk of a change", "draft", draft["id"], {"from": now, "to": level, "why": why})
    return get_risk(db, company, who, {"id": draft["id"]})


# ---- Deciding

def _what_changed(request, edits, cards):
    """Where the draft is not what it was when the request was sent: "sentence 2 of the answer"."""
    was = {(x["kind"], x["card"]): x["body"] for x in request["edits"]}
    now = {k: e["body"] for k, e in edits.items()}
    for kind, id in dict.fromkeys([*was, *now]):
        a, b = was.get((kind, id)), now.get((kind, id))
        if a == b:
            continue
        if kind == KIND:
            return "the texts"
        if not a or not b:
            return f"“{title(kind, a or b or {'id': id})}”"
        field = next((f for f in dict.fromkeys([*a, *b]) if a.get(f) != b.get(f)), None)
        x, y = a.get(field), b.get(field)
        if isinstance(x, str) and isinstance(y, str):
            x, y = risk.sentences(x), risk.sentences(y)
            n = next((n for n, (p, q) in enumerate(zip(x, y, strict=False), 1) if p != q), min(len(x), len(y)) + 1)
            return f"sentence {n}" if field == "answer" else f"{the(field)} of “{title(kind, b)}”"
        return f"“{title(kind, b)}”"
    return "the draft"


def _proof(given, asked, decision):
    """What the person has answered to the question about the proof, to keep it with the signature: a source of the sentence, or that nothing is sufficient."""
    said = given.get("evidence")
    if not asked:
        return None
    if said != NOTHING and (not isinstance(said, int) or isinstance(said, bool) or not 0 <= said < len(asked["sources"])):
        raise Mistake(f"Say first what proves {asked['where']}: “{asked['text']}”", "evidence")
    if said == NOTHING and decision == "approve":
        raise Mistake(f"You have said that nothing proves {asked['where']}. Send it back or edit it.", "evidence")
    return {**{k: asked[k] for k in ("kind", "card", "field", "n", "text")}, "answer": None if said == NOTHING else asked["sources"][said]}


def decide(db, company, who, given):
    """Approve, send back or reject. With the last approval it is published, in the same transaction. In high risk, `evidence` says what proves the sentence that is asked about, and `review_by`, before which day each piece has to be reviewed."""
    row, decision = _row(db, company, given, "draft"), one_of(given, "decision", DECISIONS, drafts.ODD)
    if not decision:
        raise Mistake(drafts.ODD, "decision")
    reason = _said(given, "reason", decision != "approve" and "Say why. Whoever wrote it will read it.")
    release = publishing_now = None
    try:
        with db.tx() as c:
            draft, *linked = publishing.locked(c, row["id"])      # two people who decide at once take turns
            request, now = _request(db, draft["id"]), _now(db, draft)
            names, revision = {p.id: p.name for p in now["staff"]}, number(given, "revision")
            if not request:
                raise Mistake("Nobody has asked for a signature for this draft.")
            if revision != draft["revision"]:
                sent = db.one("select * from signature_request where draft = %s and revision = %s order by id desc limit 1", draft["id"], revision)
                raise Changed(f"Your decision was not saved. Revision {draft['revision']} changed {_what_changed(sent, now['edits'], now['cards']) if sent else 'the draft'} while you were deciding. Your notes are still here.", {"revision": draft["revision"]})
            if draft["state"] == "scheduled":
                raise Changed(f"It is already signed. {publishing.until(draft)}", {"state": "scheduled"})
            if draft["state"] != "in_review" or request["ended"]:
                raise Changed(f"{'You' if request['ended_by'] == who.id else names.get(request['ended_by'], 'Somebody')} {SAYS[request['ended']].replace('has', 'have', 1) if request['ended_by'] == who.id else SAYS[request['ended']]}.", {"state": draft["state"]})
            if who.id in now["authors"]:
                raise NotAllowed("You have edited this draft, so somebody else signs it.")
            me = next((p for p in now["staff"] if p.id == who.id), None)      # as they are now, not as they were when they opened the page
            needed = [r["keys"] for r in c.execute("select keys from signature_needed where request = %s order by position", (request["id"],)).fetchall()]
            able = _able(now["staff"], now["authors"], needed, now["touched"])
            valid = _valid(db, request, able, c)
            if who.id in {s["person"] for s in valid.values()}:
                raise Changed("You have already signed it. Somebody else has to sign too.")
            mine = [n for n in range(1, len(needed) + 1) if me and who.id in able[n - 1]]
            if not mine:
                raise NotAllowed("You cannot sign this change. It is for: " + "; ".join(people.listed([names[id] for id in x]) for x in able if x) + ".")
            if decision == "approve" and replaying.missing(db, request["id"], who.id):
                raise Mistake("Classify first the cases of the rule that changes. You will see then what whoever wrote it has said of them.", "cases")
            if decision == "approve":
                rehearsals.agreed(request, given)
                disagreements.agreed(db, draft, now["edits"], given)
            free = [n for n in mine if n not in valid]
            if not free:
                raise Changed(f"{names[valid[mine[0]]['person']]} has already decided for you both. Your signature is not needed.")
            # Whoever could sign in two places takes the one that leaves the rest possible
            others = {n: [p for p in able[n - 1] if p != who.id and p not in {s["person"] for s in valid.values()}] for n in range(1, len(needed) + 1) if n not in valid}
            place = next((n for n in free if _fits([x for k, x in others.items() if k != n])), free[0])
            proof = _proof(given, evidence.question(now["documents"], now["cards"], now["edits"], now["together"]) if draft["risk"] == "high" else None, decision)
            solves = stopping.answered(given, stopping.in_draft(db, company, who, now["edits"], now["cards"], now["markets"]), who, request["asked_by"], now["authors"]) if decision == "approve" else {}
            dates = expiry.answered(given, expiry.asked(db, draft, now)) if decision == "approve" else {}
            c.execute("""insert into signature (request, position, person, as_key, decision, reason, evidence, solves, review_by, opened)
                         values (%s, %s, %s, %s, %s, %s, %s, %s, %s, (select at from review_opened where request = %s and person = %s))""",
                      (request["id"], place, who.id, able[place - 1][who.id], decision, reason, proof and as_jsonb(proof), as_jsonb(solves), as_jsonb(dates), request["id"], who.id))
            people.note(c, company, who, DECISIONS[decision], "draft", draft["id"], {"request": request["id"], "revision": revision, "as": able[place - 1][who.id], **({"why": reason} if reason else {})})
            if decision != "approve":
                state = "returned" if decision == "send_back" else "rejected"
                drafts.end_request(c, draft["id"], who, state)
                c.execute("update draft set state = %s, updated = now() where id = %s", (state, draft["id"]))
            elif len(valid) + 1 == len(needed):
                publishing_now = True
                if publishing.waits(draft) or any(publishing.waits(d) or d["state"] != "scheduled" for d in linked):      # it has all its signatures, and its day or the others have not come
                    if not (found := drafts.signable(db, draft["id"]))["ok"]:
                        raise Mistake("It could not be scheduled. " + " ".join(found["reasons"][:3]))
                    c.execute("update draft set state = 'scheduled', updated = now() where id = %s", (draft["id"],))
                    people.note(c, company, who, "left a change signed for its day", "draft", draft["id"], {"on": draft["publish_on"].isoformat()} if draft["publish_on"] else {"with": [d["id"] for d in linked]})
                else:
                    release = publishing.publish(c, db, who, [(draft, request, [*(s["person"] for s in valid.values()), who.id]), *((d, *signed(c, db, d)) for d in linked)])
    except Exception as error:
        if publishing_now:      # nothing was saved, not even the signature: it stays as it was, and says why
            why = str(error) if isinstance(error, Mistake) else "It could not be published: something failed while it was being built. Nothing has changed for customers."
            db.run("update signature_request set stuck = %s where draft = %s and ended is null", why, row["id"])
        raise
    if release:
        suggestions.later(db, company)
    return {**get(db, company, who, {"draft": row["id"]}), "release": release}


# ---- What the review page shows

def _changes(documents, cards, kind, e):
    """Each part that changes, before and after."""
    markets = documents["company"]["markets"]
    return [{"field": f, "name": drafts.part_name(documents, cards, kind, f), "before": evidence.lines(a), "after": evidence.lines(b)}
            for f in drafts.differing(e["before"], e["body"], markets) for a, b in [drafts._two(documents, cards, kind, f, e["before"], e["body"])]]


def _where(e, markets, staff):
    """What it means in each country. Where it has a text of its own that does not change, with its figure and who decides on it."""
    if "_dep" not in (e["body"] or e["before"]):      # words and fixed texts are of a language, not of a country
        return []
    changed, result = risk.affected(e["before"], e["body"], markets), []
    for m, about in markets.items():
        there = risk.in_market(e["body"], m)
        result.append({"id": m, "name": about["name"], "state": "changes" if m in changed and there else "gone" if m in changed else "same" if there else "none", "own": None})
        if there and m not in changed and (own := (e["body"] or {}).get("by_market", {}).get(m)):
            said = [t for f, v in own.items() if f not in risk.NOT_WORDS and f != "questions" for t in texts_in(v)]
            result[-1]["own"] = {"figures": [w for t in said for _, w in risk.figures(t)][:3], "text": " ".join(said)[:200],
                                 "who": [p.name for p in staff if any(k["key"] == "market" and m in k["markets"] for k in p.permissions) and people.may(p, "sign_as_market", e["body"]["_dep"], m)]}
    return result


def _simulated(r, documents, edits):
    """What the chat answered in the test, today and with the change, and the phrases that open another topic."""
    info, languages = documents["company"]["markets"], documents["languages"]["languages"]

    def of(x):
        return {"country": info.get(x["market"], {}).get("name", x["market"]), "language": languages.get(x["language"], x["language"])}

    def text(x):
        return None if not x else {"error": True} if "error" in x else {"text": x["text"]}
    phrases = [p for k in ("found", "others") for p in r[k]["phrases"]]
    reads = [p["reads"] for p in phrases] + [a["verdict"] for a in r["answers"]]
    return {"n": len(reads), "better": reads.count("better"), "worse": reads.count("worse"),
            "answers": [{**of(a), "article": title("article", x) if (x := (edits.get(("article", a["article"])) or {}).get("body")) else a["article"], "asked": a["asked"], "before": text(a["before"]), "after": text(a["after"]), "verdict": a["verdict"], "note": a["note"]}
                        for a in r["answers"]],
            "phrases": [{**of(p), "text": p["text"], "before": p["before"], "after": p["after"]} for p in phrases if p["reads"] == "worse"]}


def _tested(db, draft, edits, r, documents):
    """What whoever signs has to know of the test."""
    if not r:
        return {"state": "none", "says": "There was nothing to test: what changes does not move which topic opens or what an article says." if draft["state"] != "in_review" or testing.ready(db, draft["id"])["ok"] else "Not tested."}
    said = [a["verdict"] for a in r["answers"]]
    parts = {k: {x: r[k][x] for x in ("before", "after", "better", "worse", "unclear")} for k in ("found", "others")}
    return {"state": "tested", **parts, "answers": {"n": len(said), **{v: said.count(v) for v in ("better", "same", "worse")}, "waiting": said.count(None)}, "losses": r["losses"], "accepted_loss": r["accepted_loss"],
            "accepted_by": r["accepted_by"], "said": _simulated(r, documents, edits), "missing": r["missing"], "at": r["at"], "model": r["model"], "against": r["base_label"]}


def get(db, company, who, given):
    """A draft for whoever signs it, or for whoever wants to see what was published."""
    people.need(who, "read")
    draft = _row(db, company, given, "draft")
    request, now = _request(db, draft["id"]), _now(db, draft)
    if not request:
        raise Mistake("Nobody has asked for a signature for this draft yet.", "draft")
    documents, cards, names = now["documents"], now["cards"], {p.id: p.name for p in now["staff"]}
    if draft["release"]:      # as it was when it was published, whatever came later
        documents, cards = drafts._cards(db, draft["release"])
    signers, can = _in_words(db, draft, request, who, now)
    pieces = [{"kind": kind, "id": id, "name": title(kind, e["body"] or e["before"]), "department": " and ".join(dict.fromkeys(cards["department"][x[1]]["name"] for x in _touched({(kind, id): e}, now["markets"], now["texts"]))),
               "state": "removed" if not e["body"] else "changed" if e["before"] else "new", "changes": _changes(documents, cards, kind, e), "countries": _where(e, now["markets"], now["staff"]),
               "sources": drafts.check.sources(e["body"] or e["before"]), "proof": evidence.of_piece(documents, cards, kind, e, now["together"].get((kind, id), ())), "asked": proposing.history(db, draft["id"], kind, id, e["body"])}
              for (kind, id), e in now["edits"].items()]
    decided = [] if can else [{"by": names.get(s["person"], s["person"]), "as": s["as_key"], "decision": s["decision"], "reason": s["reason"], "evidence": s["evidence"], "at": s["at"].isoformat()}
                              for s in db.all("select * from signature where request = %s order by id", request["id"])]
    can = can and draft["state"] == "in_review"
    if can:
        db.run("insert into review_opened (request, person) values (%s, %s) on conflict do nothing", request["id"], who.id)
    told = db.all("select person, seen from change_told where draft = %s", draft["id"])
    test = _test(db, draft, now["edits"])
    if test:
        test["accepted_by"] = names.get(test["accepted_by"], test["accepted_by"])
    return {"draft": {"id": draft["id"], "title": draft["title"], "state": draft["state"], "on": _on(draft), "together": together(db, draft, who, now["authors"]), "revision": draft["revision"], "release": draft["release"], "authors": [names.get(a, a) for a in sorted(now["authors"])]},
            "risk": draft["risk"], "why": _named(draft["risk_why"], names), "request": _last(db, request, names), "pieces": pieces, "test": _tested(db, draft, now["edits"], test, documents), "check": full_check.for_whoever_signs(db, draft, who, now["edits"], now["authors"]),
            "disagreed": disagreements.for_whoever_signs(db, draft, now["edits"]), "customers": request["rehearsal"], "rules": replaying.for_whoever_signs(db, draft, request, who, documents, cards, now["edits"], now["authors"], can), "signers": signers, "decided": decided, "origin": draft["origin"],
            "question": evidence.question(documents, cards, now["edits"], now["together"]) if can and draft["risk"] == "high" else None, "again": _again(db, company, now["edits"], draft["id"], names) if draft["state"] == "in_review" else [],
            "stops": stopping.in_draft(db, company, who, now["edits"], now["cards"], now["markets"]) if draft["state"] in drafts.WAITING else [], "review": expiry.asked(db, draft, now) if can else None,
            "will_tell": [{"name": p.name, "of": of} for p, _, of in publishing.told(db, draft, now["edits"], documents, cards, [who.id])] if can else [],
            "if_edited": _if_edited(db, draft, now, who, request, names) if can else [], "can": can, "author": who.id in now["authors"], "edit": draft["state"] == "in_review" and (
                all(drafts.may_write(who, a, documents) for e in now["edits"].values() for a in e["body"]) if any(k == KIND for k, _ in now["edits"]) else any(people.may(who, "propose", d, m, k) for k, d, *_ in now["touched"] for m in (None, *now["markets"]))),
            "steps": [{"says": x["body"]["says"], "by": names.get(x["by"], x["by"]), "lost": x["body"]["lost"], "unsure": len(x["body"]["unsure"])} for x in now["steps"]],
            "broken": suggestions.broken(db, company, now["edits"], now["cards"], now["markets"], names) if draft["state"] in drafts.WAITING else [],
            "unreviewed": draft["state"] == "in_review" and _unreviewed(db, request, now),
            "versions": [{**v, **({"name": now["texts"].named(v["id"])} if v["kind"] == KIND else {})} for v in db.all("select kind, card as id, version from piece_version where draft = %s order by kind, card", draft["with_draft"] or draft["id"]) if not draft["with_draft"] or (v["kind"], v["id"]) in now["edits"]],
            "told": sorted(names.get(t["person"], t["person"]) for t in told), "look": any(t["person"] == who.id and not t["seen"] for t in told),
            "raise": [x for x in risk.LEVELS[1:] if risk.LEVELS.index(x) > risk.LEVELS.index(draft["risk"])] if draft["state"] == "in_review" and _may_raise(who) else []}


def _unreviewed(db, request, now):
    """Whether what is going to be signed is in a language that nobody who has written it or signs it reviews."""
    languages = {x[3] for x in now["touched"] if x[3]}
    first = db.one("select keys from signature_needed where request = %s and position = 1", request["id"])["keys"]
    return bool(languages) and "language_reviewer" not in first and not _writes_it_natively(now["staff"], now["authors"], languages)


def _if_edited(db, draft, now, who, request, names):
    """Who could sign it if this person became one of its authors."""
    needed = [r["keys"] for r in db.all("select keys from signature_needed where request = %s order by position", request["id"])]
    authors = {*now["authors"], who.id}
    if any(kind == KIND for kind, _ in now["edits"]):      # without that reviewer, it may be for an owner
        needed = positions(db, draft["company"], now["edits"], draft["risk"], now["markets"], now["staff"], now["touched"], authors)["needed"]
    able = _able(now["staff"], authors, needed, now["touched"])
    return sorted({names[id] for x in able for id in x})


def classify(db, company, who, given):
    """Whoever is going to sign a rule says of some cases whether they should change, before seeing what its writers have said."""
    draft = _row(db, company, given, "draft")
    request, now = _request(db, draft["id"]), _now(db, draft)
    if not request or draft["state"] != "in_review" or not _in_words(db, draft, request, who, now)[1]:
        raise NotAllowed("This is for whoever has to sign it now.")
    replaying.answer(db, company, who, draft, request["id"], given.get("answers"))
    return get(db, company, who, {"draft": draft["id"]})


CALLS = {"review_classify": classify, "draft_risk": get_risk, "draft_ask": ask, "draft_withdraw": withdraw, "draft_raise_risk": raise_risk, "review_get": get, "review_decide": decide, "draft_alone": alone}
