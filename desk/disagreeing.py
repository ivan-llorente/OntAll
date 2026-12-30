"""What somebody is writing against what is already said: when it is a clash, what may be shown of what the AI points out, and what each answer does to the pieces.
Only rules: nothing here reads the database or calls a model. desk/disagreements.py looks for the pieces, asks the AI and keeps the answers."""
import copy
import dataclasses
import re

from assistant.loading import check

from . import clashes, organise, risk, suggesting
from .content import EDITED

READ = ("article", "product", "service", "reason", "policy")      # what is compared with an article. The rest says nothing that a customer reads
SAID = {"product": "description", "service": "description", "reason": "say", "policy": "rule"}
ANSWERS = ("published", "version", "both", "right", "ask")
VERSION, DUPLICATE, DATUM, NOTHING = "version", "duplicate", "datum", "nothing"      # what two pieces are to each other, as the AI labels them
DOUBT = "doubt"      # code sees two figures, and the AI has read both texts and says why both can be true
FIRST = {VERSION: "version", DUPLICATE: "published", DATUM: "both"}      # which answer is offered first. All of them can be chosen


@dataclasses.dataclass(frozen=True)
class View:
    """What a piece says in some countries. part: whose text it is, "" for the common one. lines: [(the field, its text)]."""
    kind: str
    id: str
    part: str
    markets: frozenset
    questions: tuple
    lines: tuple

    @property
    def text(self):
        return "\n".join(t for _, t in self.lines)

    @property
    def says(self):
        """All that it says, to know whether it is still the same."""
        return [self.kind, self.id, self.part, sorted(self.markets), list(self.questions), self.text]


@dataclasses.dataclass(frozen=True)
class Clash:
    """Two sentences that cannot both be told to the same customer. by: "code" or "ai". label: what the AI says that the two pieces are, or nothing."""
    mine: View
    other: View
    said: str
    published: str
    by: str
    label: str = ""
    why: str = ""

    @property
    def pair(self):
        return self.mine.id, self.other.kind, self.other.id

    @property
    def blocks(self):
        return self.label not in (DUPLICATE, DOUBT)

    @property
    def markets(self):
        return self.mine.markets & self.other.markets


# ---- What each piece says

def _lines(kind, card):
    if kind == "article":
        return (("answer", card.get("answer", "")),)
    terms = tuple((f"terms.{name}", str(value)) for name, value in (card.get("terms") or {}).items())
    return tuple((f, t) for f, t in ((SAID[kind], card.get(SAID[kind], "")), *((("hours", card.get("hours", "")),) if kind == "service" else ()), *terms) if t)


def _asked(kind, card):
    return tuple(card.get("questions", ())) if kind == "article" else tuple(filter(None, [card.get("name") or card.get("means")]))


def views(kind, card, markets):
    """The common text, for the countries that get it, and that of each country with one of its own."""
    if not card or kind not in READ:
        return []
    exists, found = organise.exists(card, markets), []
    own = {m: x for m in exists if (x := {f: v for f, v in organise.own(card, m).items() if f != "source"})}
    if common := frozenset(m for m in exists if m not in own):
        found.append(View(kind, card["id"], "", common, _asked(kind, card), _lines(kind, card)))
    for m, x in own.items():
        whole = {**card, **{f: {**card[f], **v} if isinstance(v, dict) and isinstance(card.get(f), dict) else v for f, v in x.items()}}
        found.append(View(kind, card["id"], m, frozenset([m]), _asked(kind, whole), _lines(kind, whole)))
    return found


def print_of(mine, other):
    """What the AI would read of a pair. While it is the same, it is not asked again."""
    return suggesting.digest([[v.says for v in mine], [v.says for v in other]])


# ---- When it is a clash

def _sentence(text, figure):
    """The sentence that writes a figure."""
    return next((s for s in risk.sentences(text) if figure in s), text)


def by_figures(mine, other):
    """What code sees in two texts that are asked the same: figures of the same kind with nothing in common."""
    found = suggesting._clash(mine.text, other.text)
    return Clash(mine, other, _sentence(mine.text, found[0][0][0]), _sentence(other.text, found[0][1][0]), "code") if found else None


