"""The pages of OntAll Flows: which flows there are, how to start one, its cases, and what each person can do in them.
Who may see a case and act in it is said by the permissions of the console; what they may do in it, by the gate."""
import functools

from assistant.knowledge import Company
from assistant.loading import check
from backends import contract, store
from flows import cards, reading
from flows.asking import dead_ends
from flows.planning import PERSON_DECIDES, PROGRAM, Case
from flows.running import Refused, Runner
from flows.store import Store
from flows.systems import DELICATE, Systems

from . import people, reviewing
from .errors import Changed, Mistake, NotAllowed

STATES = {"working": "Going on", "person": "Waits for a person", "signature": "Waits for a signature", "identity": "Waits for the customer to prove who they are", "waiting": "Waits for an answer", "stuck": "Needs help", "finished": "Finished", "closed": "Closed by hand"}
WHY = {"rules": "No rule lets anybody go on", "who": "Nobody knows who the customer is", "read": "Something is not in the text", "identity": "The code was wrong too many times", "system": "A system did not answer"}      # why it is stuck
STARTS = {"operator": "Somebody of the team, for a customer", "customer": "The customer, by email", "schedule": "By itself, on a date"}


@functools.lru_cache(maxsize=8)
def _cards(db, company, release, services):
    """`services`: which version of each service is signed. When it changes, the cards are put together again."""
    published, signed = Company(db, company, release), store.Store(db, company).signed()
    known = {o for r in signed for o in store.operations(contract.read(company, r["backend"], r["version"]))}
    return *cards.together(company, published, {*Systems.KNOWN, *known}, [(kind, card) for r in signed for kind, card in r["cards"]]), {k: m["name"] for k, m in published.info["markets"].items()}


class Desk:
    """What a call needs, for the person who asks."""

    def __init__(self, db, company, who):
        self.db, self.company, self.who = db, company, who
        self.there = cards.there(company)
        if not self.there:
            return
        row = db.one("select id from release where company = %s and active", company)
        services = store.Store(db, company)
        self.model, self.cards, self.markets = _cards(db, company, row["id"], tuple((r["backend"], r["version"], r["signed_at"]) for r in services.signed()))
        self.flows, self.settings = cards.flows(self.cards), cards.settings(company)
        self.staff_all = people.staff(db, company)
        self.names = {p.id: p.name for p in self.staff_all}
        self.store = Store(db, company)
        self.runner = Runner(self.store, self.model, self.cards, self.staff, Systems(self.store, services.running()), reading.read, self.settings["market"])

    def staff(self, department, market):
        """Who may act in the cases of a team in a country, with what the rules may read of them, and who may sign there."""
        bodies = {r["id"]: r["body"] for r in self.db.all("select id, body from human_agent where space = %s", self.company)}
        able = [p for p in self.staff_all if p.active and p.human_agent in bodies and people.may(p, "handle_case", department, market)]
        found = {PROGRAM: {**self.settings["program"], "id": PROGRAM, "name": "The program", "kind": "program", "department": department, "market": market}}
        found |= {p.id: {"pay_limit": 0, **bodies[p.human_agent], "id": p.id, "name": p.name, "kind": "person"} for p in able}
        return found, [p.id for p in able if people.may(p, "sign_second", department, market)]

    def sees(self, flow, market):
        return people.may(self.who, "handle_case", self.cards["concept"][flow]["_dep"], market)

    def looks(self, row):
        """Why this person looks at a case that cannot go on, as the cards of the company say, or nothing."""
        if row["state"] != "stuck" or row["flow"] not in self.flows:
            return None
        return reviewing.Reviewing(self.cards, self.staff_all).of("stuck-case", self.cards["concept"][row["flow"]]["_dep"], [row["market"]]).get(self.who.id)

    def row(self, id):
        """A case of theirs or, while it cannot go on, one that they look at."""
        found = self.store.get(str(id))
        if not found or found[0]["flow"] not in self.flows or not (self.sees(found[0]["flow"], found[0]["market"]) or self.looks(found[0])):
            raise Mistake("There is no such case, or it is of another team.")
        return found


FOR_WHO_LOOKS = ("get", "identify", "fill", "again", "close")      # with these somebody helps a case that cannot go on, also without attending cases: `Desk.row` says which


def call(f):
    """What was not done because of a rule, or because somebody was faster, is said to the person as it is."""
    @functools.wraps(f)
    def inside(db, company, who, given):
        if f.__name__ not in FOR_WHO_LOOKS:
            people.need_somewhere(who, "handle_case")
        desk = Desk(db, company, who)
        if not desk.there and f is not get_list.__wrapped__:
            raise Mistake("This company has no flows.")
        try:
            return f(desk, given)
        except Refused as error:
            raise (Changed if str(error).startswith("Somebody has already") else Mistake)(str(error)) from None
    return inside


