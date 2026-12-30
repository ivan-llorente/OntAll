"""How risky a change is. Code calculates it from what changes, never the model, and says why: "it changes 1,500 € to 1,200 €".
Each piece gets the highest that applies, and the draft, the highest of its pieces."""
import calendar
import collections
import difflib
import functools
import re

import wording as reading
from assistant.loading import FOLDER, check
from assistant.settings import setting

from . import drafts
from .languages import KIND, Texts
from .people import listed
from .wording import FACT, GAP, called, texts_in, the

LEVELS = ["low", "medium", "high"]
ORGANISES = ("incident", "role", "review")      # who looks at what. The company decides it, so no document proves it
RULES = ("policy", "action", "escalation", *ORGANISES)
READ_BY_RULES = ("data", "internal_data", "states")      # of a concept: conditions read them, and internal_data hides them from the customer
NOT_WORDS = ("id", "_dep", "reviewed", "source", "markets", "by_market", "topic", "concepts", "needs_market_answer")


def rules(kind, e):
    """Whether an edit changes a rule, which Risk signs. Of a department, only which roles its people have and whether customers know of it: with them, others look at things."""
    a, b = e["before"] or {}, e["body"] or {}
    return kind in RULES or kind == "department" and (any(a.get(f) != b.get(f) for f in ("roles", "only")) or not all(check.attends(x) for x in (a, b)))


def highest(levels):
    return max(levels, key=LEVELS.index, default="low")


# ---- What a change is in each country

def in_market(card, market):
    """The card as it is there, or nothing."""
    return card and check.in_market({"article": {"x": card}, "topic": {}}, market)["article"].get("x")


def _same(card):
    return {k: v for k, v in (card or {}).items() if k not in ("reviewed", "_dep", "id", "needs_market_answer")}


def _said_in(card, market):
    """What is said there. The common source is not that of a text that the country has of its own."""
    own, there = (card or {}).get("by_market", {}).get(market, {}), _same(in_market(card, market))
    return {k: v for k, v in there.items() if k != "source" or "source" in own or not own.keys() - {"questions"}}


def affected(before, body, markets):
    """The countries where what is said changes. Those with their own text are not touched by the common one."""
    return [m for m in markets if _said_in(before, m) != _said_in(body, m)]


# ---- The conditions of a rule

def _implies(a, b):
    """Whether whatever meets the condition `a` also meets `b`. Only what code can compare: anything else is a no."""
    (thing, how, x), (other, wanted, y) = a, b
    if thing != other:
        return False
    if (how, x) == (wanted, y):
        return True
    several, number = (lambda v: v if isinstance(v, list) else [v]), lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)
    if wanted == "in" and how in ("in", "="):
        return all(v in several(y) for v in several(x))
    if number(x) and number(y):
        return wanted == "<=" and how in ("<=", "=") and x <= y or wanted == ">=" and how in (">=", "=") and x >= y
    return False


def as_strict(was, now):
    """Whether the conditions of `now` ask at least for all that those of `was` do."""
    return all(any(_implies(n, w) for n in now) for w in was)


def stricter(was, now):
    """Whether they ask for more: a lower maximum, a shorter time, one more requirement. If code cannot compare them, they do not."""
    return as_strict(was, now) and not as_strict(now, was)


# ---- Figures and dates

DAYS = [*calendar.month_name[1:], *calendar.day_name]
DATE = re.compile(rf"\b(?:{'|'.join(d for d in DAYS if d != 'May')})\b|(?<=[a-z\d,] )May\b|\bMay(?= \d)")      # "May I…?" is not a month


@functools.cache
def _numbers():
    """Those written in words in the language of the knowledge: {"fourteen": 14}. "One" only counts with a unit."""
    language = check.read(FOLDER / "model.yaml")["knowledge_language"]
    return {form: n for n, forms in enumerate(check.read(FOLDER / "units.yaml")["numbers"][language], 1) for form in forms.lower().split("/")}


