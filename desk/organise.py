"""Changing where things are and not what they say: moving an article to another topic, splitting it in two, joining two, or giving a country its own answer.
Each function receives cards and returns cards, notices and losses. None of them touches the database, and none loses a text without saying so."""
import dataclasses
import re

from assistant.loading import check

from . import risk
from .errors import Mistake
from .people import listed
from .wording import GAP

COMMON = "*"                                  # the text that is for every country, beside the codes of the countries
SIDES = {"A": ("A",), "B": ("B",), "both": ("A", "B"), "out": ()}      # where a sentence goes. "out": somebody has decided that it is not said any more
HALF = {"A": "the first one", "B": "the second one"}


@dataclasses.dataclass
class Result:
    cards: dict                                              # {(kind, id): the card as it will be, or None if it goes}. Only those that change
    notices: list = dataclasses.field(default_factory=list)  # [{"kind", "text"}]: what to look at first
    lost: list = dataclasses.field(default_factory=list)     # [{"where", "text"}]: what nobody will say any more, because somebody has chosen so
    open: list = dataclasses.field(default_factory=list)     # [{"at", "text"}]: what has to be decided before it can be saved
    rows: list = dataclasses.field(default_factory=list)     # of a join: what each article says in each country, and what stays


# ---- A text, sentence by sentence

def sentences(text):
    """[(what goes before it, the sentence)]. Put together again they are the same text, letter by letter."""
    found, at = [], 0
    for m in [*re.finditer(r"(?<=[.!?])\s+(?=[^\sa-z])|\n+", text), None]:
        said = text[at:m.start() if m else len(text)]
        if m and (said.count("[") > said.count("]") or re.fullmatch(r"\s*\d+[.)]", said)):      # inside a gap, or the number of a list
            continue
        if said:
            found.append((text[found[-1][2]:at] if found else "", said, m.start() if m else len(text)))
        at = m.end() if m else at
    return [(before, said) for before, said, _ in found]


def together(parts):
    return "".join((before if n else "") + said for n, (before, said) in enumerate(parts))


# ---- A card in each country

def exists(card, markets):
    return [m for m in markets if m in card.get("markets", markets)]


def own(card, market):
    return card.get("by_market", {}).get(market, {})


def _source(card, market):
    """What proves the answer that a country gets. The common source proves nothing of a text of its own."""
    mine = own(card, market)
    return mine.get("source") if "answer" in mine else mine.get("source", card.get("source"))


def in_full(card, market):
    """What the article says there, whole."""
    mine = own(card, market)
    return {**{f: mine.get(f, card[f]) for f in ("questions", "answer", "concepts") if f in card or f in mine}, "source": _source(card, market)}


def simplified(common, whole, markets):
    """The card with whole texts for each country, {market: in_full}, leaving in each one only what is not as the common one. The rest of what a country had of its own is in `common`."""
    left, rest = {}, common.get("by_market", {})
    for m in exists(common, markets):
        mine = {f: v for f, v in whole[m].items() if v and f != "source" and v != common.get(f)}
        if whole[m]["source"] and whole[m]["source"] != common.get("source"):
            mine["source"] = whole[m]["source"]
        mine = {**{f: v for f, v in rest.get(m, {}).items() if f not in ("questions", "answer", "concepts", "source")}, **mine}
        if common.get("needs_market_answer") and not mine and GAP.search(common["answer"]):      # the same fact is missing, but each country has its own
            mine = {"answer": GAP.sub(lambda x, m=m: f"[Missing: {x[1].strip()}, in {markets[m]['name']}]", common["answer"])}
        if mine:
            left[m] = mine
    result = {k: v for k, v in common.items() if k != "by_market" and v is not None}
    if result.get("needs_market_answer") and set(exists(common, markets)) - left.keys():      # some country gets the common text now, because it says the same
        del result["needs_market_answer"]
    return {**result, **({"by_market": left} if left else {})}


def _name(card):
    return f"“{card['questions'][0]}”" if card.get("questions") else "an article without questions"


def _once(texts):
    return list({" ".join(t.lower().split()): t for t in reversed(texts)}.values())[::-1]


# ---- Move

def articles_in(articles, markets):
    """How many articles each topic has in each country: {topic: {market: n}}."""
    found = {}
    for a in articles.values():
        for m in exists(a, markets):
            there = found.setdefault(a.get("topic"), {})
            there[m] = there.get(m, 0) + 1
    return found