# ---- The list

def _says(c):
    """A condition in words that a person can read."""
    left, op, right = c
    words = {"=": "is", "!=": "is not", "<=": "is at most", ">=": "is at least", ">": "is more than", "in": "is"}
    right = " or ".join(filter(None, [", ".join(map(str, right[:-1])), str(right[-1])])) if isinstance(right, list) else "yes" if right is True else "no" if right is False else str(right).replace(".", " ").replace("_", " ") if isinstance(right, str) else "known" if right is None and op == "!=" else "not known" if right is None else right
    return f"{left.partition('.')[2].replace('_', ' ')} of the {left.partition('.')[0].replace('-case', '').replace('-', ' ')} {'is' if c[2] is None else words[op]} {right}"


def _when(action, field, level):
    """Always, never or when: for the proof and for the second signature."""
    x = action.get(field)
    if x is None:
        return "Only if nobody of the team vouches for them" if field == "proof" and level["verification"] != "none" else "Never"
    return "Always" if x is True else "Never" if x is False else f"If the {_says(x)}"


def _loose(a, flow, set_by):
    """Whether what changes something outside waits for no other step and no rule. What nobody has written is skipped, so it is shown."""
    waits_for = {c[0].partition(".")[2] for c in a["conditions"] if c[0].startswith(f"{flow}.") and not (c[1] == "=" and c[2] is None)}
    return a["uses"] in DELICATE and not a["policies"] and not any(set_by.get(x, set()) - {a["id"]} for x in waits_for)


def _place(action, set_by, actions, seen=()):
    """How many steps have to come before this one at least, by what it needs that others leave."""
    before = [b for c in action["conditions"] if c[2] is not None or c[1] != "=" for b in set_by.get(c[0].partition(".")[2], ()) if b not in (action["id"], *seen) and c[0].startswith(f"{action['target']}.")]
    return 1 + max((_place(actions[b], set_by, actions, (*seen, action["id"])) for b in before), default=0)


def card(desk, id, market):
    """What the cards of a flow say, step by step. The same as what the gate reads."""
    here = check.in_market(desk.cards, market)
    flow, rows, set_by = here["concept"][id], [], {}
    for a in here["action"].values():
        for x in a.get("sets", {}) if a["target"] == id else ():
            set_by.setdefault(x, set()).add(a["id"])
    for a in (a for a in here["action"].values() if a["target"] == id):
        rules = [here["policy"][p] for p in a["policies"]]
        rows.append({"id": a["id"], "name": a["name"], "effect": a["effect"], "place": _place(a, set_by, here["action"]), "needs": [_says(c) for c in a["conditions"] if c[1:] != ["=", None]],      # that it is not done yet goes without saying
                     "rules": [{"id": p["id"], "says": p["rule"], "shared": any(p["id"] in x["policies"] and "uses" not in x for x in here["action"].values())} for p in rules],
                     "proof": _when(a, "proof", desk.model["levels"][a["level"]]), "signature": _when(a, "second_signature", None), "actor": "model" if a["uses"] == "model.read" else "person" if a["uses"] == PERSON_DECIDES else "code", "loose": _loose(a, id, set_by), "anyway": a.get("anyway") is True})
    return {"id": id, "name": flow["name"], "definition": flow["definition"], "team": here["department"][flow["_dep"]]["name"], "goal": [f"it is {c[0].partition('.')[2].replace('_', ' ')}" if c[1:] == ["=", True] else f"the {_says(c)}" for c in flow["goal"]], "customer": list(flow["starts"]) != ["schedule"], "steps": sorted(rows, key=lambda r: r["place"])}


def _begin(desk, id):
    """What has to be said to start one."""
    flow = desk.flows[id]
    return {"id": id, "name": flow["name"], "definition": flow["definition"], "team": desk.cards["department"][flow["_dep"]]["name"],
            "starts": [{"id": s, "name": STARTS[s], "asks": [{"id": f, "name": n, "about": f in (flow.get("about") or []), "long": f in ("message", "invoice", "what")} for f, n in asks.items()]} for s, asks in flow["starts"].items()],
            "examples": desk.settings.get("examples", {}).get(id, [])}


def _short(desk, row, customers):
    case = desk.flows[row["flow"]]
    return {"id": row["id"], "number": row["id"][:6].upper(), "name": case["name"], "customer": customers[row["customer"]]["name"] if row["customer"] in customers else None, "country": desk.markets[row["market"]],
            "state": row["state"], "says": STATES[row["state"]], "yours": _yours(desk, row), "changed": row["changed"].isoformat()}


def _yours(desk, row):
    return row["state"] in ("person", "signature") and desk.who.id in row["now"].get("who", []) or bool(desk.looks(row))


