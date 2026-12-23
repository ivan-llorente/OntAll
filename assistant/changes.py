"""What code says about an action: the card to confirm, with the data read at that moment, and how it ended.
The texts are the company's, in `action_texts` of languages.yaml, and what each action shows is in its card, in `shows`. The model writes none of it."""
import zoneinfo

from .loading import FOLDER, check

MARKS = {"en": (",", "."), "fr": ("\u202f", ",")}      # thousands and decimals. The rest write 1.500,50
MONEY = "€"


def number(value, language):
    thousands, decimals = MARKS.get(language, (".", ","))
    text = f"{value:,.2f}" if value != int(value) else f"{int(value):,}"
    return text.translate({ord(","): thousands, ord("."): decimals})


def hour(company, market, moment):
    """The time in the customer's country."""
    zone = ((check.read(FOLDER / "settings.yaml").get(company) or {}).get("time_zones") or {}).get(market)
    try:
        return moment.astimezone(zoneinfo.ZoneInfo(zone) if zone else None).strftime("%H:%M")
    except zoneinfo.ZoneInfoNotFoundError:      # a computer without the list of zones
        return moment.astimezone().strftime("%H:%M")


class Words:
    """The texts of one company in one language."""

    def __init__(self, company, language):
        self.company, self.language, self.texts = company, language, company.languages.get("action_texts") or {}

    def fill(self, texts, blanks):
        text = (texts or {}).get(self.language) or (texts or {}).get("en") or ""
        for blank, value in blanks.items():
            text = text.replace("{" + blank + "}", str(value))
        return text

    def fixed(self, name, **blanks):
        """Nothing, with cards from before these texts."""
        return self.fill((self.texts.get("fixed") or {}).get(name), blanks)

    def of(self, action, name, **blanks):
        return self.fill(((self.texts.get("actions") or {}).get(action["id"]) or {}).get(name), blanks)

    def concept(self, key):
        names = self.company.languages["words"].get(key, {}).get(self.language) or [self.company.cards["concept"][key]["name"]]
        return names[0][:1].upper() + names[0][1:]

    def value(self, action, value, field=None, parameter=None):
        """A datum of the thing, or a parameter, as the customer reads it."""
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            money = field in action["shows"].get("money", []) or action["parameters"].get(parameter) == "amount"
            return number(value, self.language) + (f"\u00a0{MONEY}" if money else "")
        if field == "state":
            return self.fill(((self.texts.get("states") or {}).get(action["target"]) or {}).get(value), {}) or str(value)
        return str(value)

    def now(self, action, thing):
        """The datum that changes, as it is, or nothing if it has none."""
        field = action["shows"].get("now")
        return self.value(action, thing[field], field) if field and thing.get(field) is not None else ""

    def new(self, action, thing, parameters):
        """What it will be: also as a number, if it is one, to know whether it goes up or down."""
        field, new = action["shows"].get("now"), action["shows"].get("new")
        if isinstance(new, dict):       # a sum
            total = (thing.get(field) or 0) + parameters[new["add"][1:]]
            return self.value(action, total, field), total
        if isinstance(new, list):
            return ", ".join(self.value(action, parameters[v[1:]], parameter=v[1:]) for v in new), None
        if isinstance(new, str) and new.startswith("$"):
            value = parameters[new[1:]]
            return self.value(action, value, field, new[1:]), value
        return ("" if new is None else self.value(action, new, field)), None


def known(company, action):
    """Whether there is a card for it. If not, the question is the name of the action and its values, as the model words them."""
    return "shows" in action and action["id"] in ((company.languages.get("action_texts") or {}).get("actions") or {})


def summed(words, action, thing, parameters):
    """The change in one line, for the notice of the app and for whoever listens to the page."""
    now, (new, _) = words.now(action, thing), words.new(action, thing, parameters)
    return words.of(action, "title") + (f": {now} → {new}" if now and new else f": {new}" if new else "")


def card(words, action, id, thing, parameters, sensitive, note=""):
    """What there is now and what there will be, with its buttons. Only what the customer may read."""
    shows, title = action["shows"], words.of(action, "title")
    now, (new, value) = words.now(action, thing), words.new(action, thing, parameters)
    which = " · ".join(words.value(action, thing[f], f) for f in shows.get("thing", []) if thing.get(f) is not None) or id
    lasts = words.fill((words.texts.get("lasts") or {}).get(shows.get("lasts")), {})
    rows = [(words.concept(action["target"]), which), (words.fixed("now"), now), (words.of(action, "label") or words.fixed("new"), new), (words.fixed("lasts"), lasts)]
    before = thing.get(shows.get("now"))
    less = isinstance(value, (int, float)) and isinstance(before, (int, float)) and value < before
    change = shows.get("change")
    return {"title": title, "rows": [list(r) for r in rows if r[1]], "note": note, "go": less and words.of(action, "button_less", new=new, now=now) or words.of(action, "button", new=new, now=now),
            "change": {"label": words.of(action, "change"), "value": parameters[change], "number": action["parameters"][change] in ("amount", "number")} if change else None,
            "warning": words.fixed("warning") if sensitive else ""}


def is_now(words, action, thing, seen):
    """How it is, for a change that was not made. If it is no longer what they had in front of them, it says so."""
    if not known(words.company, action) or not (now := words.now(action, thing)):
        return ""
    if thing.get(action["shows"]["now"]) != seen:
        return words.fixed("it_changed", now=now)
    return words.of(action, "still", now=now) or f"{words.concept(action['target'])}: {now}."


def ended(words, action, state, thing=None, parameters=None, seen=None):
    """The sentence of the result. `thing`: as it was read again."""
    if state == "done":
        if not known(words.company, action):
            return words.fixed("done")
        read = words.now(action, thing)
        return words.of(action, "done", new=read if action["shows"].get("now") else words.new(action, thing, parameters)[0], now=read) or words.fixed("done")
    if state == "failed":
        return " ".join(x for x in (words.fixed("not_done"), is_now(words, action, thing, seen)) if x)
    return words.fixed("unconfirmed")