def emptied(cards, result, markets):
    """The topics that are left without articles, notices to look at first: in every country, or only in some."""
    after = {i: c for i, c in {**cards["article"], **{id: c for (kind, id), c in result.cards.items() if kind == "article"}}.items() if c}
    was, now, found = articles_in(cards["article"], markets), articles_in(after, markets), []
    for topic, there in was.items():
        gone = [m for m in there if not now.get(topic, {}).get(m)]
        if topic not in cards["topic"] or not gone:
            continue
        name = cards["topic"][topic]["name"]
        if len(gone) == len(there):
            goes = result.cards.get(("topic", topic), 0) is None
            found.append({"kind": "empty", "topic": topic, "name": name, "removed": goes, "text": f"“{name}” is left with no articles, and it is removed too." if goes else f"“{name}” is left with no articles. It cannot be published like that: remove it, or move something into it."})
        else:
            found.append({"kind": "empty_in", "topic": topic, "name": name, "text": f"“{name}” is left with no articles in {listed([markets[m]['name'] for m in markets if m in gone])}, so it will not be there."})
    return found


def move(cards, markets, articles, to, new=None, remove=()):
    """Articles to another topic, and nothing else of them changes. `new`: the topic `to` does not exist yet, and this is it: {"name", "covers"}. `remove`: the topics to remove if they are left empty."""
    if not cards["topic"]:
        raise Mistake("This company has no topics of its own: the program makes one from each concept, so nothing can be moved.")
    if not articles or any(a not in cards["article"] for a in articles):
        raise Mistake("Choose at least one article." if not articles else "There is no such article.", "articles")
    if not new and to not in cards["topic"]:
        raise Mistake("Choose where it goes.", "to")
    moved = {a: cards["article"][a] for a in articles if cards["article"][a]["topic"] != to}
    if not moved:
        raise Mistake("It is in that topic already.", "to")
    result = Result({("article", a): {**card, "topic": to} for a, card in moved.items()})
    if new:
        first = cards["topic"].get(next(iter(moved.values()))["topic"], next(iter(moved.values())))
        result.cards = {("topic", to): {"id": to, "_dep": first["_dep"], **new, "concepts": list(dict.fromkeys(c for a in moved.values() for c in a["concepts"]))}, **result.cards}
    for notice in emptied(cards, result, markets):      # only an empty one can be removed
        if notice["kind"] == "empty" and notice["topic"] in remove:
            result.cards[("topic", notice["topic"])] = None
    result.notices = emptied(cards, result, markets)
    return result


# ---- Split

def to_divide(card, markets):
    """What somebody has to share out: the questions, and the sentences of the common text and of each country that has its own.
    {"questions": [{"id", "text", "market"}], "texts": [{"market", "used_in", "sentences": [{"id", "text"}]}]}"""
    places = [(COMMON, card), *((m, own(card, m)) for m in exists(card, markets))]
    return {"questions": [{"id": f"{m}.q.{n}", "text": q, "market": m} for m, part in places for n, q in enumerate(part.get("questions", []))],
            "texts": [{"market": m, "used_in": [m] if m != COMMON else [x for x in exists(card, markets) if "answer" not in own(card, x)],
                       "sentences": [{"id": f"{m}.s.{n}", "text": s} for n, (_, s) in enumerate(sentences(part["answer"]))]} for m, part in places if "answer" in part]}


def _proofs(source, text):
    """The sources that still prove something of a text: those of the whole piece, and those of a sentence that is in it."""
    if not source or not GAP.sub("", text).strip():
        return None
    left = [x for x in check.sources({"source": source}) if not x.get("proves") or any(risk.has_source(s, {"source": [x]}) for s in risk.sentences(text))]
    return source if len(left) == len(check.sources({"source": source})) else left or None