def get_list(desk, given):
    """The flows that this person may start and their cases, with those that wait for them first. A case whose days have passed goes on."""
    if not desk.there:
        return {"flows": [], "cases": [], "customers": [], "model": reading.ready()}
    desk.runner.overdue()
    customers = desk.store.customers()
    mine = [id for id in desk.flows if any(desk.sees(id, m) for m in desk.markets)]
    rows = [r for r in desk.store.all() if r["flow"] in mine and desk.sees(r["flow"], r["market"])]
    markets = [m for m in desk.markets if any(desk.sees(id, m) for id in mine)]
    return {"flows": [_begin(desk, id) for id in mine], "cases": sorted((_short(desk, r, customers) for r in rows), key=lambda x: not x["yours"]), "model": reading.ready(),
            "customers": [{"id": id, "name": x["name"], "country": desk.markets[x["market"]], "things": {kind: [{"id": k, "says": _thing(b)} for k, b in group.items()] for kind, group in desk.store.world(id).items() if kind != "customer"}}
                          for id, x in customers.items() if x["market"] in markets]}


def _thing(body):
    return ", ".join(f"{k.replace('_', ' ')} {v}" for k, v in body.items() if k != "owner" and isinstance(v, (int, float, str)))


def get_cards(desk, given):
    """A flow as its cards say it in a country, drawn as a way, and what they leave without a way out: the questions for operations."""
    id = given.get("flow")
    country = given.get("country") or next((m for m in desk.markets if id in desk.flows and desk.sees(id, m)), None)
    if id not in desk.flows or country not in desk.markets or not desk.sees(id, country):
        raise Mistake("There is no such flow, or it is of another team.")
    return {**card(desk, id, country), "country": country, "countries": [{"id": m, "name": n} for m, n in desk.markets.items() if desk.sees(id, m)], **dead_ends(desk.model, desk.cards, id, country, *desk.staff(desk.cards["concept"][id]["_dep"], country))}


# ---- One case

def get(desk, given):
    """A case: what is known, what has happened, what it waits for, and the way that is left, worked out from the cards."""
    return _show(desk, desk.row(given.get("case")))


def _show(desk, found):
    row, steps, effects = found
    customers, now = desk.store.customers(), row["now"]
    planner = desk.runner.planner(Case(row["id"], row["flow"], row["market"], row["facts"], row["customer"], row["verification"], row["took_part"]))
    actions, ended = planner.cards["action"], row["state"] in ("finished", "closed")
    way = [] if ended or row["state"] == "stuck" else planner.plan() or []
    named = lambda ids: [desk.names.get(x, "The program") for x in ids]      # noqa: E731
    waits = {"why": now.get("why"), "says": now.get("says", []), "fields": [{"id": k, "says": x["says"]} for k, x in now.get("fields", {}).items()], "until": now.get("until"), "left": now.get("left")}
    if row["state"] in ("person", "signature", "waiting"):
        a = actions[now["action"]]
        asked = (a.get("wait") or {}).get("answers")
        waits |= {"action": a["id"], "name": a["name"], "effect": a["effect"], "choices": asked or a.get("choices") or [], "who": named(now.get("who", [])), "choice": now.get("choice"), "by": named([now["by"]])[0] if now.get("by") else None,
                  "rules": [actions_rule["rule"] for p in a["policies"] if (actions_rule := planner.cards["policy"][p])], "why_not": _why_not(desk, planner, a, row)}
    about = {kind: planner.world.get(kind, {}).get(row["facts"].get(kind)) for kind in planner.concept.get("about") or []}
    return {**_short(desk, row, customers), "team": planner.cards["department"][planner.concept["_dep"]]["name"], "definition": planner.concept["definition"], "started": STARTS[row["started_by"]], "customer_id": row["customer"],
            "internal": "schedule" in planner.concept["starts"], "verification": row["verification"], "waits": waits, "simulated": [{"operation": e["operation"], "told": [{"name": k, "says": str(v)} for k, v in e["told"].items() if v is not None], "at": e["at"].isoformat()} for e in effects],
            "facts": [{"name": k.replace("_", " ").replace("-", " "), "says": desk.names.get(v, v) if k == "registered_by" else _thing(about[k]) if about.get(k) else "yes" if v is True else str(v)} for k in planner.concept["data"] if k != "owner" and (v := row["facts"].get(k)) is not None],
            "done": [{"actor": s["actor"], "by": desk.names.get(s["by"], s["by"]), "says": s["says"], "at": s["at"].isoformat()} for s in steps],
            "way": [{"name": s.action["name"] if s.action else "The customer proves who they are", "actor": "data" if not s.action else "model" if s.action["uses"] == "model.read" else "code" if s.who == PROGRAM else "person", "signature": s.signature, "maybe": s.maybe} for s in way],
            "customers": [{"id": k, "name": x["name"]} for k, x in customers.items() if desk.sees(row["flow"], x["market"]) or desk.looks({**row, "market": x["market"]})] if now.get("why") == "who" else []}


