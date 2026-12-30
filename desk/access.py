"""Who may do what, and for how long: giving, reducing and removing permissions, naming a deputy, suspending somebody at once and the review of every six months.
Whoever gives access asks; whoever is responsible for that person decides. If the responsible is a management that does not use the console, its answer is noted, with its date and how it was received.
What each permission allows, and which ones cannot go together, is in desk/people.py. Nobody asks for a permission of their own, or accepts it."""
import contextlib
import dataclasses
import datetime
import threading
import traceback

from assistant import requests

from . import drafts, people, second, settings, signing
from .content import number, one_of, text
from .days import in_words, later
from .errors import Changed, Mistake, NotAllowed
from .people import NAMES, SCOPES, listed, within
from .publishing import PROGRAM

EVERY = 300                      # seconds between two looks at the clock
MONTHS = 6                       # between two reviews, and for how long the use is counted
DAYS, WARNS = 10, 7              # working days to answer a review, and when those who have not answered are told
ROWS = 50                        # of the record, in a page
LIMITS = {"owner": ("departments", "markets", "kinds"), "market": ("markets", "departments", "kinds"), "risk": ("departments", "markets", "kinds"), "quality": ("departments", "markets"), "actions": ("departments", "markets"),
          "access": (), "audit": (), "care": ("departments", "markets"), "on_call": ("departments", "markets"), "second_signer": ("departments", "markets"), "language_reviewer": ("languages",), "supervisor": ("departments", "markets")}
SIGNS = ("owner", "market", "risk", "actions", "language_reviewer", "second_signer")      # those whose signatures are counted
ABLE = {     # {of}: the departments. {there}: departments and countries, or nothing if there is no limit
    "owner": "sign changes in {of}{markets}", "market": "sign what affects {countries}{departments}", "risk": "sign policies, actions and settings{there}", "quality": "sign how a test is written and read the conversations with customers' data masked{there}",
    "actions": "sign how much the assistant does by itself{there}, and move approved phases on", "access": "give and remove permissions, with the agreement of whoever is responsible", "audit": "read and export everything, with customers' data masked, and change nothing",
    "care": "handle the cases{there}", "on_call": "stop any piece or action{there} in an emergency, and sign when an earlier version is restored", "second_signer": "give the second signature that some actions on a customer's data need{there}",
    "language_reviewer": "review the texts in {languages}", "supervisor": "supervise the cases{there}, and authorise the exceptions that a policy admits"}
ASKED = {"give": "asked for a new permission for", "cover": "asked for somebody to act as deputy", "reduce": "asked to reduce a permission of", "remove": "asked to remove a permission of", "resume": "asked to let in again", "move": "asked for another department for"}
DONE = {"give": "gave a permission to", "cover": "gave the permissions of a deputy to", "reduce": "reduced a permission of", "remove": "removed a permission of", "resume": "let in again", "move": "changed the department of"}
DECISIONS = {"keep": "kept a permission of", "reduce": DONE["reduce"], "remove": DONE["remove"]}
OWN = "You cannot ask for a permission of your own, or accept it. Somebody else has to do it."
OVER = "It has already been decided. Look at it again."


# ---- What there is

class _Office:
    """The people of a company with their permissions, as they are now."""

    def __init__(self, db, company):
        self.db, self.company = db, company
        self.staff = people.staff(db, company)
        self.by_id, self.called = {p.id: p for p in self.staff}, {p.id: p.name for p in self.staff}
        documents, cards = drafts._cards(db, drafts.active(db, company))
        self.teams, self.roles = cards["department"], cards["role"]
        self.looks = {r for x in cards["review"].values() for own in (x, *x.get("by_market", {}).values()) for r in own.get("reviewed_by", ())}      # the roles that some review names
        self.names = {"departments": {k: d["name"] for k, d in cards["department"].items() if drafts.check.attends(d)}, "markets": {k: m["name"] for k, m in documents["company"]["markets"].items()}, "languages": documents["languages"]["languages"],
                      "kinds": {**{k: many for k, many in drafts.check.PLURAL.items()}, "autonomy": "plans of autonomy", signing.KIND: "words and fixed texts"}}
        self.today = people.clock() or db.one("select current_date as d")["d"]
        self.rows = db.all("""select * from permission where company = %s and state <> 'ended' and (until_date is null or until_date >= %s) order by id""", company, self.today)

    def of(self, id):
        """The permissions of a person, also those that wait, that are suspended or that have not begun."""
        return [r for r in self.rows if r["person"] == id]

    def decides(self, id, but=None):
        """Who decides on the permissions of a person: (the id of a person, or nothing if they do not use the console, and their name). If the responsible is away, or is who asks, it is whoever is responsible for them."""
        passed, up = {id}, self.by_id[id].responsible
        while up in self.by_id:
            if up in passed:      # two people who answer for each other
                return None, None
            if up != but and self.by_id[up].active:
                return up, self.called[up]
            passed.add(up)
            up = self.by_id[up].responsible
        return None, up

    def team(self, id):
        return self.teams[id]["name"] if id in self.teams else id

    def role(self, key):
        return self.roles[key]["name"] if key in self.roles else NAMES.get(key, key)

    def brings(self, department):
        """What belonging to it means, in words."""
        roles = self.teams.get(department, {}).get("roles", [])
        if not roles:
            return "This department has no roles, so nothing reaches them because of it."
        return f"What {listed([self.role(r) for r in roles])} looks at reaches them, and they can answer it. It lets them sign nothing."

    def called_as(self, id):
        return self.called.get(id, id)


def _give(who):
    people.need(who, "give_access")


def _reads(who):
    """Whoever gives access and whoever audits see everybody. The rest, those they answer for."""
    return people.may(who, "give_access") or people.somewhere(who, "export")


def _person(o, given, name="person"):
    id = text(given, name)
    if id not in o.by_id:
        raise Mistake("There is no such person.", name)
    return o.by_id[id]


# ---- In plain words

def _place(o, p, scope):
    return listed([o.names[scope].get(x, x) for x in p[scope]]) if p[scope] else ""


def able(o, p):
    """What a permission lets somebody do: "sign changes in Accounts, Spain, only articles"."""
    departments, markets = _place(o, p, "departments"), _place(o, p, "markets")
    there = ", ".join(filter(None, (departments, markets)))
    says = ABLE[p["key"]].format(of=departments or "every department", countries=markets or "every country", languages=_place(o, p, "languages") or "every language",
                                 markets=f", {markets}" if markets else "", departments=f", in {departments}" if departments else "", there=f" in {there}" if there else "")
    return says + (f", only {_place(o, p, 'kinds')}" if p["kinds"] else "")


