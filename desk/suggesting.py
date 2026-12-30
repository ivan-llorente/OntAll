"""What could be better in the content, seen by code: descriptions that fall short, topics that overlap, facts that are repeated or do not agree.
Nothing here calls a model or knows what a text means. It counts words, so each suggestion can say which words it has seen, and a person decides."""
import collections
import hashlib
import json
import math
import re

from . import organise, risk
from .content import title
from .finding import _roots, _split
from .people import listed
from .wording import OWN, without_source

# Every threshold, with its reason. They were chosen by reading what each one brings out of the 510 articles of the example bank: calibrate them with yours
LEAST = {
    "missing": 3,           # articles that a description does not mention. One or two are normal: a description is not an index
    "missing_part": 0.5,    # and at least this share of its articles. Below it, the description does its work for most of them
    "overlap": 0.6,         # how alike the question and the answer of two articles are, from 0 to 1. At 0.5 they only share a way of speaking ("in the app, in 2 working days")
    "same": 0.8,            # how alike two answers are, to say that they say the same. At 0.7 the subject is another one
    "shared": 4,            # main words in common, for both of the above. With three, "30 days" and "2 working days" would already be alike
    "asks": 0.6,            # how alike two questions are, to compare their figures. One of them must also have all the words of the other: "Costa" and "Faro" ask about two things
    "asks_shared": 2,       # main words in common of those two questions. With one, "How much does it cost?" would be like any other price
    "two_things": 0.2,      # two questions of an article that share less than this ask about different things
    "sentences": 3,         # an answer with more sentences than these...
    "conditions": 2,        # ...and at least these conditions answers several cases at once
    "dry": 4,               # words of an answer. With fewer, the customer has to guess what it is about
}
RULES = ["contradict", "twins", "overlap", "same", "split", "covers", "dry", "source"]      # the order between two that affect the same number of articles: first what may tell a customer something false
KEPT = 1000                 # of each rule in a release, those that affect most: nobody reads more, and an enormous company would fill the database
PAIRS, WORDS = 3, 6         # pairs of articles kept for two topics that overlap, and words shown of what they share
CONDITION = re.compile(r"\b(?:if|unless|when|except|only|otherwise)\b", re.IGNORECASE)
WORD = re.compile(r"[\w%€]+")


# ---- How alike two texts are

class Said:
    """One text that an article gives in some countries: {root: the word as it is written}."""

    def __init__(self, article, markets, text, words):
        self.article, self.markets, self.text, self.words = article, markets, text, words


def alike(all_, least, shared, weight, wanted=lambda a, b: True):
    """The pairs of texts of different articles that some country gets together and are at least that alike: {(article, article): (how much, said, said)}, the best of each pair.
    The more articles have a word, the less it weighs. Only texts that share one of their rare words are compared: without one of them no pair can reach `least`, so none is lost."""
    of, shelves, best = [sum(weight[w] for w in x.words) for x in all_], collections.defaultdict(list), {}
    for n, x in enumerate(all_):
        left, near = of[n], {}
        for w in sorted(x.words, key=lambda w: (-weight[w], w)):
            if left < least / (2 - least) * of[n] - 1e-9:      # what is left of it is not enough by itself
                break
            for m in shelves[w]:
                near[m] = True
            shelves[w].append(n)
            left -= weight[w]
        for m in near:
            y = all_[m]
            if x.article == y.article or not x.markets & y.markets or not wanted(y.article, x.article):
                continue
            both = x.words.keys() & y.words.keys()
            much = 2 * sum(weight[w] for w in both) / (of[n] + of[m]) if len(both) >= shared else 0
            key = tuple(sorted((x.article, y.article)))
            if much >= least and much > best.get(key, (0,))[0]:
                best[key] = (much, *sorted((x, y), key=lambda s: s.article))
    return best


def _common(x, y, weight):
    """The words that both have, the rarest first, as the first one writes them."""
    return [x.words[w] for w in sorted(x.words.keys() & y.words.keys(), key=lambda w: (-weight[w], w))][:WORDS]


# ---- The content, ready to be read

