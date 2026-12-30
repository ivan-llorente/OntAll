"""What the pages for the staff can ask the server for: POST /api/desk/<name>, and the menu of the web. Nothing outside CALLS can be called.
Each function gets the database, the company, the person and what the page sent, and checks the permission itself."""
import json
import traceback

from assistant import loading

from . import access, autonomy, backends, cases, clashes, complaints, content, conversations, correcting, disagreements, drafts, excepting, expiry, extracting, failing, finding, flows, full_check, inbox, overview, people, policies, portal, proposing, publishing, quality, reorganising, rehearsals, replying, second, settings, settling, shift, signing, sources, stopping, suggestions, testing, updating, variants, versions, words
from .errors import Changed, Mistake, NotAllowed

# The pages of the web: the name of each one, which is also its address, and the permissions that open it: any of them, in any place.
# None: everybody, also without having said who they are. Those that are not in READY are not built yet, and nobody sees them in the menu.
SECTIONS = {
    "bench": ("Test bench", None), "cases": ("Cases", ["handle_case"]), "complaints": ("Complaints", ["handle_case", "sign_language"]), "shift": ("The shift", list(shift.READS)), "signatures": ("Second signatures", ["sign_second"]),
    "flows": ("Flow cases", ["handle_case"]), "processes": ("Processes", ["handle_case"]),
    "content": ("Content", ["read"]), "topics": ("Topic map", ["read"]), "words": ("Words and texts", ["read"]), "markets": ("Countries", ["read"]), "sources": ("Sources", ["read"]),
    "inbox": ("Inbox", ["sign_as_owner", "sign_as_market", "sign_as_risk", "sign_as_actions", "sign_language", "sign_restore", "propose", "stop", "give_access", "handle_case"]), "history": ("History", ["read"]),
    "quality": ("What to fix", ["sign_test", "sign_as_owner", "sign_language"]), "experiments": ("Experiments", None), "conversations": ("Conversations", ["see_conversation"]),
    "policies": ("Policies", ["read"]), "autonomy": ("Autonomy", ["read"]), "access": ("Access", ["give_access", "export"]), "settings": ("Settings", ["read"]),
    "backends": ("Backend services", ["read"]),
    "how-it-works": ("How it works", None)}
FRONTS = {"": "Home", "assistant": "OntAll Assistant"}     # open to everybody, and not in the menu: the name of the web and the list of products lead to them. The front of OntAll Flows is its list of cases
INSIDE = {"drafts": ("Drafts", ["read"], "content"), "finding": ("How topics are found", ["read"], "content"), "reviews": ("Review", ["read"], "inbox"), "versions": ("Versions", ["read"], "content"), "tests": ("Tests", ["read"], "experiments")}     # pages inside another one, that is the last value. They are not in the menu
READY = {"access", "autonomy", "backends", "bench", "cases", "complaints", "shift", "signatures", "flows", "processes", "content", "topics", "words", "markets", "sources", "inbox", "history", "quality", "experiments", "conversations", "policies", "settings", "how-it-works"}     # each one needs its folder in web/app/(staff)

# The menu of the header, in its order. A group with more than one page built shows them at the side of each of them
MENU = {"Test bench": ["bench"], "Cases": ["cases", "complaints", "shift", "signatures"], "Content": ["content", "topics", "words", "markets", "sources"], "Review": ["inbox", "history"], "Quality": ["quality", "experiments", "conversations"],
        "Flow cases": ["flows"], "Processes": ["processes"],
        "Knowledge": ["policies", "autonomy", "access", "settings", "backends"], "How it works": ["how-it-works"]}
PRODUCT = {**dict.fromkeys(["Test bench", "Cases", "Content", "Review", "Quality"], "assistant"), **dict.fromkeys(["Flow cases", "Processes"], "flows")}     # of which product each group is. The rest is of both


def companies(db):
    return {r["company"]: r["name"] for r in db.all("""select r.company, d.body->>'name' as name from release r
        join document d on d.release = r.id and d.name = 'company' where r.active and r.company not like '%%~check' order by r.company""")}


def names_in(db, company):
    """How departments, roles, markets and languages are called in the published release."""
    documents = {r["name"]: r["body"] for r in db.all("""select d.name, d.body from document d join release r on r.id = d.release
        where r.company = %s and r.active and d.name in ('company', 'languages')""", company)}
    departments = db.all("""select s.id, s.body->>'name' as name from source_card s join release r on r.id = s.release
        where r.company = %s and r.active and s.kind = 'department'""", company)
    roles = db.all("select s.id, s.body->>'name' as name from source_card s join release r on r.id = s.release where r.company = %s and r.active and s.kind = 'role'", company)
    return {"departments": {r["id"]: r["name"] for r in departments}, "roles": {r["id"]: r["name"] for r in roles}, "markets": {k: m["name"] for k, m in documents["company"]["markets"].items()},
            "languages": documents["languages"]["languages"]}


def everybody(db, company):
    return {r["id"]: r["name"] for r in db.all("select id, name from person where company = %s", company)}


def opens(who, section):
    """Without a person, only what is open to everybody."""
    verbs = {**SECTIONS, **INSIDE}[section][1]
    return verbs is None or bool(who) and (any(people.somewhere(who, verb) for verb in verbs)
                                         or section == "inbox" and who.active and who.id == loading.maintainer(who.company)      # who maintains the assistant gets failures there
                                         or section == "inbox" and who.active and bool(who.roles)      # what the roles of their department look at
                                         or section in ("inbox", "access") and who.active and who.answers)      # whoever is responsible for somebody decides on their permissions


