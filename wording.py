"""Whether a reply says what a test looks for: names, and figures with their unit in the languages of the customers. The words are in knowledge/units.yaml."""
import functools
import re
import types
import unicodedata

from assistant.loading import FOLDER, check

# Names that each language writes in its own way
NAMES = {"mediator": r"m[eé]diat", "Banco de España": r"banco de españa|banc d.espanya|espainiako bank"}
NUMBER = r"(?<![\d.])(\d+(?:\.\d+)?)(?!\d|\.\d)"


def plain(text):
    """26.375 %, 26,375 % and % 26,375 are the same; so are 1,000, 1.000 and 1 000."""
    text = re.sub(r"(\d)[.,\s\u00a0\u202f'](?=\d{3}(?!\d))", r"\1", text)
    return re.sub(r"(\d),(\d)", r"\1.\2", text).lower()


def simple(text):
    """Without accents, capitals, hyphens in words, marks of format or double spaces."""
    text = "".join(c for c in unicodedata.normalize("NFD", plain(text)) if not unicodedata.combining(c))
    text = re.sub(r"(?<=\w)[-\u2010\u2011](?=[^\W\d])", " ", re.sub(r"[*_`]", "", text))
    return " ".join(text.split())


def any_of(words):
    """Longest first, so that "working days" is not taken for "days". An * at the end is any ending."""
    return "|".join(re.escape(w).replace(r"\*", r"\w*") for w in sorted(words, key=len, reverse=True))


@functools.cache
def words():
    """units.yaml, ready to look things up."""
    read, w = check.read(FOLDER / "units.yaml"), types.SimpleNamespace()
    w.unit = {simple(x).replace(" *", "*") + ("*" if x.endswith("*") else ""): unit for unit, group in read["units"].items() for x in group}
    w.before = {simple(x): unit for unit, group in read["before"].items() for x in group}
    w.number = {simple(form): n for group in read["numbers"].values() for n, forms in enumerate(group, 1) for form in forms.split("/")}
    bigger = {f"{simple(ten)} {simple(form)}" for language, tens in read["bigger"].items() for ten in tens for forms in read["numbers"][language] for form in forms.split("/")}
    w.phrases = re.compile(rf"(?<!\w)(?:{any_of({*w.number, *bigger})})(?!\w)")
    last = {simple(form) for language in read["one_goes_after"] for form in read["numbers"][language][0].split("/")}
    joins = any_of({simple(x) for x in read["between"]})
    shared = rf"(?:\s?(?:[,–—-]|(?:{joins})(?:\s(?:{joins}))?\b)\s?\d+(?:\.\d+)?)*"
    w.after = re.compile(rf"{NUMBER}{shared}(?:\s?\([^)]{{1,30}}\))?\s?({any_of(w.unit)})(?!\w)")
    w.ahead = re.compile(rf"(?<!\d)(?<!\d\s)(?<!\w)({any_of(w.before)})\s?{NUMBER}")
    w.one = re.compile(rf"(?<!\w)({any_of(w.unit)})\s(?:{any_of(last)})(?!\w)")
    return w


def unit_of(word):
    w = words()
    return w.unit.get(word) or w.unit[max((x for x in w.unit if x.endswith("*") and word.startswith(x[:-1])), key=len)]


def in_digits(text):
    """Without capitals or accents, and with the numbers that are written in words as digits."""
    return words().phrases.sub(lambda m: str(words().number.get(m[0], "#")), simple(text))


def figures(text, in_words=True):
    """The figures with a unit that a text gives: {(14.0, "day")}. From one to thirty, also those written in words, unless it is told that they do not count."""
    w, text = words(), simple(text)
    found = {(1.0, unit_of(m[1])) for m in w.one.finditer(text)} if in_words else set()
    text = in_digits(text) if in_words else text
    start = 0
    while m := w.after.search(text, start):       # one by one, because those of "19, 21 y 23 %" overlap
        found.add((float(m[1]), unit_of(m[2])))
        start = m.end(1)
    return found | {(float(m[2]), w.before[m[1]]) for m in w.ahead.finditer(text)}


def says(text, wanted):
    """Whether a text says it. `wanted`: a text, as in the files, or what a person writes in the console: {"figure": 14, "unit": "day", "words": true} or {"any": [...]}."""
    if isinstance(wanted, dict):
        if "any" in wanted:
            return any(says(text, w) for w in wanted["any"])
        in_words, value = wanted.get("words", True), float(wanted["figure"])
        if wanted.get("unit"):
            return (value, wanted["unit"]) in figures(text, in_words)
        return value in {float(n) for n in re.findall(NUMBER, in_digits(text) if in_words else simple(text))}
    if "|" in wanted:
        return any(says(text, w) for w in wanted.split("|"))
    if wanted in NAMES:
        return bool(re.search(NAMES[wanted], text, re.I))
    if with_unit := figures(wanted):
        return with_unit <= figures(text)
    number = re.search(NUMBER, plain(wanted))
    if number:
        return bool(re.search(rf"(?<![\d.]){re.escape(number[1])}(?!\d|\.\d)", plain(text)))
    if simple(wanted) in words().number:        # "ten" is not in "attention"
        return bool(re.search(rf"(?<!\w){re.escape(simple(wanted))}(?!\w)", simple(text)))
    return wanted.lower() in text.lower()


