"""Whether a sentence that the AI wrote is in the passages that it names. Code decides it, with no model: figures, dates, names, countries, and what only the staff may know.
What cannot be proved does not stay in the text: a gap goes in its place."""
import datetime
import functools
import re

import wording as reading
from assistant.loading import FOLDER, check

from . import risk
from .reading import countries_in
from .wording import GAP

MISSING = {"figure": "[Missing: a figure that the documents do not give]", "date": "[Missing: a date that the documents do not give]", "name": "[Missing: a name that the documents do not give]",
           "country": "[Missing: the documents do not speak of this country]", "proof": "[Missing: a document that proves what goes here]"}
# Orders for the staff inside a text. The model says which sentences are internal; these are so whatever it says
FOR_STAFF = re.compile(r"\binternal(?: only)?\s*:|\bINTERNAL\b|\b(?:for )?(?:agents|staff) only\b|\bnot shown to customers\b|\bnever (?:disclosed|tell|say|promise|mention)\b"
                       r"|\b(?:do not|don't|must not) (?:say|mention|disclose|reveal|promise|tell (?:the )?customers?)\b|\bcustomers? must not\b|\bmust not be told\b", re.I)
BIGGER = re.compile(r"\b(?:forty|fifty|sixty|seventy|eighty|ninety|hundreds?|thousands?|millions?|dozens?|half|double|twice|triple)\b", re.I)      # risk.figures reads up to thirty
COUNTRY = re.compile(r"\b(?:market|country|countries|land|pays|paese|pa[ií]s(?:es)?|mercado|mercat|herrialdea?)\b", re.I)
FROM = re.compile(r"\b(?:from|since|starts?|begins?|desde|ab|von|depuis|dal|des de)\b", re.I)
UNTIL = re.compile(r"\b(?:until|to|till|ends?|expires?|hasta|bis|jusqu\w*|fino|al|fins|até|ata)\b", re.I)
DATED = re.compile(r"\b(?:valid\w*|effective|force|applies|dates?|vigen\w*|gültig\w*|from|until)\b", re.I)
WORD = re.compile(r"[^\W\d_][\w’'&-]*")
SMALL = set("""about above after again also always another because been before being below between both cannot could does done down each else even ever every from have here into just like made make many more most much must
    need needs only other over same shall should some such than that their them then there these they this those through under until very want what when where which while will with without would your yours""".split())


# ---- The calendar, in every language

@functools.cache
def _calendar():
    """Each month and day in any language, and how it is called in the language of the knowledge, in small letters."""
    all_ = check.read(FOLDER / "units.yaml")["calendar"]
    own = all_[check.read(FOLDER / "model.yaml")["knowledge_language"]]
    found = {}
    for names in all_.values():
        for name, here in zip(names, own, strict=True):
            found.setdefault(reading.simple(name), set()).add(here.lower())
    return found


@functools.cache
def _months():
    return {name: n for n, name in enumerate(check.read(FOLDER / "units.yaml")["calendar"]["en"][:12], 1)}


def dates_of(text):
    """The days written in figures, 2026-09-01 or 01/09/2026, and those with the month in words."""
    found, months = [], _months()
    shapes = [(r"\b(\d{4})-(\d\d)-(\d\d)\b", (1, 2, 3)), (r"\b(\d{1,2})[/.](\d{1,2})[/.](\d{4})\b", (3, 2, 1))]
    for shape, (y, m, d) in shapes:
        found += [(int(x[y]), int(x[m]), int(x[d])) for x in re.finditer(shape, text)]
    for x in re.finditer(r"\b(\d{1,2})(?:st|nd|rd|th|\.)?(?: of| de)? ([^\W\d_]+)(?: de)?,? (\d{4})\b", text):
        month = next((months[n.capitalize()] for n in _calendar().get(reading.simple(x[2]), ()) if n.capitalize() in months), None)
        found += [(int(x[3]), month, int(x[1]))] if month else []
    days = set()
    for x in found:
        try:
            days.add(datetime.date(*x))
        except ValueError:
            continue
    return days


def _days_in(text):
    """The months and the days of the week that a text names, also inside a date in figures."""
    simple, calendar = reading.simple(text), _calendar()
    found = {own for word, names in calendar.items() if re.search(rf"(?<!\w){re.escape(word)}(?!\w)", simple) for own in names}
    return found | {risk.DAYS[day.month - 1].lower() for day in dates_of(text)}


def period(passage):
    """From when and until when a row counts, by its own columns: (first day, last day). Nothing if it does not say."""
    begins = ends = None
    for head, value in passage["cells"] or []:
        days = dates_of(value or "")
        if len(days) == 1 and DATED.search(head or ""):
            day = days.pop()
            begins, ends = (begins, day) if UNTIL.search(head) and not FROM.search(head) else (day, ends) if FROM.search(head) or not UNTIL.search(head) else (begins, ends)
    return begins, ends


# ---- What a passage says besides its words

def around(p):
    """The words that prove something: those of the passage, and the titles that it is under."""
    return "\n".join(filter(None, (p["text"], p["place"].get("section"), p["source_name"])))


def countries(p, named):
    """The countries that it names, or for which its source is. `named`: {code: [names in each language]}."""
    text = around(p)
    found = {m for m, names in named.items() for n in names if countries_in(text, {m: n})}
    return found | {m for m in named for _, v in p["cells"] or [] if (v or "").strip() == m} | set(p["source_markets"])