def figures(text):
    """What a text says in figures, in its order: [(what it is worth, as it is written)]. 1,500 €, 1.500 € and €1500 are worth the same."""
    found = [(at, (value, unit), written) for at, value, unit, written in reading.written(text)]
    for m in re.finditer(rf"\b({'|'.join(_numbers())})\b(?:[\s-]([a-z]+)(?:\s([a-z]+))?)?", text, re.IGNORECASE):
        unit, said = None, m[1]
        for more in (f"{m[2]} {m[3]}" if m[3] else None, m[2]):
            if more and not unit and (got := [u for _, u in reading.figures(f"2 {more}")]) and reading.words().after.fullmatch(reading.simple(f"2 {more}")):
                unit, said = got[0], f"{m[1]} {more}"
        if unit or _numbers()[m[1].lower()] != 1:
            found.append((m.start(), (float(_numbers()[m[1].lower()]), unit), said))
    found += [(m.start(), m[0].lower(), m[0]) for m in DATE.finditer(text)]
    return [(worth, written) for _, worth, written in sorted(found, key=lambda x: x[0])]


def changed_figures(a, b):
    """In words, what happens to the figures of a field, or nothing. In a list, the order of its lines does not matter."""
    def of(value):
        each = [figures(t) for t in texts_in(value)]
        return sorted((x for f in each for x in f), key=str) if isinstance(value, list) else [x for f in each for x in f]
    a, b, says = of(a), of(b), []
    for op, i, j, k, m in difflib.SequenceMatcher(None, [str(x[0]) for x in a], [str(x[0]) for x in b], autojunk=False).get_opcodes():
        was, now = ([w for _, w in side] for side in (a[i:j], b[k:m]))
        if op == "replace":
            says.append(f"it changes {listed(was)} to {listed(now)}")
        elif op != "equal":
            says.append(f"it removes {listed(was)}" if was else f"it adds {listed(now)}")
    return says


# ---- Typos

MEANS = set("""not no never none nor neither without within with only unless until except if when before after must may might can cannot could should shall will would need needs
    always all any every each both either less more least most over under above below than and or but free paid open closed allowed""".split())      # changing one of these is never a typo
WORD = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)*|\d+|[^\w\s]")


def _close(a, b):
    """Whether one slip of the finger separates two words: a letter more, less, different, or two swapped. In a long word, two slips."""
    before, rows = None, [list(range(len(b) + 1))]
    for i, x in enumerate(a, 1):
        row = [i]
        for j, y in enumerate(b, 1):
            row.append(min(rows[-1][j] + 1, row[-1] + 1, rows[-1][j - 1] + (x != y)))
            if before and i > 1 and j > 1 and x == b[j - 2] and a[i - 2] == y:
                row[-1] = min(row[-1], before[j - 2] + 1)
        before = rows[-1]
        rows.append(row)
    return rows[-1][-1] <= (2 if min(len(a), len(b)) >= 8 else 1)


@functools.lru_cache(maxsize=4)
def _vocabulary(db, release):
    """How often each word is in the published content, and those that are only written with a capital: names."""
    count, small, large = collections.Counter(), set(), set()
    for kind, group in drafts._cards(db, release)[1].items():
        for card in group.values():
            for text in _texts(card):
                for m in WORD.finditer(text):
                    count[m[0].lower()] += 1
                    if m[0][0].isupper():
                        if re.search(r"[a-z,] $", text[:m.start()]):      # not only because a sentence begins there
                            large.add(m[0].lower())
                    else:
                        small.add(m[0])
    return count, large - small


def _texts(card):
    return [t for f, v in (card or {}).items() if f not in NOT_WORDS for t in texts_in(v)] + [t for own in (card or {}).get("by_market", {}).values() for t in _texts(own)]


