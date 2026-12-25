"""What the pages for the staff can ask the server for: POST /api/desk/<name>, and the menu of the web. Nothing outside CALLS can be called.
Each function gets the database, the company, the person and what the page sent, and checks the permission itself."""
import json
import traceback

from assistant import loading

from . import access, autonomy, cases, clashes, complaints, content, conversations, correcting, demands, drafts, excepting, expiry, extracting, failing, finding, full_check, inbox, overview, people, policies, proposing, publishing, quality, reorganising, replying, second, settings, settling, shift, signing, sources, stopping, suggestions, testing, updating, variants, versions, words
from .errors import Changed, Mistake, NotAllowed, NotSignedIn

# The pages of the web: the name of each one, which is also its address, and the permissions that open it: any of them, in any place.
# None: everybody who works in the company, as with what people.PUBLISHED allows. Those that are not in READY are not built yet, and nobody sees them in the menu.
SECTIONS = {
    "demands": ("Demands", [people.PUBLISHED]),
    "bench": ("Test bench", ["read"]), "cases": ("Cases", ["handle_case"]), "complaints": ("Complaints", ["handle_case", "sign_language"]), "shift": ("The shift", list(shift.READS)), "signatures": ("Second signatures", ["sign_second"]),
    "content": ("Content", [people.PUBLISHED]), "topics": ("Topic map", ["read"]), "words": ("Words and texts", ["read"]), "markets": ("Countries", ["read"]), "sources": ("Sources", ["read"]),
    "inbox": ("Inbox", ["sign_as_owner", "sign_as_market", "sign_as_risk", "sign_as_actions", "sign_language", "sign_restore", "propose", "stop", "give_access"]), "history": ("History", ["read"]),
    "quality": ("What to fix", ["sign_test", "sign_as_owner", "sign_language"]), "experiments": ("Experiments", ["read"]), "conversations": ("Conversations", ["see_conversation"]),
    "policies": ("Policies", ["read"]), "autonomy": ("Autonomy", ["read"]), "access": ("Access", ["give_access", "export"]), "settings": ("Settings", ["read"]),
    "how-it-works": ("How it works", None)}
INSIDE = {"drafts": ("Drafts", ["read"], "content"), "finding": ("How topics are found", ["read"], "content"), "reviews": ("Review", ["read"], "inbox"), "versions": ("Versions", ["read"], "content"), "tests": ("Tests", ["read"], "experiments")}     # pages inside another one, that is the last value. They are not in the menu
READY = {"demands", "access", "autonomy", "bench", "cases", "complaints", "shift", "signatures", "content", "topics", "words", "markets", "sources", "inbox", "history", "quality", "experiments", "conversations", "policies", "settings", "how-it-works"}     # each one needs its folder in web/app/(staff)

# The menu of the header, in its order. A group with more than one page built shows them at the side of each of them
MENU = {"Demands": ["demands"], "Test bench": ["bench"], "Cases": ["cases", "complaints", "shift", "signatures"], "Content": ["content", "topics", "words", "markets", "sources"], "Review": ["inbox", "history"], "Quality": ["quality", "experiments", "conversations"],
        "Rules": ["policies", "autonomy", "access", "settings"], "How it works": ["how-it-works"]}


def companies(db):
    return {r["company"]: r["name"] for r in db.all("""select r.company, d.body->>'name' as name from release r
        join document d on d.release = r.id and d.name = 'company' where r.active and r.company not like '%%~check' order by r.company""")}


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
    verbs = {**SECTIONS, **INSIDE}[section][1]
    return (verbs is None or any(people.somewhere(who, verb) for verb in verbs)
            or section == "inbox" and who.active and who.id == loading.maintainer(who.company)      # who maintains the assistant gets failures there
            or section in ("inbox", "access") and who.active and who.answers)      # whoever is responsible for somebody decides on their permissions


def menu(allowed):
    """The groups of the header with the pages that `allowed` lets through. A group with a single page built has the name of that page, for everybody."""
    result = []
    for group, all_ in MENU.items():
        built = [k for k in all_ if k in READY]
        pages = [{"id": k, "name": SECTIONS[k][0]} for k in built if allowed(k)]
        if pages:
            result.append({"name": SECTIONS[built[0]][0] if len(built) == 1 else group, "pages": pages})
    return result


