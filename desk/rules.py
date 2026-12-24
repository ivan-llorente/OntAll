"""What a rule asks for, for its editor: which data its conditions can read, how a condition is said in words, whether a change widens or restricts
what is allowed, and whether what it says, what the code checks and what the customer hears tell the same. It is all worked out by code, without a model."""
import re

from assistant.changes import number as written
from assistant.settings import same

from . import risk
from .content import title
from .errors import Mistake
from .people import listed

EDITED = ("policy", "action")
FIELDS = {"policy": ("rule", "checks", "if_fails", "source"), "action": ("conditions", "level", "policies", "say_if_not", "source")}      # what the editor writes, in its order
CHECKS = {"policy": "checks", "action": "conditions"}
HEARS = {"policy": "if_fails", "action": "say_if_not"}
WIDENS, RESTRICTS, MIXED, SAME = "widens", "restricts", "mixed", "same"
WAYS = {WIDENS: "It widens what is allowed", RESTRICTS: "It restricts what is allowed", MIXED: "It widens some of what is allowed and restricts some, or code cannot compare it. It counts as widening", SAME: "It does not change what is allowed"}
NEVER = ("owner", "customer")                  # who it is, which the gate checks by itself
MOST = 20                                      # conditions in a rule
ONLY = {"number": ["=", "!=", "<=", ">="], "yesno": ["="], "choice": ["=", "!=", "in"], "text": ["=", "!=", "in"]}
ODD = "The server did not understand what the page sent."

# Terms that two people understand in two ways, unless the text says which one it is: (the term, how to find it, how to know that it is defined, what to ask)
UNDEFINED = [
    ("a year", r"\b(?:a|an|per|each|every|one|this|in the) year\b|\byearly\b|\bannual(?:ly)?\b", r"\bcalendar year|\b(?:twelve|12) months\b|\b365 days\b|\brolling\b|\bfrom 1 january\b", "Say whether it is a calendar year or the last twelve months"),
    ("a month", r"\b(?:a|per|each|every|one|this|in the) month\b|\bmonthly\b", r"\bcalendar month|\b30 days\b|\brolling\b", "Say whether it is a calendar month or the last 30 days"),
    ("income", r"\bincome\b", r"\b(?:net|gross|taxable) (?:\w+ )?income\b|\bincome (?:before|after) tax", "Say whether it is before or after tax"),
    ("recently", r"\brecent(?:ly)?\b", r"$^", "Say in how many days")]


# ---- The data that a rule can read

def users(cards, policy):
    """The actions that use a policy, in any country."""
    return [a for a in cards["action"].values() if any(policy in (part.get("policies") or []) for part in (a, *a.get("by_market", {}).values()))]


def _places(documents, cards, kind, card):
    """The data that every action that uses the rule has, by where they are read: {"loan": {"state", ...}}."""
    model = documents["model"]

    def of(action):
        found = {"conversation": set(model["conversation"]), "parameter": set(action["parameters"])}
        if action.get("only") == "agent":
            found["agent"] = set(model["agent"])
        for c in {"customer", action["target"]}:
            concept = cards["concept"][c]
            found[c] = set(concept["data"]) | ({"state"} if concept.get("states") else set())
        return found
    all_ = [of(a) for a in ([card] if kind == "action" else users(cards, card["id"]))]
    if not all_:      # nothing uses it yet: what is always there
        return {"conversation": set(model["conversation"]), "customer": of({"parameters": {}, "target": "customer"})["customer"]}
    return {p: both for p in all_[0] if (both := set.intersection(*(x.get(p, set()) for x in all_)))}