def _until(o, p):
    begins = f" from {in_words(p['from_date'], o.today)}" if p["from_date"] > o.today else ""
    return begins + (f" until {in_words(p['until_date'], o.today)}" if p["until_date"] else "")


def will(o, person, p):
    """What saving it would let them do: "Luis will be able to sign changes in Accounts until 7 January."."""
    covers = f", in the place of {o.called_as(p['deputy_of'])}" if p["deputy_of"] else ""
    return f"{person.name} will be able to {able(o, p)}{_until(o, p)}{covers}."


def moves(o, person, department):
    """What changing their department would do: "Luis will belong to Legal, and not to Accounts. What Legal looks at reaches them…"."""
    now = o.team(person.department)
    if not department:
        return f"{person.name} will not belong to {now}, or to any other department."
    return f"{person.name} will belong to {o.team(department)}{f', and not to {now}' if now else ''}. {o.brings(department)}"


# ---- What a change of permissions leaves behind

def _after(staff, out=(), off=(), on=(), new=()):
    """How the staff would be: without the permissions `out`, with the people of `off` suspended and those of `on` let in again, and with the permissions `new` ([(person, permission)])."""
    return [dataclasses.replace(p, active=(p.active or p.id in on) and p.id not in off, permissions=tuple([x for x in p.permissions if x["id"] not in out] + [x for id, x in new if id == p.id])) for p in staff]


def _moved(o, person, department):
    """How the staff would be with that person in another department."""
    roles = () if any(r["key"] == "audit" for r in o.of(person.id)) else tuple(o.teams.get(department, {}).get("roles", ()))
    return [dataclasses.replace(p, department=department, roles=roles) if p.id == person.id else p for p in o.staff]


def _administer(staff):
    return [p for p in staff if people.may(p, "give_access")]


def holes(o, staff):
    """Where nobody can sign, and the roles that nobody has: {what: a sentence}."""
    def anybody(key, scope=None, value=None):
        return any(p.active and any(x["key"] == key and (not scope or not x[scope] or value in x[scope]) for x in p.permissions) for p in staff)
    return {**{("departments", k): f"Nobody signs for {name}." for k, name in o.names["departments"].items() if not anybody("owner", "departments", k)},
            **{("markets", k): f"Nobody reviews what affects {name}." for k, name in o.names["markets"].items() if not anybody("market", "markets", k)},
            **({} if anybody("risk") else {"risk": "Nobody signs as Risk and compliance."}),
            **{("roles", k): f"Nobody has the role {o.role(k)}. What it looks at goes to whoever is next." for k in sorted(o.looks - {"owner", "market", "risk"}) if not anybody(k) and not any(p.active and k in p.roles for p in staff)}}


def _asked_again(o, after):
    """The proposals that wait and that somebody could sign, or had signed, and with this cannot: [{"says", "nobody"}]."""
    db, before = o.db, o.staff
    if {p.id: p for p in before} == {p.id: p for p in after}:
        return
    called = {p.id: p.name for p in after}

    def says(title, to, nobody, again):
        to = " or ".join(sorted(called[id] for id in to))
        begins = f"{title[0].upper()}{title[1:]}"
        if nobody:
            return {"nobody": True, "says": f"Nobody is left who can sign {title}."}
        return {"nobody": False, "says": f"{begins} was already signed, and has not been published. That signature does not count any more: {to} can give it." if again else f"{begins} is now for {to}."}
    for draft in db.all("select * from draft where company = %s and state = any(%s) order by id", o.company, list(drafts.WAITING)):
        request, now = signing._request(db, draft["id"]), signing._now(db, draft)
        needed = _needed(db, request)
        was, able_ = (signing._able(x, now["authors"], needed, now["touched"]) for x in (before, after))
        signed, still = signing._valid(db, request, was), signing._valid(db, request, able_)
        lost = [n for n in range(len(needed)) if n + 1 not in still and was[n].keys() - able_[n].keys()]
        if lost:
            done = {s["person"] for s in still.values()}
            free = [[p for p in able_[n] if p not in done] for n in range(len(needed)) if n + 1 not in still]
            yield says(f"“{draft['title']}”", {p for n in lost for p in able_[n] if p not in done}, not signing._fits(free), any(n + 1 in signed for n in lost))
    waiting = db.all("select * from setting_request where company = %s and state = 'pending' order by id", o.company)
    changes = settings._changes(db, [r["id"] for r in waiting])
    for r in waiting:
        was, now = ({p.id for p in settings._signers(x, r["author"])[1]} for x in (before, after))
        if was - now and r["id"] in changes:
            yield says(f"“{settings.title(changes[r['id']])}”", now, not now, False)
    for plan in db.all("select * from autonomy_plan where company = %s and state = 'pending' order by id", o.company):
        card = drafts._cards(db, drafts.active(db, o.company))[1]["action"].get(plan["action"])
        if card:
            was, now = (signing.for_autonomy(len(plan["needed"]), x, (plan["author"],), [("autonomy", card["_dep"], (plan["market"],), None)], plan["needed"])[1] for x in (before, after))
            if any(a.keys() - b.keys() for a, b in zip(was, now, strict=True)):
                yield says(f"“{card['name']} in {o.names['markets'].get(plan['market'], plan['market'])}”", {p for x in now for p in x}, not signing._fits([list(x) for x in now]), False)
    for r in db.all("""select g.*, s.body->>'department' as department, s.body->>'market' as market from second_signature g join support_case s on s.id = g.case_id
                       where s.space = %s and g.state in ('asked', 'more') and s.closed is null order by g.id""", o.company):
        apart = second.took_part(db, r["case_id"]) | {r["asked_by"]}
        was, now = ({p.id for p in x if p.id not in apart and second.signs(p, r["department"], r["market"])} for x in (before, after))
        if was - now:
            yield says(f"the second signature of case {requests.number(r['case_id'])}", now, not now, False)


def _needed(db, request):
    return [r["keys"] for r in db.all("select keys from signature_needed where request = %s order by position", request["id"])]


def _checked(o, after, given):
    """What stops a change, and what whoever makes it has to know first: ({"sure": [...]} or nothing, what is asked of others from now on)."""
    if _administer(o.staff) and not _administer(after):
        raise Mistake("There has to be at least one active person who gives access, and there would be nobody. Give it to somebody else first.")
    had, moved = holes(o, o.staff), list(_asked_again(o, after))
    warns = [says for k, says in holes(o, after).items() if k not in had] + [x["says"] for x in moved if x["nobody"]]
    return {"sure": warns} if warns and given.get("sure") is not True else None, [x["says"] for x in moved]


