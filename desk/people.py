"""Who uses the console and what each one may do. The sign-in is simulated; the permissions are not."""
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
    "risk": {"read": ANY, "propose": ["policy", "review", "role", "incident", "department"], "change_settings": None, "sign_as_risk": None, "stop": None, "resume": None, "ask_restore": None, "see_conversation": None, "reveal": None},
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
CONVERSATIONS = ("see_conversation", "reveal")      # whoever gives the permissions never has these, whatever else they were given. `reveal`: read them masked, and see one datum with a reason
VERBS = {verb for verbs in KEYS.values() for verb in verbs}
SIGNS_PIECES = ("owner", "market", "risk")
NO = "You do not have permission to do this. Ask the access administrator."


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
    department: str | None = None   # the one they belong to
    roles: tuple = ()               # those that its card gives to its people: what they look at and answer. They let nobody sign


def clock():
    """The day for which the permissions are looked at. None: that of the database, which is also the one that dates each permission. The tests put another one."""
    return None


def person(db, company, id):
    """The person with today's permissions, or nothing."""
    return next(iter(staff(db, company, id)), None)


def staff(db, company, id=None):
    """Everybody of the company, or only one, with the permissions that count today: active, and between their dates."""
    permissions, day = {}, clock()
    for p in db.all("""select id, person, key, departments, markets, kinds, languages, from_date, until_date, deputy_of from permission
                       where company = %s and (%s::text is null or person = %s) and state = 'active' and from_date <= coalesce(%s, current_date) and (until_date is null or until_date >= coalesce(%s, current_date)) order by id""", company, id, id, day, day):
        permissions.setdefault(p.pop("person"), []).append(p)
    # Whoever audits changes nothing, whatever else they were given
    return [Person(**{**row, "roles": () if audits else tuple(row["roles"] or ())}, permissions=tuple([p for p in mine if p["key"] == "audit"] or mine))
            for row in db.all("""select company, id, name, active, human_agent, responsible, speaks, department,
                                 (select s.body->'roles' from source_card s join release r on r.id = s.release where r.company = p.company and r.active and s.kind = 'department' and s.id = p.department) as roles, exists (select 1 from person x where x.company = p.company and x.responsible = p.id) as answers
                                 from person p where company = %s and (%s::text is null or id = %s) order by name""", company, id, id)
            for mine in [permissions.get(row["id"], [])] for audits in [any(p["key"] == "audit" for p in mine)]]


def may(person, verb, department=None, market=None, kind=None, language=None):
    """Whether they may do it there. What is not said counts as all of it: somebody limited to Portugal may not change
    what has no market, because it is every country's. To know if they may do it in some place, use `somewhere`."""
    asked = {"departments": department, "markets": market, "kinds": kind, "languages": language}
    if verb == "read" and person.active and person.roles:      # to answer what reaches them, they have to see what it is about
        return True
    for p in _that_give(person, verb):
        limit = KEYS[p["key"]][verb]
        if isinstance(limit, list) and kind not in limit:
            continue
        if verb == "read" or all(not p[scope] or value in p[scope] or (scope == "departments" and limit == ANY) for scope, value in asked.items()):
            return True
    return False


def holds(person, key, department=None, market=None, kind=None):
    """Whether they have this role there: from their department, which is for every place, or from a permission of theirs, whatever it allows.
    As in `may`, what is not said counts as all of it. It is to look at something and answer it. To sign, only `may` counts."""
    if person.active and key in person.roles:
        return True
    asked = {"departments": department, "markets": market, "kinds": kind}
    return person.active and any(p["key"] == key and all(not p[scope] or value in p[scope] for scope, value in asked.items()) for p in person.permissions)


def somewhere(person, verb):
    """Whether they may do it in at least one place. It is for showing a page, never for allowing a change."""
    return verb == "read" and person.active and bool(person.roles) or bool(_that_give(person, verb))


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
        for k, p in people.items():      # databases seeded before there were languages, or departments, lack them. What somebody has written stays
            c.execute("update person set speaks = %s where company = %s and id = %s and name = %s and speaks is null", (p.get("speaks"), company, k, p["name"]))
            c.execute("""update person p set department = %s where company = %s and id = %s and name = %s and department is null
                         and not exists (select 1 from access_request where company = p.company and person = p.id and what = 'move' and state = 'accepted')""", (p.get("department"), company, k, p["name"]))
        if c.execute("select 1 from person where company = %s limit 1", (company,)).fetchone():
            # Companies from before had nobody to give access. Those who do it come in, and the rest stay as they are
            missing = not c.execute("select 1 from permission where company = %s and key = 'access' limit 1", (company,)).fetchone()
            there = {r["id"] for r in c.execute("select id from person where company = %s", (company,)).fetchall()}
            people = {k: p for k, p in people.items() if missing and k not in there and any(x["key"] == "access" for x in p["permissions"])}
        if not people:
            return 0
        with c.cursor() as cur:
            cur.executemany("insert into person (company, id, name, human_agent, responsible, speaks, department) values (%s, %s, %s, %s, %s, %s, %s)",
                            [(company, k, p["name"], p.get("human_agent"), p.get("responsible"), p.get("speaks"), p.get("department")) for k, p in people.items()])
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