def _type(documents, cards, actions, datum, seen):
    """What values it can have: {"type": number, yesno, choice or text, "choices"}. The cards only name the data of a concept, so for those it is what the company's systems give."""
    model, info, languages = documents["model"], documents["company"], documents["languages"]["languages"]
    origin, _, field = datum.partition(".")
    fixed = {"conversation.verification": [("none", "none"), ("basic", "signed in"), ("strong", "proved")], "conversation.language": list(languages.items()), "agent.department": [(d["id"], d["name"]) for d in cards["department"].values()],
             "customer.market": (countries := [(m, x["name"]) for m, x in info["markets"].items()]), "agent.market": countries}.get(datum)
    if field == "state" and origin in cards["concept"]:
        fixed = [(s, s) for s in cards["concept"][origin]["states"]]
    if fixed:
        return {"type": "choice", "choices": [{"id": k, "name": name} for k, name in fixed]}
    if datum == "conversation.confirmed":
        return {"type": "yesno"}
    if origin == "parameter":
        return {"type": "number" if any(a["parameters"].get(field) in ("amount", "number") for a in actions) else "text"}
    values = seen.get(datum) or [v for group in ("policy", "action") for c in cards[group].values() for left, how, v in c.get(CHECKS[group], []) if left == datum and how != "in" and not isinstance(v, list)]
    first = next((v for v in values if v is not None), None)
    return {"type": "yesno" if isinstance(first, bool) else "number" if isinstance(first, (int, float)) else "text", **({} if datum in seen or origin == "agent" else {"unseen": True})}


def seen(db, company, concepts):
    """One value of each datum that the company's systems give, to know its type. They never leave the server."""
    found = {}
    for r in db.all("select kind, body from thing where space = %s and kind = any(%s) order by kind, id limit 500", company, list(concepts)):
        for k, v in r["body"].items():
            if v is not None:
                found.setdefault(f"{r['kind']}.{k}", [v])
    row = db.one("select body from human_agent where space = %s limit 1", company)
    return {**found, **{f"agent.{k}": [v] for k, v in (row["body"] if row else {}).items()}}


def data(db, company, documents, cards, kind, card):
    """What the conditions of the rule can read: {"loan.missed_instalments": {"name", "type", "choices", "how"}}."""
    places, actions = _places(documents, cards, kind, card), [card] if kind == "action" else users(cards, card["id"])
    values, all_ = seen(db, company, [p for p in places if p in cards["concept"]]), {}
    now = {x for part in (card, *card.get("by_market", {}).values()) for c in part.get(CHECKS[kind], []) for x in c[::2] if isinstance(x, str)}
    for origin in sorted(places, key=lambda p: (p in ("conversation", "agent"), p == "customer", p == "parameter", p)):
        for field in sorted(places[origin]):
            datum = f"{origin}.{field}"
            if field in NEVER and datum not in now:
                continue
            about = _type(documents, cards, actions, datum, values)
            all_[datum] = {"name": named(cards, datum), **about, "how": [x for x in documents["model"]["operators"] if x in ONLY[about["type"]]]}
    return all_


# ---- A condition in words

def _field(datum):
    return datum.partition(".")[2].replace("_", " ")


def _concept(cards, id):
    card = cards["concept"].get(id)
    return card["name"].lower() if card else id.replace("-", " ")


def named(cards, datum):
    """loan.missed_instalments: "missed instalments of the loan"."""
    origin, field = datum.partition(".")[0], _field(datum)
    whose = {"parameter": "that is asked for", "conversation": "in the conversation", "agent": "of the human agent"}.get(origin) or f"of the {_concept(cards, origin)}"
    return f"{field} {whose}"


def _several(field):
    return any(w.endswith("s") and not w.endswith("ss") and w not in ("this", "is", "has", "was", "status") for w in field.split())


def value(x):
    if isinstance(x, bool):
        return "yes" if x else "no"
    if isinstance(x, (int, float)):
        return written(x, "en")
    return listed([str(value(v)) for v in x]) if isinstance(x, list) and x else "nothing" if isinstance(x, list) else str(x)


def is_datum(cards, x):
    return isinstance(x, str) and "." in x and x.partition(".")[0] in {"parameter", "conversation", "agent", *cards["concept"]}