class Content:
    def __init__(self, db, documents, cards):
        self.info, self.cards = documents["company"], cards
        self.markets, self.articles, self.own_topics = self.info["markets"], cards["article"], bool(cards["topic"])
        self.topics = cards["topic"] if self.own_topics else cards["concept"]
        self.order = {t: n for n, t in enumerate(self.topics)}.get
        self.topic_of = {k: a.get("topic") if self.own_topics else a["concepts"][0] for k, a in self.articles.items()}
        self.said = {k: self._texts(a) for k, a in self.articles.items()}
        language = documents["model"]["knowledge_language"]
        synonyms = [group.get(language, []) for group in documents["languages"]["words"].values()]
        texts = [t for all_ in self.said.values() for q, a, _ in all_ for t in (*q, a)] + [t for x in self.topics.values() for t in (x["name"], x.get("covers", ""))] + [w for group in synonyms for w in group]
        self.root = _roots(db, {w for t in texts for w in _split(t)})
        self.synonyms = [[found for w in group if (found := self.words(w).keys())] for group in synonyms]

    def _texts(self, card):
        """What it says, once for each different text: [(questions, answer, the countries that get it)]."""
        there = organise.exists(card, self.markets)
        if not card.get("by_market"):
            return [(card["questions"], card["answer"], frozenset(there))]
        found = {}
        for m in there:
            x = organise.in_full(card, m)
            found.setdefault((tuple(x["questions"]), x["answer"]), set()).add(m)
        return [(list(q), a, frozenset(where)) for (q, a), where in found.items()]

    def words(self, text):
        found = {}
        for w in _split(text):
            if w in self.root:
                found.setdefault(self.root[w], w)
        return found

    def name(self, id):
        return title("article", self.articles[id])

    def where(self, markets, all_):
        """ in Ireland, if it is not everywhere."""
        return "" if markets >= all_ else f", in {listed([self.markets[m]['name'] for m in self.markets if m in markets])}"

    def ref(self, id):
        t = self.topic_of[id]
        return {"id": id, "name": self.name(id), "topic": {"id": t, "name": self.topics[t]["name"] if t in self.topics else t}}


# ---- The rules. Each one gives {"rule", "pieces", "affects", "found": {"says", "why", ...}}

def _one(rule, pieces, affects, says, why, **more):
    return {"rule": rule, "pieces": [{"kind": kind, "id": id} for kind, id in pieces], "affects": affects, "found": {"says": says, "why": why, **more}}


def _mentions(c, asked, described):
    return bool(asked & described) or any(any(a <= asked for a in group) and any(b <= described for b in group) for group in c.synonyms)


def covers(c):
    """Descriptions that do not mention many of their articles. The program writes those of a company without topics of its own, from the questions."""
    mine = collections.defaultdict(list)
    for id, t in c.topic_of.items():
        mine[t].append(id)
    for t, topic in c.topics.items() if c.own_topics else ():
        described = c.words(f"{topic['name']} {topic['covers']}").keys()
        lacks = [id for id in mine[t] if not _mentions(c, {w for q, *_ in c.said[id] for x in q for w in c.words(x)}, described)]
        if len(lacks) >= LEAST["missing"] and len(lacks) >= LEAST["missing_part"] * len(mine[t]):
            yield _one("covers", [("topic", t), *(("article", id) for id in lacks)], len(lacks),
                       f"Widen the description of “{topic['name']}”. It does not mention {len(lacks)} of its {len(mine[t])} articles.",
                       f"No main word of their questions is in its name or in “{topic['covers']}”.", articles=[c.ref(id) for id in lacks])


def _seen(c, pair, weight):
    much, x, y = pair
    return {"a": c.ref(x.article), "b": c.ref(y.article), "words": _common(x, y, weight)}


def overlaps(c, texts, weight):
    """Pairs of topics with articles that look alike: whoever asks about one may be taken to the other."""
    found = alike(texts, LEAST["overlap"], LEAST["shared"], weight, lambda a, b: c.topic_of[a] != c.topic_of[b])
    topics = collections.defaultdict(list)
    for (a, b), pair in found.items():
        topics[tuple(sorted((c.topic_of[a], c.topic_of[b]), key=c.order))].append(pair)
    for (s, t), pairs in topics.items():
        pairs = [_seen(c, p, weight) for p in sorted(pairs, key=lambda p: (-p[0], p[1].article, p[2].article))]
        pairs = [p if p["a"]["topic"]["id"] == s else {**p, "a": p["b"], "b": p["a"]} for p in pairs]
        first, articles = pairs[0], {p[k]["id"] for p in pairs for k in "ab"}
        kind = "topic" if c.own_topics else "concept"
        yield _one("overlap", [(kind, s), (kind, t), ("article", first["a"]["id"]), ("article", first["b"]["id"])], len(articles),
                   f"Clarify two topics that overlap: “{c.topics[s]['name']}” and “{c.topics[t]['name']}”.",
                   f"“{first['a']['name']}” and “{first['b']['name']}” both talk about: {listed(first['words'])}.", pairs=pairs[:PAIRS])