def split(card, markets, sides, about=None, add=None, new="new-article", today=None):
    """An article in two. `sides`: where each question and each sentence of `to_divide` goes. `about`: what each half is about, for the gaps. `add`: new questions for each half.
    The first one, A, keeps the id. A country whose text says nothing of a half gets a gap there, not the text of another country."""
    parts, about, add = to_divide(card, markets), about or {}, add or {}
    ids = {q["id"]: q for q in parts["questions"]} | {s["id"]: {**s, "market": t["market"]} for t in parts["texts"] for s in t["sentences"]}
    if any(k not in ids or v not in SIDES or ".q." in k and v == "both" for k, v in sides.items()):
        raise Mistake("That is not in this article any more. Look at it again.", "sides")
    named = {COMMON: "the common text", **{m: x["name"] for m, x in markets.items()}}
    result = Result({})
    for k, x in ids.items():
        if k not in sides:
            result.open.append({"at": k, "text": f"This {'question' if '.q.' in k else 'sentence'} would be lost, in {named[x['market']]}: “{x['text']}”"})
        elif not SIDES[sides[k]]:
            result.lost.append({"where": named[x["market"]], "text": x["text"]})

    def side(half):
        def questions(m):
            return [q["text"] for q in parts["questions"] if q["market"] == m and half in SIDES[sides.get(q["id"], "out")]]

        def answer(m):
            part = card["answer"] if m == COMMON else own(card, m)["answer"]
            return together([s for n, s in enumerate(sentences(part)) if half in SIDES[sides.get(f"{m}.s.{n}", "out")]]) or f"[Missing: {topic}]"
        common = questions(COMMON) + list(add.get(half, []))
        topic = (about.get(half) or (common[0].rstrip("?¿!. ") if common else "what it answers")).replace("[", "(").replace("]", ")")
        if not common:
            result.open.append({"at": f"add.{half}", "text": f"Write or choose at least one question for {HALF[half]}."})
        said, whole = answer(COMMON), {}
        for m in exists(card, markets):
            mine = own(card, m)
            text = answer(m) if "answer" in mine else said
            whole[m] = {**in_full(card, m), "questions": questions(m) + list(add.get(half, [])) if "questions" in mine and questions(m) else common, "answer": text, "source": _proofs(_source(card, m), text)}
            if "answer" in mine and GAP.fullmatch(text):
                result.notices.append({"kind": "gap", "text": f"{markets[m]['name']}, in {HALF[half]}: {text}"})
        if GAP.fullmatch(said):
            result.notices.append({"kind": "gap", "text": f"The common text, in {HALF[half]}: {said}"})
        return simplified({**card, "questions": common, "answer": said, "source": _proofs(card.get("source"), said)}, whole, markets)
    second = {**side("B"), "id": new}
    result.cards = {("article", card["id"]): side("A"), ("article", new): {**second, **({"reviewed": today} if today else {})}}
    result.notices.sort(key=lambda n: HALF["A"] not in n["text"])
    return result


# ---- Join

def _different(a, b):
    """The figures that are not the same in two texts, as each one writes them, or nothing."""
    x, y = ({worth: said for worth, said in risk.figures(t)} for t in (a, b))
    return None if x.keys() == y.keys() else {"a": [x[k] for k in x if k not in y], "b": [y[k] for k in y if k not in x]}


def _reader(card):
    return card.get("only"), bool(card.get("only_customers"))


def join(a, b, markets, choices=None):
    """Two articles in one: `a`, that keeps its id. `choices`: for the common text and for each country, "A", "B" or {"text": a new one}.
    Without a choice, a country's own answer stays, and where only one of them exists, so does that one. If both have their own, or the common ones give different figures, somebody has to choose."""
    choices = choices or {}
    if a["id"] == b["id"]:
        raise Mistake("Choose two different articles.", "other")
    if _reader(a) != _reader(b):
        raise Mistake("One of them is only for some readers and the other is for everybody, so they cannot be joined.", "other")
    there = {m: (m in exists(a, markets), m in exists(b, markets)) for m in markets}
    shared = [m for m in markets if all(there[m]) and "answer" not in own(a, m) and "answer" not in own(b, m)]      # the countries where the common text of one replaces that of the other
    result = Result({})

    def chosen(at, x, y, by_default):
        """What stays in a place: (the text, its source, the choice)."""
        choice = choices.get(at) or by_default
        if isinstance(choice, dict):
            text = choice.get("text")
            if not isinstance(text, str) or not text.strip():
                return None, None, choice
            return text, _mixed(x, y, text), choice
        if choice not in ("A", "B", None) or choice and not (x, y)[choice == "B"]:
            raise Mistake("That text is not there any more. Look at it again.", "choices")
        side = {"A": x, "B": y, None: x or y}[choice]
        return side["answer"], side["source"], choice

    whole = {}
    common = [{"answer": c["answer"], "source": c.get("source")} for c in (a, b)]
    figures = _different(common[0]["answer"], common[1]["answer"])
    said, proof, choice = chosen(COMMON, *common, None if shared and figures else "A")
    result.rows.append({"market": COMMON, "a": common[0]["answer"], "b": common[1]["answer"], "own": [], "used_in": shared, "text": said, "choice": choice, "figures": figures, "same": common[0]["answer"] == common[1]["answer"]})
    if not choice or not said:
        result.open.append({"at": COMMON, "text": "The two common texts give different figures. Choose which one stays." if not choice else "Write the new common text."})
    for m in markets:
        x, y = (in_full(c, m) if is_ else None for c, is_ in zip((a, b), there[m], strict=True))
        if not x and not y:
            continue
        has = ["answer" in own(c, m) for c in (a, b)]
        same, by_rule = bool(x and y) and x["answer"] == y["answer"], None
        if not x or not y or same or has[0] != has[1]:
            by_rule = "A" if x and (not y or same or has[0]) else "B"
        if m in shared and not choices.get(m) and not same:      # it gets the common text, whichever it is
            text, source, choice = said, proof, "common"
        else:
            text, source, choice = chosen(m, x, y, by_rule)
        if not choice or not text and choice != "common":
            result.open.append({"at": m, "text": f"In {markets[m]['name']} each one has its own answer. Choose which one stays." if not choice else f"Write the new text for {markets[m]['name']}."})
        figures = x and y and _different(x["answer"], y["answer"])
        result.rows.append({"market": m, "a": x and x["answer"], "b": y and y["answer"], "own": [s for s, is_ in zip("AB", has, strict=True) if is_], "text": text, "choice": choice, "figures": figures or None, "same": same})
        whole[m] = {"questions": _once([*(x or a)["questions"], *(y or b)["questions"]]), "answer": text or "", "source": source,
                    "concepts": list(dict.fromkeys([*(x or a).get("concepts", []), *(y or b).get("concepts", [])]))}
        if not x or not y:
            missing = a if not x else b
            result.notices.append({"kind": "begins", "market": m, "text": f"In {markets[m]['name']}, {_name(missing)} had no answer and now it will. Confirm it with its market reviewer."})
    for r in result.rows:      # what each one said in a place and is not said there any more
        for text in {r["a"], r["b"]} - {None}:
            for s in risk.sentences(text):
                if r["text"] and s not in risk.sentences(r["text"]) and (r["market"] != COMMON or not any(s in risk.sentences(x["text"] or "") for x in result.rows[1:])):
                    result.lost.append({"where": markets[r["market"]]["name"] if r["market"] != COMMON else "the common text", "text": s})
        if r["figures"] and r["market"] not in shared and (r["market"] != COMMON or shared):
            result.notices.append({"kind": "figures", "text": _says(r, markets)})
    where = [m for m in markets if any(there[m])]
    flag = any(c.get("needs_market_answer") for c in (a, b))
    base = {**{k: v for k, v in a.items() if k not in ("markets", "by_market", "needs_market_answer")}, "questions": _once([*a["questions"], *b["questions"]]), "answer": said or "", "source": proof,
            "concepts": list(dict.fromkeys([*a["concepts"], *b["concepts"]])), **({"markets": where} if len(where) < len(markets) else {}), **({"needs_market_answer": True} if flag else {})}
    rest = {m: {**own(b, m), **own(a, m)} for m in where}
    result.cards = {("article", a["id"]): simplified({**base, "by_market": rest}, whole, markets), ("article", b["id"]): None}
    if a.get("topic") != b.get("topic"):
        result.notices.append({"kind": "topic", "text": "They are in different topics. The one that stays does not move."})
    result.lost = _by_text(result.lost)
    return result


