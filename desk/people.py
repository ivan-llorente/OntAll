"""Who uses the console and what each one may do. Who they are is said by the company's sign-on (sign_on.py). Everybody who works in the company reads what is published; for the rest they need a permission."""
import dataclasses

from assistant.db import as_jsonb
from assistant.loading import read

from .errors import NotAllowed

# What each permission allows, and with what limits of its own. Departments, markets, kinds of piece and languages come from the
# person's permission. "any department": the permission's departments do not count for that verb. A list: only those kinds of piece.
ANY = "any department"
KEYS = {
    "owner": {"read": ANY, "propose": ANY, "add_source": None, "sign_as_owner": None, "stop": None, "resume": None, "ask_restore": None},
    "market": {"read": ANY, "propose": None, "sign_as_market": None, "stop": None, "resume": None},
    "risk": {"read": ANY, "propose": ["policy"], "change_settings": None, "sign_as_risk": None, "stop": None, "resume": None, "ask_restore": None, "see_conversation": None, "reveal": None},
    "quality": {"read": ANY, "propose": None, "sign_test": None, "see_conversation": None, "reveal": None},
    "actions": {"read": ANY, "propose": ["autonomy"], "sign_as_actions": None, "move_phase": None, "stop": ["action"], "resume": ["action"]},
    "access": {"read": ANY, "give_access": None, "add_source": None},
    "audit": {"read": ANY, "see_conversation": None, "reveal": None, "note_finding": None, "export": None},
    "care": {"read": ANY, "handle_case": None, "see_conversation": None},
    # The four functions, which are added to a person
    "on_call": {"read": ANY, "stop": None, "sign_restore": None},
    "second_signer": {"read": ANY, "sign_second": None},
    "language_reviewer": {"read": ANY, "sign_language": None},
    "supervisor": {"read": ANY, "supervise": None},      # only the cases that they may also handle
}
PUBLISHED = "read_published"      # what every employee may do, without anybody giving it: read what customers get now. Never drafts
CONVERSATIONS = ("see_conversation", "reveal")      # whoever gives the permissions never has these, whatever else they were given. `reveal`: read them masked, and see one datum with a reason
VERBS = {verb for verbs in KEYS.values() for verb in verbs}
SIGNS_PIECES = ("owner", "market", "risk")
ASK = "Ask the access administrator."      # as it is written. Whoever reads it gets the names: `whom`
NOBODY = "Nobody else can give access yet."
NO = f"You do not have permission to do this. {ASK}"


@dataclasses.dataclass(frozen=True)
class Person:
    company: str
    id: str
    name: str
    active: bool
    human_agent: str | None
    responsible: str | None
    permissions: tuple      # only those that count today
    speaks: list | None = None      # the languages in which they attend customers. None: nobody has written them
    answers: bool = False           # whether somebody has them as responsible for their permissions


def whom(db, company, reader):
    """The names of whoever gives access today, for the person `reader` to ask them. None if there is nobody else."""
    names = [p.name for p in staff(db, company) if p.id != reader and somewhere(p, "give_access")]
    return f"{', '.join(names[:-1])} or {names[-1]}" if len(names) > 1 else names[0] if names else None


def refused(db, company, reader, text):
    """Why the person `reader` may not do something, with the name of the person to ask."""
    if ASK not in text:
        return text
    name = whom(db, company, reader)
    return text.replace(ASK, f"Ask {name}." if name else NOBODY)


def clock():
    """The day for which the permissions are looked at. None: that of the database, which is also the one that dates each permission. The tests put another one."""
    return None


def person(db, company, id):
    """The person with today's permissions, or nothing."""
    return next(iter(staff(db, company, id)), None)


def employee(db, company, id, name):
    """Whoever has signed in. Somebody whom nobody has given a permission is not in the database, and reads what is published."""
    return person(db, company, id) or Person(company, id, name, True, None, None, ())