def _why_not(desk, planner, action, row):
    """Why this person may not do the step that waits, in the words of the rule."""
    if row["state"] == "signature":
        return None if desk.who.id in planner.may_sign(row["now"]["by"]) else "It has to be somebody else of the team, who may sign and has not taken part in this case."
    if row["state"] != "person" or desk.who.id in row["now"]["who"]:
        return None
    if desk.who.id not in planner.staff:
        return "You are not in the team that does this."
    _, rule = planner.asks(action, desk.who.id)
    return planner.cards["policy"][rule]["if_fails"] if rule in planner.cards["policy"] else "The rules do not let you do this step."


def _after(desk, id):
    """How it is after what this person did, although it is not theirs to look at any more."""
    return _show(desk, desk.store.get(id))


def start(desk, given):
    """Begins a case. In the simulation, whoever may attend them also says what the customer writes or what comes on its date."""
    flow, starter, customer = given.get("flow"), given.get("as"), given.get("customer") or None
    if flow not in desk.flows:
        raise Mistake("There is no such flow.")
    if not desk.sees(flow, desk.store.customers().get(customer, {}).get("market") or desk.settings["market"]):
        raise NotAllowed("You do not attend this flow in that country.")
    return {"id": desk.runner.start(flow, starter, desk.who.id, customer, given.get("said") if isinstance(given.get("said"), dict) else {})}


def do(desk, given):
    """The step that waits for a person. The gate is asked again now."""
    id = desk.row(given.get("case"))[0]["id"]
    desk.runner.do(id, desk.who.id, given.get("action"), given.get("choice"))
    return _after(desk, id)


def sign(desk, given):
    """The second signature: somebody else says yes or no."""
    row = desk.row(given.get("case"))[0]
    people.need(desk.who, "sign_second", desk.cards["concept"][row["flow"]]["_dep"], row["market"])
    desk.runner.sign(row["id"], desk.who.id, given.get("yes") is True)
    return _after(desk, row["id"])


def prove(desk, given):
    """The code that the customer says. In the simulation it is seen among what the systems did."""
    id = desk.row(given.get("case"))[0]["id"]
    desk.runner.prove(id, given.get("code"))
    return _after(desk, id)


def identify(desk, given):
    """Whose message it is, when it came from an address that nobody knows."""
    id = desk.row(given.get("case"))[0]["id"]
    desk.runner.identify(id, desk.who.id, given.get("customer"))
    return _after(desk, id)


def fill(desk, given):
    """What the model did not find in the text."""
    id = desk.row(given.get("case"))[0]["id"]
    desk.runner.fill(id, desk.who.id, given.get("values") if isinstance(given.get("values"), dict) else {})
    return _after(desk, id)


def answered(desk, given):
    """Only in the simulation: whoever was asked answers, or the days pass."""
    id = desk.row(given.get("case"))[0]["id"]
    desk.runner.answered(id, given.get("yes") is True, given.get("says"))
    return _after(desk, id)


def again(desk, given):
    """Tries once more, after a system that did not answer or a rule that somebody has changed."""
    id = desk.row(given.get("case"))[0]["id"]
    desk.runner.again(id)
    return _after(desk, id)


def close(desk, given):
    """Ends a case by hand, with what was done outside."""
    id = desk.row(given.get("case"))[0]["id"]
    desk.runner.close(id, desk.who.id, given.get("why"))
    return _after(desk, id)


def stuck(db, company, who):
    """For the inbox: the cases that cannot go on and that this person looks at."""
    desk = Desk(db, company, who)
    if not desk.there:
        return
    customers = None
    for row in desk.store.all():
        if why := desk.looks(row):
            customers = desk.store.customers() if customers is None else customers
            x = _short(desk, row, customers)
            says = [f"{s['action']}: {s['says']}" if s["action"] else s["says"] for s in row["now"].get("says", [])]
            yield {"what": "flow", "case": x["id"], "number": x["number"], "title": x["name"], "customer": x["customer"], "country": x["country"], "team": desk.cards["department"][desk.flows[row["flow"]]["_dep"]]["name"], "why": WHY[row["now"]["why"]], "says": says,
                   "at": x["changed"], "because": why.shown(), "kinds": [], "markets": [row["market"]], "can_draft": False}


get_list = call(get_list)
CALLS = {"flows_list": get_list, **{f"flows_{name}": call(f) for name, f in {"get": get, "cards": get_cards, "start": start, "do": do, "sign": sign, "prove": prove, "identify": identify, "fill": fill, "answered": answered, "again": again, "close": close}.items()}}
