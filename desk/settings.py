"""Changing the settings from their page: somebody of Risk proposes, another person signs, and everything stays in the history.
What each setting is, with its choices and its starting value, is in assistant/settings.py."""
from assistant import settings as rules
from assistant import tracing
from assistant.db import as_jsonb
from assistant.loading import check
from assistant.settings import SETTINGS, setting

from . import drafts, people, signing
from .content import number, one_of
from .errors import Changed, Mistake, NotAllowed
from .languages import KIND

GROUPS = [("Signatures", "In content, the first signature is that of the owner of the piece. The second, of the affected countries. The third, of Risk and compliance.",
           ["signatures.content.low", "signatures.content.medium", "signatures.content.high", "signatures.country", "signatures.policy", "signatures.autonomy"]),
          ("Tests", "Repeating more costs more and gives a more reliable result.", ["tests.repeat_failure", "tests.repeat_check", "tests.critical_blocks", "tests.hide_reserved", "rehearsal.starts", "rehearsal.rounds", "rehearsal.cap"]),
          ("Content over time", "", ["review.high", "review.medium", "review.when_expired", "unsourced_figure", "disagree.ai", "disagree.candidates", "disagree.within", "policies.country_may_tighten", "due"]),
          ("Data", "", ["trace.keep_values", "trace.days"])]
# What each setting of signatures is about: who signs it, in order, as which kind of piece, and whether it can also be of all the countries at once
ORDERS = {**{f"signatures.content.{level}": [(signing.CONTENT, "article", True), (signing.WORDS, KIND, True)] for level in ("low", "medium", "high")},
          "signatures.country": [(signing.COUNTRY, "article", False), (signing.STRICTER, "policy", False)],
          "signatures.policy": [(signing.POLICY, "policy", True), (signing.POLICY, "action", True)], "signatures.autonomy": [(signing.AUTONOMY, "autonomy", False)]}
KEYS = {"owner": "the owner of the piece", "market": "the reviewer of the affected country", "risk": "Risk and compliance", "actions": "the owner of the action"}
COUNTS = ["nobody", "one", "two", "three"]
NOT_USED = "Nothing uses it yet: it will count when the part of the console that needs it is built."
DECISIONS = {"approve": "signed a change of settings", "reject": "rejected a change of settings"}
SAYS = {"active": "has already approved it", "rejected": "has already rejected it", "withdrawn": "has withdrawn it"}


# ---- In plain words

def label(key, value):
    """How the screen calls a value. One that is not a choice any more, as it is."""
    return next((name for v, name in SETTINGS[key].choices if rules.same(v, value)), str(value))


def _deletes(db, company, key, was, value):
    """How many decisions a change deletes, or nothing if it is not of those that delete."""
    if key == "trace.keep_values" and was and not value:
        return tracing.kept(db, company)
    return tracing.kept(db, company, value) if key == "trace.days" and value < was else None


def _delete(c, company, key, was, value):
    """What the change says that it deletes, in the transaction in which it is signed. The rest of what a conversation keeps is deleted some minutes later, by the server."""
    if key == "trace.keep_values" and not value:
        tracing.drop(c, company)
    elif key == "trace.days" and value < was:
        tracing.shorten(c, company, value)