def only_a_typo(a, b, before, vocabulary):
    """Whether two versions of a text say the same and only correct how a word is spelled. The wrong word is nowhere else in the
    content, and the right one is: without that, code cannot tell "charged" from "changed", and it is not taken for a typo."""
    count, names = vocabulary
    a, b = (WORD.findall("\n".join(texts_in(x))) if x else [] for x in (a, b))
    here = collections.Counter(w.lower() for t in _texts(before) for w in WORD.findall(t))
    changed = [(x, y) for x, y in zip(a, b, strict=False) if x != y]
    if len(a) != len(b) or not changed:
        return False
    for x, y in changed:
        old, new = x.lower(), y.lower()
        if (not (old.isalpha() and new.isalpha()) or min(len(old), len(new)) < 4 or old[0] != new[0] or x[0].isupper() != y[0].isupper() or {old, new} & MEANS or {old, new} & names
                or {old, new} & {d.lower() for d in DAYS} or {old, new} & _numbers().keys() or count[old] > here[old] or count[new] <= here[new] or not _close(old, new)):
            return False
    return True


# ---- Sentences and their source

def sentences(text):
    return [s for s in (x.strip() for x in re.split(r"(?<=[.!?])\s+|\n+", text)) if s]


def _flat(text):
    return " ".join(reading.plain(text).split()).strip(" .")


def has_source(sentence, card):
    """A source that does not say what it proves is of the whole piece."""
    for x in check.sources(card):
        if not x.get("proves") or _flat(sentence) in _flat(x["proves"]) or _flat(x["proves"]) in _flat(sentence):
            return True
    return False


def _unsourced(kind, before, body, how, own=None):
    """The sentences that state a figure, a deadline or a requirement without a source: those that were edited or, with `always`, any.
    `own`: what a country changes. Its own text needs its own source."""
    if how == "never" or not body or kind == "topic":
        return []
    found = []
    for f, v in body.items():
        if f in NOT_WORDS or f in ("name", "questions"):
            continue
        proof = own if f in (own or {}) else body
        old = {s for t in texts_in((before or {}).get(f, "")) for s in sentences(t)}
        found += [s for t in texts_in(v) for s in sentences(t) if (how == "always" or s not in old) and FACT.search(s) and not has_source(s, proof)]
    return found


# ---- The risk

def _same_proof(a, b, markets):
    """Whether the same documents prove the same sentences, and only their words are others: another version of a document says it another way, and code has seen that it still proves it."""
    def of(part):
        return [(x["where"], x.get("proves")) for x in check.sources(part)]
    each = lambda x: [x, *(x.get("by_market", {}).get(m, {}) for m in markets)]  # noqa: E731
    return all(of(x) == of(y) and all(p for _, p in of(x)) for x, y in zip(each(a), each(b), strict=True))