def me(db, company, who, given):
    """The person of the header and their menu."""
    return {"id": who.id, "name": who.name, "role": people.role(who, names_in(db, company)), "only_reads": people.only_reads(who), "ask": people.whom(db, company, who.id),
            "menu": menu(lambda section: opens(who, section))}


def screen(db, company, who, given):
    """Whether the page of an address may be opened."""
    section = given.get("screen")
    if section == "":      # the home page, which is not in the menu: the name of the web leads to it
        return {"name": "Home", "ready": True}
    if not isinstance(section, str) or section not in {**SECTIONS, **INSIDE}:
        raise Mistake("There is no such page.")
    name, _, *inside = {**SECTIONS, **INSIDE}[section]
    if not opens(who, section):
        raise NotAllowed(f"You do not have permission to see this. {people.ASK}")
    return {"name": name, "ready": bool(inside) or section in READY, **({"inside": inside[0]} if inside else {})}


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


CALLS = {"me": me, "screen": screen, "home": home, **access.CALLS, **autonomy.CALLS, **cases.CALLS, **complaints.CALLS, **excepting.CALLS, **expiry.CALLS, **shift.CALLS, **second.CALLS, **replying.CALLS, **content.CALLS, **conversations.CALLS, **demands.CALLS, **drafts.CALLS, **finding.CALLS, **failing.CALLS, **correcting.CALLS, **testing.CALLS, **full_check.CALLS, **policies.CALLS, **proposing.CALLS, **reorganising.CALLS, **signing.CALLS, **publishing.CALLS, **quality.CALLS, **inbox.CALLS, **sources.CALLS, **overview.CALLS, **extracting.CALLS, **clashes.CALLS, **updating.CALLS, **settings.CALLS, **settling.CALLS, **stopping.CALLS, **suggestions.CALLS, **variants.CALLS, **versions.CALLS, **words.CALLS}
WITHOUT_COMPANY = {"companies"}     # to know which ones there are


EVERYBODY = {"me", "screen", "home", "overview", "stop_list", *content.CALLS, *demands.CALLS}     # what whoever has no permission may ask for: who they are and what is published. Any other call is refused to them before it begins, so a new one is closed until it is written here


def _outside(who, name):
    """Whether this call is not for them. Whoever is responsible for somebody, and whoever maintains the assistant, have work without a permission of their own: each call looks at it."""
    return name not in EVERYBODY and people.only_reads(who) and not who.answers and who.id != loading.maintainer(who.company)


def within(body, company):
    """What came, asked of a company. What cannot be read stays as it is, and `answer` says so."""
    try:
        given = json.loads(body or "{}")
    except ValueError:
        return body
    return json.dumps({**given, "company": company}) if isinstance(given, dict) else body


def answer(db, name, person, body, called=None):
    """Status and reply for a call. `person` is who the sign-on says that is asking, `called` their name there, and `body` what came, as it came."""
    company = None
    try:
        if name not in WITHOUT_COMPANY and name not in CALLS:
            return 404, {"error": "not found"}
        if not person:
            raise NotSignedIn("Sign in to go on.")
        try:
            given = json.loads(body or "{}")
        except ValueError:
            given = None
        if not isinstance(given, dict):
            raise Mistake("The server did not understand what the page sent.")
        loaded, company = companies(db), given.get("company")
        if name == "companies":
            return 200, {"companies": loaded, "id": person, "name": called or person}
        if not isinstance(company, str) or company not in loaded:
            raise Mistake("There is no such company. If it is new, run: uv run python load.py", "company")
        who = people.employee(db, company, person, called or person)
        if not who.active:
            raise NotAllowed(f"Your access is not active. {people.ASK}")
        if _outside(who, name):
            raise NotAllowed(people.NO)
        return 200, CALLS[name](db, company, who, given)
    except (Mistake, NotAllowed, NotSignedIn, Changed) as error:
        more = {k: getattr(error, k, None) for k in ("field", "now", "missing")}
        said = people.refused(db, company, person, str(error)) if isinstance(error, NotAllowed) else str(error)
        return error.status, {"error": said, **{k: v for k, v in more.items() if v}}
    except Exception:
        traceback.print_exc()
        return 500, {"error": "Something failed in the server. Try again. The details are in the window where it runs."}