def _effect(key, was, value, staff):
    """What the change does, in a sentence."""
    if key in ORDERS:
        needed, _ = signing.in_order(ORDERS[key][0][0], value, staff)
        names = [" or ".join(KEYS[k] for k in keys).replace(" or the owner of", " or of") for keys in needed]
        names = [name if name not in names[:n] else "another owner" for n, name in enumerate(names)]      # without reviewers, an owner signs for the countries
        said = people.listed(names)
        return f"Only {said} will have to sign." if value == 1 else f"{said[0].upper()}{said[1:]} will have to sign."
    if key.startswith("tests.repeat"):
        times = "once" if value == 1 else f"{value} times"
        return f"{'What fails will be asked again' if key == 'tests.repeat_failure' else 'Before signing, each question will be asked'} {times}. It costs {'more, and the result is more' if value > was else 'less, and the result is less'} reliable."
    if key == "due":
        return "Whoever signs will have " + people.listed([f"{value[level]} working day{'' if value[level] == 1 else 's'} in {level} risk" for level in ("high", "medium", "low")]) + "."
    if key.startswith("review.") and key != "review.when_expired":
        return f"A {key.removeprefix('review.')} risk piece will have to be reviewed {value} months after its last review. The dates already set do not change."
    if key == "trace.days":
        return f"What was checked in each decision will be deleted after {value} days."
    if key == "rehearsal.rounds":
        return f"Before signing, each invented customer will ask {'once' if value == 1 else f'{value} times'}. It costs {'more, and finds more of what only fails sometimes' if value > was else 'less, and misses more of what only fails sometimes'}."
    if key == "rehearsal.cap":
        return "The invented customers will ask whatever it costs." if value == "none" else f"If the invented customers of a draft would cost more than ${value}, they will not start until its author says so."
    if key == "disagree.candidates":
        return f"The AI will compare each article with the {value} pieces most like it, and with as many of its topic. It costs {'more' if value > was else 'less'}."
    return {"rehearsal.starts": {"itself": "When somebody stops writing an article, some invented customers will ask about it. All of them will before it is signed. It costs money.", "hand": "The invented customers will ask only when somebody starts them, and before a draft is signed.",
                                 "never": "Nobody will check whether new articles say what their source says. A draft can be signed without it."},
            "disagree.ai": {True: "When somebody writes an article, the AI will say if it does not agree with what is already said. Each look costs money.", False: "Only the figures of articles that are asked the same will be compared. It costs nothing."},
            "disagree.within": {"company": "What somebody writes will be compared with the pieces of all the departments.", "department": "What somebody writes will only be compared with the pieces of its own department. Nobody will be told if it does not agree with another one."},
            "tests.critical_blocks": {True: "A change that makes a critical question worse cannot be signed.", False: "A change that makes a critical question worse can be signed if somebody says why."},
            "tests.hide_reserved": {True: "Whoever writes a change will not see the reserved questions.", False: "Whoever writes a change will see the reserved questions, and could write for them."},
            "review.when_expired": {"stop": "The chat will stop using a high risk piece that nobody has reviewed in time, and will pass to a person.", "warn": "The chat will go on using a high risk piece that nobody has reviewed in time. Its owner will be told."},
            "unsourced_figure": {"same sentence": "The risk goes up only if the sentence that changes has a figure without a source.", "always": "The risk of any change goes up if its piece has a figure without a source, wherever it is.", "never": "The risk of a change does not go up because a figure has no source."},
            "policies.country_may_tighten": {True: "The reviewer of a country will sign first a policy that is made stricter only there.", False: "A policy made stricter in one country will need the same signatures as any other change of a policy."},
            "trace.keep_values": {True: "What was checked in each decision will be kept, without the customer's identity.", False: "What was checked in each decision will not be kept any more."}}[key][value]


def _loses(db, company, key, was, value):
    """What a change that deletes data deletes, or nothing."""
    n = _deletes(db, company, key, was, value)
    if n is None:
        return None
    older = f"Values older than {value} days" if key == "trace.days" else "The values already kept"
    return f"{older} will be deleted: {n:,} decision{'' if n == 1 else 's'}. They cannot be recovered." if n else "There is nothing that old, so nothing is deleted now." if key == "trace.days" else "Nothing is kept yet, so nothing is deleted now."


def _line(db, company, key, was, value, staff):
    """A change, for whoever proposes it and for whoever signs it."""
    says = [_effect(key, was, value, staff), _loses(db, company, key, was, value), None if SETTINGS[key].used else NOT_USED]
    return {"key": key, "name": SETTINGS[key].name, "from": label(key, was), "to": label(key, value), "says": " ".join(filter(None, says))}


# ---- Whether there are enough people

def _hole(able, needed, market):
    """Why these positions cannot be filled by different people, or nothing. It goes on after the name of the department."""
    if signing._fits([list(x) for x in able]):
        return None
    empty = next((keys for keys, x in zip(needed, able, strict=True) if not x), None)
    if empty:
        return "nobody can sign" + (f" for {market or 'the countries'}" if empty == ["market"] else f" as {' or '.join(KEYS[k].removeprefix('the ') for k in empty)}") + "."
    n = len({p for x in able for p in x})
    if n < len(needed):
        return f"there {'is' if n == 1 else 'are'} only {COUNTS[n]} {'person' if n == 1 else 'people'} who can sign{f' for {market}' if market else ''}. {COUNTS[len(needed)].capitalize()} are needed."
    return f"somebody would have to sign twice{f' for {market}' if market else ''}. {COUNTS[len(needed)].capitalize()} different people are needed."