def in_words(cards, condition):
    """What a condition asks for: "the deferrals this year of the loan are at most 1"."""
    datum, how, x = condition
    origin, _, field = datum.partition(".")
    said = f"the {named(cards, x)}" if is_datum(cards, x) else " or ".join(str(value(v)) for v in x) if isinstance(x, list) else value(x)
    if field == "state":
        return f"the {_concept(cards, origin)} is {'not ' if how == '!=' else ''}{said}"
    if isinstance(x, bool):
        return f"the {named(cards, datum)} is {'on' if x is (how == '=') else 'off'}"
    verb = "are" if _several(_field(datum)) else "is"
    return f"the {named(cards, datum)} {verb} {dict(zip(('=', '!=', '<=', '>=', 'in'), ('', 'not ', 'at most ', 'at least ', ''), strict=True)).get(how, how + ' ')}{said}"


def sentence(cards, conditions):
    text = listed([in_words(cards, c) for c in conditions]) if conditions else ""
    return f"{text[0].upper()}{text[1:]}." if text else "Nothing is checked."


def changed(cards, was, now):
    """What changes in the conditions, in few words: "deferrals this year, from 0 to at most 1"."""
    sign = {"=": "", "!=": "not ", "<=": "at most ", ">=": "at least ", "in": "one of "}
    short = lambda c: f"{sign.get(c[1], c[1])}{named(cards, c[2]) if is_datum(cards, c[2]) else value(c[2])}"  # noqa: E731
    says, gone, new = [], [c for c in was if c not in now], [c for c in now if c not in was]
    for c in new:
        old = next((x for x in gone if x[0] == c[0]), None)
        if old:
            gone.remove(old)
        says.append(f"{_field(c[0])}, from {short(old)} to {short(c)}" if old else f"also {_field(c[0])}, {short(c)}")
    return listed(says + [f"without {_field(c[0])}" for c in gone]) if says or gone else ""


# ---- What the page sends, made into conditions

def conditions(offered, before, sent):
    """The conditions that the page sent, each one with a datum that exists, an operator of the model and a value of its type. Nothing else can be written."""
    if not isinstance(sent, list) or len(sent) > MOST:
        raise Mistake(ODD if not isinstance(sent, list) else f"A rule can have {MOST} conditions at most.", "checks")
    found = []
    for n, c in enumerate(sent, 1):
        if not isinstance(c, list) or len(c) != 3 or not isinstance(c[0], str) or not isinstance(c[1], str):
            raise Mistake(ODD, "checks")
        datum, how, x = c
        about = offered.get(datum)
        if not about:
            raise Mistake(f"Condition {n}: there is no datum “{datum}” that this rule can read.", "checks")
        if was := next((b for b in before if same(b, c)), None):      # as it was, whatever its form
            found += [was] if was not in found else []
            continue
        if how not in about["how"]:
            raise Mistake(f"Condition {n}: the {about['name']} cannot be compared like that.", "checks")
        kind, ids = about["type"], [x["id"] for x in about.get("choices", [])]
        if kind == "number" and isinstance(x, str) and offered.get(x, {}).get("type") == "number" and x != datum:
            c = [datum, how, x]      # against another datum: "at most the maximum limit of the card"
        elif kind == "number":
            if not isinstance(x, (int, float)) or isinstance(x, bool) or not -10**12 < x < 10**12:      # also refuses what is not a number
                raise Mistake(f"Condition {n}: write a number for the {about['name']}.", "checks")
            c = [datum, how, int(x) if float(x).is_integer() else x]
        elif kind == "yesno":
            if not isinstance(x, bool):
                raise Mistake(f"Condition {n}: say yes or no for the {about['name']}.", "checks")
        else:
            all_ = x if how == "in" else [x]
            if not isinstance(all_, list) or not all_ or not all(isinstance(v, str) and v.strip() and len(v) <= 200 and "\0" not in v for v in all_) or kind == "choice" and any(v not in ids for v in all_):
                raise Mistake(f"Condition {n}: choose a value for the {about['name']}.", "checks")
            all_ = list(dict.fromkeys(v.strip() for v in all_))
            if any(v.partition(".")[0] in {d.partition(".")[0] for d in offered} and "." in v for v in all_):      # the gate would take it for a datum
                raise Mistake(f"Condition {n}: “{listed(all_)}” looks like the name of a datum. Write it another way.", "checks")
            c = [datum, how, all_ if how == "in" else all_[0]]
        found += [c] if c not in found else []
    return found


