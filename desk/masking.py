"""Hides the personal data of a conversation before it leaves the server: what the company knows of the customer, and what looks like somebody's data.
It is a net, not a guarantee: a name that nobody knows, or a number written in words, goes through until somebody says that it should be hidden."""
import functools
import hashlib
import re
import unicodedata

from . import hiding

# What is hidden and how it is called. `customer` is whoever the conversation is with
LABELS = {"customer": "The customer's name", "name": "A name", "email": "An email address", "phone": "A telephone number", "account": "An account number", "card": "A card number",
          "identity": "An identity document", "number": "A number", "other": "Something they said"}
MARKS = {"identity": "document"}
AS_DIGITS = ("phone", "account", "card", "identity", "number")
RUN = re.compile(r"(?<!\w)\+?\d(?:[ .\-/()\u00a0\u202f]{0,2}\d){6,}(?!\w)(?!\s*(?:[€$£%]|EUR\b|euros?\b))", re.IGNORECASE)
DATE = re.compile(r"\d{4}-\d\d-\d\d|\d{1,2}[./-]\d{1,2}[./-](?:\d\d){1,2}")
CASES = "(?:s|k|ri|i|en|ren|rentzat|rekin|gandik|gana|gatik)?"      # what German and Basque add to a name


def flat(text):
    """Without accents or capitals, and where each letter was."""
    letters, places = [], []
    for n, x in enumerate(text):
        for y in unicodedata.normalize("NFKD", x.casefold()):
            if not unicodedata.combining(y):
                letters.append(y)
                places.append(n)
    return "".join(letters), [*places, len(text)]


def _same(kind, value):
    return re.sub(r"[\W_]", "", flat(value)[0]) if kind in AS_DIGITS else " ".join(flat(value)[0].split())


@functools.lru_cache(maxsize=2000)
def _pattern(kind, value):
    plain = _same(kind, value)
    if kind in AS_DIGITS and len(plain) > 4:      # written in groups or not
        return re.compile(r"(?<!\w)\+?" + r"[\s.\-/()]{0,3}".join(map(re.escape, plain)) + r"(?!\w)")
    return re.compile(rf"(?<!\w){re.escape(' '.join(flat(value)[0].split()))}{CASES if kind in ('customer', 'name') else ''}(?!\w)")


def words(text):
    """All of them, without what a language may add to a name. People do not always write names with a capital."""
    return {w for x in re.findall(r"\w{2,}", flat(text)[0]) for w in (x, re.sub(f"{CASES}$", "", x))}


class Mask:
    """Of one conversation. The same datum has always the same mark in it, so that it can be followed. `hidden` has what was found, without the data."""

    def __init__(self, salt, known, name="", opened=(), off=False):
        """known: [(kind, value)]. name: the customer's. opened: the data that this person may see now. off: nothing is hidden, for whoever has the case."""
        self.salt, self.opened, self.off, self.hidden, self.marks = salt, set(opened), off, {}, {}
        self.customer = f"{name.strip()[:1].upper()}•••" if name.strip() else "•••"
        self.known = sorted({(k, v) for k, v in known if len(_same(k, v)) > 1}, key=lambda x: (-len(_same(*x)), x))
        self.whole = {_same(k, v): k for k, v in reversed(self.known)}

    def field(self, kind, value):
        """What it is and a mark of which one. It cannot be read back: the salt is the id of the conversation, which the page never gets."""
        return f"{kind}:{hashlib.sha256(f'{self.salt}|{_same(kind, value)}'.encode()).hexdigest()[:16]}"

    def _found(self, text):
        """[(begins, ends, kind)], what is known before what only looks like something."""
        plain, places = flat(text)
        for kind, value in self.known:
            for m in _pattern(kind, value).finditer(plain):
                yield places[m.start()], places[m.end() - 1] + 1, kind
        for kind, value in hiding._numbers(text):
            for m in re.finditer(re.escape(value), text):
                yield *m.span(), kind
        for pattern in (hiding.SAYS_NAME, hiding.IS_NAME, hiding.BY_ENDING, hiding.BY_EMAIL):
            for m in pattern.finditer(text):
                yield *m.span(1), "name"
        for m in hiding.ENDING.finditer(text):
            yield *m.span(1 if m[1] else 2), "number"
        for m in RUN.finditer(text):
            if not DATE.fullmatch(m[0]):
                yield *m.span(), "number"

    def _mark(self, kind, value):
        """What goes in its place, or the datum if this person has asked for it."""
        kind = self.whole.get(_same(kind, value), kind)      # the same number is the same thing, however it was found
        field = self.field(kind, value)
        if field not in self.marks:
            n = 1 + sum(x.startswith(f"{kind}:") for x in self.marks)
            self.marks[field] = self.customer if kind == "customer" else f"[{MARKS.get(kind, kind)} {n}]"
        self.hidden[field] = {"field": field, "kind": LABELS[kind], "mark": self.marks[field], "open": field in self.opened}
        return value if field in self.opened else self.marks[field]

    def text(self, text):
        if self.off or not text:
            return text
        spans, end, out = [], 0, []
        for begins, ends, kind in self._found(text):      # in order: the first that takes a place keeps it
            if all(ends <= a or begins >= b for a, b, _ in spans):
                spans.append((begins, ends, kind))
        for begins, ends, kind in sorted(spans):
            out += [text[end:begins], self._mark(kind, text[begins:ends])]
            end = ends
        return "".join([*out, text[end:]])

    def whole_text(self, value):
        """A value that is somebody's as a whole, such as an address."""
        return value if self.off else self._mark("other", value)