def staff(db, company, id=None):
    """Everybody of the company, or only one, with the permissions that count today: active, and between their dates."""
    permissions, day = {}, clock()
    for p in db.all("""select id, person, key, departments, markets, kinds, languages, from_date, until_date, deputy_of from permission
                       where company = %s and (%s::text is null or person = %s) and state = 'active' and from_date <= coalesce(%s, current_date) and (until_date is null or until_date >= coalesce(%s, current_date)) order by id""", company, id, id, day, day):
        permissions.setdefault(p.pop("person"), []).append(p)
    # Whoever audits changes nothing, whatever else they were given
    return [Person(**row, permissions=tuple([p for p in mine if p["key"] == "audit"] or mine))
            for row in db.all("""select company, id, name, active, human_agent, responsible, speaks, exists (select 1 from person x where x.company = p.company and x.responsible = p.id) as answers
                                 from person p where company = %s and (%s::text is null or id = %s) order by name""", company, id, id)
            for mine in [permissions.get(row["id"], [])]]


def may(person, verb, department=None, market=None, kind=None, language=None):
    """Whether they may do it there. What is not said counts as all of it: somebody limited to Portugal may not change
    what has no market, because it is every country's. To know if they may do it in some place, use `somewhere`."""
    if verb == PUBLISHED:
        return person.active
    asked = {"departments": department, "markets": market, "kinds": kind, "languages": language}
    for p in _that_give(person, verb):
        limit = KEYS[p["key"]][verb]
        if isinstance(limit, list) and kind not in limit:
            continue
        if verb == "read" or all(not p[scope] or value in p[scope] or (scope == "departments" and limit == ANY) for scope, value in asked.items()):
            return True
    return False


def somewhere(person, verb):
    """Whether they may do it in at least one place. It is for showing a page, never for allowing a change."""
    return person.active if verb == PUBLISHED else bool(_that_give(person, verb))


def only_reads(person):
    """Whether they have no permission: they see what is published, and nothing of how it is made."""
    return not somewhere(person, "read")


def proposes(person, kind):
    """Whether they may propose something of this kind that belongs to no country: with a permission that is not only for some kinds."""
    return any(not isinstance(KEYS[p["key"]]["propose"], list) and (not p["kinds"] or kind in p["kinds"]) for p in _that_give(person, "propose"))


def _that_give(person, verb):
    if verb not in VERBS:
        raise ValueError(f"There is no permission to {verb}")
    if verb in CONVERSATIONS and any(p["key"] == "access" for p in person.permissions):
        return []
    return [p for p in person.permissions if verb in KEYS[p["key"]]] if person.active else []


def own(person):
    """The person with only the permissions that they use every day: those with which they cover somebody count while the cover has an end."""
    return dataclasses.replace(person, permissions=tuple(p for p in person.permissions if not p["deputy_of"] or p["until_date"]))


def need(person, verb, department=None, market=None, kind=None, language=None):
    if not may(person, verb, department, market, kind, language):
        raise NotAllowed(NO)


def need_somewhere(person, verb):
    """For what is not of a place, or when the place is checked afterwards."""
    if not somewhere(person, verb):
        raise NotAllowed(NO)


def forbidden(keys):
    """Why nobody may have all these permissions at once: a sentence for each reason. That nobody signs what they wrote is looked at in each change, whoever they are."""
    keys, found = set(keys), []
    if "audit" in keys and len(keys) > 1:
        found.append("Whoever audits cannot change anything, so independent control goes with no other permission.")
    if "access" in keys and (signs := [k for k in SIGNS_PIECES if k in keys]):
        found.append(f"Whoever gives access cannot sign pieces, so the access administrator cannot also be {listed([NAMES[k].lower() if k != 'risk' else NAMES[k] for k in signs])}.")
    return found


def within(small, big):
    """Whether a permission allows no more than another one of the same kind. An empty list is all of them."""
    return small["key"] == big["key"] and all(not big[s] or small[s] and set(small[s]) <= set(big[s]) for s in SCOPES)


