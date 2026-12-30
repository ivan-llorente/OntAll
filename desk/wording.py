"""What check.py finds in a draft, in words for whoever writes the content, and the piece and the field it belongs to."""
import re

from assistant.texts import KIND

from .people import listed

LABELS = {"covers": "Description", "means": "What happened", "say": "What the customer is told", "internal": "Only for the staff", "internal_data": "Data that customers never see", "when": "When it is used", "opening": "Opening hours", "human_hours": "Hours, in words"}
LEADS = {"reviewed_by": "who looks at it", "resolves": "what it resolves", "roles": "its roles"}      # inside a sentence, those that lead to other pieces
OWN = "by_market."      # what is of one country goes in one field: by_market.IE


def label(field):
    return LABELS.get(field) or field.replace("_", " ").capitalize()


def the(field):
    """The name of a field inside a sentence: "the answer", "what the customer is told"."""
    if field in LEADS:
        return LEADS[field]
    name = label(field).lower()
    return name if name.startswith(("what ", "when ")) else f"the text {name}" if name.startswith("only ") else f"the {name}"


def called(kind, card):
    """How to call a piece in a sentence, also when somebody has just emptied its name."""
    if kind == KIND:
        return "the words and fixed texts"
    name = card and next((x for x in (card.get("name"), *(card.get("questions") or [])[:1], card.get("means"), card.get("when"), card.get("rule")) if x), None)
    return f"“{name}”" if name else f"the {kind} without a name" if card else "a piece that is no longer there"


def of(country):
    return f"{country}'" if country.endswith("s") else f"{country}'s"


def in_words(errors, cards, info, edits):
    """`errors`: each text of check.py with the countries where it appears, or none if it is about all of them. `edits`: the pieces of the draft.
    A problem goes with a piece of the draft whenever one takes part in it, because that is the one that can be corrected."""
    markets, found = {k: m["name"] for k, m in info["markets"].items()}, []

    def card_of(kind, id):
        return cards.get(kind, {}).get(id) or (edits.get((kind, id)) or {}).get("before")

    def add(kind, id, field, text):
        item = {"kind": kind, "card": id, "field": field, "name": called(kind, card_of(kind, id)), "text": text}
        if item not in found:
            found.append(item)

    for error, where in errors.items():
        head = re.fullmatch(r"(\w+) (\S+): (.*)", error)
        if not head:
            if error == "the concept customer is missing":
                add("concept", "customer", "markets", f"The assistant needs {called('concept', card_of('concept', 'customer'))} in every country.")
            else:
                add("", "", "", "Something does not fit with the rest of the content. Tell whoever maintains the assistant.")
            continue
        kind, id, rest = head.groups()
        card = card_of(kind, id) or {}
        exists = [m for m in markets if m in card.get("markets", markets)]
        some = [] if set(where) >= set(exists) else where       # only said when it is not everywhere
        there = f" in {listed([markets[m] for m in some])}" if some else ""

        def says(pattern, rest=rest):
            m = re.fullmatch(pattern, rest)
            return m and m.groups()

        def country(field, own=some, card=card):      # a problem in a country's own text goes with that country
            return OWN + own[0] if own and field in card.get("by_market", {}).get(own[0], {}) else field

        if m := says(r"(\w+) repeats the common (\w+)"):
            add(kind, id, OWN + m[0], f"{of(markets[m[0]])} own {label(m[1]).lower()} is the same as the common one. Change it, or go back to the common one.")
        elif m := says(r"no answer for (\w+)"):
            add(kind, id, OWN + m[0], f"{markets[m[0]]} needs its own text: here the common one is not enough.")
        elif m := says(r"changes (\w+), where it does not exist"):
            add(kind, id, OWN + m[0], f"It does not exist in {markets.get(m[0], 'that country')}, so it cannot have its own text there.")
        elif m := says(r"(\w+) points at (\w+) (\S+), which does not exist"):
            field, other, target = m
            lacks = card_of(other, target)
            what = f"{called(kind, card)} needs the {other} {called(other, lacks)}, which does not exist{there or ' any more'}." if lacks else f"{called(kind, card)} needs {'an' if other[0] in 'aeiou' else 'a'} {other} that no longer exists."
            add(*(((other, target, "markets") if (kind, id) not in edits and (other, target) in edits else (kind, id, country(field)))), what[0].upper() + what[1:])
        elif m := says(r"related to (\S+), which does not exist"):
            what = f"{called(kind, card)} is related to {called('concept', card_of('concept', m[0]))}, which does not exist{there or ' any more'}."
            add(*((("concept", m[0], "markets") if (kind, id) not in edits and ("concept", m[0]) in edits else (kind, id, "relations"))), what[0].upper() + what[1:])
        elif m := says(r"same question as (\S+)"):
            other = card_of("article", m[0]) or {}
            def asked(c, own=where):
                return {q.lower(): q for x in (c, *(c.get("by_market", {}).get(k, {}) for k in own)) for q in x.get("questions", [])}
            same = next((q for k, q in asked(card).items() if k in asked(other)), "")
            if m[0] == id:
                add(kind, id, "questions", "The same question is written twice.")
            else:
                mine, theirs = (id, other) if (kind, id) in edits else (m[0], card)
                there = [m for m in markets if m in (card_of("article", mine) or {}).get("markets", markets)]
                there = "" if set(where) >= set(there) else f" in {listed([markets[m] for m in where])}"
                add("article", mine, "questions", f"“{same}” is also a question of the article {called('article', theirs)}{there}. Only one of them can have it.")
        elif m := says(r"no (questions|concepts)"):
            add(kind, id, country(m[0]), "Write at least one question." if m[0] == "questions" else "Choose at least one concept: they decide which rules and products come with it.")
        elif says("no topic"):
            add(kind, id, "topic", "It has no topic, so nobody would find it.")
        elif m := says(r"missing (\w+)") or says(r"(\w+) is not (?:text|ref \w+)"):
            field = country(m[0])
            add(kind, id, field, f"{of(markets[some[0]])} own {label(m[0]).lower()} is empty." if field.startswith(OWN) else f"{label(m[0])} is empty.")
        elif (m := says(r"cannot read (\w[\w-]*)\.(\w+)")) and card_of("concept", m[0]):
            add("concept", m[0], "data", f"The {kind} {called(kind, card)} needs “{m[1].replace('_', ' ')}” in the data of {called('concept', card_of('concept', m[0]))}.")
        elif m := says(r"(\S+) has no owner"):
            add("concept", m[0], "data", f"The {kind} {called(kind, card)} needs “owner” in the data of {called('concept', card_of('concept', m[0]))}.")
        elif m := says(r"(.+) is not a state of (\S+)"):
            add("concept", m[1], "states", f"The {kind} {called(kind, card)} needs “{m[0].replace('_', ' ')}” in the states of {called('concept', card_of('concept', m[1]))}.")
        elif m := says(r"role (\S+) does not resolve (\S+)"):
            add(kind, id, country("reviewed_by"), f"The role {called('role', card_of('role', m[0]))} does not resolve {called('incident', card_of('incident', m[1]))}. Choose another one, or change first what that role resolves.")
        elif m := says(r"review (\S+) already says who looks at it there"):
            add(kind, id, "departments", f"{called('review', card_of('review', m[0]))} already says who looks at it there. Change that one, or choose another department.")
        elif m := says(r"(\w+) is empty"):
            add(kind, id, country(m[0]), f"{label(m[0])} is empty.")
        elif says("nobody can have it: .+"):
            add(kind, id, "", f"Nobody would have the role {called(kind, card)}. Some department has to have it.")
        elif m := says(r"(\w+) is not .+"):
            add(kind, id, country(m[0]), f"{label(m[0])} is not written as it should be.")
        else:
            add(kind, id, "", f"Something in {called(kind, card)} does not fit with the rest of the content. Tell whoever maintains the assistant.")
    return found