def _places(db, company, key, n, staff, author=None):
    """Each department with each country, and what has to be signed there: (department's name, country's name or nothing, positions, who can fill each one). `author`: who does not sign, because they write it."""
    documents, cards = drafts._cards(db, drafts.active(db, company))
    markets = documents["company"]["markets"]
    for order, kind, everywhere in ORDERS[key]:
        needed, _ = signing.in_order(order, n, staff)
        for dep, card in ((k, d) for k, d in cards["department"].items() if check.attends(d)):
            # words belong to no country. A piece may change in one or in all of them, and then other people can sign
            for where in [()] if kind == KIND else [*([tuple(markets)] if everywhere else []), *((m,) for m in markets)]:
                touched, without = [(kind, dep, where, None)], (author,) if author else ()
                its, able = signing.for_autonomy(n, staff, without, touched) if kind == "autonomy" else (needed, signing._able(staff, without, needed, touched))
                yield card["name"], markets[where[0]]["name"] if len(where) == 1 else None, its, able


def _too_few(db, company, key, n, staff):
    """In which departments that many signatures cannot be given, in words. Nothing if they can in all."""
    found, all_ = {}, set()
    for dep, market, needed, able in _places(db, company, key, n, staff):
        all_.add(dep)
        if (why := _hole(able, needed, market)) and not any(dep in x for x in found.values()):      # the first reason of each department is enough
            found.setdefault(why, []).append(dep)
    return " ".join(f"In {'every department' if len(deps) == len(all_) and len(all_) > 1 else people.listed(deps)} {why}" for why, deps in found.items())


def _only_ones(db, company, key, n, staff):
    """Who cannot be missing: nobody signs what they wrote, so if one of these writes a change, there is nobody to sign it."""
    names = {p.id: p.name for p in staff}
    if key == "signatures.autonomy":      # somebody else takes the place of its owner, so each one has to be tried
        return sorted(names[p.id] for p in staff if people.somewhere(p, "move_phase") and any(not signing._fits([list(x) for x in able]) for *_, able in _places(db, company, key, n, staff, p.id)))
    found = {p for *_, able in _places(db, company, key, n, staff) for p in {p for x in able for p in x} if not signing._fits([[q for q in x if q != p] for x in able])}
    return sorted(names[p] for p in found)


# ---- Who

def _may(who):
    return people.may(who, "change_settings")      # a setting is of all the countries, so a permission for one of them is not enough


def _signers(staff, author):
    """Who can sign a change of settings of this person, and as what. If there is nobody else in Risk, an owner."""
    others = [p for p in staff if p.id != author]
    risk = [p for p in others if _may(p)]
    return ("risk", risk) if risk else ("owner", [p for p in others if people.somewhere(p, "sign_as_owner")])


def _asked_to(staff, author):
    """The same for the page: whose signature it is, and why it is not of Risk."""
    key, found = _signers(staff, author)
    return {"names": [p.name for p in found], "of": found[0].name if len(found) == 1 else "Risk and compliance" if key == "risk" else "an owner" if found else None,
            "why": "There is nobody else in Risk and compliance who can sign the settings, so an owner signs." if key == "owner" else None}


# ---- The page

def _changes(db, requests):
    result = {}
    for r in db.all("select * from setting_change where request = any(%s)", requests):
        if r["key"] in SETTINGS:      # one that is not in the code any more changes nothing
            result.setdefault(r["request"], {})[r["key"]] = r
    return {id: [(k, all_[k]["before"], all_[k]["after"]) for k in SETTINGS if k in all_] for id, all_ in result.items()}


def title(changes):
    """How a request is called."""
    key, was, value = changes[0]
    more = len(changes) - 1
    return f"{SETTINGS[key].name}: from «{label(key, was)}» to «{label(key, value)}»" + (f", and {more} more" if more else "")


def pending(db, company, who, staff):
    """What waits for a signature, the first one first."""
    rows, names = db.all("select * from setting_request where company = %s and state = 'pending' order by id", company), {p.id: p.name for p in staff}
    all_ = _changes(db, [r["id"] for r in rows])
    for r in rows:
        if changes := all_.get(r["id"]):
            yield {"id": r["id"], "title": title(changes), "changes": [_line(db, company, *x, staff) for x in changes], "reason": r["reason"], "by": names.get(r["author"], r["author"]), "at": r["at"], "mine": r["author"] == who.id,
                   "can": any(p.id == who.id for p in _signers(staff, r["author"])[1]), "signers": _asked_to(staff, r["author"])}