# ---- Whether it widens or restricts

def _together(ways):
    ways = set(ways) - {SAME}
    return SAME if not ways else ways.pop() if len(ways) == 1 else MIXED


def compared(was, now):
    """Two lists of conditions."""
    tighter, looser = risk.as_strict(was, now), risk.as_strict(now, was)
    return SAME if tighter and looser else RESTRICTS if tighter else WIDENS if looser else MIXED


def _levels(model, was, now):
    """Two levels, by all that each one asks for."""
    def of(level):
        x = model["levels"][level]
        return [x["confirmation"], x["verification"] == "strong", *(["runs", "app", "person"].index(x[who]) for who in ("customer", "agent"))]
    a, b = of(was), of(now)
    more, less = any(y > x for x, y in zip(a, b, strict=True)), any(y < x for x, y in zip(a, b, strict=True))
    return MIXED if more and less else RESTRICTS if more else WIDENS if less else SAME


def _all_of(cards, market, action):
    """All the conditions of an action in a country: its own and those of its policies."""
    return [*action["conditions"], *(c for p in action["policies"] if (rule := risk.in_market(cards["policy"].get(p), market)) for c in rule["checks"])]


def way_in(documents, old, new, kind, id, market):
    """Whether a rule widens or restricts what is allowed in one country. `old` and `new`: the cards, all of them."""
    a, b = (risk.in_market(cards[kind].get(id), market) for cards in (old, new))
    if kind == "policy":      # where it does not exist, it asks for nothing
        return compared(a["checks"] if a else [], b["checks"] if b else [])
    if not a or not b:
        return SAME if not a and not b else RESTRICTS if a else WIDENS
    if any(a.get(f) != b.get(f) for f in ("target", "parameters", "effect")):
        return MIXED
    only = SAME if a.get("only") == b.get("only") else RESTRICTS if not a.get("only") else WIDENS if not b.get("only") else MIXED
    signature = lambda x: 2 if x is True else 1 if x else 0      # always, sometimes or never  # noqa: E731
    was, now = a.get("second_signature"), b.get("second_signature")
    signs = SAME if signature(was) == signature(now) == 0 or was == now else RESTRICTS if signature(now) > signature(was) else WIDENS if signature(now) < signature(was) else MIXED
    return _together([signs, compared(_all_of(old, market, a), _all_of(old if a["policies"] == b["policies"] else new, market, b)), _levels(documents["model"], a["level"], b["level"]), only])


def ways(documents, old, new, edits):
    """The same for all the rules that a draft changes: {"way", "markets": {(kind, id): {market: way}}}. What is mixed, or cannot be compared, counts as widening."""
    found = {(kind, id): {m: way_in(documents, old, new, kind, id, m) for m in documents["company"]["markets"]} for kind, id in edits if kind in EDITED}
    return {"way": _together(w for x in found.values() for w in x.values()), "markets": found}


# ---- Whether the three forms say the same

ONE = re.compile(r"\b(?:(?:at most|at least|up to|only|no more than|a maximum of|just) one|once (?:a|per|every|each) (?:calendar )?(?:day|week|month|year)|a single)\b", re.IGNORECASE)
TWICE = re.compile(r"\btwice\b", re.IGNORECASE)
DAYS = {"week": 7}