def _flat(text):
    return " ".join(text.split())


def _quoted(view, quote):
    """The words of a text that somebody says to be copying, as they are in it, or nothing. A quote of one or two letters proves nothing."""
    words = quote.split()
    found = words and len(_flat(quote)) > 2 and re.search(r"\s+".join(map(re.escape, words)), view.text)
    line = found and next((t for _, t in view.lines if found[0] in t), None)
    return line and next((s for s in risk.sentences(line) if found[0] in s), found[0])


def label_of(same_question, same_facts, clash):
    """What two pieces are, from what the AI answers to two separate questions."""
    return (DUPLICATE if same_facts else VERSION if clash else NOTHING) if same_question else DATUM if clash and not same_facts else NOTHING


def _figures(text):
    return {worth for worth, _ in risk.figures(text)}


def checked(mine, others, label, said, published, why):
    """What the AI says of a pair, if code can prove it: both sentences are written as it copies them, some country gets both, and they do not give the same figures. Otherwise nothing."""
    if label not in FIRST:
        return None
    for a in mine:
        for b in others:
            x, y = (a.markets & b.markets) and _quoted(a, said), _quoted(b, published)
            if x and y and (label == DUPLICATE or _flat(x) != _flat(y) and not (_figures(x) and _figures(x) == _figures(y))):
                return Clash(a, b, x, y, "ai", label, _flat(why)[:300])
    return None


def together(code, ai, reason=""):
    """One notice for each pair. What code sees is never hidden by the AI, and the label of the AI is added. reason: why the AI says that both can be true. Then the notice is still there, but it stops nobody, and whoever signs reads it."""
    if code and not ai and reason:
        return dataclasses.replace(code, label=DOUBT, why=reason)
    if code and ai and ai.blocks:
        return dataclasses.replace(code, by="both", label=ai.label, why=ai.why)
    return code or ai


def ordered(all_):
    """The rules of the company first, then what has figures, then the rest, and last what only repeats."""
    return sorted(all_, key=lambda c: (not c.blocks, c.other.kind != "policy", not (_figures(c.said) and _figures(c.published)), c.other.kind, c.other.id))


def figures_of(clash):
    """The only figure that is not the same, as each one writes it, or nothing: then the whole sentence is what changes."""
    a, b = ({worth: said for worth, said in risk.figures(t)} for t in (clash.said, clash.published))
    mine, theirs = ([x for w, x in one.items() if w not in other] for one, other in ((a, b), (b, a)))
    units = [{w[1] for w in one if w not in other and isinstance(w, tuple)} for one, other in ((a, b), (b, a))]
    return (mine[0], theirs[0]) if len(mine) == len(theirs) == 1 and units[0] == units[1] else None


# ---- What each answer does

def offered(clash, new, may):
    """The answers that this person can give, the first one first. new: whether the piece is not published yet. may: whether they can change the other one."""
    article = clash.other.kind == "article"
    if clash.label == DUPLICATE:
        return ["published"] if new else []
    all_ = ["published", *(["version"] if new and article and may else []), *(["both"] if may and clash.other.kind in EDITED else []), "right", "ask"]
    first = FIRST.get(clash.label)
    if first == "version" and first not in all_ and may:
        first = "both"
    return [first, *(a for a in all_ if a != first)] if first in all_ else all_


def _put(body, field, market, old, new):
    """Another sentence in place of one, in the common text or in that of a country, which begins as the common one."""
    if market:
        name, _, line = field.partition(".")
        own = body.setdefault("by_market", {}).setdefault(market, {})
        whole = clashes.value_at(body, name if line else field, market)
        if line and line not in (own.get(name) or {}):
            own[name] = {**(own.get(name) or {}), line: whole[line]}
        elif not line and name not in own:
            own[name] = whole
    if clashes.swap(body, field, market, old, new):
        clashes._cite(body, market, old, None, [])      # what proved the old sentence does not prove this one
        return True
    return False


