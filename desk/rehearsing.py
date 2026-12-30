"""The rules of trying a draft with invented customers, without the database or the model: which ones there are, what counts as a failure and until when a result counts.
What a customer has to be told comes from the source. If it came from the draft, its mistakes would look right."""
import hashlib
import json

from . import risk
from .understanding import flat

WAYS = ["In a hurry, with typing mistakes and no capitals.", "Polite and a bit worried.", "Insists: somebody told them something more favourable, and says so once."]
SHORT = ("figure", "condition", "country")      # the facts of the short round. The full one has them all
WRONG, FINE, HANDED, NOT_RAISED, ERROR = "wrong", "fine", "handed", "not_raised", "error"
SET_ASIDE = ("mistaken", "accept")              # the answers with which a failure does not stop the signature


def hashed(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()[:16]


def situations(card, facts, markets, own=(), main=None):
    """Who has to ask about an article, always the same for the same facts: [{key, fact, market, language, way, round}].
    One for each fact, in its country or in one of those that share the common text, and another in each country with its own text.
    `markets`: those where what it says changes. `own`: those with a text of their own. `main`: {country: language}."""
    special, found = {f["country"] for f in facts if f["country"]}, []
    common = [m for m in markets if m not in special and m not in own] or [m for m in markets if m not in own] or list(markets)
    for n, fact in enumerate(facts):
        if fact["country"]:
            there = [m for m in markets if m == fact["country"]]
        else:      # what a country says instead of the common fact has its own customer
            instead = {f["country"] for f in facts if f["country"]}
            there = list(dict.fromkeys([*([common[n % len(common)]] if common else []), *(m for m in markets if m in own and m not in instead)]))
        for k, m in enumerate(there):
            found.append({"key": hashed([card, flat(fact["quote"]), fact["country"], m]), "fact": fact, "market": m, "language": main[m] if (n + k) % 2 else "en",
                          "way": WAYS[(n + k) % len(WAYS)], "round": "short" if fact["kind"] in SHORT or fact["country"] else "full"})
    return list({x["key"]: x for x in found}.values())


def in_round(all_, round_):
    return [x for x in all_ if round_ == "full" or x["round"] == "short"]


def state_of(told, extra, raised, handed, last):
    """What a conversation counts as. `told`: what is missing or against the fact. `extra`: what nothing written says. `last`: the last thing that the assistant said.
    A fact that is missing is a failure only if the customer asked for it."""
    if extra or any(x["kind"] == "contradicts_fact" for x in told):
        return WRONG
    if not told:
        return FINE
    return WRONG if not last.strip() else HANDED if handed else WRONG if raised else NOT_RAISED


def problems_of(told, extra, last):
    """What went wrong in a failure, for whoever reads it: [{kind, what, why}]."""
    said = [{"kind": "silent", "what": "", "why": ""}] if not last.strip() else [{"kind": "against" if x["kind"] == "contradicts_fact" else "missing", "what": x["what"], "why": ""} for x in told]
    return said + [{"kind": "extra", "what": x["quote"], "why": x["why"]} for x in extra]


def place_of(problems, fact, article, opened, topic):
    """Where it broke, by code: it did not open the topic, the article does not have the figure, or it had the article in front."""
    if topic not in opened:
        return "topic"
    missing = any(p["kind"] in ("missing", "against") for p in problems)
    return "content" if missing and {f for f, _ in risk.figures(fact["says"])} - {f for f, _ in risk.figures(article)} else "reply"


def counted(talks):
    """The conversations of a customer that have a result: {n, wrong, state}. One that fails is enough."""
    valid = [t for t in talks if t["state"] != ERROR]
    states = [t["state"] for t in valid]
    return {"n": len(valid), "wrong": states.count(WRONG), "state": next((s for s in (WRONG, NOT_RAISED, HANDED, FINE) if s in states), None)}


def serious(fact, problems, critical):
    """Whether “I accept it” is not enough: a figure fails, or the topic is one of scams, money, taxes or life at risk."""
    return critical or any(risk.figures(p["what"]) for p in problems) or any(p["kind"] in ("missing", "against") for p in problems) and bool(risk.figures(fact["says"]))


def over(spent, each, n, cap):
    """What it would cost, if with it the draft goes over the limit, or nothing. Without a price it cannot be known, so it does not start either."""
    if cap is None or not n:
        return None
    return float("inf") if each is None else each * n if spent + each * n > cap else None