def _says(row, markets):
    f, at = row["figures"], "The common texts" if row["market"] == COMMON else f"In {markets[row['market']]['name']}, the two texts"
    return f"{at} give different figures: {' and '.join(filter(None, (f'one says {listed(f['a'])}' if f['a'] else '', f'the other says {listed(f['b'])}' if f['b'] else '')))}."


def _by_text(lost):
    """Each sentence once, with all the places where it is lost."""
    found = {}
    for x in lost:
        found.setdefault(x["text"], []).append(x["where"])
    return [{"where": listed(list(dict.fromkeys(where))), "text": text} for text, where in found.items()]


def _mixed(x, y, text):
    """The sources of a new text: each one proves only the sentences that it had in its own article."""
    said, found = risk.sentences(text), []
    for side in filter(None, (x, y)):
        for one in check.sources({"source": side["source"]} if side["source"] else {}):
            kept = [s for s in said if s in risk.sentences(side["answer"]) and risk.has_source(s, {"source": [one]})]
            found += [{**one, "proves": s} for s in ([one["proves"]] if one.get("proves") and kept else kept)]
    return [x for n, x in enumerate(found) if x not in found[:n]] or None


# ---- A country's own answer

def own_answer(card, markets, market, answer):
    """What a country says instead of the common text. Its source is not that of the common one: it has none until somebody adds it."""
    if market not in markets or market not in exists(card, markets):
        raise Mistake(f"This article does not exist in {markets[market]['name']}. Say first that it exists there." if market in markets else "This company does not work in that country.", "market")
    result, name, was = Result({}), markets[market]["name"], in_full(card, market)["answer"]
    if not answer.strip():
        result.open.append({"at": "answer", "text": f"Write what is answered in {name}."})
    elif answer == card["answer"]:
        result.open.append({"at": "answer", "text": "It is the same as the common one. Change it, or leave it as it is."})
    elif answer == was:
        result.open.append({"at": "answer", "text": "Nothing has changed yet."})
    mine = {**{k: v for k, v in own(card, market).items() if k != "source" or "answer" in own(card, market)}, "answer": answer}
    result.cards = {("article", card["id"]): {**card, "by_market": {**card.get("by_market", {}), market: mine}}}
    result.lost = [{"where": name, "text": s} for s in risk.sentences(was) if "answer" in own(card, market) and s not in risk.sentences(answer)]
    result.notices = [{"kind": "own", "text": f"Its own answer replaces the general one completely. If the general one changes tomorrow, {name} does not change by itself."}]
    return result
