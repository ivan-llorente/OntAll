"""The page of the backend services: what each one publishes of itself, the cards that come out of it, what people have to say, which product sees each thing and what a new version touches.
Whoever answers or opens something does not sign it. Nothing counts until it is signed, and what is signed does not change when the service does."""
import datetime

from assistant import loading
from assistant.knowledge import Company
from assistant.loading import check
from backends import comparing, contract, proposing
from backends.store import Store, operations
from flows import cards as flow_cards
from flows.asking import dead_ends
from flows.systems import Systems

from . import flows, people, reviewing
from .errors import Changed, Mistake, NotAllowed

ENDED = ("finished", "closed")
MARKS = {"concept": "Concept", "topic": "Topic", "article": "Answer", "policy": "Rule", "action": "Step"}


class Desk:
    def __init__(self, db, company, who):
        self.db, self.company, self.who, self.store = db, company, who, Store(db, company)
        row = db.one("select id from release where company = %s and active", company)
        self.published = Company(db, company, row["id"])
        self.model = check.read(loading.FOLDER / "model.yaml")      # that of the program: the release may be from before there were products
        self.cards = loading.cards_of(db, row["id"])[1]
        self.staff = people.staff(db, company)
        self.names = {p.id: p.name for p in self.staff}

    def rows(self, backend):
        rows = self.store.all(backend) if isinstance(backend, str) else []
        if not rows:
            raise Mistake("There is no such service.")
        return rows

    def looks(self, department):
        """Why this person looks at the new versions of the services of a department, as the cards of the company say, or nothing."""
        return reviewing.Reviewing(self.cards, self.staff).of("new-version", department).get(self.who.id)

    def answers(self, department):
        """Whether they may say what the service does not say. Signing it is something else."""
        return _may_answer(self.who, department) or bool(self.looks(department))

    def read(self, row):
        return contract.read(self.company, row["backend"], row["version"])


def _may_answer(who, department):
    return people.may(who, "handle_case", department) or people.may(who, "propose", department) or any(people.may(who, "handle_case", department, m) for p in who.permissions for m in p["markets"])


def _signed(cards):
    return [(kind, card) for kind, card in cards or []]


def _before(rows, row):
    """The version whose cards count now, if it is not this one."""
    return next((r for r in rows if r["state"] == "signed" and r["version"] != row["version"]), None)


def _missing(desk, c, row, before):
    """Why it cannot be signed yet: what people have not said, what would tell customers what they must not know, and what is not right with the rest of the company."""
    broken = contract.problems(c, desk.cards)
    if broken:
        return broken
    found = proposing.missing(c, row["answers"], row["products"], desk.published.info["markets"] and desk.published.languages["languages"])
    if before:
        for question, (was, now) in comparing.stale(desk.read(before), c).items():
            if "assistant" in row["products"].get(contract.slug(question), []):
                found.append(f"“{question}” still says {was:,}, and the rule of the service is now {now:,}. Until its team corrects it, do not open it to OntAll Assistant.")
    return found or _wrong(desk, c, row, before)


def _new(desk, c, row):
    return proposing.with_products(c, proposing.pieces(c, row["answers"], datetime.date.today()), row["products"], bool(desk.cards.get("topic")))


def _wrong(desk, c, row, before):
    """What the checks of the cards say of them, with the rest of the company: what the assistant would have, and the flows."""
    cards, others = _new(desk, c, row), [x for r in desk.store.signed() if r["backend"] != row["backend"] for x in _signed(r["cards"])]
    known = {o for r in desk.store.signed() for o in operations(desk.read(r))} | operations(c).keys() | Systems.KNOWN
    errors = [f"{kind} {card['id']}: the company already has one" for kind, card in cards if card["id"] in desk.cards[kind]]
    for market in desk.published.info["markets"]:
        errors += check.check_cards(desk.model, check.in_market(proposing.together(desk.model, desk.cards, cards, "assistant"), market))
    if not errors and flow_cards.there(desk.company):
        try:
            flow_cards.together(desk.company, desk.published, known, [*others, *cards])
        except ValueError as error:
            errors += str(error).split("\n")[1:]
    return list(dict.fromkeys(errors))


# ---- What each product sees

def _assistant(desk, c, row):
    """The rows that the assistant of a customer would read, made by the same code that writes them when something is published. What is not here, its model cannot say."""
    cards = _new(desk, c, row)
    ids = {(kind, card["id"]) for kind, card in cards}
    market = next(iter(desk.published.info["markets"]))
    return [{"kind": MARKS.get(kind, kind), "id": key, "fields": [{"name": f.replace("_", " "), "says": _plain(v)} for f, v in body.obj.items()]}
            for _, _, kind, key, _, _, _, body, *_ in loading.seen(desk.model, proposing.together(desk.model, desk.cards, cards, "assistant"), market, "customer") if (kind, key) in ids]