def menu(allowed):
    """The groups of the header with the pages that `allowed` lets through. A group with a single page built has the name of that page, for everybody."""
    result = []
    for group, all_ in MENU.items():
        built = [k for k in all_ if k in READY]
        pages = [{"id": k, "name": SECTIONS[k][0]} for k in built if allowed(k)]
        if pages:
            result.append({"name": SECTIONS[built[0]][0] if len(built) == 1 else group, "product": PRODUCT.get(group), "pages": pages})
    return result


def sign_in(db, company):
    """Who there is to pick from, in which groups to look for them, and the menu until somebody is picked: all that is built, so that it can be found. Each page then asks who they are."""
    names, all_ = names_in(db, company), everybody(db, company)
    found = [p for p in people.staff(db, company) if p.active]
    return {"people": [{"id": p.id, "name": p.name, "role": people.role(p, names), "does": people.functions(p, names, all_)} for p in found], "groups": people.groups(found, names, all_), "menu": menu(lambda _: True)}


def me(db, company, who, given):
    """The person of the header and their menu."""
    return {"id": who.id, "name": who.name, "role": people.role(who, names_in(db, company)),
            "menu": menu(lambda section: opens(who, section))}


def screen(db, company, who, given):
    """Whether the page of an address may be opened. `person`: it depends on who they are, so without one it cannot be shown yet."""
    section = given.get("screen")
    if isinstance(section, str) and section in FRONTS:
        return {"name": FRONTS[section], "ready": True, "person": False}
    if not isinstance(section, str) or section not in {**SECTIONS, **INSIDE}:
        raise Mistake("There is no such page.")
    name, verbs, *inside = {**SECTIONS, **INSIDE}[section]
    if who and not opens(who, section) and not (section == "flows" and people.may(who, "read")):      # somebody may look at one case that cannot go on without attending the rest: the case itself says who
        raise NotAllowed("You do not have permission to see this. Ask the access administrator.")
    return {"name": name, "ready": bool(inside) or section in READY, "person": verbs is not None, **({"inside": inside[0]} if inside else {})}


def home(db, company, who, given):
    """What the person can do, and the last things in the record that they did or that were done to them."""
    names = everybody(db, company)
    rows = db.all("""select max(id) as id, max(at) as at, person, what, about_kind, about_id from record      -- a draft is saved every few seconds: it counts once
                     where company = %s and (person = %s or (about_kind = 'person' and about_id = %s))
                     group by person, what, about_kind, about_id order by 1 desc limit 10""", company, who.id, who.id)
    titles = {str(r["id"]): r["title"] for r in db.all("select id, title from draft where company = %s and id::text = any(%s)", company, [r["about_id"] for r in rows if r["about_kind"] == "draft"])}
    loaded = {str(r["id"]): r["name"] for r in db.all("select id, name from source where company = %s and id::text = any(%s)", company, [r["about_id"] for r in rows if r["about_kind"] == "source"])}
    suggested = {str(r["id"]): r["says"] for r in db.all("select id, found->>'says' as says from suggestion where company = %s and id::text = any(%s)", company, [r["about_id"] for r in rows if r["about_kind"] == "suggestion"])}
    return {"can": people.in_words(who, names_in(db, company), names),
            "record": [{**r, "at": r["at"].isoformat(), "by": names.get(r["person"], r["person"]),
                        "about": names.get(r["about_id"], r["about_id"]) if r["about_kind"] == "person"
                        else titles.get(r["about_id"]) if r["about_kind"] == "draft" else loaded.get(r["about_id"]) if r["about_kind"] == "source" else suggested.get(r["about_id"]) if r["about_kind"] == "suggestion" else f"case {r['about_id'][:6].upper()}" if r["about_kind"] == "case" else f"{r['about_kind'].replace('_', ' ')} {r['about_id']}"} for r in rows]}


CALLS = {"me": me, "screen": screen, "home": home, **access.CALLS, **autonomy.CALLS, **backends.CALLS, **cases.CALLS, **complaints.CALLS, **excepting.CALLS, **expiry.CALLS, **shift.CALLS, **second.CALLS, **rehearsals.CALLS, **replying.CALLS, **content.CALLS, **conversations.CALLS, **disagreements.CALLS, **drafts.CALLS, **finding.CALLS, **flows.CALLS, **failing.CALLS, **correcting.CALLS, **testing.CALLS, **full_check.CALLS, **policies.CALLS, **proposing.CALLS, **reorganising.CALLS, **signing.CALLS, **publishing.CALLS, **quality.CALLS, **inbox.CALLS, **sources.CALLS, **overview.CALLS, **portal.CALLS, **extracting.CALLS, **clashes.CALLS, **updating.CALLS, **settings.CALLS, **settling.CALLS, **stopping.CALLS, **suggestions.CALLS, **variants.CALLS, **versions.CALLS, **words.CALLS}
WITHOUT_PERSON = {"companies", "sign_in"}     # to pick a company, and then who you are in it
OPTIONAL = {"screen", "overview", "portal"}     # some pages, the home page and the front of the assistant are open to whoever has not said who they are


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
            raise Mistake("There is no such company. If it is new, run: uv run python load.py", "company")
        if name == "sign_in":
            return 200, sign_in(db, company)
        who = people.person(db, company, person) if person else None
        if not who and (person or name not in OPTIONAL):
            raise NotAllowed("Pick who you are first.")
        if who and not who.active:
            raise NotAllowed("Your access is not active. Ask the access administrator.")
        return 200, CALLS[name](db, company, who, given)
    except (Mistake, NotAllowed, Changed) as error:
        more = {k: getattr(error, k, None) for k in ("field", "now")}
        return error.status, {"error": str(error), **{k: v for k, v in more.items() if v}}
    except Exception:
        traceback.print_exc()
        return 500, {"error": "Something failed in the server. Try again. The details are in the window where it runs."}
