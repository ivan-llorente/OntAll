"""What proves each sentence of a proposal, and the question that whoever signs has to answer when the risk is high.
It only reads what the pieces say about their sources: it never judges whether a source is good."""
import json
import re

from assistant.loading import check

from . import drafts, risk
from .languages import KIND
from .wording import FACT, OWN, called, label, the

NONE, PIECE, SENTENCE = "none", "piece", "sentence"      # without a source, with one of the whole piece, with one that says that it proves that sentence
STRENGTH = [NONE, PIECE, SENTENCE]
NOT_PROVED = ("name", "questions", "source", "topic")      # names and what customers ask state nothing
PROVED = ("text", "list", "map")                           # the forms of a field that say something. The rest are links between pieces and data for the rules


# ---- A text with what changes marked, sentence by sentence

def lines(marked):
    """Pieces of text, where the odd ones are what changes, cut into sentences: [{"parts": pieces, "changed"}]. They are the same as those of risk.sentences."""
    text, at, found = "".join(marked), 0, []
    for sentence in risk.sentences(text):
        begins = text.index(sentence, at)
        at = begins + len(sentence)
        parts, here = [], 0
        for piece in marked:
            parts.append(piece[max(0, begins - here):max(0, at - here)])
            here += len(piece)
        found.append({"parts": parts, "changed": any(p.strip() for p in parts[1::2])})
    return found


# ---- What proves it

def _sources(sentence, card):
    """The sources that speak of a sentence: those that say so and, after them, those of the whole piece."""
    own = [x for x in check.sources(card) if x.get("proves") and risk.has_source(sentence, {"source": [x]})]
    return own, [x for x in check.sources(card) if not x.get("proves")]


def _fields(documents, kind):
    return [f for f, wanted in drafts.fields_of(documents["model"], kind).items() if wanted in PROVED and f not in NOT_PROVED] if kind not in ("topic", KIND) else []


def _texts(documents, cards, kind, card, fields):
    """The sentences of some fields of a card, as the page shows them: [(field, text)]."""
    return [(f, s) for f in card if f in fields for s in risk.sentences(drafts._said(documents, cards, kind, f, card[f]))]


def _said_before(together, body, m, markets):
    """The sentences that the customers of a place already got from any of the articles that were split or joined with this one. For the common text, in all the countries that get it."""
    places = [m] if m else [x for x in body.get("markets", markets) if "answer" not in body.get("by_market", {}).get(x, {})]
    each = [{s for card in together if (there := risk.in_market(card, x)) for s in risk.sentences(there["answer"])} for x in places]
    return set.intersection(*each) if each else {s for card in together for s in risk.sentences(card["answer"])}


def of_piece(documents, cards, kind, e, together=()):
    """Each sentence that the proposal says, by parts: the common text, and that of each country that changes its own.
    [{"field", "name", "sentences": [{"n", "text", "new", "fact", "figure", "proof", "sources"}]}]. `new`: some customer did not get it before.
    `together`: as they were, the articles that were split or joined with this one."""
    before, body, markets, found = e["before"], e["body"], documents["company"]["markets"], []
    fields = _fields(documents, kind)
    if not body or not fields:
        return []
    changed = drafts.differing(before, body, markets)
    begins = before and set(body.get("markets", markets)) - set(before.get("markets", markets))      # where it begins to exist, all of it is new
    for f in [f for f in dict.fromkeys([*body, *changed]) if f in fields and f in body and (f in changed or begins or kind in risk.RULES)] + [f for f in changed if f.startswith(OWN)]:
        m = f.removeprefix(OWN) if f.startswith(OWN) else None
        now, was = (x.get("by_market", {}).get(m, {}) if m else {f: x[f]} if f in x else {} for x in (body, before or {}))
        known = _said_before(together, body, m, markets) if together else set()
        old = {s for _, s in _texts(documents, cards, kind, was, fields)} | known
        moved, all_new, said = {x: bool(risk.changed_figures(was.get(x), now.get(x))) for x in fields}, bool(begins and (not m or m in begins)), []
        for n, (field, text) in enumerate(_texts(documents, cards, kind, now, now), 1):      # numbered as they are read, also when what a country has of its own begins with its questions
            if field not in fields:
                continue
            own, whole = _sources(text, now if m else body)
            new = text not in known if all_new else text not in old
            said.append({"n": n, "text": text, "new": new, "fact": bool(FACT.search(text)), "figure": new and moved[field] and bool(risk.figures(text)),
                         "proof": SENTENCE if own else PIECE if whole else NONE, "sources": own + whole})
        if said:
            found.append({"field": f, "name": markets[m]["name"] if m else label(f), "sentences": said})
    return found