def of_edit(kind, before, body, documents, vocabulary, unsourced="same sentence"):
    """The reasons of one piece, [(level, text)], the most serious first. The first one is its risk."""
    markets, fields = documents["company"]["markets"], documents["model"]["types"][kind]["fields"]
    a, b, why = before or {}, body or {}, {}
    names = {m: x["name"] for m, x in markets.items()}

    def add(level, text, where=""):      # where: a country, or nothing if it is about the common text
        why.setdefault((level, text), []).append(where)
    if kind in RULES:
        add("high", {"policy": "it changes a policy", "action": "it changes what the assistant can do", "escalation": "it changes when a person comes in", "incident": "it changes what somebody has to look at",
                     "role": "it changes what a role may resolve", "review": "it changes who looks at an incident"}[kind])
    elif rules(kind, {"before": before, "body": body}):
        add("high", "it changes what the people of a department look at" if a.get("roles") != b.get("roles") else "it changes a department that does not attend customers")
    if not before or not body:
        add("medium", f"it {'removes' if before else 'adds'} {'an' if kind[0] in 'aeiou' else 'a'} {kind}")
    else:
        was, now = (set(x.get("markets", markets)) for x in (a, b))
        if was - now:
            add("high", f"it stops existing in {listed([names[m] for m in markets if m in was - now])}")
        if now - was:
            add("high", f"it begins to exist in {listed([names[m] for m in markets if m in now - was])}")
    views = [("", a, b), *((m, in_market(before, m) or {}, in_market(body, m) or {}) for m in markets)]
    for m, x, y in views:
        if m and (not x or not y) and before and body:
            continue      # it begins or stops existing there, and that is said already
        for f in [f for f in dict.fromkeys([*y, *x]) if f in fields and f != "reviewed" and x.get(f) != y.get(f)]:
            wanted, said = fields[f], the(f)
            if not wanted.startswith("ref") and wanted != "relations":
                for text in changed_figures(x.get(f), y.get(f)):
                    add("high", text, m)
            if f == "terms":
                add("high", f"it changes the terms: {listed([k.replace('_', ' ') for k in dict.fromkeys([*x.get(f, {}), *y.get(f, {})]) if x.get(f, {}).get(k) != y.get(f, {}).get(k)])}", m)
            elif kind == "concept" and f in READ_BY_RULES:
                add("high", f"it changes {said} that the rules read", m)
            elif not before or not body:
                continue
            elif kind == "topic":
                add("low", f"it changes {said} of a topic", m)
            elif kind == "article" and f in ("questions", "topic"):
                add("low", f"it changes {said} of an article", m)
            elif (wanted == "text" or wanted == "list") and only_a_typo(x.get(f), y.get(f), before, vocabulary):
                add("low", "only a typo", m)
            else:
                add("medium", f"it changes {said}", m)
    if before and body and a.get("source") != b.get("source") or any(a.get("by_market", {}).get(m, {}).get("source") != b.get("by_market", {}).get(m, {}).get("source") for m in markets if before and body):
        add(*("low", "it only updates the words of its source") if _same_proof(a, b, markets) else ("medium", "it changes the source"))
    result = [(level, text if "" in where else f"in {listed([names[m] for m in where])}, {text}") for (level, text), where in why.items()]
    base = highest([level for level, _ in result])
    lacks = list(dict.fromkeys(s for m, x, y in views for s in _unsourced(kind, x, y, unsourced, b.get("by_market", {}).get(m))))
    if lacks and result:
        result.append((LEVELS[min(LEVELS.index(base) + 1, 2)], f"“{lacks[0]}” has no source" + (f", and {len(lacks) - 1} more" if len(lacks) > 1 else "")))
    return sorted(result, key=lambda x: -LEVELS.index(x[0]))


def groups(steps, edits):
    """The articles that a draft has split or joined, together: what one says may come from another. [({"split", "join"}, [(kind, id)])]."""
    found = []
    for s in steps:
        if s["kind"] in ("split", "join"):
            keys, kinds = {(p["kind"], p["card"]) for p in s["body"]["pieces"]}, {s["kind"]}
            for other in [g for g in found if g[1] & keys]:
                found.remove(other)
                kinds, keys = kinds | other[0], keys | other[1]
            found.append((kinds, keys))
    return [(kinds, there) for kinds, keys in found if len(there := [k for k in edits if k in keys]) > 1]