def get(db, company, who, given):
    """All the settings with their value in force, what waits and what was changed."""
    people.need(who, "read")
    staff, names = people.staff(db, company), drafts._names(db, company)
    now = {key: setting(db, company, key) for key in SETTINGS}
    waiting = list(pending(db, company, who, staff))
    taken = {x["key"]: r["id"] for r in waiting for x in r["changes"]}

    def shown(key):
        s, starts = SETTINGS[key], rules.starting(company, key)
        return {"key": key, "name": s.name, "says": s.says, "used": s.used, "choices": [{"value": v, "label": name, "now": rules.same(v, now[key])} for v, name in s.choices],
                "starts": None if rules.same(starts, now[key]) else label(key, starts), "waits": taken.get(key)}
    rows = db.all("select * from setting_request where company = %s and state = 'active' order by id desc", company)
    changes = _changes(db, [r["id"] for r in rows])
    return {"can": _may(who), "groups": [{"name": name, "says": says, "settings": [shown(k) for k in keys]} for name, says, keys in GROUPS], "signers": _asked_to(staff, who.id),
            "pending": [{**r, "at": r["at"].isoformat()} for r in waiting],
            "history": [{"id": r["id"], "reason": r["reason"], "by": names.get(r["author"], r["author"]), "signed_by": names.get(r["signed_by"], r["signed_by"]), "at": r["signed_at"].isoformat(),
                         "changes": [{"key": k, "name": SETTINGS[k].name, "from": label(k, was), "to": label(k, value), "before": was,
                                      "back": not rules.same(was, now[k]) and any(rules.same(was, v) for v, _ in SETTINGS[k].choices)} for k, was, value in changes[r["id"]]]} for r in rows if r["id"] in changes]}


def _wanted(db, company, given):
    """What the page asks to change, checked: [(key, value in force, value wanted)], in the order of the list."""
    asked = given.get("changes")
    if not isinstance(asked, dict) or not asked:
        raise Mistake("Choose first what to change.", "changes")
    for key, value in asked.items():
        try:
            rules.checked(key, value)
        except ValueError as error:
            raise Mistake(f"{error}.", "changes") from None
    result = [(key, setting(db, company, key), asked[key]) for key in SETTINGS if key in asked]
    for key, was, value in result:
        if rules.same(was, value):
            raise Mistake(f"“{SETTINGS[key].name}” is already «{label(key, value)}».", "changes")
    return result


def _problems(db, company, changes, staff):
    """Why these changes cannot be, for lack of people. Asking for fewer signatures is always possible."""
    found = [(key, _too_few(db, company, key, value, staff)) for key, was, value in changes if key in ORDERS and value > was]
    return [f"{SETTINGS[key].name}: {why[0].lower()}{why[1:]}" if len(found) > 1 else why for key, why in found if why]


def preview(db, company, who, given):
    """What the changes chosen would do, and what stops them. It saves nothing."""
    _need(who)
    changes, staff = _wanted(db, company, given), people.staff(db, company)
    problems = _problems(db, company, changes, staff)
    alone = [] if problems else sorted({name for key, was, value in changes if key in ORDERS and value > was for name in _only_ones(db, company, key, value, staff)})
    return {"changes": [_line(db, company, *x, staff) for x in changes], "problems": problems, "signers": _asked_to(staff, who.id),
            "careful": f"Nobody signs what they wrote. There is nobody to take the place of {people.listed(alone)}: in some departments or countries, what {'they write' if len(alone) == 1 else 'any of them writes'} could not be signed." if alone else None}


def _need(who):
    if not _may(who):
        raise NotAllowed("You can read the settings. Risk and compliance changes them.")


def _turn(c, company):
    """Two changes of the settings of a company take turns, so that a setting is never in two that wait."""
    c.execute("select pg_advisory_xact_lock(7267, hashtext(%s))", (company,))


def ask(db, company, who, given):
    """Sends the changes, all together, to whoever can sign them. Until then they change nothing."""
    _need(who)
    reason = signing._said(given, "reason", "Say why. Whoever signs will read it, and it stays in the history.")
    with db.tx() as c:
        _turn(c, company)
        changes, staff = _wanted(db, company, given), people.staff(db, company)
        waits = db.one("""select h.key, r.author from setting_change h join setting_request r on r.id = h.request
                          where r.company = %s and r.state = 'pending' and h.key = any(%s) order by r.id limit 1""", company, [key for key, *_ in changes])
        if waits:
            raise Changed(f"A change of “{SETTINGS[waits['key']].name}” already waits for a signature. {'You' if waits['author'] == who.id else drafts._names(db, company).get(waits['author'], waits['author'])} asked for it.")
        if problems := _problems(db, company, changes, staff):
            raise Mistake(" ".join(problems), "changes")
        if not _signers(staff, who.id)[1]:
            raise Mistake("Nobody else can sign it. Ask the access administrator for another person.")
        id = c.execute("insert into setting_request (company, reason, author) values (%s, %s, %s) returning id", (company, reason, who.id)).fetchone()["id"]
        for key, was, value in changes:
            c.execute("insert into setting_change values (%s, %s, %s, %s)", (id, key, as_jsonb(was), as_jsonb(value)))
        people.note(c, company, who, "asked for a change of settings", "setting", id, {key: value for key, _, value in changes})
    return get(db, company, who, {})