def of_file(company):
    """The invented people of the company's folder, checked: what the console refuses is not let in through the file either."""
    people = read(company, "people", missing={}) or {}
    all_ = {id: [{**x, **{s: x.get(s, []) for s in SCOPES}} for x in p["permissions"]] for id, p in people.items()}
    for id, p in people.items():
        def wrong(why, name=p["name"]):
            raise ValueError(f"people.yaml of {company}, {name}: the system does not allow it. {why}")
        if unknown := [x["key"] for x in all_[id] if x["key"] not in KEYS]:
            wrong(f"There is no permission called {listed(unknown)}.")
        if why := forbidden(x["key"] for x in all_[id]):
            wrong(" ".join(why))
        if p.get("responsible") == id:
            wrong("Nobody decides on their own permissions.")
        for x in all_[id]:
            if (covers := x.get("deputy_of")) and (covers == id or not any(within(x, own) for own in all_.get(covers, ()) if not own.get("deputy_of"))):
                wrong("A deputy covers another person with the same permissions as theirs, or fewer, and does not pass on those of somebody else.")
    return people


def note(c, company, person, what, kind, id, body=None):
    """Writes in the record, inside the caller's transaction. `what` is what the person did, as the console will say it: "signed a change"."""
    c.execute("insert into record (company, person, what, about_kind, about_id, body) values (%s, %s, %s, %s, %s, %s)",
              (company, person.id, what, kind, str(id), as_jsonb(body or {})))


def seed(db, company):
    """The invented people of the company's folder, only if it has nobody. Returns how many came in."""
    people = of_file(company)
    with db.tx() as c:
        c.execute("select pg_advisory_xact_lock(7263, hashtext(%s))", (company,))     # two at once take turns
        for k, p in people.items():      # databases seeded before there were languages lack them. What somebody has written stays
            c.execute("update person set speaks = %s where company = %s and id = %s and name = %s and speaks is null", (p.get("speaks"), company, k, p["name"]))
        if c.execute("select 1 from person where company = %s limit 1", (company,)).fetchone():
            # Companies from before had nobody to give access. Those who do it come in, and the rest stay as they are
            missing = not c.execute("select 1 from permission where company = %s and key = 'access' limit 1", (company,)).fetchone()
            there = {r["id"] for r in c.execute("select id from person where company = %s", (company,)).fetchall()}
            people = {k: p for k, p in people.items() if missing and k not in there and any(x["key"] == "access" for x in p["permissions"])}
        if not people:
            return 0
        with c.cursor() as cur:
            cur.executemany("insert into person (company, id, name, human_agent, responsible, speaks) values (%s, %s, %s, %s, %s, %s)",
                            [(company, k, p["name"], p.get("human_agent"), p.get("responsible"), p.get("speaks")) for k, p in people.items()])
            cur.executemany("""insert into permission (company, person, key, departments, markets, languages, given_by, deputy_of)
                               values (%s, %s, %s, %s, %s, %s, 'load.py', %s)""",
                            [(company, k, x["key"], x.get("departments", []), x.get("markets", []), x.get("languages", []), x.get("deputy_of"))
                             for k, p in people.items() for x in p["permissions"]])
            # Databases seeded before there were people lack some human agents. Those already there stay as they are
            agents = read(company, "state")["agent"]
            cur.executemany("insert into human_agent values (%s, %s, %s) on conflict do nothing",
                            [(company, p["human_agent"], as_jsonb(agents[p["human_agent"]])) for p in people.values() if "human_agent" in p])
    return len(people)


# ---- In plain words

def listed(names):
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


SCOPES = ("departments", "markets", "kinds", "languages")
NAMES = {"owner": "Head of a department", "market": "Market reviewer", "risk": "Risk and compliance", "quality": "Quality", "actions": "Owner of actions", "access": "Access administrator", "audit": "Independent control",
         "care": "Human agent", "on_call": "On call", "second_signer": "Second signer", "language_reviewer": "Language reviewer", "supervisor": "Supervisor"}