WRITTEN = r"(?<![\d.,])\d+(?:[.,\s\u00a0\u202f']\d{3}(?!\d))*(?:[.,]\d+)?"      # a number as people write it: 1.000, 1,000 and 1 000
SIGN = {"euro": " €", "percent": " %"}


def written(text):
    """The figures of a text that are written with digits, one by one: (where, how much, its unit or nothing, as it is written)."""
    for m in re.finditer(WRITTEN, text):
        if not (number := re.fullmatch(NUMBER, plain(m[0]))):
            continue
        at, value, said, unit = m.start(), float(number[1]), m[0], None
        for shape in (r"\s?[^\W\d]+[\s-][^\W\d]+", r"\s?(?:%|€|-?[^\W\d]+)"):      # "14 working days" before "14 days"
            if not unit and (x := re.match(shape, text[m.end():])) and words().after.fullmatch(simple(m[0] + x[0])):
                unit, said = next((u for n, u in figures(m[0] + x[0]) if n == value), None), m[0] + x[0]
        if not unit and (before := re.search(r"(?:€|\bEUR)\s?$", text[:m.start()])):
            unit, at, said = "euro", before.start(), before[0] + m[0]
        yield at, value, unit, " ".join(said.split())


def number_of(value):
    return f"{value:,.12g}"


def named(wanted):
    """What a test looks for, in a few words of English."""
    if isinstance(wanted, str):
        return wanted
    if "any" in wanted:
        return " or ".join(map(named, wanted["any"]))
    unit = wanted.get("unit")
    said = number_of(wanted["figure"]) + (SIGN.get(unit) or f" {unit}{'' if wanted['figure'] == 1 else 's'}" if unit else "")
    return said if wanted.get("words", True) else f"{said} in figures"


def called(unit, language, value=2):
    """How a unit is said in a language."""
    one, many = check.read(FOLDER / "units.yaml")["said"][language][unit]
    return one if value == 1 else many


OTHER = {"day": "month", "working day": "day", "week": "month", "month": "day", "year": "month", "hour": "day", "minute": "hour", "euro": "percent", "percent": "euro"}      # with which each one is confused


def swapped(text, value, unit, new, new_unit, language):
    """The text with another figure where it gives that one, with digits or in words. None if it does not give it so that it can be found."""
    def gives(part):
        return (value, unit) in figures(part) if unit else value in {float(n) for n in re.findall(NUMBER, in_digits(part))}

    said = number_of(new) + (f" {called(new_unit, language, new)}" if new_unit else "")
    for _ in range(20):      # it may be more than once
        if not gives(text):
            return text
        parts = [(m.start(), m.start() + len(m[0].rstrip(".,;:!?)»”\""))) for m in re.finditer(r"\S+", text)]
        found = next(((a, b) for n in range(1, 8) for (a, _), (_, b) in zip(parts, parts[n - 1:]) if gives(text[a:b])), None)
        if not found:
            return None
        start = found[0] + len(text[found[0]:]) - len(text[found[0]:].lstrip("(«“¿¡\"*"))
        text = text[:start] + said + text[found[1]:]
    return None


def mistaken(text, wanted, language):
    """Wrong replies made from a good one: with another figure and with another unit. `wanted`: a figure that the test looks for."""
    value, unit = float(wanted["figure"]), wanted.get("unit")
    other = (14 if value == 30 else 30) if unit == "day" else value * 2
    made = [swapped(text, value, unit, other, unit, language)] + ([swapped(text, value, unit, value, OTHER[unit], language)] if unit else [])
    return [x for x in made if x and x != text]


def lost(text, other):
    """The figures of a text that another one does not give, as the first one writes them. The same number with another unit is another figure."""
    theirs, given = {float(n) for n in re.findall(NUMBER, plain(other))}, figures(other)
    theirs |= {n for n, _ in given}
    found, mine = {}, set()

    def gone(value, unit):
        return value not in theirs or bool(unit and (value, unit) not in given and any(n == value for n, _ in given))

    for _, value, unit, said in written(text):
        mine.add(value)
        if gone(value, unit):
            found.setdefault((value, unit), said)
    for value, unit in sorted(figures(text)):      # those written in words. "One" is often just an article
        if value not in mine and value != 1 and gone(value, unit):
            found.setdefault((value, unit), f"{value:g}{SIGN.get(unit) or f' {unit}s'}")
    return list(found.values())
