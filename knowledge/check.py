"""Checks every company's cards against model.yaml, market by market; runs its cases through the
action gate and its questions against the cards; writes a readable version.
Usage: uv run python check.py [folder]   (needs PyYAML)"""
import datetime
import pathlib
import re
import sys

import yaml

PLURAL = {"concept": "concepts", "topic": "topics", "product": "products", "service": "services", "reason": "reasons", "article": "articles",
          "procedure": "procedures", "policy": "policies", "action": "actions", "escalation": "escalations",
          "incident": "incidents", "role": "roles", "review": "reviews"}
NOT_CARDS = {"company.yaml", "languages.yaml", "state.yaml", "cases.yaml", "questions.yaml", "conversations.yaml", "people.yaml", "critical.yaml", "settings.yaml"}
MARKET_FIELDS = {"markets", "by_market", "needs_market_answer", "source"}
WHO_FIELDS = {"only_customers"}
PRODUCT_FIELDS = {"products", "backend"}      # which products may see it, and the version of the service that it came from
HOUSEKEEPING = {"id", "_dep"} | MARKET_FIELDS | WHO_FIELDS | PRODUCT_FIELDS
DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
DAY_NAMES = dict(zip(DAYS, ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"], strict=True))
HOURS = {"department": "human_hours", "service": "hours"}      # the sentence that `opening` writes
UNITS = ("working_days", "days", "months", "years")            # of the deadlines of a complaint


def read(path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def load(folder):
    cards, errors = {t: {} for t in ["department", *PLURAL]}, []

    def add(kind, card, dep):
        if card["id"] in cards[kind]:
            errors.append(f"{kind} {card['id']}: declared twice")
        cards[kind][card["id"]] = {**card, "_dep": dep}

    for path in sorted(folder.glob("*.yaml")):
        if path.name in NOT_CARDS:
            continue
        data = read(path)
        dep = data.pop("department")
        if isinstance(dep, str):  # a second file of a department only names it
            dep = {"id": dep}
        else:
            add("department", dep, dep["id"])
        errors += [f"{path.name}: unknown section {k}" for k in data.keys() - set(PLURAL.values())]
        for kind, plural in PLURAL.items():
            for card in data.get(plural) or []:
                add(kind, card, dep["id"])
    return cards, errors


def minutes(text):
    """An hour of the day, "9:00" to "24:00", in minutes."""
    found = re.fullmatch(r"(\d{1,2}):([0-5]\d)", text) if isinstance(text, str) else None
    value = int(found[1]) * 60 + int(found[2]) if found else None
    return value if found and value <= 24 * 60 else None


def fits_opening(value):
    """A list of {days, from, to}, and `holidays: true` if it is also open on public holidays."""
    def good(x):
        return (isinstance(x, dict) and {"days", "from", "to"} <= x.keys() <= {"days", "from", "to", "holidays"} and isinstance(x.get("holidays", True), bool)
                and isinstance(x["days"], list) and bool(x["days"]) and all(d in DAYS for d in x["days"]) and len(set(x["days"])) == len(x["days"])
                and None not in (a := minutes(x["from"]), b := minutes(x["to"])) and a < b)
    return isinstance(value, list) and bool(value) and all(map(good, value))


def always_open(opening):
    """Whether there is somebody at any time of any day, public holidays included."""
    whole = {d for x in opening if x.get("holidays") and (minutes(x["from"]), minutes(x["to"])) == (0, 24 * 60) for d in x["days"]}
    return whole == set(DAYS)


def hours_text(opening):
    """The same for people: "Working days, 9:00 to 18:00 local time"."""
    if always_open(opening):
        return "24 hours"

    def one(x):
        days, holidays = [d for d in DAYS if d in x["days"]], x.get("holidays")
        at = [DAYS.index(d) for d in days]
        if days == DAYS:
            text = "Every day"
        elif days == DAYS[:5] and not holidays:
            text = "Working days"
        elif len(days) > 2 and at == list(range(at[0], at[-1] + 1)):
            text = f"{DAY_NAMES[days[0]]} to {DAY_NAMES[days[-1]]}"
        else:
            text = " and ".join(x for x in (", ".join(DAY_NAMES[d] for d in days[:-1]), DAY_NAMES[days[-1]]) if x)
        except_ = "" if holidays or text == "Working days" else ", except public holidays"
        return f"{text}, {x['from']} to {x['to']} local time{except_}"
    return "; ".join(map(one, opening))


def with_hours(kind, card):
    """The card with the sentence of its hours written from `opening`, also the ones that a country has of its own."""
    if kind not in HOURS:
        return card
    def write(part):
        return {**part, HOURS[kind]: hours_text(part["opening"])} if fits_opening(part.get("opening")) else part
    card = write(card)
    return {**card, "by_market": {m: write(own) for m, own in card["by_market"].items()}} if "by_market" in card else card


def in_market(cards, market):
    """The cards as they are in one market: what does not exist there is gone, what changes is replaced."""
    result = {}
    for kind, group in cards.items():
        result[kind] = {}
        for key, card in group.items():
            if market not in card.get("markets", [market]):
                continue
            own = card.get("by_market", {}).get(market, {})
            merged = {f: v for f, v in card.items() if f not in ("by_market", "markets")}
            for field, value in own.items():
                merged[field] = {**merged[field], **value} if isinstance(value, dict) else value
            result[kind][key] = with_hours(kind, merged)
    used = {a.get("topic") for a in result["article"].values()}
    result["topic"] = {k: t for k, t in result["topic"].items() if k in used}  # nothing to open here otherwise
    return result


def of_product(card, product):
    """Whether a product may see a card. One that came from a service is closed until somebody opens it. Those that people wrote before there were products say nothing, and all of them see them."""
    return product in card["products"] if "products" in card else "backend" not in card


def for_product(cards, product):
    """The cards that a product may see, in one market or in all of them. What names a card that it may not see goes without that name, or does not go at all if it is nothing without it."""
    left = {kind: {k: c for k, c in group.items() if of_product(c, product)} for kind, group in cards.items()}
    if all(len(left[kind]) == len(group) for kind, group in cards.items()):
        return cards
    concepts, there = left["concept"], None
    while there != (there := sum(map(len, left.values()))):      # what falls may leave something else without what it is about
        for kind, one in (("product", "concept"), ("reason", "concept"), ("action", "target")):
            left[kind] = {k: c for k, c in left[kind].items() if c[one] in concepts}
        left["topic"] = {k: {**c, "concepts": kept} for k, c in left["topic"].items() if (kept := [x for x in c["concepts"] if x in concepts])}
        left["article"] = {k: {**c, "concepts": kept} for k, c in left["article"].items() if (kept := [x for x in c["concepts"] if x in concepts]) and c.get("topic", None) in {None, *left["topic"]}}
    def refs(card, field, kind):
        return {**card, field: [x for x in card[field] if x in left[kind]]} if field in card else card
    left["concept"] = {k: {**c, "relations": [r for r in c["relations"] if r["to"] in concepts]} if "relations" in c else c for k, c in concepts.items()}
    left["action"] = {k: refs(c, "policies", "policy") for k, c in left["action"].items()}
    left["reason"] = {k: refs(c, "actions", "action") for k, c in left["reason"].items()}
    left["procedure"] = {k: refs(c, "may_offer", "action") for k, c in left["procedure"].items()}
    left["escalation"] = {k: refs(c, "still_allows", "action") for k, c in left["escalation"].items()}
    return left


def for_assistant(model, cards, assistant):
    """Internal content is removed here, in code; the model is never asked to keep it quiet. Neither what is not for OntAll Assistant, also for the assistant of a human agent."""
    cards = for_product(cards, "assistant")
    if model["assistants"][assistant]["sees_internal"]:
        return cards
    hidden = model["internal"]
    def public(card):
        card = {**card, **({"data": [d for d in card["data"] if d not in card["internal_data"]]} if "internal_data" in card else {})}
        return {f: v for f, v in card.items() if f not in hidden["fields"]}
    identified = model["assistants"][assistant].get("identified", True)     # a visitor reads what a customer does, but for what is only for customers
    reader = assistant if identified else "customer"
    left = {kind: {k: public(c) for k, c in group.items()
                   if c.get("only", reader) == reader and (identified or not c.get("only_customers"))}
            for kind, group in cards.items() if kind not in hidden["types"]}
    if not identified and cards["topic"]:       # without its topic an article cannot be opened, and a topic without articles opens nothing
        left["article"] = {k: a for k, a in left["article"].items() if a["topic"] in left["topic"]}
        used = {a["topic"] for a in left["article"].values()}
        left["topic"] = {k: t for k, t in left["topic"].items() if k in used}
    return left


def sources(card):
    """Where its facts were taken from: {where, proves, sentence}. Only `where` is always there."""
    source = card.get("source") or []
    return [{"where": source}] if isinstance(source, str) else source


def fits_source(value):
    def good(x):
        return isinstance(x, dict) and "where" in x and x.keys() <= {"where", "proves", "sentence"} and all(isinstance(t, str) and t.strip() for t in x.values())
    return isinstance(value, str) and bool(value.strip()) or isinstance(value, list) and bool(value) and all(map(good, value))


def fits(kind, value, model):
    if kind == "text":
        return isinstance(value, str) and bool(value.strip())
    if kind == "date":
        return isinstance(value, datetime.date)
    if kind == "map":
        return isinstance(value, dict)
    if kind == "level":
        return value in model["levels"]
    if kind == "assistant":
        return value in model["assistants"]
    if kind == "flag":
        return isinstance(value, bool)
    if kind.startswith("ref "):
        return isinstance(value, str)
    if kind == "opening":
        return fits_opening(value)
    if kind == "exception":
        return (isinstance(value, dict) and value.keys() == {"by", "up_to"} and value["by"] in model.get("authorisers", [])
                and bool(value["up_to"]) and fits("conditions", value["up_to"], model))
    if kind == "signature":      # always, never (for a country where the rest need it) or when a condition is met
        return isinstance(value, bool) or isinstance(value, list) and len(value) == 3 and isinstance(value[0], str) and value[1] in [*model["operators"], ">"]
    if kind == "minutes":
        return type(value) is int and 0 < value <= 24 * 60
    if kind == "relations":
        return isinstance(value, list) and all(set(r) == {"verb", "to"} for r in value)
    if kind == "conditions":
        return isinstance(value, list) and all(len(c) == 3 and c[1] in model["operators"] for c in value)
    return isinstance(value, list)


def check_variants(model, cards, markets):
    errors = []
    for kind, group in cards.items():
        fields = set(model["types"][kind]["fields"]) | {"source"}
        for card in group.values():
            where, exists = f"{kind} {card['id']}", set(card.get("markets", markets))
            errors += [f"{where}: unknown market {m}" for m in exists - set(markets)]
            for market, own in card.get("by_market", {}).items():
                if market not in exists:
                    errors.append(f"{where}: changes {market}, where it does not exist")
                errors += [f"{where}: {market} changes unknown field {f}" for f in own.keys() - fields]
                errors += [f"{where}: {market} repeats the common {f}" for f, v in own.items() if card.get(f) == v]
            if card.get("needs_market_answer"):
                errors += [f"{where}: no answer for {m}" for m in sorted(exists - card.get("by_market", {}).keys())]
    return errors


def check_cards(model, cards):
    errors = []
    for kind, definition in model["types"].items():
        optional = set(definition.get("optional", []))
        for card in cards[kind].values():
            where = f"{kind} {card['id']}"
            errors += [f"{where}: unknown field {f}" for f in card.keys() - definition["fields"].keys() - HOUSEKEEPING]
            if "products" in card and (not isinstance(card["products"], list) or set(card["products"]) - set(model.get("products", card["products"]))):
                errors.append(f"{where}: products is not a list of products")
            if "source" in card and not fits_source(card["source"]):
                errors.append(f"{where}: source is not a source")
            if not isinstance(card.get("only_customers", False), bool):
                errors.append(f"{where}: only_customers is not a flag")
            if kind in ("topic", "article"):      # without them nobody could find it
                errors += [f"{where}: no {f}" for f in ("questions", "concepts") if card.get(f) == []]
            for field, wanted in definition["fields"].items():
                if field not in card:
                    if field not in optional:
                        errors.append(f"{where}: missing {field}")
                    continue
                value = card[field]
                if not fits(wanted, value, model):
                    errors.append(f"{where}: {field} is not {wanted}")
                    continue
                if wanted.startswith("ref"):
                    other = wanted.split()[1]
                    errors += [f"{where}: {field} points at {other} {n}, which does not exist"
                               for n in (value if isinstance(value, list) else [value]) if n not in cards[other]]
                if wanted == "relations":
                    errors += [f"{where}: related to {r['to']}, which does not exist" for r in value if r["to"] not in cards["concept"]]
    if cards["topic"]:
        errors += [f"article {a['id']}: no topic" for a in cards["article"].values() if "topic" not in a]
    asked = {}
    for a in cards["article"].values():
        for q in a["questions"]:
            errors += [f"article {a['id']}: same question as {asked[q.lower()]}"] if q.lower() in asked else []
            asked[q.lower()] = a["id"]
    if "customer" not in cards["concept"]:
        errors.append("the concept customer is missing")
    if errors:
        return errors
    errors += check_departments(model, cards) + check_reviews(model, cards)
    for e in cards["escalation"].values():
        if not ({"offer_when", "pass_when"} & e.keys()):
            errors.append(f"escalation {e['id']}: it never offers or passes")
        if "if_closed" in e and not e.get("urgent"):
            errors.append(f"escalation {e['id']}: if_closed is only for what is urgent")
        for datum, _, _ in e.get("offer_when", []) + e.get("pass_when", []):
            if datum not in {f"conversation.{x}" for x in model["counters"]} | ({"signal.times"} if "signal" in e else set()):
                errors.append(f"escalation {e['id']}: cannot read {datum}")
    for p in cards["policy"].values():
        users = [a.get("only") for a in cards["action"].values() if p["id"] in a["policies"]]
        if users and set(users) == {"agent"} and p.get("only") != "agent":
            errors.append(f"policy {p['id']}: only agents' actions use it, so it needs only: agent")
    for a in cards["action"].values():
        if bool(a["conditions"]) != ("say_if_not" in a):
            errors.append(f"action {a['id']}: conditions and say_if_not go together")
        places = {"parameter": set(a["parameters"]), "conversation": set(model["conversation"])}
        if a.get("only") == "agent":
            places["agent"] = set(model["agent"])
        for c in {"customer", a["target"]}:
            concept = cards["concept"][c]
            places[c] = set(concept["data"]) | ({"state"} if concept.get("states") else set())
        for c in cards["concept"][a["target"]].get("about") or []:      # only in a flow: the things that its case is about, such as an order
            concept = cards["concept"][c]
            places[c] = set(concept["data"]) | ({"state"} if concept.get("states") else set())
        errors += check_shows(model, a, cards["concept"][a["target"]], places[a["target"]])
        if "owner" not in places[a["target"]]:
            errors.append(f"action {a['id']}: {a['target']} has no owner")
        if a.get("second_signature") and model["levels"].get(a["level"], {}).get("agent") != "runs":
            errors.append(f"action {a['id']}: nobody can sign for what a human agent does not do by themselves")
        if "signature_minutes" in a and "second_signature" not in a:
            errors.append(f"action {a['id']}: signature_minutes is only for what needs a second signature")
        for datum, _, value in a["conditions"] + signature_when(a) + signature_when(a, "proof") + [c for p in a["policies"] for c in cards["policy"][p]["checks"] + limit_of(cards["policy"][p])]:
            for x in (datum, value):
                if x is datum or is_datum(x, places):
                    origin, _, field = str(x).partition(".")
                    if field not in places.get(origin, set()):
                        errors.append(f"action {a['id']}: cannot read {x}")
            origin, _, field = datum.partition(".")
            if field == "state" and any(x not in cards["concept"].get(origin, {}).get("states", []) for x in (value if isinstance(value, list) else [value])):
                errors.append(f"action {a['id']}: {value} is not a state of {origin}")
    return errors


def attends(department):
    """Whether customers may reach it. One that is only for the staff, such as Legal, is never named to them."""
    return department.get("only") != "agent"


def check_departments(model, cards):
    """That customers get nothing from a department that does not attend them, and that the others say when they do."""
    errors = [f"department {k}: missing human_hours" for k, d in cards["department"].items() if attends(d) and "human_hours" not in d]
    inside = {k for k, d in cards["department"].items() if not attends(d)}
    errors += [f"{kind} {k}: department {c['_dep']} does not attend customers, so it cannot have it" for kind in PLURAL if kind not in model["internal"]["types"] for k, c in cards[kind].items() if c.get("_dep") in inside]
    errors += [f"{kind} {k}: {f} is {c[f]}, which does not attend customers" for kind in ("policy", "escalation") for k, c in cards[kind].items() for f in ("hands_over_to", "if_closed") if c.get(f) in inside]
    return errors


def check_reviews(model, cards):
    """That each incident is one that code finds, and that whoever looks at it can resolve it. Two reviews for the same place would leave it to chance."""
    errors = [f"incident {i}: the program does not find it" for i in cards["incident"] if i not in model["incidents"]]
    given = {r for d in cards["department"].values() for r in d.get("roles", [])}
    errors += [f"role {r}: nobody can have it: no department has it, and it is no permission of the console" for r in cards["role"] if r not in model["reviewers"] and r not in given]
    taken = {}
    for r in cards["review"].values():
        where = f"review {r['id']}"
        errors += [f"{where}: {f} is empty" for f in ("departments", "reviewed_by") if r.get(f) == []]
        errors += [f"{where}: role {x} does not resolve {r['incident']}" for x in r["reviewed_by"] if r["incident"] not in cards["role"][x]["resolves"]]
        for dep in r.get("departments", [None]):
            if other := taken.get((r["incident"], dep)):
                errors.append(f"{where}: review {other} already says who looks at it there")
            taken[r["incident"], dep] = r["id"]
    return errors


def signature_when(action, field="second_signature"):
    """The condition with which an action needs a second signature, or with `proof` that the customer has proved who they are, as a list of conditions: none if it always or never does."""
    return [when] if isinstance(when := action.get(field), list) else []


def limit_of(policy):
    """Up to where an exception to a policy may be authorised: conditions. Nothing if it admits none."""
    return (policy.get("exception") or {}).get("up_to") or []


def used_in(value):
    """The parameters that `new` names: "$x", a list of them or {add: "$x"}."""
    return [v[1:] for v in (value if isinstance(value, list) else value.values() if isinstance(value, dict) else [value]) if isinstance(v, str) and v.startswith("$")]


def check_shows(model, action, concept, data):
    """What an action shows to be confirmed: data that exist, and values that somebody gives."""
    shows, where = action.get("shows"), f"action {action['id']}"
    if shows is None:
        return []
    fields = [f for name in ("thing", "money") for f in shows.get(name, [])] + ([shows["now"]] if "now" in shows else [])
    errors = [f"{where}: unknown {f} in shows" for f in shows.keys() - model.get("shows", {}).keys()]
    errors += [f"{where}: shows {f}, which is not a datum of {concept['id']}" for f in dict.fromkeys(fields) if f not in data]
    errors += [f"{where}: shows the parameter {p}, which it does not have" for p in dict.fromkeys(used_in(shows.get("new")) + ([shows["change"]] if "change" in shows else [])) if p not in action["parameters"]]
    if shows.get("now") == "state" and shows.get("new") not in concept.get("states", []):
        errors.append(f"{where}: shows {shows.get('new')}, which is not a state of {concept['id']}")
    return errors


def check_languages(cards, company, languages, model):
    known, errors = set(languages["languages"]), []
    for code, m in company["markets"].items():
        used = {*m["languages"], *m["human_languages"], m["main"]}
        errors += [f"market {code}: unknown language {x}" for x in used - known]
    errors += [f"escalation {e['id']}: no approved text {e['say_first']}" for e in cards["escalation"].values()
               if "say_first" in e and e["say_first"] not in languages["approved_texts"]]
    if cards["escalation"] and "offer_person" not in languages["approved_texts"]:
        errors.append("escalations need the approved text offer_person")
    for concept in cards["concept"]:
        errors += [f"concept {concept}: no word in {x}" for x in sorted(known - languages["words"].get(concept, {}).keys())]
    for dep in (k for k, d in cards["department"].items() if attends(d)):
        errors += [f"department {dep}: no name in {x}" for x in sorted(known - languages["departments"].get(dep, {}).keys())]
    for name, texts in languages["approved_texts"].items():
        errors += [f"approved text {name}: missing in {x}" for x in sorted(known - texts.keys())]
        if name == "native_review":      # what the releases from before each text had its own state say
            continue
        if not all(isinstance(t, str) for t in texts.values()):
            errors.append(f"approved text {name}: not a text")
        gaps = {frozenset(re.findall(r"\{(\w+)\}", str(t))) for t in texts.values()}
        if len(gaps) > 1:
            errors.append(f"approved text {name}: not all languages have the same blanks")
    if "complaint_rules" in company:
        errors += check_complaints(company, cards["department"])
    if model.get("interface_texts"):      # the releases from before the customer's page have none
        errors += check_interface(company, languages, model["interface_texts"], known)
    if model.get("urgent_texts") and "urgent" in languages:
        errors += check_urgent(languages["urgent"], model["urgent_texts"], known)
    if model.get("action_texts"):         # nor those from before the card to confirm
        errors += check_action_texts(cards["action"], languages.get("action_texts") or {}, model, known)
    return errors


def fits_date(value):
    """A date, also as the database gives it back."""
    try:
        return isinstance(value, datetime.date) or isinstance(value, str) and bool(datetime.date.fromisoformat(value))
    except ValueError:
        return False


def check_complaints(company, departments):
    """The deadlines of a complaint in each country, and who to go to next. Whether somebody has signed them is not a mistake: the chat does not use them until then."""
    errors = []
    for market, own in (company["complaint_rules"] or {}).items():
        where = f"complaint rules {market}"
        if market not in company["markets"]:
            errors.append(f"{where}: unknown market")
        if not isinstance(own, dict) or not {"signed", "answer"} <= own.keys() <= {"signed", "answer", "next", "source", "waiting_stops"} or not isinstance(own.get("waiting_stops", False), bool):
            errors.append(f"{where}: it needs signed and answer, and may have next, source and waiting_stops, which is true or false")
            continue

        def length(x, where=where):
            good = isinstance(x, dict) and x.keys() == {"number", "unit"} and type(x["number"]) is int and x["number"] > 0 and x["unit"] in UNITS
            return [] if good else [f"{where}: {x} is not a number and a unit"]

        signed, after = own["signed"], own.get("next")
        if signed is not None and not (isinstance(signed, dict) and signed.keys() == {"by", "on"} and isinstance(signed["by"], str) and signed["by"].strip() and fits_date(signed["on"])):
            errors.append(f"{where}: signed says by whom and on which date")
        named = []
        for x in own["answer"] or []:
            errors += length(x.get("within"))
            named.append(x.get("departments"))
            errors += [f"{where}: there is no department {d}" for d in x.get("departments") or [] if d not in departments]
            if not isinstance(x.get("subject"), str) or x.keys() - {"subject", "departments", "within"}:
                errors.append(f"{where}: each answer has a subject, its departments and within")
        every = [d for n in named for d in n or []]
        if named.count(None) > 1 or len(every) != len(set(every)):
            errors.append(f"{where}: two answers for the same thing")
        if after is not None:
            if not isinstance(after.get("body"), str) or not after["body"].strip() or after.keys() - {"body", "until"}:
                errors.append(f"{where}: next has a body, and may have until")
            errors += length(after["until"]) if "until" in after else []
    return errors


def check_action_texts(actions, texts, model, known):
    """What code says about an action: the common texts, and those of each action that says what it shows."""
    errors = []

    def one(name, own, languages, blanks, exactly=False):
        for x in sorted(languages):
            text = (own or {}).get(x)
            found = set(re.findall(r"\{(\w+)\}", text)) if isinstance(text, str) else set()
            if not isinstance(text, str) or not text.strip():
                errors.append(f"action text {name}: missing in {x}")
            elif found - blanks or exactly and found != blanks:
                errors.append(f"action text {name}: in {x} its blanks are not {', '.join(sorted(blanks)) or 'none'}")

    fixed = texts.get("fixed") or {}
    for name in sorted(fixed.keys() - model["action_texts"].keys()):
        errors.append(f"action text {name}: nothing uses it")
    for name, blanks in model["action_texts"].items():
        one(name, fixed.get(name), known, set(blanks), True)
    errors += [f"action text {a}: there is no such action, or it shows nothing" for a in (texts.get("actions") or {}) if "shows" not in actions.get(a, {})]
    for key, action in actions.items():
        shows = action.get("shows")
        if not isinstance(shows, dict):
            continue
        own = (texts.get("actions") or {}).get(key) or {}
        for name in dict.fromkeys(["title", "button", "done", *(["change"] if "change" in shows else []), *own]):
            one(f"{name} of {key}", own.get(name), known, {"now", "new"} if name in ("button", "button_less", "done", "still") else set())
        if "lasts" in shows:
            one(f"lasts {shows['lasts']}", (texts.get("lasts") or {}).get(shows["lasts"]), known, set())
        if shows.get("now") == "state":
            for state, words in ((texts.get("states") or {}).get(action.get("target")) or {shows.get("new"): None}).items():
                one(f"state {state} of {action.get('target')}", words, known, set())
    return list(dict.fromkeys(errors))


def check_interface(company, languages, wanted, known):
    """The texts of the customer's page: all of them, in every language, with the blanks that code fills in."""
    texts, countries = languages.get("interface_texts") or {}, languages.get("markets") or {}
    errors = [f"interface text {name}: nothing uses it" for name in sorted(texts.keys() - wanted.keys() - {"native_review"})]
    errors += [f"market {m}: no name in {x}" for m in company["markets"] for x in sorted(known - (countries.get(m) or {}).keys())]
    for name, blanks in wanted.items():
        own = texts.get(name) or {}
        for x in sorted(known):
            if not isinstance(own.get(x), str) or not own[x].strip():
                errors.append(f"interface text {name}: missing in {x}")
            elif set(re.findall(r"\{(\w+)\}", own[x])) != set(blanks):
                errors.append(f"interface text {name}: in {x} its blanks are not {', '.join(blanks) or 'none'}")
    return errors


def check_urgent(texts, wanted, known):
    """What code says to whoever warns of a theft without signing in. Every language, and at least one thing that may have happened."""
    options, errors = {o["id"]: o for o in texts.get("options") or []}, []      # a list: the database does not keep the order of a map
    every = {**{name: (texts.get(name), blanks) for name, blanks in wanted.items()},
             **{f"{part} of {key}": (one.get(part), []) for key, one in options.items() for part in ("label", "advice")}}
    if not options:
        errors.append("urgent text options: there are none")
    errors += [f"urgent text {name}: nothing uses it" for name in sorted(texts.keys() - wanted.keys() - {"options", "native_review"})]
    for name, (own, blanks) in every.items():
        for x in sorted(known):
            text = (own or {}).get(x)
            if not isinstance(text, str) or not text.strip():
                errors.append(f"urgent text {name}: missing in {x}")
            elif set(re.findall(r"\{(\w+)\}", text)) != set(blanks):
                errors.append(f"urgent text {name}: in {x} its blanks are not {', '.join(blanks) or 'none'}")
    return errors


def check_tests(sets):
    """sets: the questions, cases and conversations of a company, by the name of the set. The id is what lets two runs be compared."""
    errors, seen = [], set()
    for name, group in sets.items():
        for x in group:
            key = x.get("id")
            if not isinstance(key, str) or not key.strip():
                errors.append(f"{name}: no id in {x.get('asks') or x.get('says') or (x.get('messages') or [{}])[-1].get('says')}")
            elif key in seen:
                errors.append(f"{name} {key}: repeated id")
            seen.add(key)
    return errors


def is_datum(x, places):
    return isinstance(x, str) and "." in x and x.split(".")[0] in places


def holds(condition, context):
    def datum(x):
        origin, field = x.split(".", 1)
        return context[origin][field]

    left, op, right = condition
    a, b = datum(left), datum(right) if is_datum(right, context) else right
    if op == "!=" and a is None and right is not None:      # what nobody knows is not different from anything: it is missing, as with the other operators
        raise TypeError(f"{left} is not known")
    return {"=": lambda: a == b, "!=": lambda: a != b, "<=": lambda: a <= b, ">=": lambda: a >= b, ">": lambda: a > b, "in": lambda: a in b}[op]()


def missing(action, given):
    """Parameters the customer has not given, or that make no sense: an amount or a number must be above zero."""
    def good(kind, v):
        if kind in ("amount", "number"):
            return isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0
        return isinstance(v, str) and bool(v.strip())
    return [p for p, kind in action["parameters"].items() if not good(kind, given.get(p))]


def gate(model, all_cards, state, case):
    """Returns the result, the rule that decided it and the department that receives the case, if any."""
    return gate_steps(model, all_cards, state, case)[:3]


def gate_steps(model, all_cards, state, case, steps=None):
    """The same as gate(), and every check in order: {check, left, op, right, holds}. `holds` is None if it was not reached, and the one that decided is the last one with an answer.
    `rule`: the policy that a check belongs to. `waits`: it was skipped, because it needs something that the customer has not said yet.
    `excepted`: it does not hold, and who authorised it all the same, in case["exception"]: {policy, by, id}. Whoever calls has checked that it is for this action, thing and value, and still counts.
    `signed_by`: who gave the second signature, in case["signed"]: {by, id}. Whoever calls has checked that it is for this action, thing and values, of somebody else, and still counts.
    A flow of OntAll Flows also says case["about"], the things that its case is about ({"order": "o1"}), which have to be of the same customer, and may have no customer: then case["market"] says the country.
    `values`: the data that it looked at, by their name. steps: the list to fill, for whoever wants what was checked even if a datum is missing and this fails."""
    steps = [] if steps is None else steps
    who = "agent" if "agent" in case else "customer"
    customer = {"market": case["market"]} if case["customer"] is None else state["customer"][case["customer"]]
    about = {kind: state[kind][id] for kind, id in case.get("about", {}).items()}
    cards = in_market(all_cards, customer["market"])
    common = all_cards["action"][case["action"]]
    action = cards["action"].get(case["action"])
    level = model["levels"][(action or common)["level"]]

    def step(check, left=None, op=None, right=None, **more):
        steps.append({"check": check, "left": left, "op": op, "right": right, "holds": None, **more})
        return steps[-1]

    def decides(s, holds, value=None):
        """Writes the answer of a check, and returns it."""
        s["holds"] = holds
        if value is not None:
            s["values"] = value
        return holds

    ownership = step("ownership", f"{common['target']}.owner", "=", "customer")
    going = step("stopped", f"action.{case['action']}.stopped", "=", False) if "stopped" in case else None      # only the application knows it: it is in no card
    in_country = step("market", "customer.market", "in", f"action.{case['action']}.markets")
    autonomy = case.get("autonomy")      # {on, chat}: whether there is anything of it in the country, and whether the chat does it for this customer. As the stops, only the application knows it
    available = step("available", f"action.{case['action']}.autonomy", "!=", "off") if autonomy else None
    if action:      # all of them from the beginning, so that the ones that are not reached are also there
        reader = step("assistant", who, "=", action.get("only", who))
        conditions = [(c, step("condition", *c)) for c in action["conditions"]]
        policies = [(p, [(c, step("policy", *c, rule=p)) for c in cards["policy"][p]["checks"]]) for p in action["policies"]]
        data = {p: step("data", f"parameter.{p}", "given", None) for p in action["parameters"]}
        by_chat = step("autonomy", f"action.{case['action']}.autonomy", "=", "chat", chat=autonomy["chat"]) if autonomy else None
        allowed = step("level", action["level"], "for", who)
        proof = action.get("proof")      # only in a flow. It says for this action what the level says for the rest: always, never, or with a condition
        verification = step("verification", "conversation.verification", ">=", "strong" if proof or proof is None and level["verification"] == "strong" else "basic" if proof is None else "none")
        confirmation = [step("confirmation", "conversation.confirmed", "=", True)] if level["confirmation"] else []
        needs = action.get("second_signature") if who == "agent" else None      # a customer never gets it: what they may do by themselves is said by the level
        second = [step("second_signature", *(needs if isinstance(needs, list) else (f"action.{case['action']}.second_signature", "=", True)))] if needs else []

    thing = state[common["target"]][case["target"]]
    if not decides(ownership, thing["owner"] == case["customer"] and all(x["owner"] == case["customer"] for x in about.values())):
        return "denied", "ownership", None, steps
    if going and not decides(going, not case["stopped"]):
        return "denied", "stopped", common["_dep"], steps
    if not decides(in_country, bool(action), {"customer.market": customer["market"]}):
        return "denied", "not_in_market", common["_dep"], steps
    if available and not decides(available, autonomy["on"]):
        return "denied", "not_available", common["_dep"], steps
    if not decides(reader, action.get("only", who) == who):
        return "denied", f"only {action['only']}", None, steps
    context = {**about, action["target"]: thing, "customer": customer, "parameter": case["parameter"],
               "conversation": {k: case[k] for k in model["conversation"]}}
    if who == "agent":
        context["agent"] = state["agent"][case["agent"]]
    lacking = missing(action, case["parameter"])

    def fails(c, s):
        """A check that needs a missing parameter waits until the customer gives it."""
        if any(f"parameter.{p}" in c for p in lacking):
            s["waits"] = True
            return False
        used = {x: context[x.split(".", 1)[0]].get(x.split(".", 1)[1]) for n, x in enumerate(c) if n != 1 and is_datum(x, context)}
        return not decides(s, holds(c, context), used)

    def within(policy):
        """Whether what is asked for is among what an exception to the policy may allow."""
        limit = limit_of(policy)
        return bool(limit) and not any(f"parameter.{p}" in c for c in limit for p in lacking) and all(holds(c, context) for c in limit)

    for c, s in conditions:
        if fails(c, s):
            return "denied", f"condition {c}", None, steps
    for p, checks in policies:
        excepted = who == "agent" and (case.get("exception") or {}).get("policy") == p and within(cards["policy"][p])
        for c, s in checks:
            if fails(c, s):
                if not excepted:
                    return "denied", p, cards["policy"][p].get("hands_over_to"), steps
                s["excepted"] = case["exception"]["by"]
    for p, s in data.items():
        if not decides(s, p not in lacking):
            return "needs_data", p, None, steps
    foreign = who == "agent" and (action["level"] == "reserved" or level.get("own_team")) and (
        context["agent"]["department"] != action["_dep"] or context["agent"]["market"] != customer["market"])
    if level[who] == "person" or foreign:
        decides(allowed, False)
        return "to_a_person", action["level"], action["_dep"], steps
    if by_chat and not decides(by_chat, autonomy["chat"]):      # it takes away from what the level allows, and never adds to it
        return "to_a_person", "autonomy", action["_dep"], steps
    if not decides(allowed, level[who] != "app"):
        return "to_the_app", action["level"], None, steps
    when = signature_when(action, "proof")
    strong = holds(when[0], context) if when else proof if proof is not None else level["verification"] == "strong"
    if not decides(verification, case["verification"] == "strong" if strong else proof is not None or case["verification"] != "none", {"conversation.verification": case["verification"]}):
        return "needs_verification", action["level"], None, steps
    if confirmation and not decides(confirmation[0], bool(case["confirmed"])):
        return "needs_confirmation", action["level"], None, steps
    if second:
        when = signature_when(action)
        used = {x: context[x.split(".", 1)[0]].get(x.split(".", 1)[1]) for c in when for x in (c[0], c[2]) if is_datum(x, context)}
        needed, signed = not when or holds(when[0], context), case.get("signed")
        if needed and signed:
            second[0]["signed_by"] = signed["by"]
        if not decides(second[0], not needed or bool(signed), used):
            return "needs_second_signature", "second_signature", None, steps
    return "allowed", action["level"], None, steps


def escalate(cards, counters, signals):
    """The first rule that applies, in the order of the cards; passing on goes before offering.
    signals: how many messages carried each rule's signal. Returns (rule, "pass" or "offer") or nothing."""
    for how in ("pass", "offer"):
        for e in cards["escalation"].values():
            context = {"conversation": counters, "signal": {"times": signals.get(e["id"], 0)}}
            if e.get(f"{how}_when") and all(holds(c, context) for c in e[f"{how}_when"]):
                return e["id"], how
    return None


def play(cards, conversation):
    """Runs a conversation whose signals are already given: what happens after its last message."""
    counters, signals = {"unresolved": 0, "failed_verifications": 0}, {}
    for turn in conversation["messages"]:
        for s in turn.get("signals", []):
            signals[s] = signals.get(s, 0) + 1
        if "on_behalf" in signals:
            return "on_behalf", "pass"
        counters["unresolved"] += turn.get("unresolved", 0)
        counters["failed_verifications"] += turn.get("failed_verification", 0)
        result = escalate(cards, counters, signals)
        if result and result[1] == "pass":
            break
    return result


def handover(all_cards, company, state, case, result, rule, department):
    """What the agent's assistant receives. The model only adds the English summary."""
    market = state["customer"][case["customer"]]["market"]
    cards, spoken = in_market(all_cards, market), company["markets"][market]["human_languages"]
    policy = cards["policy"].get(rule)
    return {"customer": case["customer"], "contact": None, "market": market, "customer_language": case["language"],
            "human_language": case["language"] if case["language"] in spoken else [*spoken, "translation"],
            "language_chosen": None, "customer_note": None, "explained": None, "complaint": None,
            "verification": case["verification"], "original_words": case["says"], "target": case["target"],
            "reason": "policy" if policy else rule if rule == "not_in_market" else "reserved_action",
            "escalation": None,
            "attempt": {"action": case["action"], "result": result, "rule": rule},
            "already_said": [policy["if_fails"]] if policy else [],
            "department": department,
            "procedures": [p["id"] for p in cards["procedure"].values() if p["_dep"] == department]}


def readable(company, cards):
    names = {m: d["name"] for m, d in company["markets"].items()}

    def variants(card):
        lines = []
        if "markets" in card:
            lines.append(f"  - Only in: {', '.join(names[m] for m in card['markets'])}")
        for m, own in card.get("by_market", {}).items():
            what = []
            for f, v in own.items():
                if f in ("source", "opening"):
                    continue
                if isinstance(v, dict):
                    v = "; ".join(f"{k.replace('_', ' ')}: {x}" for k, x in v.items())
                elif f == "checks":
                    continue
                what.append(str(v) if f in ("answer", "say", "description", "human_hours", "hours", "terms", "rule", "if_fails") else f"{f}: {v}")
            src = "".join(f" ([source]({x['where']}))" for x in sources(own))
            lines.append(f"  - **{names[m]}:** {'. '.join(w.rstrip('.') for w in what)}.{src}")
        return lines

    def item(card, text):
        return [f"- {text}", *variants(card)]

    def refusal(card):
        return f"If not possible: “{card['say_if_not']}” " if "say_if_not" in card else ""

    cards = {kind: {k: with_hours(kind, c) for k, c in group.items()} for kind, group in cards.items()}
    out = [f"# {company['name']}", "", company["summary"], "", "| Market | Chat languages customers use most | Languages people speak |", "| --- | --- | --- |"]
    out += [f"| {m['name']} | {', '.join(m['languages'])} | {', '.join(m['human_languages'])} |" for m in company["markets"].values()]
    out.append("")
    for d in cards["department"].values():
        own = {k: [c for c in cards[k].values() if c["_dep"] == d["id"]] for k in PLURAL}
        out += [f"## {d['name']}", "", f"{d['covers']}. Owner: {d['owner']}. {f"People available: {d['human_hours']}" if attends(d) else 'It does not attend customers'}.{f" Its people have the roles: {', '.join(cards['role'][r]['name'] for r in d['roles'])}." if d.get('roles') else ''}", *variants(d), ""]
        blocks = {
            "Products": [x for c in own["product"] for x in item(c, f"**{c['name']}.** {c['description']}. " + "; ".join(f"{k.replace('_', ' ')}: {v}" for k, v in c["terms"].items()) + ".")],
            "Services": [x for c in own["service"] for x in item(c, f"**{c['name']}.** {c['description']}. Channels: {', '.join(c['channels'])}. {c['hours']}.")],
            "Customer care answers": [x for c in sorted(own["article"], key=lambda c: list(cards["topic"]).index(c["topic"]) if "topic" in c else 0) for x in item(c, f"{'[' + cards['topic'][c['topic']]['name'] + '] ' if 'topic' in c else ''}**{' / '.join(c['questions'])}** {c['answer']} (Reviewed {c['reviewed']})")]
            + [x for c in own["reason"] for x in item(c, f"**When: {c['means']}.** {c['say']}")],
            "Agents only": [x for c in own["procedure"] for x in item(c, f"**{c['when']}.** {'; '.join(c['steps'])}. May offer: {', '.join(cards['action'][a]['name'].lower() for a in c['may_offer']) or 'nothing else'}. Never promise: {c['never_promise']}.")]
            + [f"- **About “{c['means']}”.** {c['internal']}" for c in own["reason"] if "internal" in c],
            "When a person comes in": [x for c in own["escalation"] for x in item(c, f"**{c['name']}.** {'Sign: ' + c['signal'] + '. ' if 'signal' in c else ''}{'Does not count: ' + c['does_not_count'] + '. ' if 'does_not_count' in c else ''}" + " ".join(f"{t} when {' and '.join(' '.join(map(str, k)) for k in c[f])}." for t, f in (("Offered", "offer_when"), ("Passed on", "pass_when")) if f in c) + f" Goes to {cards['department'][c['hands_over_to']]['name']}{', urgent' if c.get('urgent') else ''}.")],
            "Concepts": [x for c in own["concept"] for x in item(c, f"**{c['name']}.** {c['definition']}. States: {', '.join(c.get('states', []))}. Relations: {'; '.join(r['verb'] + ' ' + cards['concept'][r['to']]['name'].lower() for r in c.get('relations', []))}.")],
            "Who looks at what": [x for c in own["review"] for x in item(c, f"**{c['rule']}.** {cards['incident'][c['incident']]['name']}{', in ' + ', '.join(cards['department'][k]['name'] for k in c['departments']) if 'departments' in c else ''}: {', '.join(cards['role'][k]['name'] for k in c['reviewed_by'])}.")],
            "Policies": [x for c in own["policy"] for x in item(c, f"**{c['rule']}.** Checked as: {'; '.join(' '.join(map(str, k)) for k in c['checks'])}. If it fails: “{c['if_fails']}”")],
            "Actions": [x for c in own["action"] for x in item(c, f"**{c['name']}** ({c['level']}{', agents only' if c.get('only') else ''}). {refusal(c)}Policies: {'; '.join(cards['policy'][p]['rule'] for p in c['policies']) or 'none'}. Effect: {c['effect']}.")],
        }
        for title, lines in blocks.items():
            if lines:
                out += [f"### {title}", "", *lines, ""]
    return "\n".join(out)


def main():
    root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else pathlib.Path(__file__).parent)
    model, bad = read(root / "model.yaml"), 0
    for path in sorted(root.glob("*/company.yaml")):
        folder, company = path.parent, read(path)
        markets, languages = company["markets"], read(folder / "languages.yaml")
        cards, errors = load(folder)
        errors += [f"topic {t}: no articles" for t in cards["topic"] if not any(a.get("topic") == t for a in cards["article"].values())]
        errors += check_variants(model, cards, markets) + check_languages(cards, company, languages, model)
        for market in markets:
            errors += [f"[{market}] {e}" for e in check_cards(model, in_market(cards, market))]
        print(f"{company['name']}: {len(markets)} markets, {len(languages['languages'])} languages, "
              + ", ".join(f"{len(cards[t])} {'departments' if t == 'department' else PLURAL[t]}" for t in cards))
        print(f"  {sum('by_market' in c or 'markets' in c for g in cards.values() for c in g.values())} cards change by market")
        for e in errors:
            print("  ERROR", e)
        bad += len(errors)
        if errors:
            continue
        secrets = [c["internal"] for c in cards["reason"].values() if "internal" in c]
        secrets += [s for p in cards["procedure"].values() for s in [*p["steps"], p["never_promise"]]]
        for market in markets:
            public = [yaml.safe_dump(for_assistant(model, in_market(cards, market), who), allow_unicode=True, width=10**6) for who, a in model["assistants"].items() if not a["sees_internal"]]
            leaks = [s for s in secrets if any(s in p for p in public)]
            bad += len(leaks)
            if leaks:
                print("  WRONG internal text reaches the customer's assistant:", leaks)
        print(f"  {len(secrets)} internal texts kept from the customer's assistant in every market")
        state, right = read(folder / "state.yaml"), 0
        cases, questions = read(folder / "cases.yaml"), read(folder / "questions.yaml")
        talks = read(folder / "conversations.yaml") if (folder / "conversations.yaml").exists() else []
        for e in check_tests({"questions": questions, "cases": cases, "conversations": talks}):
            print("  ERROR", e)
            bad += 1
        for case in cases:
            result, rule, department = gate(model, cards, state, case)
            ok, spoken = result == case["expect"] and department == case.get("to"), ""
            if department:
                package = handover(cards, company, state, case, result, rule, department)
                ok = ok and set(package) == set(model["handover"]["filled_by_code"]) and package["reason"] in model["handover"]["reasons"]
                ok = ok and package["human_language"] == case["human_language"]
                spoken = f"-> {department} ({package['human_language'] if isinstance(package['human_language'], str) else 'ask language'})"
            right += ok
            market = state["customer"][case["customer"]]["market"]
            print(f"  {'ok   ' if ok else 'WRONG'} {market}/{case['language']} {'agent   ' if 'agent' in case else 'customer'} {result:18} {rule:22} {spoken:32} {case['says']}")
        for q in questions:
            here = in_market(cards, q["market"])
            card = next((g[q["card"]] for kind, g in here.items() if kind != "topic" and q["card"] in g), None) if "card" in q else None
            if q.get("no_answer"):
                ok = "card" not in q or card is None
            elif q.get("not_offered"):
                ok = card is None and any(q["card"] in g for g in cards.values())
            else:
                ok = card is not None and all(any(w in card["answer"] for w in t.split("|")) for t in q["must"]) and not any(t in card["answer"] for t in q["must_not"])
            right += ok
            print(f"  {'ok   ' if ok else 'WRONG'} {q['market']}/{q['language']} question {q.get('card', 'nobody knows'):28} {q['asks']}")
        for t in talks:
            found = play(in_market(cards, state["customer"][t["customer"]]["market"]), t)
            wanted = (t["rule"], t["expect"]) if t["expect"] != "nothing" else None
            ok = found == wanted and {s for m in t["messages"] for s in m.get("signals", [])} <= cards["escalation"].keys() | model["signals"].keys()
            right += ok
            print(f"  {'ok   ' if ok else 'WRONG'} {t['language']} conversation {t['expect']:8} {t.get('rule', ''):22} {t['messages'][-1]['says']}")
        bad += len(cases) + len(questions) + len(talks) - right
        print(f"  {right} of {len(cases) + len(questions) + len(talks)} as expected")
        (root / f"{folder.name}.md").write_text(readable(company, cards), encoding="utf-8")
    print("Everything fits" if not bad else f"{bad} problems")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