def role(person, names):
    """One line for the bar: the first of their permissions, in the order of KEYS. `names` are those of departments, markets and languages."""
    keys = [k for k in KEYS if k in {p["key"] for p in person.permissions}]
    if not keys:
        return "Reads what is published"
    mine = [p for p in person.permissions if p["key"] == keys[0]]

    def of(scope, everything):
        return listed(list(dict.fromkeys(names[scope].get(x, x) for p in mine for x in p[scope]))) if all(p[scope] for p in mine) else everything

    markets = of("markets", "all countries")
    return {"owner": f"Head of {of('departments', 'every department')}", "market": f"Market reviewer, {markets}", "risk": "Risk and compliance", "quality": "Quality",
            "actions": "Owner of actions", "access": "Access administrator", "audit": "Independent control",
            "care": f"{'Supervisor' if 'supervisor' in keys else 'Human agent'}, {markets}", "on_call": "On call", "second_signer": "Second signer",
            "language_reviewer": f"Language reviewer, {of('languages', 'all languages')}", "supervisor": f"Supervisor, {markets}"}[keys[0]]


SAYS = {     # {of}: the departments. {there}: departments and markets, or nothing if there is no limit
    "owner": "You can propose changes to any piece and sign those of {of}. You can stop a piece of {of} and add its sources.",
    "market": "You can propose and sign what affects {markets}, and stop a piece there.",
    "risk": "You can propose policies and settings, and sign policies, actions and settings{there}. You can stop a piece{there}, and read the conversations with customers' data masked.",
    "quality": "You can read everything, with customers' data masked, propose changes to any piece and sign how a test is written. You never sign a piece.",
    "actions": "You can propose how much the assistant does by itself{there}, and sign it when somebody else wrote it. You can move approved phases on and stop an action.",
    "access": "You can give and remove permissions, with the agreement of whoever is responsible, and add sources. You never sign a piece.",
    "audit": "You can read everything, with customers' data masked, and export it. You cannot change anything.",
    "care": "You can handle the cases{there} and report a fault.",
    "on_call": "You can stop any piece or action{there} in an emergency, and sign when an earlier version is restored.",
    "second_signer": "You can give the second signature that some actions on a customer's data need{there}.",
    "language_reviewer": "You can review the texts in {languages}.",
    "supervisor": "You supervise the cases{there}: you say who takes each one, and authorise the exceptions that a policy admits. You never authorise what you have asked for.",
}


def in_words(person, names, people):
    """What they can do, a sentence for each permission. `people` are the names of the others, for whoever covers one."""
    groups = {}     # the same permission in two departments is one sentence
    for p in person.permissions:
        same = groups.setdefault((p["key"], *map(tuple, (p["markets"], p["kinds"], p["languages"])), p["until_date"], not p["departments"]), {"departments": [], "covers": []})
        same["departments"] += [x for x in p["departments"] if x not in same["departments"]]
        same["covers"] += [(p["deputy_of"], p["departments"])] if p["deputy_of"] else []

    def named(scope, ids, everything):
        return listed([names[scope].get(x, x) for x in ids]) if ids else everything

    result = []
    for (key, markets, kinds, languages, until, _), same in groups.items():
        places = [named(scope, ids, "") for scope, ids in (("departments", same["departments"]), ("markets", markets)) if ids]
        says = SAYS[key].format(of=named("departments", same["departments"], "every department"), markets=named("markets", markets, "every country"),
                                languages=named("languages", languages, "every language"), there=f" in {', '.join(places)}" if places else "")
        if kinds:
            says += f" Only for: {listed(list(kinds))}."
        for who, where in same["covers"]:
            says += f" You cover {people.get(who, who)}{f' in {named('departments', where, '')}' if where else ''}."
        if until:
            says += f" Until {until.day} {until:%B %Y}, that day included."
        result.append(says)
    return result
