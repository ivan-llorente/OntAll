"""What the console can ask the server for: POST /api/desk/<name>. Nothing outside CALLS can be called.
Each function gets the database, the company, the person and what the page sent, and checks the permission itself."""
import json
import traceback

from . import content, people
from .errors import Changed, Mistake, NotAllowed

# The sections of the console, in the order of the menu, and the permissions that open each one: any of them, in any place.
# Those that are not in READY are not built yet, and nobody sees them in the menu.
SECTIONS = {
    "sources": ("Sources", ["read"]), "content": ("Content", ["read"]),
    "inbox": ("Inbox", ["sign_as_owner", "sign_as_market", "sign_as_risk", "sign_as_actions"]),
    "history": ("History", ["read"]), "quality": ("Quality", ["sign_test", "sign_as_owner"]),
    "policies": ("Policies", ["read"]), "autonomy": ("Autonomy", ["read"]), "cases": ("Cases", ["handle_case"]),
    "access": ("Access", ["give_access", "export"]), "settings": ("Settings", ["read"])}
READY = {"content"}     # each one needs web/console/<section>.js


def companies(db):
    return {r["company"]: r["name"] for r in db.all("""select r.company, d.body->>'name' as name from release r
        join document d on d.release = r.id and d.name = 'company' where r.active order by r.company""")}


def names_in(db, company):
    """How departments, markets and languages are called in the published release."""
    documents = {r["name"]: r["body"] for r in db.all("""select d.name, d.body from document d join release r on r.id = d.release
        where r.company = %s and r.active and d.name in ('company', 'languages')""", company)}
    departments = db.all("""select s.id, s.body->>'name' as name from source_card s join release r on r.id = s.release
        where r.company = %s and r.active and s.kind = 'department'""", company)
    return {"departments": {r["id"]: r["name"] for r in departments}, "markets": {k: m["name"] for k, m in documents["company"]["markets"].items()},
            "languages": documents["languages"]["languages"]}


def everybody(db, company):
    return {r["id"]: r["name"] for r in db.all("select id, name from person where company = %s", company)}


def opens(who, section):
    return any(people.somewhere(who, verb) for verb in SECTIONS[section][1])


def sign_in(db, company):
    """Who there is to pick from."""
    names = names_in(db, company)
    found = [people.person(db, company, r["id"]) for r in db.all("select id from person where company = %s and active order by name", company)]
    return {"people": [{"id": p.id, "name": p.name, "role": people.role(p, names)} for p in found]}


def me(db, company, who, given):
    """The person of the bar and the sections of their menu."""
    return {"id": who.id, "name": who.name, "role": people.role(who, names_in(db, company)),
            "sections": [{"id": k, "name": name} for k, (name, _) in SECTIONS.items() if k in READY and opens(who, k)]}


def screen(db, company, who, given):
    """Whether this person may open the page of an address."""
    section = given.get("screen")
    if not isinstance(section, str) or section not in SECTIONS:
        raise Mistake("There is no such page in the console.")
    if not opens(who, section):
        raise NotAllowed("You do not have permission to see this. Ask the access administrator.")
    return {"name": SECTIONS[section][0], "ready": section in READY}


def home(db, company, who, given):
    """What the person can do, and the last things in the record that they did or that were done to them."""
    names = everybody(db, company)
    rows = db.all("""select id, at, person, what, about_kind, about_id from record
                     where company = %s and (person = %s or (about_kind = 'person' and about_id = %s)) order by id desc limit 10""", company, who.id, who.id)
    return {"can": people.in_words(who, names_in(db, company), names),
            "record": [{**r, "at": r["at"].isoformat(), "by": names.get(r["person"], r["person"]),
                        "about": names.get(r["about_id"], r["about_id"]) if r["about_kind"] == "person" else f"{r['about_kind']} {r['about_id']}"} for r in rows]}


CALLS = {"me": me, "screen": screen, "home": home, **content.CALLS}
WITHOUT_PERSON = {"companies", "sign_in"}     # to pick a company, and then who you are in it


def answer(db, name, person, body):
    """Status and reply for a call. `person` is the header X-Person and `body` what came, as it came."""
    try:
        if name not in WITHOUT_PERSON and name not in CALLS:
            return 404, {"error": "not found"}
        try:
            given = json.loads(body or "{}")
        except ValueError:
            given = None
        if not isinstance(given, dict):
            raise Mistake("The server did not understand what the page sent.")
        loaded, company = companies(db), given.get("company")
        if name == "companies":
            return 200, {"companies": loaded}
        if not isinstance(company, str) or company not in loaded:
            raise Mistake("There is no such company. If it is new, run: python load.py", "company")
        if name == "sign_in":
            return 200, sign_in(db, company)
        who = people.person(db, company, person) if person else None
        if not who:
            raise NotAllowed("Pick who you are first.")
        if not who.active:
            raise NotAllowed("Your access is not active. Ask the access administrator.")
        return 200, CALLS[name](db, company, who, given)
    except (Mistake, NotAllowed, Changed) as error:
        field = getattr(error, "field", None)
        return error.status, {"error": str(error), **({"field": field} if field else {})}
    except Exception:
        traceback.print_exc()
        return 500, {"error": "Something failed in the server. Try again. The details are in the window where it runs."}