def of_department(person):
    """The roles that they have only because of their department."""
    keys = {p["key"] for p in person.permissions}
    return [r for r in person.roles if r not in keys] if person.active else []


def role(person, names):
    """One line for the bar: the first of their permissions, in the order of KEYS. `names` are those of departments, markets and languages."""
    keys = [k for k in KEYS if k in {p["key"] for p in person.permissions}]
    if not keys:
        return names["departments"].get(person.department, person.department) if of_department(person) else "No permissions now"
    mine = [p for p in person.permissions if p["key"] == keys[0]]

    def of(scope, everything):
        return listed(list(dict.fromkeys(names[scope].get(x, x) for p in mine for x in p[scope]))) if all(p[scope] for p in mine) else everything

    markets = of("markets", "all countries")
    return {"owner": f"Head of {of('departments', 'every department')}", "market": f"Market reviewer, {markets}", "risk": "Risk and compliance", "quality": "Quality",
            "actions": "Owner of actions", "access": "Access administrator", "audit": "Independent control",
            "care": f"{'Supervisor' if 'supervisor' in keys else 'Human agent'}, {markets}", "on_call": "On call", "second_signer": "Second signer",
            "language_reviewer": f"Language reviewer, {of('languages', 'all languages')}", "supervisor": f"Supervisor, {markets}"}[keys[0]]


ACROSS = {"every": "Every department", "market": "Countries", "risk": "Risk and compliance", "rest": "Quality, control and support"}     # the groups of those whose work is not of some departments
GROUP = {"owner": "every", "care": "every", "supervisor": "every", "market": "market", "risk": "risk"}     # where a permission that names no department puts its person. The others: the rest


def functions(person, names, everybody, department=None):
    """All that they are, in a line: heads first, then supervisors, then the others. With `department`, only what counts there, without repeating its name. `everybody`: the names, for whoever covers one."""
    keys, said = {p["key"] for p in person.permissions}, []
    for key in sorted(keys - ({"care"} if "supervisor" in keys else set()), key=_first):
        mine = [p for p in person.permissions if p["key"] == key and (not department or not p["departments"] or department in p["departments"])]
        if not mine:
            continue

        def of(scope):
            return listed(list(dict.fromkeys(names[scope].get(x, x) for p in mine for x in p[scope]))) if all(p[scope] for p in mine) else ""

        there = "" if department else of("departments")
        name = "Head" if key == "owner" else NAMES[key]
        what = f"{name} of {there}" if there else "Head of every department" if key == "owner" and not department else name
        covers = [everybody.get(p["deputy_of"], p["deputy_of"]) for p in mine if p["deputy_of"]] if department else []
        said.append(", ".join([what, *filter(None, [of("markets"), of("languages")]), *([f"covering for {listed(covers)}"] if covers else [])]))
    if department in (None, person.department):
        said += [names["roles"].get(r, r) for r in of_department(person)]
    return " · ".join(said) or "No permissions now"


def groups(found, names, everybody):
    """Where to look for each person: under each department that their permissions name, or that gives them a role, and those that name none, under what they do. Somebody can be in several; without permissions, in none."""
    def places(p):
        return p["departments"] or [f"*{GROUP.get(p['key'], 'rest')}"]
    put = {**{d: [] for d in sorted(names["departments"], key=names["departments"].get)}, **{f"*{k}": [] for k in ACROSS}}     # * is never in the id of a department
    for person in found:
        for place in dict.fromkeys([*(x for p in person.permissions for x in places(p)), *([person.department] if of_department(person) else [])]):
            if place in put:
                put[place].append(person)

    def rank(person, place):
        return min((_first(p["key"]) for p in person.permissions if place in places(p)), default=len(KEYS) + 2)
    return [{"id": place, "name": names["departments"].get(place) or ACROSS[place[1:]], "across": place not in names["departments"],
             "people": [{"id": p.id, "does": functions(p, names, everybody, None if place not in names["departments"] else place)} for p in sorted(those, key=lambda p: rank(p, place))]}
            for place, those in put.items() if those]


def _first(key):
    return -1 if key == "owner" else 0 if key == "supervisor" else 1 if key == "care" else 2 + list(KEYS).index(key)


SAYS = {     # {of}: the departments. {there}: departments and markets, or nothing if there is no limit
    "owner": "You can propose changes to any piece and sign those of {of}. You can stop a piece of {of} and add its sources.",
    "market": "You can propose and sign what affects {markets}, and stop a piece there.",
    "risk": "You can propose policies, settings and who looks at each incident, and sign policies, actions and settings{there}. You can stop a piece{there}, and read the conversations with customers' data masked.",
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
    if roles := of_department(person):
        result.append(f"You belong to {names['departments'].get(person.department, person.department)}, so what {listed([names['roles'].get(r, r) for r in roles])} looks at reaches your inbox, and you can answer it. It lets you sign nothing.")
    return result