def of_group(kinds, edits, documents, unsourced="same sentence"):
    """The reasons of several articles that were split or joined, [(level, text)]. What counts is what all of them say in each country before and after: a sentence that only changes article is not a new one."""
    markets, why, lacks, ever = documents["company"]["markets"], {}, [], {worth for e in edits.values() for t in _texts(e["before"]) for worth, _ in figures(t)}

    def add(level, text, where=""):
        why.setdefault((level, text), []).append(where)

    def of(cards):
        return [s for x in cards for s in sentences(GAP.sub(" ", x["answer"]))]
    for kind in sorted(kinds):
        add("medium", {"split": "it splits an article in two", "join": "it joins two articles"}[kind])
    for m in markets:
        was, now = ([x for e in edits.values() if (x := in_market(e[side], m))] for side in ("before", "body"))
        if bool(was) != bool(now):
            add("high", "it stops existing there" if was else "it begins to exist there", m)
            continue
        a, b = of(was), of(now)
        x, y = ({worth: said for s in all_ for worth, said in figures(s)} for all_ in (a, b))
        if x.keys() - y.keys():
            add("high", f"it removes {listed([x[k] for k in x if k not in y])}", m)
        if y.keys() - x.keys():
            add("high", f"it adds {listed([y[k] for k in y if k not in x])}", m)
        if {_flat(s) for s in a} != {_flat(s) for s in b}:
            add("medium", "it changes the answer", m)
        asked = {q.lower() for card in was for q in card["questions"]}
        for q in dict.fromkeys(q for card in now for q in card["questions"] if q.lower() not in asked and any(q in (e["before"] or {}).get("questions", []) for e in edits.values())):
            add("high", f"“{q}” had no answer there and now it has", m)
        for e in edits.values():
            lacks += [s for s in _unsourced("article", {"answer": " ".join(a)}, in_market(e["body"], m), unsourced, (e["body"] or {}).get("by_market", {}).get(m)) if GAP.sub("", s).strip(" .") and (s not in a or unsourced == "always")]
    for e in edits.values():      # the common text, although every country has its own now
        if fresh := {worth: said for worth, said in figures(GAP.sub(" ", (e["body"] or {}).get("answer", ""))) if worth not in ever}:
            add("high", f"it adds {listed(list(fresh.values()))}")
    result = [(level, text if "" in where else f"in {listed([markets[m]['name'] for m in where])}, {text}") for (level, text), where in why.items()]
    if lacks := list(dict.fromkeys(lacks)):
        base = highest([level for level, _ in result])
        result.append((LEVELS[min(LEVELS.index(base) + 1, 2)], f"“{lacks[0]}” has no source" + (f", and {len(lacks) - 1} more" if len(lacks) > 1 else "")))
    return sorted(result, key=lambda x: -LEVELS.index(x[0]))


def of_draft(db, draft, edits=None, losses=0):
    """The risk of a draft as it is now: {risk, why, calculated}. `losses`: what gets worse in its test."""
    release = drafts.active(db, draft["company"])
    documents, cards = drafts._cards(db, release)
    edits, unsourced = drafts._edits(db, draft["id"]) if edits is None else edits, setting(db, draft["company"], "unsourced_figure")
    why, grouped = [], set()
    for kinds, keys in groups(drafts.steps(db, draft["id"]), edits):
        (kind, id), grouped = next((k for k in keys if edits[k]["body"]), keys[0]), grouped | set(keys)
        why += [{"level": level, "text": text, "kind": kind, "card": id, "name": called(kind, edits[kind, id]["body"] or edits[kind, id]["before"])} for level, text in of_group(kinds, {k: edits[k] for k in keys}, documents, unsourced)]
    why += [{"level": level, "text": text, "kind": kind, "card": id, "name": called(kind, e["body"] or e["before"])}
           for (kind, id), e in edits.items() if (kind, id) not in grouped for level, text in (Texts(documents, cards, draft["company"]).risk(e["body"]) if kind == KIND else of_edit(kind, e["before"], e["body"], documents, _vocabulary(db, release), unsourced))]
    if losses and highest([w["level"] for w in why]) == "low" and why:
        why.append({"level": "medium", "text": "the test shows that something gets worse"})
    calculated = highest([w["level"] for w in why])
    risk = highest([calculated, *filter(None, [draft["risk_raised"]])])
    if risk != calculated:
        why.append({"level": risk, "text": f"raised by a person: {draft['risk_raised_why']}", "by": draft["risk_raised_by"]})
    return {"risk": risk, "calculated": calculated, "why": sorted(why, key=lambda w: -LEVELS.index(w["level"]))}
