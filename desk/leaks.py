"""The sentences that only the staff may read, looked for in what is going to a customer. It finds them whole, as they are written in the cards:
one said in other words goes through, and that is what the person who presses the button is for."""
import functools
import re

import wording as reading

LEAST = 4      # words of a sentence that is looked for. A shorter one could be anybody's


def sentences(text):
    return [s for s in (x.strip() for x in re.split(r"(?<=[.!?;:])\s+|\n+", text)) if s]


def flat(text):
    """Only its words, to compare it."""
    return " ".join(re.findall(r"\w+", reading.simple(text)))


def _texts(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, (list, dict)):
        for x in value.values() if isinstance(value, dict) else value:
            yield from _texts(x)


NOT_TEXTS = ("id", "_dep", "_concepts", "may_offer", "hands_over_to", "if_closed", "say_first", "still_allows", "pass_when", "offer_when", "checks", "exception", "second_signature", "signature_minutes", "source", "markets")


def _cards(company, assistant):
    for market in company.info["markets"]:
        for kind in ("procedure", "policy", "reason", "product", "service", "article", "topic", "concept"):
            for card in company.group(market, assistant, kind).values():
                yield kind, card


@functools.lru_cache(maxsize=8)
def internal(company):
    """The internal sentences of a release that no customer can read anywhere: {as it is compared: as it is written}. company: a Company, which never changes."""
    types, fields = company.model["internal"]["types"], company.model["internal"]["fields"]
    found, public = {}, set()
    for kind, card in _cards(company, "agent"):
        whole = kind in types or card.get("only") == "agent"
        for text in _texts({k: v for k, v in card.items() if (whole or k in fields) and k not in NOT_TEXTS and k != "internal_data"}):
            found |= {flat(s): s for s in sentences(text)}
    for card in company.cards["escalation"].values():
        for text in _texts({k: v for k, v in card.items() if k not in NOT_TEXTS and k != "name"}):
            found |= {flat(s): s for s in sentences(text)}
    for _, card in _cards(company, "customer"):
        public |= {flat(s) for text in _texts(card) for s in sentences(text)}
    return {k: s for k, s in found.items() if len(k.split()) >= LEAST and k not in public}


def found(company, texts):
    """The internal sentences that are in any of those texts, as they are written in the cards."""
    said = [f" {flat(t)} " for t in texts if t]
    return [s for k, s in internal(company).items() if any(f" {k} " in t for t in said)]