def same(c, weight):
    """Two answers that say the same in two topics: when one changes, the other is forgotten."""
    answers = [Said(id, where, a, c.words(a)) for id, all_ in c.said.items() for _, a, where in all_]
    for pair in alike(answers, LEAST["same"], LEAST["shared"], weight, lambda a, b: c.topic_of[a] != c.topic_of[b]).values():
        p = _seen(c, pair, weight)
        yield _one("same", [("article", p["a"]["id"]), ("article", p["b"]["id"])], 2, f"Two articles say the same: “{p['a']['name']}” and “{p['b']['name']}”.",
                   f"Both answers have these words: {listed(p['words'])}.", pairs=[p])


def _clash(a, b):
    """Figures of the same kind that have nothing in common: [(as one writes them, as the other)]. An amount and a number of days do not contradict each other."""
    kinds = []
    for text in (a, b):
        of = collections.defaultdict(dict)
        for worth, written in risk.figures(text):
            if isinstance(worth, tuple) and worth[1]:      # with a unit. A month or a bare number says little by itself
                of[worth[1]][worth[0]] = written
        kinds.append(of)
    return [(list(kinds[0][u].values()), list(kinds[1][u].values())) for u in kinds[0] if u in kinds[1] and not kinds[0][u].keys() & kinds[1][u].keys()]


def asks_about_the_same(x, y):
    """One of the two questions has all the words of the other: "Costa" and "Faro" ask about two things."""
    return x.keys() <= y.keys() or y.keys() <= x.keys()


def same_question(x, y, weight):
    """Whether two questions, {root: word}, are so alike that their figures have to be the same. `contradictions` asks it of all the articles at once."""
    both = x.keys() & y.keys()
    much = 2 * sum(weight(w) for w in both) / (sum(map(weight, x)) + sum(map(weight, y))) if len(both) >= LEAST["asks_shared"] else 0
    return much >= LEAST["asks"] and asks_about_the_same(x, y)


def contradictions(c, weight):
    """Two articles that are asked the same and give different figures in the same country."""
    asked = [Said(id, where, a, c.words(x)) for id, all_ in c.said.items() for q, a, where in all_ for x in q]
    pairs = {}
    for x, y in ((x, y) for _, x, y in alike(asked, LEAST["asks"], LEAST["asks_shared"], weight).values()):
        if not asks_about_the_same(x.words, y.words):
            continue
        for _, a, there in c.said[x.article]:      # the texts of each country, not only of the one where the questions are most alike
            for _, b, where in c.said[y.article]:
                if there & where and (x.article, y.article) not in pairs and (differ := _clash(a, b)):
                    pairs[x.article, y.article] = (x, y, there & where, differ[0])
    for x, y, where, (one, other) in pairs.values():
        p = {"a": c.ref(x.article), "b": c.ref(y.article), "words": _common(x, y, weight)}
        yield _one("contradict", [("article", x.article), ("article", y.article)], 2, f"Two articles contradict each other: “{p['a']['name']}” and “{p['b']['name']}”.",
                   f"One says {listed(one)} and the other {listed(other)}{c.where(where, frozenset(c.markets))}. Both questions have: {listed(p['words'])}.", pairs=[p])


def two_things(c, weight):
    """Articles that answer more than one thing."""
    for id, card in c.articles.items():
        asked = [(q, c.words(q).keys()) for q in card["questions"]]
        apart = next(((p, q) for n, (p, a) in enumerate(asked) for q, b in asked[n + 1:] if a and b and 2 * sum(weight[w] for w in a & b) < LEAST["two_things"] * (sum(weight[w] for w in a) + sum(weight[w] for w in b))), None)
        long = next((a for _, a, _ in c.said[id] if len(risk.sentences(a)) > LEAST["sentences"] and len(CONDITION.findall(a)) >= LEAST["conditions"]), None)
        if apart or long:
            why = f"“{apart[0]}” and “{apart[1]}” share almost no words." if apart else \
                f"An answer has {len(risk.sentences(long))} sentences and {len(CONDITION.findall(long))} conditions: {listed([f'“{w.lower()}”' for w in dict.fromkeys(CONDITION.findall(long))])}."
            yield _one("split", [("article", id)], 1, f"Split “{c.name(id)}”. It answers two things at once.", why)


def dry(c):
    for id, all_ in c.said.items():
        short = [(a, where) for _, a, where in all_ if len(WORD.findall(a)) < LEAST["dry"]]
        if short:
            yield _one("dry", [("article", id)], 1, f"Very dry answer to “{c.name(id)}”.", f"It only says “{short[0][0]}”{c.where(short[0][1], frozenset(organise.exists(c.articles[id], c.markets)))}")