def _where(view, quote):
    return next(f for f, t in view.lines if quote in t)


def corrected(clash, body):
    """What somebody was writing, with what is published in its place."""
    body, pair = copy.deepcopy(body), figures_of(clash)
    new = clash.said.replace(pair[0], pair[1], 1) if pair else clash.published
    _put(body, _where(clash.mine, clash.said), clash.mine.part, clash.said, new)
    return body


def _sources(body, market, quote):
    """What proves a sentence of a piece: its own sources, and those that prove all of it."""
    part = body.get("by_market", {}).get(market, {}) if market else body
    return [x for x in check.sources(part) if x.get("proves") in (None, "", quote)]


def with_mine(clash, body, mine):
    """The other piece with the fact of this one, only in the countries where both are."""
    body, pair = copy.deepcopy(body), figures_of(clash)
    new = clash.published.replace(pair[1], pair[0], 1) if pair else clash.said
    field, proof = _where(clash.other, clash.published), [{**x, "proves": new} for x in _sources(mine, clash.mine.part, clash.said)]
    for m in [clash.other.part] if clash.markets == clash.other.markets else sorted(clash.markets):
        if _put(body, field, m, clash.published, new) and proof:
            part = body["by_market"][m] if m else body
            part["source"] = [*check.sources(part), *proof]
    return body


@dataclasses.dataclass
class Version:
    """body: the other article as it would be. lost: the sentences that nobody would say any more. own: the countries that keep a text of their own. nowhere: those that this one had and that one does not."""
    body: dict
    lost: list
    own: list
    nowhere: list


def _answer(card, market=""):
    part = card.get("by_market", {}).get(market, {})
    return part if "answer" in part else card


def next_version(clash, body, mine, markets, keep=()):
    """The other article with the text of this one, which stops being an article apart. It keeps its id, its topic and its questions. keep: sentences of the old text that stay."""
    result, there, here = copy.deepcopy(body), organise.exists(body, markets), organise.exists(mine, markets)
    apart = {m for m in there if "answer" in organise.own(body, m)} - {clash.other.part}
    common, target = {m for m in there if "answer" not in organise.own(body, m)}, {}
    if clash.other.part:
        target[clash.other.part] = _answer(mine, clash.other.part)
    elif common <= {m for m in here if "answer" not in organise.own(mine, m)}:
        target[""] = _answer(mine)
    else:
        target |= {m: _answer(mine, m) for m in common if m in here}
    target |= {m: organise.own(mine, m) for m in here if m in there and "answer" in organise.own(mine, m)}
    lost = {}
    for m, text in target.items():
        old, new = _answer(body, m)["answer"], text["answer"]
        gone = [s for s in risk.sentences(old) if _flat(s) not in _flat(new) and s != clash.published]
        lost |= dict.fromkeys(gone)
        part = result if not m else result.setdefault("by_market", {}).setdefault(m, {})
        part["answer"] = " ".join([new, *(s for s in gone if s in keep)])
        sources = [*check.sources(text), *(x for x in check.sources(_answer(body, m)) if x.get("proves") and x["proves"] in keep)]
        part.pop("source", None)
        if sources:
            part["source"] = sources
    known = {_flat(q).lower() for q in body["questions"]}
    result["questions"] = [*body["questions"], *(q for q in mine["questions"] if _flat(q).lower() not in known)]
    return Version(result, [s for s in lost if s not in keep], sorted(apart - target.keys()), sorted(set(here) - set(there)))


# ---- In words

def button(answer, clash):
    pair = figures_of(clash)
    if answer == "published" and clash.label == DUPLICATE:
        return "Use the one that exists"
    return {"published": f"{pair[1]} is right" if pair else "What is published is right", "version": "Make mine the new version", "both": f"Keep both, with {pair[0]}" if pair else "Keep both, with mine",
            "right": "Both are right", "ask": "I do not know, ask its owner"}[answer]


def left(name, other):
    return f"{name[0].upper()}{name[1:]} does not say what {other} says. Answer it below the field."