def _recount(c, o, after):
    """A change that was signed and waits for its day needs its signatures still. If one does not count any more, somebody else is asked for it now, and not on that day. If it counts again, it goes back to wait."""
    if {p.id: p for p in o.staff} == {p.id: p for p in after}:
        return
    for draft in c.execute("select * from draft where company = %s and state = any(%s) order by id for update", (o.company, list(drafts.WAITING))).fetchall():
        request, now = signing._request(o.db, draft["id"]), signing._now(o.db, draft)
        needed = _needed(o.db, request)
        full = len(signing._valid(o.db, request, signing._able(after, now["authors"], needed, now["touched"]), c)) == len(needed)
        if full != (draft["state"] == "scheduled"):
            c.execute("update draft set state = %s, updated = now() where id = %s", ("scheduled" if full else "in_review", draft["id"]))


def _covers(o, id, out):
    """The permissions of the deputies of a person that would allow more than what that person has left. Those of a deputy are the same as theirs, or fewer."""
    mine = [x for x in o.by_id[id].permissions if not x["deputy_of"]]
    left = [x for x in mine if x["id"] not in out]
    return [r["id"] for r in o.rows if r["deputy_of"] == id and r["state"] in ("active", "pending") and any(within(r, x) for x in mine) and not any(within(r, x) for x in left)]


# ---- What is asked for, checked

def _day(given, name, missing=None):
    value = given.get(name)
    if value in (None, ""):
        if missing:
            raise Mistake(missing, name)
        return None
    try:
        return datetime.date.fromisoformat(value)
    except (TypeError, ValueError):
        raise Mistake("That is not a date.", name) from None


def _dates(o, given):
    begins, ends = _day(given, "from") or o.today, _day(given, "until", "Say until when. Every permission has an end, a year at most.")
    if begins < o.today:
        raise Mistake("It cannot begin in the past.", "from")
    if ends < begins:
        raise Mistake("It ends before it begins.", "until")
    if ends > _months(begins, 12):
        raise Mistake("A year at most. It can be given again when it ends.", "until")
    return begins, ends