def _plain(v):
    if isinstance(v, list):
        return ", ".join(f"{x['verb']} {x['to']}" if isinstance(x, dict) else str(x) for x in v)
    return str(v)


def _flows(desk, c, row):
    """The flow as OntAll Flows shows it, and the situations that would still stop it."""
    cards = [(kind, card) for kind, card in _new(desk, c, row) if check.of_product(card, "flows")]
    flow = next((card for kind, card in cards if "goal" in card), None)
    if not flow or not flow_cards.there(desk.company):
        return None
    try:
        model, all_ = flow_cards.together(desk.company, desk.published, {*Systems.KNOWN, *operations(c)}, cards)
    except ValueError:      # `missing` already says why
        return None
    seen = flows.Desk(desk.db, desk.company, desk.who)
    seen.model, seen.cards = model, all_
    market = seen.settings["market"]
    return {**flows.card(seen, flow["id"], market), "country": seen.markets[market], **dead_ends(model, all_, flow["id"], market, *seen.staff(c.department, market))}


def _sdlc(c):
    """What the team of the service wrote, whole."""
    return {"operations": [{"id": o["id"], "how": o["how"], "does": o["name"], "takes": o["takes"], "answers": sorted(o["answers"])} for o in c.operations.values()],
            "events": [{"name": e["event"], "topic": e["topic"], "carries": e["carries"]} for e in c.events.values()], "fields": [{"name": k, "type": v} for k, v in c.domain["fields"].items()],
            "terms": [{"name": t["term"], "means": t["means"], "technical": bool(t.get("technical"))} for t in c.terms], "decisions": [{"file": d["file"], "title": d["title"], "text": d["text"]} for d in c.decisions]}


def _back(c, flow):
    """What goes back to the team of the service, for its next version: what the work of operations has found that nobody has written."""
    return [{"says": f"“{i['says']}”: the service checks it, but nothing in its artifacts says with which datum. OntAll only finds out when the service refuses.", "from": "domain.yaml"} for i in c.domain["invariants"] if "when" not in i] + \
           [{"says": f"{q['says']} Nobody has written what is done then.", "from": f"The step “{q['step']}”" if q["step"] else "The flow"} for q in (flow or {}).get("questions", [])]


# ---- The calls

def get_list(db, company, who, given):
    """The services that publish their artifacts, with the version that each one runs and the one whose cards count."""
    people.need_somewhere(who, "read")
    desk, found = Desk(db, company, who), []
    for backend in contract.all_of(company):
        if rows := desk.store.all(backend):
            c, signed = desk.read(rows[-1]), next((r["version"] for r in rows if r["state"] == "signed"), None)
            found.append({"id": backend, "name": c.name, "team": c.team, "runs": rows[-1]["version"], "signed": signed})
    return {"backends": found}


def _view(desk, backend, version=None):
    rows = desk.rows(backend)
    row = next((r for r in rows if r["version"] == version), rows[-1])
    c, before, who = desk.read(row), _before(rows, row) if row["state"] == "arrived" else None, desk.who
    missing, waiting = _missing(desk, c, row, before) if row["state"] == "arrived" else [], row["state"] == "arrived"
    broken = contract.problems(c, desk.cards)      # nothing can come out of artifacts that contradict each other: the page only says why
    flow = None if broken else _flows(desk, c, row)
    all_, sign = [] if broken else proposing.pieces(c, row["answers"]), people.may(who, "sign_as_owner", c.department)
    open_cases = desk.db.one("select count(*) as n from flow_case where company = %s and flow = %s and not state = any(%s)", desk.company, f"{c.concept}-case", list(ENDED))["n"]
    return {"id": backend, "name": c.name, "team": c.team, "department": desk.cards["department"][c.department]["name"], "version": c.version, "state": row["state"], "runs": rows[-1]["version"], "next": desk.store.next(backend),
            "versions": [{"version": r["version"], "state": r["state"]} for r in rows], "signed_by": desk.names.get(row["signed_by"], row["signed_by"]), "signed_at": row["signed_at"] and row["signed_at"].isoformat(),
            "pieces": [{"id": p["id"], "kind": p["kind"], "is": proposing.KINDS[p["kind"]], "name": p["name"], "says": p["says"], "sources": p["sources"], "products": row["products"].get(p["id"], []), "suggested": proposing.SUGGESTED[p["kind"]]} for p in all_],
            "questions": [{**q, "answer": row["answers"].get(q["id"])} for q in ([] if broken else proposing.questions(c))], "missing": missing,
            "sees": {"assistant": [] if broken else _assistant(desk, c, row), "flows": flow, "sdlc": _sdlc(c)}, "back": _back(c, flow),
            "changes": None if broken or not before else {"from": before["version"], "cases": open_cases, "all": comparing.changes(desk.read(before), c, _signed(before["cards"]))},
            "may": {"answer": waiting and desk.answers(c.department), "sign": waiting and sign and who.id not in row["written_by"], "wrote": who.id in row["written_by"], "arrive": _may_answer(who, c.department) or sign},
            "written_by": [desk.names.get(x, x) for x in row["written_by"]], "flow": f"{c.concept}-case" if row["state"] == "signed" and flow else None}