def no_source(c):
    """The same check that the drafts make, on what is published."""
    for id, card in c.articles.items():
        lacks = without_source(card, c.info)
        if lacks:
            places = [x["field"].removeprefix(OWN) if x["field"].startswith(OWN) else None for x in lacks]
            said = card["answer"] if places[0] is None else card["by_market"][places[0]]["answer"]
            where = [c.markets[m]["name"] for m in places if m]
            figures = list(dict.fromkeys(w for _, w in risk.figures(said)))[:2]
            yield _one("source", [("article", id)], 1, f"“{c.name(id)}” has no source.", f"It states {listed(figures) if figures else 'a requirement'}{f', in {where[0]},' if places[0] else ''} and does not say where that comes from."
                       + (f" Neither do the answers of {listed(where)}." if where and places[0] is None else f" Neither do those of {listed(where[1:])}." if len(where) > 1 else ""))


def mismatch(a, b, markets):
    """Where two linked articles give different figures: {country: {"a": [...], "b": [...]}}, with those that the other does not have."""
    return {m: found for m in markets if m in organise.exists(a, markets) and m in organise.exists(b, markets)
            and (found := organise._different(organise.in_full(a, m)["answer"], organise.in_full(b, m)["answer"]))}


def counted(differ):
    """How many figures each of the two gives that the other does not, in each country: what is kept when they are linked."""
    return {m: [len(x["a"]), len(x["b"])] for m, x in differ.items()}


def parted(a, b, before, markets):
    """Where two linked articles, in the order in which they are kept, have more figures that do not match than when they were linked.
    One may give the price and the other not: that is no reason to warn, nor is a new price, but the income that both give is."""
    return {m: x for m, x in mismatch(a, b, markets).items() if any(n > was for n, was in zip(counted({m: x})[m], before.get(m, (0, 0)), strict=True))}


def in_words(differ, markets):
    """The first country where they do not agree, and how many more there are."""
    m, x = next(iter(differ.items()))
    says = " and ".join(filter(None, (f"the first one says {listed(x['a'])}" if x["a"] else "", f"the second one says {listed(x['b'])}" if x["b"] else "")))
    lacks = "" if x["a"] and x["b"] else ", and the other does not"
    rest = [markets[k]["name"] for k in markets if k in differ and k != m]
    return f"In {markets[m]['name']}, {says}{lacks}." + (f" They do not agree in {listed(rest)} either." if rest else "")


def twins(c, links):
    """Linked articles whose figures no longer match."""
    for t in links:
        a, b = (c.articles.get(t[k]) for k in ("article_a", "article_b"))
        differ = parted(a, b, t["differ"], c.markets) if a and b else {}
        if differ:
            yield _one("twins", [("article", a["id"]), ("article", b["id"])], 2, f"“{c.name(a['id'])}” and “{c.name(b['id'])}” no longer give the same figures.",
                       f"Somebody linked them to be warned of this. {in_words(differ, c.markets)}", pairs=[{"a": c.ref(a["id"]), "b": c.ref(b["id"]), "words": []}])


# ---- All of them

def _read(c, rule, kind, id):
    """What a rule reads of a piece. If it is the same in a later release, so is the suggestion. The date of its review is not content."""
    card = (c.articles if kind == "article" else c.topics)[id]
    fields = ("questions",) if rule == "covers" and kind == "article" else ("questions", "answer", "markets", "by_market", "source") if kind == "article" else ("name", "covers", "definition")
    return [kind, id, {f: card[f] for f in fields if f in card} | ({"own": {m: x["questions"] for m, x in card.get("by_market", {}).items() if "questions" in x}} if fields == ("questions",) else {})]


def digest(content):
    return hashlib.sha256(json.dumps(content, ensure_ascii=False, sort_keys=True, default=str).encode()).hexdigest()[:32]


def mark(c, found):
    content = [found["rule"], sorted((_read(c, found["rule"], p["kind"], p["id"]) for p in found["pieces"]), key=lambda x: x[:2])]
    return digest(content)


def find(db, documents, cards, links=()):
    """Every suggestion about this content, each with its mark, the ones that affect more articles first."""
    c = Content(db, documents, cards)
    texts = [Said(id, where, a, c.words(" ".join([*q, a]))) for id, all_ in c.said.items() for q, a, where in all_]
    count = collections.Counter(w for id_words in _by_article(texts).values() for w in id_words)
    weight = {w: 1 / math.sqrt(n) for w, n in count.items()}
    result = []
    for rule in (contradictions(c, weight), twins(c, links), overlaps(c, texts, weight), same(c, weight), two_things(c, weight), covers(c), dry(c), no_source(c)):
        result += sorted(rule, key=lambda x: -x["affects"])[:KEPT]
    return [{**x, "mark": mark(c, x)} for x in sorted(result, key=lambda x: (-x["affects"], RULES.index(x["rule"])))]


def _by_article(texts):
    found = collections.defaultdict(set)
    for x in texts:
        found[x.article] |= x.words.keys()
    return found
