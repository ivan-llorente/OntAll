"""What a new version of a service touches in the cards that somebody signed from an earlier one. What touches nothing is also said, so that nobody has to look for it."""
import re

from .proposing import questions

BREAKS, DISAGREES, ASKS, NOTHING = "breaks", "disagrees", "asks", "nothing"


def changes(old, new, cards):
    """[{how, says, touches: [name of a card]}]. `cards`: those that were signed, as [(kind, card)]. breaks: a step will fail. disagrees: a card says something that is no longer so. asks: people have to say something. nothing: no card uses it."""
    return [*_operations(old, new, cards), *_rules(old, new, cards), *_texts(old, new, cards), *_questions(old, new), *_unused(old, new)]


def _using(cards, operation):
    return [card["name"] for kind, card in cards if kind == "action" and card.get("uses") == operation]


def _operations(old, new, cards):
    for key, was in old.operations.items():
        now = new.operations.get(key)
        if not now:
            yield {"how": BREAKS, "says": f"The operation {was['id']} is no longer there.", "touches": _using(cards, f"{old.id}.{was['id']}")}
        elif now["id"] != was["id"]:
            yield {"how": BREAKS, "says": f"The operation {was['id']} is now called {now['id']}.", "touches": _using(cards, f"{old.id}.{was['id']}")}


def _rules(old, new, cards):
    before, after = ({i["id"]: i for i in c.domain["invariants"]} for c in (old, new))
    names = lambda id: [card["rule"] for kind, card in cards if kind == "policy" and card["id"] == f"{old.concept}-{id}"]      # noqa: E731
    for id in dict.fromkeys([*before, *after]):
        if id not in after:
            yield {"how": DISAGREES, "says": f"The service no longer demands: {before[id]['says']}.", "touches": names(id)}
        elif id not in before:
            yield {"how": DISAGREES, "says": f"The service demands something new: {after[id]['says']}.", "touches": []}
        elif before[id].get("when") != after[id].get("when") or before[id]["says"] != after[id]["says"]:
            yield {"how": DISAGREES, "says": f"It said “{before[id]['says']}”, and now “{after[id]['says']}”.", "touches": names(id)}


def _figures(c):
    return {i["id"]: i["when"][2] for i in c.domain["invariants"] if "when" in i and type(i["when"][2]) in (int, float)}


def stale(old, new):
    """The answers for customers of the new version that still give the figure of a rule that has changed: {question: (the old figure, the new one)}."""
    before, after = _figures(old), _figures(new)
    moved = [(before[k], after[k]) for k in before.keys() & after.keys() if before[k] != after[k]]
    whole = lambda text: re.sub(r"(?<![\d.,])\d{1,3}(?:([.,])\d{3}(?:\1\d{3})*)(?![\d]|[.,]\d)", lambda m: re.sub(r"[.,]", "", m[0]), text)      # noqa: E731  2,000 and 2.000 are 2000
    says = lambda text, n: re.search(rf"(?<![\d.,]){n}(?![\d]|[.,]\d)", whole(text))      # noqa: E731
    return {q: (a, b) for q, text in new.told for a, b in moved if says(text, a) and not says(text, b)}


def _texts(old, new, cards):
    signed = {card["id"] for kind, card in cards if kind == "article"}
    for question, (was, now) in stale(old, new).items():
        yield {"how": DISAGREES, "says": f"The PRD still tells customers {was:,}, and the rule of the service is now {now:,}.", "touches": [question] if signed else []}


def _questions(old, new):
    known = {q["id"] for q in questions(old)}
    for q in questions(new):
        if q["id"] not in known:
            yield {"how": ASKS, "says": q["says"], "touches": []}


def _unused(old, new):
    before, after = set(old.domain["fields"]), set(new.domain["fields"])
    if before != after:
        yield {"how": NOTHING, "says": "Fields inside the service: " + "; ".join(filter(None, [f"{', '.join(sorted(before - after))} {'are' if len(before - after) > 1 else 'is'} gone" if before - after else "", f"{', '.join(sorted(after - before))} {'are' if len(after - before) > 1 else 'is'} new" if after - before else ""])) + ".", "touches": []}
    for d in new.decisions:
        if d["file"] not in {x["file"] for x in old.decisions}:
            yield {"how": NOTHING, "says": f"A new decision explains why: {d['title']}.", "touches": []}
