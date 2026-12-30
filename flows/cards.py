"""The cards of the flows of a company, together with those that are published. What the assistant and a flow both use is one card: a rule that somebody changes in Policies changes in both.
Those that only the flows have are still read from knowledge/<company>/flows: they are not in a release, nor signed in the console."""
import re

from assistant.loading import FOLDER, check

from .planning import ASKS, PERSON_DECIDES
from .reading import TYPES

NOT_CARDS = {"people.yaml", "settings.yaml"}


def there(company):
    return (FOLDER / company / "flows").is_dir()


def settings(company):
    return check.read(FOLDER / company / "flows" / "settings.yaml")


def people(company):
    return check.read(FOLDER / company / "flows" / "people.yaml")


def model_with(model):
    """model.yaml with what flows.yaml adds. The one that came is not touched."""
    more, types = check.read(FOLDER / "flows.yaml"), dict(model["types"])
    for kind in ("concept", "action"):
        fields = more[f"{kind}_fields"]
        types[kind] = {**types[kind], "fields": {**types[kind]["fields"], **fields}, "optional": [*types[kind].get("optional", []), *fields]}
    return {**model, "types": types, "agent": [*model["agent"], *more["agent"]], "levels": {**model["levels"], **more["levels"]}, "starters": more["starters"]}


def together(company, published, operations, signed=()):
    """(model, cards) for the planner. `published`: the release that customers use. `operations`: what the connectors know how to do. `signed`: the cards that came from the services, [(kind, card)]. Only those that are for OntAll Flows go in. If something is wrong, it says all of it and nothing runs."""
    model, cards, errors = model_with(published.model), {kind: dict(published.cards.get(kind, {})) for kind in ["department", *check.PLURAL]}, []
    for path in sorted((FOLDER / company / "flows").glob("*.yaml")):
        if path.name in NOT_CARDS:
            continue
        data = check.read(path)
        dep = data.pop("department")
        errors += [f"{path.name}: there is no department {dep}"] if dep not in cards["department"] else []
        errors += [f"{path.name}: unknown section {k}" for k in data.keys() - {"concepts", "policies", "actions"}]
        for kind in ("concept", "policy", "action"):
            for card in data.get(check.PLURAL[kind]) or []:
                errors += [f"{kind} {card['id']}: declared twice"] if card["id"] in cards[kind] else []
                cards[kind][card["id"]] = {**card, "_dep": dep}
    for kind, card in signed:
        errors += [f"{kind} {card['id']}: declared twice"] if card["id"] in cards[kind] else []
        cards[kind][card["id"]] = card
    cards = check.for_product(cards, "flows")
    for market in published.info["markets"]:
        errors = errors or check.check_cards(model, check.in_market(cards, market)) + problems(model, check.in_market(cards, market), operations)
    if errors:
        raise ValueError("The cards of the flows have problems:\n" + "\n".join(dict.fromkeys(errors)))
    return model, cards


def flows(cards):
    return {k: c for k, c in cards["concept"].items() if "goal" in c}


def problems(model, cards, operations):
    """What check.py does not look at, because only the flows have it."""
    errors = []
    for id, flow in flows(cards).items():
        data = set(flow["data"])
        errors += [f"flow {id}: {who} is not one of those who may start it" for who in flow.get("starts", {}) if who not in model["starters"]]
        errors += [f"flow {id}: nobody can start it"] if not flow.get("starts") else []
        errors += [f"flow {id}: it has no datum {x}" for x in {*(f for asks in flow.get("starts", {}).values() for f in asks), *(flow.get("about") or [])} - data]
        errors += [f"flow {id}: it is about {x}, which is not a concept" for x in flow.get("about") or [] if x not in cards["concept"]]
        errors += [f"flow {id}: its goal cannot read {c[0]}" for c in flow["goal"] if c[0].partition(".")[0] != id or c[0].partition(".")[2] not in data]
        for a in (a for a in cards["action"].values() if a["target"] == id):
            errors += [f"action {a['id']}: {x}" for x in _of_an_action(a, flow, cards, operations)]
    return errors


def _of_an_action(a, flow, cards, operations):
    places = {flow["id"]: set(flow["data"]), **{c: set(cards["concept"][c]["data"]) for c in ["customer", *(flow.get("about") or [])]}}
    uses, sets, wait = a.get("uses"), a.get("sets") or {}, a.get("wait")
    if uses != PERSON_DECIDES and uses not in operations:
        yield f"no connector knows how to do {uses}"
    if not sets:
        yield "it changes nothing, so it would never end"
    yield from (f"it changes {x}, which is not a datum of {flow['id']}" for x in {*sets, *((wait or {}).get("if_silent") or {})} - set(flow["data"]))
    for x in [*(a.get("with") or {}).values(), *sets.values()]:
        if check.is_datum(x, places) and x.partition(".")[2] not in places[x.partition(".")[0]]:
            yield f"it cannot read {x}"
    if (uses == PERSON_DECIDES) != bool(a.get("choices")) or ("$choice" in sets.values()) != bool(a.get("choices")):
        yield "a person decides between its choices, and what they choose is $choice"
    if set(a.get("expects") or {}) - set(sets):
        yield "it expects something that it does not change"
    reads = a.get("reads") or {}
    if (uses == "model.read") != bool(reads) or any(set(x) != {"type", "says"} or x["type"] not in TYPES for x in reads.values()):
        yield f"model.read needs what to read, each one with its type ({', '.join(TYPES)}) and what it says"
    if reads and set(reads) != {v[1:] for v in sets.values() if isinstance(v, str) and re.match(r"\$", v)}:
        yield "what it reads and what it changes are not the same"
    if (uses in ASKS) != bool(wait) or wait and (set(wait) - {"answers"} != {"days", "if_silent"} or type(wait["days"]) is not int or wait["days"] < 1 or not wait["if_silent"]):
        yield "what asks somebody says how many days it waits, and what happens if nobody answers"
    elif wait and ("$answer" in sets.values()) != bool(wait.get("answers")):
        yield "what they may answer goes in the answers of wait, and what they say is $answer"