def get(db, company, who, given):
    """A version of a service: its cards with what proves each one, the questions, who sees what, and what it touches of what was signed."""
    people.need_somewhere(who, "read")
    return _view(Desk(db, company, who), given.get("backend"), given.get("version"))


def _waiting(row):
    if not row or row["state"] != "arrived":
        raise Changed("This version is no longer waiting for a signature. Look at it again.")


def save(db, company, who, given):
    """Answers what the service does not say, and opens or closes each piece to a product. Whoever does it does not sign it."""
    desk = Desk(db, company, who)
    row = desk.rows(given.get("backend"))[-1]
    c = desk.read(row)
    if not desk.answers(c.department):
        raise NotAllowed(people.NO)
    if given.get("version") != row["version"]:
        raise Changed("A newer version has arrived. Look at it again.")
    answers, products = given.get("answers"), given.get("products")
    if not isinstance(answers, dict) or not isinstance(products, dict):
        raise Mistake("The server did not understand what the page sent.")

    def work(_, row):
        _waiting(row)
        ids = {p["id"] for p in proposing.pieces(c, {})}
        return {"answers": proposing.answered(c, answers), "products": {k: [x for x in proposing.CHOSEN if x in v] for k, v in products.items() if k in ids and isinstance(v, list)}}
    desk.store.change(row["backend"], row["version"], who.id, work)
    return _view(desk, row["backend"])


def sign(db, company, who, given):
    """The cards of a version count from now on in OntAll Flows. Who signs is responsible for the department, and has not answered or opened anything in it."""
    desk = Desk(db, company, who)
    rows = desk.rows(given.get("backend"))
    row, c = rows[-1], desk.read(rows[-1])
    people.need(who, "sign_as_owner", c.department)

    def work(tx, now):
        _waiting(now)
        if given.get("version") != now["version"] or given.get("answers") != now["answers"] or given.get("products") != now["products"]:
            raise Changed("Somebody has changed it since you opened it. Look at it again.")
        if who.id in now["written_by"]:
            raise NotAllowed("You have answered or opened something in it, so somebody else has to sign it.")
        if missing := _missing(desk, c, now, _before(rows, now)):
            raise Mistake(missing[0])
        people.note(tx, company, who, "signed the cards of a service", "backend", f"{c.name} {c.version}")
        return _new(desk, c, now)
    desk.store.sign(row["backend"], row["version"], who.id, work)
    return _view(desk, row["backend"])


def arrive(db, company, who, given):
    """Only in the simulation: the service publishes its next version, and it is the one that runs from now on."""
    desk = Desk(db, company, who)
    c = desk.read(desk.rows(given.get("backend"))[-1])
    if not _may_answer(who, c.department) and not people.may(who, "sign_as_owner", c.department):
        raise NotAllowed(people.NO)
    if not desk.store.arrive(c.id):
        raise Mistake("The service has no later version.")
    return _view(desk, c.id)


def arrived(db, company, who):
    """For the inbox: the services that run a version whose cards nobody has signed, for whoever looks at it."""
    if not contract.all_of(company):
        return
    desk = Desk(db, company, who)
    for backend in contract.all_of(company):
        rows = desk.store.all(backend)
        if rows and rows[-1]["state"] == "arrived" and (why := desk.looks((c := desk.read(rows[-1])).department)):
            before = _before(rows, rows[-1])
            yield {"what": "version", "backend": backend, "version": c.version, "before": before and before["version"], "title": c.name, "team": desk.cards["department"][c.department]["name"], "at": rows[-1]["at"].isoformat(), "because": why.shown(),
                   "wrote": who.id in rows[-1]["written_by"], "kinds": [], "markets": list(desk.published.info["markets"]), "can_draft": False}


CALLS = {"backends_list": get_list, "backends_get": get, "backends_save": save, "backends_sign": sign, "backends_arrive": arrive}