# ---- What is missing, and what states a fact

GAP = re.compile(r"\[Missing:\s*([^\]]*)\]", re.IGNORECASE)
UNITS = r"(?:working |business |calendar )?(?:minute|hour|day|week|month|year|time|attempt|euro)s?"
FACT = re.compile(rf"\d|%|€|\b(?:one|two|three|four|five|six|seven|eight|nine|ten|twelve|fifteen|twenty|thirty) {UNITS}\b"
                  r"|\b(?:must|needs? to|required?|requires|at least|at most|only if|no later than|deadline)\b", re.IGNORECASE)


def texts_in(value):
    if isinstance(value, str):
        return [value]
    return [t for x in (value.values() if isinstance(value, dict) else value if isinstance(value, list) else []) for t in texts_in(x)]


def gaps(card, info):
    """The facts that somebody left for later. While there is one, the piece cannot be signed."""
    places = [("", {k: v for k, v in card.items() if k != "by_market"}), *card.get("by_market", {}).items()]
    return [{"field": OWN + m if m else next(f for f, v in part.items() if any(GAP.search(t) for t in texts_in(v))), "what": what,
             "text": f"A fact{f' about {info['markets'][m]['name']}' if m else ''} is missing{f': {what}' if what else ''}. It can be saved and tested, but not signed."}
            for m, part in places for t in texts_in(part) for what in [x.strip() for x in GAP.findall(t)]]


def without_source(card, info):
    """An article that states an amount, a rate, a deadline or a requirement and does not say where it comes from."""
    own = card.get("by_market", {})
    exists = card.get("markets", list(info["markets"]))
    applies = any("answer" not in own.get(m, {}) for m in exists)
    says = [{"field": "source", "text": "No source. It can be saved, and whoever signs will see it."}] if applies and FACT.search(card.get("answer", "")) and not card.get("source") else []
    return says + [{"field": OWN + m, "text": f"No source for {of(info['markets'][m]['name'])} answer. It can be saved, and whoever signs will see it."}
                   for m, x in own.items() if FACT.search(x.get("answer", "")) and not x.get("source")]