def _months(day, n):
    """The same day some months later, or the last one of that month."""
    month = day.month - 1 + n
    first = datetime.date(day.year + month // 12, month % 12 + 1, 1)
    last = (first + datetime.timedelta(31)).replace(day=1) - datetime.timedelta(1)
    return min(last, first + datetime.timedelta(day.day - 1))


WHICH = {"departments": "departments", "markets": "countries", "kinds": "kinds of piece", "languages": "languages"}


def _limits(o, key, given, big=None):
    """Where it counts. Of what is said, only what that permission has. An empty list is all of them, so it has to be said: it is never what was forgotten."""
    result = {}
    for scope in SCOPES:
        value = given.get(scope)
        if scope not in LIMITS[key]:
            if value:
                raise Mistake(f"This permission has no limit of {WHICH[scope]}.", scope)
            result[scope] = []
            continue
        if value is None and scope == "kinds":
            value = big["kinds"] if big else []
        if value is None:
            raise Mistake(f"Say in which {WHICH[scope]}, or that it is in all of them.", scope)
        if not isinstance(value, list) or not all(isinstance(x, str) and x in o.names[scope] for x in value):
            raise Mistake(drafts.ODD, scope)
        result[scope] = [x for x in o.names[scope] if x in value]
    return result


def _together(o, person, keys, without=()):
    """Refuses what cannot go together, also with what waits, is suspended or has not begun."""
    if why := people.forbidden([*(r["key"] for r in o.of(person.id) if r["id"] not in without), *keys]):
        raise Mistake("The system does not allow it. " + " ".join(why), "key")


def _agent(person, key):
    if key == "care" and not person.human_agent:
        raise Mistake(f"{person.name} is not a human agent in the company's systems, so no case could be given to them.", "key")


def _new(o, given):
    """The permission that is asked for a person."""
    person, key = _person(o, given), one_of(given, "key", people.KEYS, "There is no such permission.")
    if not key:
        raise Mistake("Choose first what they will be able to do.", "key")
    _together(o, person, [key])
    _agent(person, key)
    limits = _limits(o, key, given)
    begins, ends = _dates(o, given)
    p = {"key": key, **limits, "from_date": begins, "until_date": ends, "deputy_of": None}
    if any(within(p, r) and not r["deputy_of"] and r["state"] in ("active", "pending") and r["from_date"] <= begins and (not r["until_date"] or r["until_date"] >= ends) for r in o.of(person.id)):
        raise Mistake(f"{person.name} already has it, or it has been asked for.", "key")
    return person, [p]


def _deputy(o, given):
    """The permissions of somebody who is away, all or some of them, for whoever signs meanwhile."""
    away, person = _person(o, given), _person(o, given, "deputy")
    if away.id == person.id:
        raise Mistake("Nobody is their own deputy.", "deputy")
    there, asked = {r["id"]: r for r in o.of(away.id) if r["state"] == "active"}, given.get("permissions")
    if not isinstance(asked, list) or not all(isinstance(x, int) and not isinstance(x, bool) and x in there for x in asked):
        raise Mistake(drafts.ODD, "permissions")
    if not asked:
        raise Mistake(f"Choose at least one permission of {away.name}.", "permissions")
    begins, ends = _dates(o, given)
    chosen = [there[x] for x in dict.fromkeys(asked)]
    for r in chosen:
        if r["deputy_of"]:
            raise Mistake(f"The system does not allow it. {away.name} has this permission as the deputy of {o.called_as(r['deputy_of'])}, and a deputy cannot name another one.", "permissions")
        if r["until_date"] and r["until_date"] < ends:
            raise Mistake(f"{away.name} has it until {in_words(r['until_date'], o.today)}, so a deputy cannot have it for longer.", "until")
        _agent(person, r["key"])
    _together(o, person, [r["key"] for r in chosen])
    return person, [{"key": r["key"], **{s: r[s] for s in SCOPES}, "from_date": begins, "until_date": ends, "deputy_of": away.id} for r in chosen]


def _less(o, r, given):
    """A permission with less than it has: fewer places, or a nearer end."""
    until = _day(given, "until") or r["until_date"]
    p = {"key": r["key"], **_limits(o, r["key"], given, r), "from_date": max(r["from_date"], o.today), "until_date": until, "deputy_of": r["deputy_of"]}
    if not within(p, r) or r["until_date"] and until > r["until_date"]:
        raise Mistake("That gives more than there is now. Ask for a new permission.", "until" if within(p, r) else "departments")
    if until and until < p["from_date"]:
        raise Mistake("It ends before it begins.", "until")
    if within(r, p) and until == r["until_date"]:
        raise Mistake("Nothing is reduced yet. Leave out some place, or choose a nearer end.", "until")
    return p


def _permission(o, given, who):
    """A permission of somebody else that counts, or that is suspended."""
    r = next((r for r in o.rows if r["id"] == number(given, "permission")), None)
    if not r or r["state"] == "pending":
        raise Changed("That permission is not there any more. Look at it again.")
    if r["person"] == who.id:
        raise NotAllowed(OWN)
    return r


# ---- Asking

@contextlib.contextmanager
def _turn(db, company):
    """One change of the permissions of a company at a time, so that two at once do not leave nobody who gives access, or somebody with what cannot go together."""
    with db.tx() as c:
        c.execute("select pg_advisory_xact_lock(7275, hashtext(%s))", (company,))
        yield c, _Office(db, company)


def _insert(c, o, person, p, by, reason, state, accepted=None, request=None):
    return c.execute("""insert into permission (company, person, key, departments, markets, kinds, languages, from_date, until_date, given_by, deputy_of, reason, state, accepted_by, request)
                        values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) returning id""",
                     (o.company, person, p["key"], *(p[s] for s in SCOPES), p["from_date"], p["until_date"], by, p["deputy_of"], reason, state, accepted, request)).fetchone()["id"]


def _ask(c, o, who, person, what, reason, new=(), permission=None, says=(), department=None):
    if person.id == who.id:
        raise NotAllowed(OWN)
    decider, name = o.decides(person.id, who.id)
    if not name:
        raise Mistake(f"Nobody is responsible for {person.name}, so nobody can accept it. It is said in people.yaml.")
    request = c.execute("insert into access_request (company, person, what, permission, department, reason, asked_by) values (%s, %s, %s, %s, %s, %s, %s) returning id", (o.company, person.id, what, permission, department, reason, who.id)).fetchone()["id"]
    for p in new:
        _insert(c, o, person.id, p, who.id, reason, "pending", request=request)
    people.note(c, o.company, who, ASKED[what], "person", person.id, {"why": reason, "says": " ".join(says), "request": request})
    return {"done": f"Asked for. {name} decides, and nothing changes until then." if decider else f"Asked for. {name} decides, outside this page. When they answer, note it here."}


def _why(given):
    return signing._said(given, "reason", "Say why. It stays in the record.")


def preview(db, company, who, given):
    """What saving it would let them do, or what stops it. It saves nothing."""
    _give(who)
    o = _Office(db, company)
    try:
        person, new = _deputy(o, given) if given.get("deputy") is not None else _new(o, given)
        if person.id == who.id:
            raise NotAllowed(OWN)
    except (Mistake, NotAllowed) as error:
        return {"says": [], "problem": str(error), "field": getattr(error, "field", None)}
    decider, name = o.decides(person.id, who.id)
    return {"says": [will(o, person, p) for p in new], "problem": None, "decides": name, "here": bool(decider)}


def give(db, company, who, given):
    """Asks for a new permission. It does not count until whoever is responsible for that person accepts it."""
    _give(who)
    with _turn(db, company) as (c, o):
        if given.get("person") == who.id:
            raise NotAllowed(OWN)
        (person, new), reason = _new(o, given), _why(given)
        return _ask(c, o, who, person, "give", reason, new, says=[will(o, person, p) for p in new])


def cover(db, company, who, given):
    """Asks for somebody to sign in the place of a person who is away, who keeps theirs. When it ends, it ends by itself."""
    _give(who)
    with _turn(db, company) as (c, o):
        (person, new), reason = _deputy(o, given), _why(given)
        return _ask(c, o, who, person, "cover", reason, new, says=[will(o, person, p) for p in new])


def reduce(db, company, who, given):
    _give(who)
    with _turn(db, company) as (c, o):
        r = _free(o, _permission(o, given, who))
        if r["state"] == "suspended":
            raise Mistake("It is suspended. Ask to use it again first, or remove it.")
        p, person, reason = _less(o, r, given), o.by_id[r["person"]], _why(given)
        warned = _take(o, r, given, p)
        return warned or _ask(c, o, who, person, "reduce", reason, [p], r["id"], [f"From: {able(o, r)}{_until(o, r)}. To: {able(o, p)}{_until(o, p)}."])


def remove(db, company, who, given):
    _give(who)
    with _turn(db, company) as (c, o):
        r = _free(o, _permission(o, given, who))
        reason = _why(given)
        warned = _take(o, r, given)
        return warned or _ask(c, o, who, o.by_id[r["person"]], "remove", reason, permission=r["id"], says=[f"It lets them {able(o, r)}{_until(o, r)}."])


def _free(o, r):
    if o.db.one("select 1 from access_request where permission = %s and state = 'pending'", r["id"]):
        raise Changed("Something has already been asked for about this permission. It waits for an answer.")
    return r


def _take(o, r, given, p=None):
    """What has to be known before asking to take away a permission, or to leave it as `p`."""
    after = _after(o.staff, {r["id"], *_covers_after(o, r, p)}, new=[(r["person"], {**p, "id": 0})] if p and p["from_date"] <= o.today else [])
    return _checked(o, after, given)[0]


def _covers_after(o, r, p=None):
    if r["deputy_of"] or r["state"] != "active":
        return []
    return [id for id in _covers(o, r["person"], {r["id"]}) if not p or not within(next(x for x in o.rows if x["id"] == id), p)]


def resume(db, company, who, given):
    """Asks to let in again somebody who was suspended, or to use again a permission that a review suspended."""
    _give(who)
    with _turn(db, company) as (c, o):
        r = _free(o, _permission(o, given, who)) if given.get("permission") else None
        person, reason = o.by_id[r["person"]] if r else _person(o, given), _why(given)
        if r["state"] != "suspended" if r else person.active:
            raise Changed("It is not suspended any more.")
        if not r and db.one("select 1 from access_request where company = %s and person = %s and what = 'resume' and permission is null and state = 'pending'", company, person.id):
            raise Changed("It has already been asked for. It waits for an answer.")
        return _ask(c, o, who, person, "resume", reason, permission=r and r["id"], says=[f"They could {able(o, r)}." if r else "With the permissions that they had."])


def move(db, company, who, given):
    """Asks to change the department of somebody, or to leave them in none. Its roles say what reaches them, so whoever is responsible for them has to accept it."""
    _give(who)
    with _turn(db, company) as (c, o):
        person, department = _person(o, given), one_of(given, "department", o.teams, "There is no such department.")
        if person.id == who.id:
            raise NotAllowed(OWN)
        if department == person.department:
            raise Mistake(f"{person.name} already belongs to {o.team(department)}." if department else "Choose a department.", "department")
        reason, warned = _why(given), _checked(o, _moved(o, person, department), given)[0]
        if db.one("select 1 from access_request where company = %s and person = %s and what = 'move' and state = 'pending'", company, person.id):
            raise Changed("Another department has already been asked for. It waits for an answer.")
        return warned or _ask(c, o, who, person, "move", reason, says=[moves(o, person, department)], department=department)


def suspend(db, company, who, given):
    """At once, and nobody has to accept it. What they could sign is asked of others, and what they signed and is not published yet does not count any more."""
    _give(who)
    with _turn(db, company) as (c, o):
        person = _person(o, given)
        if person.id == who.id:
            raise NotAllowed("You cannot suspend yourself. Somebody else has to do it.")
        if not person.active:
            raise Changed(f"{person.name} is already suspended.")
        reason, after = _why(given), _after(o.staff, off={person.id})
        warned, moved = _checked(o, after, given)
        if warned:
            return warned
        c.execute("update person set active = false where company = %s and id = %s", (company, person.id))
        _recount(c, o, after)
        people.note(c, company, who, "suspended", "person", person.id, {"why": reason, "says": " ".join(moved)})
    return {"done": f"{person.name} is suspended, from now on.", "moved": moved}


# ---- Deciding

def _request(o, given):
    row = o.db.one("select * from access_request where company = %s and id = %s", o.company, number(given, "request"))
    if not row:
        raise Mistake("There is no such request.", "request")
    if row["state"] != "pending":
        raise Changed(OVER)
    return row


def _answers(o, who, id, asked_by=None):
    """Who decides on a person, if this one may say it: (whose decision it is, who notes it if it is somebody else's)."""
    if id == who.id:
        raise NotAllowed(OWN)
    decider, name = o.decides(id, asked_by)
    if decider:
        if decider != who.id:
            raise NotAllowed(f"{name} decides on the permissions of {o.called[id]}.")
        return who.id, None
    if not name or not people.may(who, "give_access"):
        raise NotAllowed(f"{name or 'Nobody'} decides on the permissions of {o.called[id]}. The access administrator notes the answer.")
    return name, who.id


def _noted(o, given, noted_by, since):
    """When a management answered, and how it was received."""
    if not noted_by:
        return None, None
    day, how = _day(given, "on", "Say on which day they answered."), signing._said(given, "how", "Say how you received the answer: an email, a meeting...")
    if not since <= day <= o.today:
        raise Mistake("That day is before it was asked for." if day < since else "That day has not come yet.", "on")
    return day, how


def answer(db, company, who, given):
    """Accepts or refuses what was asked for. Accepted, it counts at once."""
    decision = one_of(given, "decision", ("accept", "refuse"), drafts.ODD)
    if not decision:
        raise Mistake(drafts.ODD, "decision")
    with _turn(db, company) as (c, o):
        row = _request(o, given)
        person, moved = o.by_id[row["person"]], []
        by, noted = _answers(o, who, person.id, row["asked_by"])
        day, how = _noted(o, given, noted, row["at"].date())
        why = signing._said(given, "reason", decision == "refuse" and "Say why. Whoever asked for it will read it.")
        new = [r for r in o.rows if r["request"] == row["id"] and r["state"] == "pending"]
        if decision == "accept":
            after, out = _accepted(o, who, row, person, new)
            warned, moved = _checked(o, after, given)
            if warned:
                return warned
            c.execute("update permission set state = 'active', accepted_by = %s, from_date = greatest(from_date, %s) where id = any(%s)", (by, o.today, [r["id"] for r in new]))
            _end(c, out)
            if row["what"] == "resume":
                if row["permission"]:
                    c.execute("update permission set state = 'active', accepted_by = %s where id = %s", (by, row["permission"]))
                else:
                    c.execute("update person set active = true where company = %s and id = %s", (company, person.id))
            if row["what"] == "move":
                moved = [moves(o, person, row["department"])]
                c.execute("update person set department = %s where company = %s and id = %s", (row["department"], company, person.id))
            _recount(c, o, after)
        else:
            c.execute("update permission set state = 'ended' where request = %s and state = 'pending'", (row["id"],))
        c.execute("update access_request set state = %s, decided_by = %s, noted_by = %s, answered = %s, how = %s, why_not = %s, decided_at = now() where id = %s", ("accepted" if decision == "accept" else "refused", by, noted, day, how, why if decision == "refuse" else "", row["id"]))
        people.note(c, company, who, DONE[row["what"]] if decision == "accept" else "refused what was asked for about", "person", person.id,
                    {"why": row["reason"] if decision == "accept" else why, "says": " ".join([will(o, person, r) for r in new] or moved), "request": row["id"], **({"decided by": by, "answered": day.isoformat(), "how": how} if noted else {})})
    return {"done": "Accepted. It counts from now on." if decision == "accept" else "Refused. Nothing has changed.", "moved": moved}


def _accepted(o, who, row, person, new):
    """The staff with what was asked for, looked at again: things may have changed since then."""
    if row["what"] in ("give", "cover", "reduce") and not new:
        raise Changed("Its last day has passed. Refuse it, and ask for it again.")
    if row["what"] in ("give", "cover"):
        _together(o, person, [r["key"] for r in new])
        for r in new:
            if r["deputy_of"] and not any(within(r, x) for x in o.by_id[r["deputy_of"]].permissions if not x["deputy_of"]):
                raise Changed(f"{o.called_as(r['deputy_of'])} does not have that permission any more. Refuse it.")
        return _after(o.staff, new=[(person.id, r) for r in new if r["from_date"] <= o.today]), []
    if row["what"] == "move":
        if row["department"] and row["department"] not in o.teams:
            raise Changed("That department does not exist any more. Refuse it.")
        return _moved(o, person, row["department"]), []
    if row["what"] == "resume" and not row["permission"]:
        return _after(o.staff, on={person.id}), []
    r = next((r for r in o.rows if r["id"] == row["permission"]), None)
    if not r:
        raise Changed("That permission has already ended. Refuse it.")
    if row["what"] == "resume":
        _together(o, person, [])
        return _after(o.staff, new=[(person.id, r)]), []
    out = [r["id"], *_covers_after(o, r, new[0] if new else None)]
    return _after(o.staff, out, new=[(person.id, x) for x in new if x["from_date"] <= o.today]), out


def _end(c, ids):
    """Those that end stay in the table. What was asked for about them has nothing to change any more."""
    c.execute("update permission set state = 'ended' where id = any(%s)", (list(ids),))
    asked = [r["id"] for r in c.execute("update access_request set state = 'withdrawn', decided_at = now() where permission = any(%s) and state = 'pending' returning id", (list(ids),)).fetchall()]
    c.execute("update permission set state = 'ended' where request = any(%s) and state = 'pending'", (asked,))


def withdraw(db, company, who, given):
    """Whoever gives access takes back something that was asked for."""
    _give(who)
    with _turn(db, company) as (c, o):
        row = _request(o, given)
        if row["person"] == who.id:
            raise NotAllowed(OWN)
        c.execute("update permission set state = 'ended' where request = %s and state = 'pending'", (row["id"],))
        c.execute("update access_request set state = 'withdrawn', decided_at = now() where id = %s", (row["id"],))
        people.note(c, company, who, "withdrew what was asked for about", "person", row["person"], {"request": row["id"], "why": row["reason"]})
    return {"done": "Withdrawn. Nothing has changed."}


# ---- The review

def _open(db, company):
    """What waits for an answer in the last review: [{review, begun, due, and the permission}]."""
    return db.all("""select i.review, v.begun, v.due, p.* from review_item i join access_review v on v.id = i.review join permission p on p.id = i.permission
                     where v.company = %s and v.id = (select max(id) from access_review where company = %s) and i.decision is null and p.state = 'active' and (p.until_date is null or p.until_date >= coalesce(%s, current_date)) order by p.id""", company, company, people.clock())


def begin_review(db, company, who, given):
    """Each responsible person gets the list of their people. No answer comes chosen beforehand."""
    if who.id != PROGRAM:
        _give(who)
    with _turn(db, company) as (c, o):
        if (left := _open(db, company)) and left[0]["due"] > o.today:
            raise Changed(f"There is already a review, and {len(left)} permission{' waits' if len(left) == 1 else 's wait'} for an answer.")
        rows = [r["id"] for r in o.rows if r["state"] == "active"]
        if not rows:
            raise Mistake("There are no permissions to review.")
        due = later(o.today, DAYS)
        id = c.execute("insert into access_review (company, begun, due, by) values (%s, %s, %s, %s) returning id", (company, o.today, due, who.id)).fetchone()["id"]
        c.execute("insert into review_item (review, permission) select %s, unnest(%s::bigint[])", (id, rows))
        people.note(c, company, who, "began a review of the permissions", "access_review", id, {"permissions": len(rows), "due": due.isoformat()})
    return {"done": f"The review has begun: {len(rows)} permissions. What nobody answers is suspended on {in_words(due, o.today)}."}


def review(db, company, who, given):
    """The answer about one permission: keep it, reduce it or remove it. It counts at once."""
    decision = one_of(given, "decision", DECISIONS, drafts.ODD)
    if not decision:
        raise Mistake("Choose first whether to keep it, reduce it or remove it.", "decision")
    with _turn(db, company) as (c, o):
        r = next((x for x in _open(db, company) if x["id"] == number(given, "permission")), None)
        if not r:
            raise Changed(OVER)
        person, moved, p = o.by_id[r["person"]], [], None
        by, noted = _answers(o, who, person.id)
        day, how = _noted(o, given, noted, r["begun"])
        why = signing._said(given, "reason", decision != "keep" and "Say why. It stays in the record.")
        says = f"{able(o, r)}{_until(o, r)}"
        if decision != "keep":
            p = _less(o, r, given) if decision == "reduce" else None
            out = [r["id"], *_covers_after(o, r, p)]
            after = _after(o.staff, out, new=[(person.id, {**p, "id": 0})] if p and p["from_date"] <= o.today else [])
            warned, moved = _checked(o, after, given)
            if warned:
                return warned
            if p:
                _insert(c, o, person.id, p, who.id, why, "active", by)
                says = f"From: {says}. To: {able(o, p)}{_until(o, p)}"
            _end(c, out)
            _recount(c, o, after)
        c.execute("update review_item set decision = %s, decided_by = %s, noted_by = %s, answered = %s, how = %s, reason = %s, at = now() where review = %s and permission = %s", (decision, by, noted, day, how, why, r["review"], r["id"]))
        people.note(c, company, who, DECISIONS[decision], "person", person.id, {"why": why, "says": f"{says[0].upper()}{says[1:]}.", "review": r["review"], **({"decided by": by, "answered": day.isoformat(), "how": how} if noted else {})})
    return {"done": {"keep": "Noted: they keep it.", "reduce": "Reduced, from now on.", "remove": "Removed, from now on."}[decision], "moved": moved}


def due(db, company=None):
    """What the calendar decides: it begins the review of every six months, and suspends what nobody has answered by its last day. The last one who gives access is never suspended: it stays in the page as something to solve."""
    for r in db.all("select distinct p.company from person p join release r on r.company = p.company and r.active where %s::text is null or p.company = %s order by 1", company, company):
        program = people.Person(r["company"], PROGRAM, PROGRAM, True, None, None, ())
        try:
            o = _Office(db, r["company"])
            last = db.one("select coalesce((select max(begun) from access_review where company = %s), (select min(from_date) from permission where company = %s and state = 'active')) as d", r["company"], r["company"])["d"]
            if last and _months(last, MONTHS) <= o.today and _administer(o.staff) and not any(x["due"] > o.today for x in _open(db, r["company"])):
                begin_review(db, r["company"], program, {})
            if any(x["due"] <= o.today for x in _open(db, r["company"])):
                _suspend_late(db, r["company"], program)
        except Exception:      # one company does not stop the others
            traceback.print_exc()


def _suspend_late(db, company, program):
    with _turn(db, company) as (c, o):
        for r in _open(db, company):
            if r["due"] > o.today:
                continue
            out = [r["id"], *_covers_after(o, r)]
            after = _after(o.staff, out)
            if _administer(o.staff) and not _administer(after):
                continue
            c.execute("update permission set state = 'suspended' where id = %s", (r["id"],))
            _end(c, out[1:])
            c.execute("update review_item set decision = 'none', decided_by = %s, at = now() where review = %s and permission = %s", (PROGRAM, r["review"], r["id"]))
            _recount(c, o, after)
            people.note(c, company, program, "suspended a permission of", "person", r["person"], {"why": "Nobody answered in the review.", "says": f"They could {able(o, r)}.", "review": r["review"]})
            o.staff = after
            o.by_id = {p.id: p for p in after}


def begin(db, stop=None):
    """In the background, while the server is open."""
    stop = stop or threading.Event()

    def go():
        while True:
            try:
                due(db)
            except Exception:      # the database may be down for a moment
                traceback.print_exc()
            if stop.wait(EVERY):
                return
    threading.Thread(target=go, daemon=True, name="access").start()
    return stop


# ---- How much each permission is used

def _uses(db, company):
    """What each person has signed in the last six months: {person: [(permission, departments, when)]}. It counts what is in `signature` and in `second_signature`, whatever they decided."""
    result = {}
    for r in db.all("""select s.person, s.as_key as key, s.at, array(select distinct x->'body'->>'_dep' from jsonb_array_elements(q.edits) x where x->'body'->>'_dep' is not null) as departments
                       from signature s join signature_request q on q.id = s.request join draft d on d.id = q.draft
                       where d.company = %s and s.at > now() - make_interval(months => %s)
                       union all select g.signed_by, 'second_signer', g.decided_at, array[s.body->>'department'] from second_signature g join support_case s on s.id = g.case_id
                       where s.space = %s and g.signed_by is not null and g.decided_at > now() - make_interval(months => %s) order by 3""", company, MONTHS, company, MONTHS):
        result.setdefault(r["person"], []).append(r)
    return result


def _shares(rows, uses):
    """Each signature goes to one permission: the first of that kind whose departments have what was signed, and before those of a deputy, their own. {permission: [when]}."""
    result = {r["id"]: [] for r in rows}
    for u in uses:
        same = sorted((r for r in rows if r["key"] == u["key"]), key=lambda r: bool(r["deputy_of"]))
        if to := next((r for r in same if not r["departments"] or set(u["departments"]) & set(r["departments"])), same[0] if same else None):
            result[to["id"]].append(u["at"])
    return result


# ---- The pages

def _shown(o, r, uses=None):
    """A permission, for the page."""
    return {"id": r["id"], "key": r["key"], "name": NAMES[r["key"]], "says": able(o, r), "where": [x for x in (_place(o, r, s) for s in SCOPES) if x] or ["Everywhere"], **{s: r[s] for s in SCOPES}, "limits": list(LIMITS[r["key"]]),
            "from": r["from_date"].isoformat(), "until": r["until_date"] and r["until_date"].isoformat(), "state": "not begun" if r["state"] == "active" and r["from_date"] > o.today else r["state"], "deputy_of": r["deputy_of"] and o.called_as(r["deputy_of"]), "reason": r["reason"],
            "given_by": "Loaded with the company" if r["given_by"] == "load.py" else o.called_as(r["given_by"]), "accepted_by": r["accepted_by"] and o.called_as(r["accepted_by"]),
            "used": len(uses) if uses is not None and r["key"] in SIGNS else None, "last": uses[-1].isoformat() if uses else None}


def _can_answer(o, who, id, asked_by=None):
    try:
        return bool(_answers(o, who, id, asked_by))
    except NotAllowed:
        return False


def _requests(o, who, person=None):
    """What waits for an answer, about those this person may see."""
    for q in o.db.all("select * from access_request where company = %s and state = 'pending' and (%s::text is null or person = %s) order by id", o.company, person, person):
        decider, name = o.decides(q["person"], q["asked_by"])
        if not _reads(who) and decider != who.id:
            continue
        subject, new, old = o.by_id[q["person"]], [r for r in o.rows if r["request"] == q["id"]], next((r for r in o.rows if r["id"] == q["permission"]), None)
        says = {"give": lambda: [will(o, subject, r) for r in new], "cover": lambda: [will(o, subject, r) for r in new], "resume": lambda: [f"{subject.name} could {able(o, old)}, and would again." if old else f"{subject.name} would come back with the permissions that they had."],
                "reduce": lambda: [f"Now {subject.name} can {able(o, old)}{_until(o, old)}.", *(will(o, subject, r) for r in new)] if old else [], "move": lambda: [moves(o, subject, q["department"])], "remove": lambda: [f"{subject.name} will not be able to {able(o, old)}."] if old else []}[q["what"]]()
        yield {"id": q["id"], "person": q["person"], "name": subject.name, "what": q["what"], "says": says or ["Its last day has passed, so it can only be refused."], "reason": q["reason"], "by": o.called_as(q["asked_by"]), "at": q["at"].isoformat(),
               "decides": name, "here": bool(decider), "can": _can_answer(o, who, q["person"], q["asked_by"]), "withdraw": people.may(who, "give_access") and q["person"] != who.id}


def _review(o, who, uses):
    """The review that is open, with what this person may see of it, or nothing."""
    rows = _open(o.db, o.company)
    if not rows:
        return None
    first, by_person = rows[0], {}
    for r in rows:
        by_person.setdefault(r["person"], []).append(r)
    items = []
    for id, mine in by_person.items():
        decider, name = o.decides(id)
        if _reads(who) or decider == who.id:
            shares = _shares(o.of(id), uses.get(id, []))
            items += [{**_shown(o, r, shares.get(r["id"], [])), "person": id, "of": o.called[id], "decides": name, "here": bool(decider), "can": _can_answer(o, who, id)} for r in mine]
    soon = o.today >= later(first["begun"], WARNS)
    late = o.today >= first["due"]
    return {"begun": first["begun"].isoformat(), "due": first["due"].isoformat(), "items": items,
            "notice": f"{_permissions(len(items))} without an answer. What nobody has answered by {in_words(first['due'], o.today)} is suspended." if soon and not late and items else None} if items else None


def _permissions(n):
    return f"{n} permission{'' if n == 1 else 's'}"


def _alone(o, person):
    """Whether nobody else could do what they do in some place, and nobody covers them."""
    others = [p for p in o.staff if p.active and p.id != person.id]
    for x in person.permissions:
        if x["deputy_of"] or x["key"] in ("care", "audit"):
            continue
        scopes = [(s, v) for s in SCOPES if s != "kinds" for v in (x[s] or ([] if s == "languages" and x["key"] != "language_reviewer" else o.names[s]))] if LIMITS[x["key"]] else [(None, None)]
        if any(not any(y["key"] == x["key"] and (s is None or not y[s] or v in y[s]) for p in others for y in p.permissions) for s, v in scopes if s is None or s in LIMITS[x["key"]]):
            return True
    return False


def _solve(o):
    """What the data have and the system does not allow, and where nobody is left."""
    for p in o.staff:
        for why in people.forbidden(r["key"] for r in o.of(p.id)):
            yield {"person": p.id, "says": f"{p.name} has permissions that cannot go together. {why}"}
        for r in o.of(p.id):
            if r["deputy_of"] and r["state"] == "active":
                theirs = [x for x in o.of(r["deputy_of"]) if x["state"] == "active" and within(r, x)]
                if theirs and all(x["deputy_of"] for x in theirs):
                    yield {"person": p.id, "says": f"{p.name} covers {o.called_as(r['deputy_of'])} with a permission that they have as a deputy, and a deputy does not pass it on."}
    if not _administer(o.staff):
        yield {"person": None, "says": "Nobody gives access."}
    for x in _open(o.db, o.company):
        if x["due"] <= o.today and x["key"] == "access":
            yield {"person": x["person"], "says": f"Nobody has answered in the review about {o.called[x['person']]}, who is the only one who gives access, so it was not suspended. Give access to somebody else, who can note the answer."}
    for says in holes(o, o.staff).values():
        yield {"person": None, "says": says}


def _state(o, person, waits):
    if not person.active or any(r["state"] == "suspended" for r in o.of(person.id)):
        return "suspended"
    return "pending" if waits else "alone" if _alone(o, person) and not _deputies(o, person.id) else "fine"


def _deputies(o, id):
    return list(dict.fromkeys(o.called[r["person"]] for r in o.rows if r["deputy_of"] == id and r["state"] == "active" and o.by_id[r["person"]].active))


def list_(db, company, who, given):
    """Everybody with what they may do, what waits for an answer and what has to be solved. For whoever is responsible for somebody, only theirs."""
    if not _reads(who) and not who.answers:
        raise NotAllowed(people.NO)
    o, uses = _Office(db, company), _uses(db, company)
    asked, review_ = list(_requests(o, who)), _review(o, who, uses)
    waits = {x["person"] for x in [*asked, *(review_["items"] if review_ else [])]}
    all_ = _reads(who)
    last = db.one("select max(begun) as d from access_review where company = %s", company)["d"]
    return {"all": all_, "give": people.may(who, "give_access"), "audit": people.somewhere(who, "export"), "pending": len(asked) + len(review_["items"] if review_ else []), "requests": asked, "review": review_, "last": last and last.isoformat(),
            "solve": list(_solve(o)) if all_ else [], "months": MONTHS, "today": o.today.isoformat(), "names": o.names,
            "people": [{"id": p.id, "name": p.name, "department": o.team(p.department), "roles": [o.role(r) for r in people.of_department(p)], "deputies": _deputies(o, p.id), "permissions": [_shown(o, r) for r in o.of(p.id) if r["state"] in ("active", "suspended")], "signs": any(r["key"] in SIGNS for r in o.of(p.id)), "used": len(uses.get(p.id, [])),
                        "decides": o.decides(p.id)[1], "state": _state(o, p, p.id in waits)} for p in o.staff if all_ or o.decides(p.id)[0] == who.id]}


def get(db, company, who, given):
    """One person: their permissions with where each one comes from, its dates and its use, those that ended, and their record."""
    o = _Office(db, company)
    person = _person(o, given)
    decider, name = o.decides(person.id)
    if not _reads(who) and decider != who.id:
        raise NotAllowed(people.NO)
    uses = _uses(db, company).get(person.id, [])
    shares, give_ = _shares(o.of(person.id), uses), people.may(who, "give_access") and person.id != who.id
    review_ = _review(o, who, {person.id: uses})
    ended = db.all("select * from permission where company = %s and person = %s and (state = 'ended' or until_date < %s) order by id desc limit 50", company, person.id, o.today)
    rest = [p for p in o.staff if p.id != person.id and p.active]
    return {"id": person.id, "name": person.name, "department": person.department, "roles": [o.role(r) for r in people.of_department(person)], "teams": {k: {"name": d["name"], "says": o.brings(k)} for k, d in o.teams.items()}, "active": person.active, "own": person.id == who.id, "decides": name, "here": bool(decider), "give": give_, "audit": people.somewhere(who, "export"), "today": o.today.isoformat(), "last_day": _months(o.today, 12).isoformat(), "names": o.names,
            "deputies": _deputies(o, person.id), "used": len(uses), "permissions": [_shown(o, r, shares[r["id"]]) for r in o.of(person.id) if r["state"] != "pending"], "ended": [_shown(o, r) for r in ended], "requests": list(_requests(o, who, person.id)),
            "review": {**review_, "items": mine} if review_ and (mine := [x for x in review_["items"] if x["person"] == person.id]) else None, "others": [{"id": p.id, "name": p.name} for p in rest if p.id != who.id] if give_ or person.id == who.id and people.may(who, "give_access") else [],
            "keys": [{"id": k, "name": NAMES[k], "limits": list(LIMITS[k])} for k in people.KEYS], "record": _record(o, person=person.id)["rows"]}


def _record(o, words="", person=None, start=0):
    """What was done about the permissions, the last thing first. `words`: in who did it, to whom, what or why."""
    like = [id for id, name in o.called.items() if words.lower() in name.lower()]
    rows = o.db.all("""select id, at, person, what, about_kind, about_id, body from record where company = %s and (about_kind = 'person' and (%s::text is null or about_id = %s) or about_kind = 'access_review' and %s::text is null)
                       and (%s = '' or strpos(lower(what || ' ' || coalesce(body->>'why', '') || ' ' || coalesce(body->>'says', '') || ' ' || coalesce(body->>'decided by', '')), lower(%s)) > 0 or person = any(%s) or about_kind = 'person' and about_id = any(%s))
                       order by id desc limit %s offset %s""", o.company, person, person, person, words, words, like, like, ROWS + 1, start)
    return {"rows": [{"id": r["id"], "at": r["at"].isoformat(), "by": o.called_as(r["person"]), "what": r["what"], "about": o.called_as(r["about_id"]) if r["about_kind"] == "person" else None, "why": r["body"].get("why"), "says": r["body"].get("says"),
                      "decided": r["body"].get("decided by"), "answered": r["body"].get("answered"), "how": r["body"].get("how")} for r in rows[:ROWS]], "more": len(rows) > ROWS}


def record(db, company, who, given):
    if not _reads(who):
        raise NotAllowed(people.NO)
    return _record(_Office(db, company), drafts.clean(given.get("words") or "")[:200], start=number(given, "start"))


# ---- For the inbox of whoever decides

def waiting(db, company, who):
    """What asks this person for an answer: each request, and the review as one thing."""
    if not who.answers and not people.may(who, "give_access"):
        return
    o = _Office(db, company)
    for q in _requests(o, who):
        if q["can"]:
            yield {"what": "access", "person": q["person"], "title": q["name"], "says": " ".join(q["says"]), "reason": q["reason"], "by": q["by"], "decides": None if q["here"] else q["decides"], "at": q["at"], "kinds": [], "markets": [], "can_draft": False}
    review_ = _review(o, who, {})
    if review_ and (n := sum(x["can"] for x in review_["items"])):
        yield {"what": "access_review", "title": "Review of permissions", "n": n, "notice": review_["notice"], "due": review_["due"], "at": review_["begun"], "kinds": [], "markets": [], "can_draft": False}


CALLS = {"access_list": list_, "access_get": get, "access_preview": preview, "access_give": give, "access_cover": cover, "access_reduce": reduce, "access_remove": remove, "access_suspend": suspend, "access_resume": resume, "access_move": move, "access_answer": answer, "access_withdraw": withdraw,
         "access_begin_review": begin_review, "access_review": review, "access_record": record}