def _waiting(db, c, company, who, given):
    """The request that the page speaks about, if it still waits."""
    _turn(c, company)
    row = c.execute("select * from setting_request where company = %s and id = %s", (company, number(given, "id"))).fetchone()
    if not row:
        raise Mistake("There is no such change of settings.", "id")
    if row["state"] != "pending":
        by = row["signed_by"] or row["author"]
        said = SAYS[row["state"]]
        raise Changed(f"You {said.replace('has', 'have', 1)}." if by == who.id else f"{drafts._names(db, company).get(by, by)} {said}.")
    return row


def decide(db, company, who, given):
    """Approve or reject, all its changes together. The next one who asks for a setting gets the new value. What deletes data needs `sure`."""
    decision = one_of(given, "decision", DECISIONS, drafts.ODD)
    if not decision:
        raise Mistake(drafts.ODD, "decision")
    reason = signing._said(given, "reason", decision == "reject" and "Say why. Whoever asked for it will read it.")
    with db.tx() as c:
        row = _waiting(db, c, company, who, given)
        if row["author"] == who.id:
            raise NotAllowed("You asked for this change, so somebody else signs it.")
        staff = people.staff(db, company)
        if not any(p.id == who.id for p in _signers(staff, row["author"])[1]):
            raise NotAllowed(f"You cannot sign this change. It is for {people.listed(_asked_to(staff, row['author'])['names']) or 'somebody of Risk and compliance'}.")
        changes = _changes(db, [row["id"]]).get(row["id"], [])
        if decision == "approve":
            _still_possible(db, company, changes, staff)
            loses = [_loses(db, company, *x) for x in changes if _deletes(db, company, *x)]
            if loses and given.get("sure") is not True:
                return {"sure": " ".join(loses)}
        c.execute("update setting_request set state = %s, signed_by = %s, signed_at = now(), why_not = %s where id = %s", ("active" if decision == "approve" else "rejected", who.id, reason if decision == "reject" else "", row["id"]))
        for change in changes if decision == "approve" else ():
            _delete(c, company, *change)
        people.note(c, company, who, DECISIONS[decision], "setting", row["id"], {**{key: value for key, _, value in changes}, **({"why": reason} if reason else {})})
    return get(db, company, who, {})


def _still_possible(db, company, changes, staff):
    """What was checked when it was asked for may not be true any more."""
    for key, was, _ in changes:
        if not rules.same(was, now := setting(db, company, key)):      # the file has another starting value
            raise Changed(f"“{SETTINGS[key].name}” is now «{label(key, now)}», not «{label(key, was)}» as when this was asked for. Reject it, and ask for it again.")
    if problems := _problems(db, company, changes, staff):
        raise Mistake("It cannot be approved now. " + " ".join(problems))


def withdraw(db, company, who, given):
    """Whoever asked for it takes it back."""
    with db.tx() as c:
        row = _waiting(db, c, company, who, given)
        if row["author"] != who.id:
            raise NotAllowed("Only whoever asked for this change can withdraw it.")
        c.execute("update setting_request set state = 'withdrawn' where id = %s", (row["id"],))
        people.note(c, company, who, "withdrew a change of settings", "setting", row["id"])
    return get(db, company, who, {})


def rejected(db, company, who, since):
    """Those of this person that somebody has rejected since a day, for their inbox."""
    names = drafts._names(db, company)
    rows = db.all("select * from setting_request where company = %s and author = %s and state = 'rejected' and signed_at::date > %s order by signed_at desc", company, who.id, since)
    all_ = _changes(db, [r["id"] for r in rows])
    return [{"id": r["id"], "title": title(all_[r["id"]]), "by": names.get(r["signed_by"], r["signed_by"]), "reason": r["why_not"], "at": r["signed_at"].isoformat()} for r in rows if r["id"] in all_]


CALLS = {"settings_get": get, "setting_preview": preview, "setting_ask": ask, "setting_decide": decide, "setting_withdraw": withdraw}