def _said(text):
    """The figures of a text, those of a time also in days: [(all that it may be worth, as it is written)]."""
    found = []
    for worth, how in risk.figures(text or ""):
        if isinstance(worth, tuple):
            n, unit = worth
            found.append(({n, *([n * DAYS[unit]] if unit in DAYS else []), *([n * 12] if unit == "year" else [])}, how))
    said = " ".join(how.lower() for _, how in found)
    found += [({n}, m[0]) for pattern, n in ((ONE, 1), (TWICE, 2)) for m in pattern.finditer(text or "") if m[0].split()[-1].lower() not in said.split() or m[0].lower().startswith("once")]
    return found


def _counters(documents, cards, kind, card):
    """The data to which the action itself adds a fixed number, such as the deferrals of this year: {datum: how many}. The check sees how many there were before this one."""
    found = {}
    for a in [card] if kind == "action" else users(cards, card["id"]):
        for field, change in ((documents.get("effects") or {}).get(a["id"]) or {}).items():
            if isinstance(change, dict) and isinstance(change.get("add"), (int, float)):
                found[f"{a['target']}.{field}"] = change["add"]
    return found


def match(documents, cards, kind, card):
    """What to look at so that the forms of a rule say the same, in one country: [{"ok", "text"}]. They are notes: a person knows whether a figure is right."""
    checks, counters, notes = card[CHECKS[kind]], _counters(documents, cards, kind, card), []
    limits = [(datum, how, x) for datum, how, x in checks if isinstance(x, (int, float)) and not isinstance(x, bool)]
    wanted, told = {x + counters.get(datum, 0) if how in ("=", "<=") else x for datum, how, x in limits}, {}
    for name, field in (("What it says", "rule"), ("What the customer hears", HEARS[kind])):
        if not isinstance(card.get(field), str):
            continue
        told[field] = _said(card[field])
        for worth, how in told[field]:
            if worth & wanted:
                continue
            counted = next(((datum, x) for datum, sign, x in limits if datum in counters and sign in ("=", "<=") and x in worth), None)
            if counted:
                datum, x = counted
                notes.append({"ok": False, "text": f"“{name}” gives “{how}”, and the check lets it through when there have already been {value(x)}, so this would be number {value(x + counters[datum])}. Change one of the two."})
            else:
                notes.append({"ok": False, "text": f"“{name}” gives “{how}”, and the check does not have it."})
    if "rule" in told:
        for datum, how, x in limits:
            right = x + counters.get(datum, 0) if how in ("=", "<=") else x
            if x and not any({right, x} & worth for worth, _ in told["rule"]):
                notes.append({"ok": False, "text": f"The check has {value(x)} for the {named(cards, datum)}, and “What it says” does not say it."})
            elif datum in counters and how in ("=", "<=") and any(right in worth for worth, _ in told["rule"]):
                notes.append({"ok": True, "text": f"The check counts the {_field(datum)} that there were before this one, so {'at most ' if how == '<=' and x else ''}{value(x)} there and {value(right)} in the text are the same."})
    return list({n["text"]: n for n in notes}.values())


def undefined(card):
    """The terms of what a policy says that can be understood in two ways: [{"term", "text"}]. It cannot be sent until the text says which one it is."""
    text = card.get("rule") or ""
    found = []
    for term, there, defined, ask in UNDEFINED:
        if (m := re.search(there, text, re.IGNORECASE)) and not re.search(defined, text, re.IGNORECASE):
            found.append({"term": term, "text": f"“{m[0]}” is not defined. {ask}, in “What it says”."})
    return found


def heading(documents, cards, kind, before, now):
    """How to call a change of a rule: "Defer an instalment: deferrals this year, from 0 to at most 1"."""
    used = users(cards, now["id"]) if kind == "policy" else []
    name = title(kind, now) if kind == "action" or len(used) != 1 else used[0]["name"]
    what = changed(cards, before[CHECKS[kind]], now[CHECKS[kind]]) if before else ""
    return f"{name}: {what}" if what else name