def question(documents, cards, edits, together=None):
    """The sentence that whoever signs a high risk change has to answer for, or nothing if the proposal says nothing new.
    First those that state a figure, a deadline or a requirement; among them, the one with the weakest proof and, if they are equal, one with a figure that changes."""
    markets, all_ = documents["company"]["markets"], []
    for (kind, id), e in edits.items():
        if kind in risk.ORGANISES or kind == "department" and risk.rules(kind, e):      # the company decides how it shares its work, so no document proves it
            continue
        parts = of_piece(documents, cards, kind, e, (together or {}).get((kind, id), ()))
        there = [(p, s) for p in parts for s in p["sentences"] if s["new"]] or [(p, s) for p in parts for s in p["sentences"] if kind in risk.RULES]      # a rule may change without changing its text
        all_ += [(not s["fact"], STRENGTH.index(s["proof"]), not s["figure"], len(all_) + n, (kind, id), p["field"], s) for n, (p, s) in enumerate(there)]
    if not all_:
        return None
    *_, (kind, id), field, s = min(all_, key=lambda x: x[:4])
    where = f"sentence {s['n']}" + ("" if field == "answer" else f" of {markets[field.removeprefix(OWN)]['name']}" if field.startswith(OWN) else f" of {the(field)}")
    return {"kind": kind, "card": id, "field": field, "n": s["n"], "text": s["text"], "where": where + (f", in {called(kind, edits[kind, id]['body'])}" if len(edits) > 1 else ""),
            "proof": s["proof"], "sources": s["sources"]}


# ---- What somebody has already said no to

def _alike(card):
    return {k: v for k, v in card.items() if k not in ("source", "reviewed", "by_market")} | {"by_market": {m: {k: v for k, v in x.items() if k != "source"} for m, x in card.get("by_market", {}).items()}}


def _proofs(card):
    return {tuple(sorted(x.items())) for part in (card, *card.get("by_market", {}).values()) for x in check.sources(part)}


def _refused(db, company, kind, id, ends):
    """The last ones first: requests that ended like that and changed this piece, with the piece as they wanted it."""
    return [{**r, "body": x["body"]} for r in db.all("""select q.id, q.draft, q.edits, q.ended_by, q.ended_at, d.title,
                (select reason from signature where request = q.id and decision <> 'approve' order by id desc limit 1) as reason
                from signature_request q join draft d on d.id = q.draft where d.company = %s and q.ended = any(%s) and q.edits @> %s::jsonb order by q.id desc limit 200""",
            company, ends, json.dumps([{"kind": kind, "card": id}])) for x in r["edits"] if (x["kind"], x["card"]) == (kind, id)]


def rejected_before(db, company, edits, draft=None):
    """The proposals that were rejected with the same text of a piece, if there is no new source now: whoever writes and whoever signs see why."""
    found = {}
    for (kind, id), e in edits.items():
        for r in _refused(db, company, kind, id, ["rejected"]):
            same = not e["body"] and not r["body"] or e["body"] and r["body"] and _alike(e["body"]) == _alike(r["body"]) and _proofs(e["body"]) <= _proofs(r["body"])
            if same and r["draft"] != draft:
                found.setdefault(r["id"], {k: r[k] for k in ("draft", "title", "reason", "ended_by", "ended_at")})
    return [found[k] for k in sorted(found, reverse=True)]


def already_refused(db, company, documents, cards, kind, id, body):
    """The sentences of `body` that somebody sent back or rejected and that have no new source. The AI does not propose them again: the features where it writes ask here.
    `cards`: the published ones. What is published now was accepted later."""
    fields = _fields(documents, kind)

    def said(card):
        return {re.sub(r"\s+", " ", s) for part in (card, *card.get("by_market", {}).values()) for _, s in _texts(documents, cards, kind, part, fields)} if card else set()
    published, mine, found = said(cards[kind].get(id)), said(body), []
    for r in _refused(db, company, kind, id, ["returned", "rejected"]):
        if r["body"] and _proofs(body) <= _proofs(r["body"]):
            found += [s for s in mine & said(r["body"]) if s not in published and s not in found]
    return found