def bound(p, named):
    """The only countries of a passage when its shape says it: "Germany: 8 €", "IT only", or a row with its column of countries. None if it does not."""
    for head, value in p["cells"] or []:
        if COUNTRY.search(head or "") and (value or "").strip():
            found = {m for m, names in named.items() if any(countries_in(value, {m: n}) or value.strip().casefold() == n.casefold() for n in (m, *names))}
            if found:
                return found
    text = re.sub(r"^\W*(?:\(?\d+\)|[A-Z]+-\d+)?\W*", "", p["text"])
    for m, names in named.items():
        if any(re.match(rf"{re.escape(n)}\W{{0,3}}(?:only\b|:)|{re.escape(n)}\.\W", text) for n in (m, *names)):
            return {m}
    return None


def parts(p):
    return [s for s in risk.sentences(p["text"]) if s]


def for_staff(p, said=()):
    """The sentences of a passage that customers must not know: those that the model points out, if they are there, and those that read as an order to the staff."""
    flat = lambda t: " ".join(re.sub(r"[*_`]", "", t).split()).casefold().strip(" .")  # noqa: E731
    marked = [flat(x) for x in said if len(flat(x)) > 3]
    return [s for s in parts(p) if FOR_STAFF.search(s) or any(m in flat(s) or flat(s) in m for m in marked if flat(s))]


# ---- What is not in the passages

def _roots(text):
    """Words by their beginning, so that "devices" and "device" are the same one. Those that say nothing are left out."""
    return {w[:6] for w in re.findall(r"[^\W\d_]{4,}", reading.simple(GAP.sub(" ", text))) if w not in SMALL}


class Proof:
    """What can be proved with some passages: {id: passage}, with `internal` (sentences) and `text`. `cards`: what is published, whose names can begin a sentence."""

    def __init__(self, documents, cards, passages):
        info, languages = documents["company"], documents["languages"].get("markets") or {}
        self.passages, self.markets = passages, info["markets"]
        self.named = {m: list(dict.fromkeys([x["name"], *(languages.get(m) or {}).values()])) for m, x in info["markets"].items()}
        self.ours = {reading.simple(w) for w in WORD.findall(info["name"])}
        self.names = {reading.simple(WORD.findall(c["name"])[0]) for kind in ("product", "service") for c in cards[kind].values() if WORD.findall(c["name"])}
        public, inner = set(), set()
        for p in passages.values():
            hidden = set(p["internal"])
            inner |= _roots(" ".join(hidden))
            public |= _roots(" ".join([*(s for s in parts(p) if s not in hidden), p["place"].get("section") or ""]))
        self.inner = inner - public

    def unproved(self, text, ids):
        """What it says that is not in those passages: [(where it begins, where it ends, what it is)]."""
        given = [self.passages[i] for i in ids]
        other, found, at = "\n".join(around(p) for p in given), [], 0
        # Of the row that calls a note, only the names count: its figures are what the note changes
        blank = GAP.sub(lambda m: " " * len(m[0]), text)
        days, said, there = _days_in(other), {reading.simple(w) for w in WORD.findall("\n".join([other, *(x for p in given for x in p.get("note_of", ()))]))}, set().union(*(countries(p, self.named) for p in given)) if given else set()
        for worth, written in risk.figures(blank):
            begins = blank.find(written, at)
            if begins < 0:
                begins = blank.find(written)
            at = begins + len(written)
            if isinstance(worth, str):
                if worth not in days:
                    found.append((begins, at, "date"))
            elif reading.lost(written, other):
                found.append((begins, at, "figure"))
        found += [(m.start(), m.end(), "figure") for m in BIGGER.finditer(blank) if m[0].lower() not in other.lower()]
        for m, names in self.named.items():
            if m not in there:
                found += [(x.start(), x.end(), "country") for n in names for x in re.finditer(rf"\b{re.escape(n)}\b", blank)]
        taken = [range(a, b) for a, b, _ in found]
        for m in WORD.finditer(blank):
            word = reading.simple(re.sub(r"[’']s$", "", m[0]))
            if not m[0][0].isupper() or m[0] == "I" or word in said or word in self.ours or word in _calendar() or any(m.start() in r for r in taken):
                continue
            if any(re.search(rf"\b{re.escape(m[0])}\b", n) for names in self.named.values() for n in names):
                continue      # a country, that has been looked at already
            if re.search(r"(?:^|[.!?:;“\"(]\s*|\n|- )$", blank[:m.start()]) and word not in self.names and not m[0][1:2].isupper():
                continue      # any word begins a sentence with a capital
            found.append((m.start(), m.end(), "name"))
        return sorted(found)

    def with_gaps(self, text, ids, missing=MISSING):
        """The text with a gap instead of each thing that is not proved, and what was taken out."""
        found, out, joined = self.unproved(text, ids), [], []
        for a, b, what in found:
            if joined and a <= joined[-1][1] + 1 and (what == joined[-1][2] or a < joined[-1][1]):      # the words of a name, or 1 + January
                joined[-1] = (joined[-1][0], max(b, joined[-1][1]), joined[-1][2])
            else:
                joined.append((a, b, what))
        for a, b, what in reversed(joined):
            out.insert(0, text[a:b])
            text = text[:a] + missing[what] + text[b:]
        return text, out

    def leaks(self, text, ids):
        """Whether it says something that only the staff may know, whatever passage it names."""
        given = [self.passages[i] for i in ids]
        if given and all(set(parts(p)) <= set(p["internal"]) for p in given):
            return True
        mine = _roots(text)
        inside = mine & self.inner
        return len(inside) >= 2 or bool(inside) and len(inside) * 2 >= len(mine)
