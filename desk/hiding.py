"""Customers' data in a document: what looks like it, and the passages with a mark in its place. It is done before anything is saved.
It looks for patterns, so it does not find every name: whoever loads a document sees it first, and can hide more."""
import re
import unicodedata

from .reading import tidy

# What is found, how it is called, and whether a person may say that it is not a customer's: the email of the bank itself, for example
KINDS = {"name": ("a name", True), "ending": ("the last digits of an account, a card or a phone", False), "email": ("an email address", True), "phone": ("a phone number", True),
         "account": ("an account number", True), "card": ("a card number", False), "identity": ("an identity number", False), "other": ("something you asked to hide", True)}
MARKS = {"ending": "[hidden]", "email": "[email]", "phone": "[phone]", "account": "[account]", "card": "[card number]", "identity": "[identity number]", "other": "[hidden]"}

WORD = r"[^\W\d_a-zß-ÿ][\w’'-]{0,40}"
NAME = rf"(?!(?i:i['’]m|it['’]s|this|hi|hello|dear|hola|hallo|bonjour|ciao)\b){WORD}(?:\s+(?:(?:de|del|da|do|dos|das|di|van|von|der|la|le|y|i|e)\s+){{0,2}}(?:[^\W\d_a-zß-ÿ]\.|{WORD})){{1,3}}"
FIRST = rf"(?:{NAME}|{WORD})"
THING = r"(?:account|card|phone|mobile|number|iban|cuenta|tarjeta|tel[eé]fono|m[oó]vil|n[uú]mero|konto|karte|telefon|nummer|compte|carte|t[eé]l[eé]phone|num[eé]ro|conto|carta|telefono|conta|cart[aã]o|telem[oó]vel|targeta|tel[eè]fon|tarxeta|kontua|txartela)"
ENDS = r"(?:end(?:ing|s)(?:\s+(?:in|with))?|(?:que\s+)?(?:termina(?:d[ao]|nte)?|acaba(?:d[ao])?)\s+(?:en|em|amb)|terminante\s+em|endet\s+auf|endend\s+auf|(?:se\s+)?termin(?:e|ant)\s+par|finissant\s+par|che\s+(?:finisce|termina)\s+(?:con|per)|terminante\s+con|amaitzen)"
ENDING = re.compile(rf"(?i:\b{THING}\b[^.\n]{{0,25}}?(?:{ENDS}\s*:?\s*[*•x.]{{0,20}}(?=\d)(?!(?:19|20)\d\d\b)|\bending\s+in\s+))(\d{{3,6}})\b|(?:(?<!\*)\*{{4,20}}|(?<!•)•{{2,20}}|\b[xX]{{3,20}})[ -]?(\d{{3,6}})\b")
EMAIL = re.compile(r"(?<![\w.+-])[\w.+-]{1,64}@[\w-]{1,63}(?:\.[\w-]{1,63}){1,6}")
IBAN = re.compile(r"(?<![\w/=.-])[A-Z]{2}\d{2}(?:[ -]?[A-Z0-9]){11,30}(?!\w)")
LONG = re.compile(r"(?<![\w/=.,-])\d(?:[ -]?\d){12,18}(?![\w/])")
PHONE = re.compile(r"(?<![\w/=.,+-])(?:(?:\+|00)[1-9]\d{0,2}(?:[ .\-]?\(?\d{1,4}\)?){2,5}|0\d(?:[ .-]?\d{2}){4}|0\d{2,4}[ /-]\d{5,8}|[26789]\d{2}[ .-]?\d{3}[ .-]?\d{3}|[26789]\d{2}(?:[ .-]\d{2}){3})(?![\w/]|[.,]\d|\s*(?:€|EUR|euro|%|\$|£))")
SPANISH, ITALIAN, IRISH = re.compile(r"\b([XYZ]?)(\d{7,8})-?([A-Z])\b"), re.compile(r"\b[A-Z]{6}\d{2}[A-Z]\d{2}[A-Z]\d{3}[A-Z]\b"), re.compile(r"\b(\d{7})([A-W])([A-IW]?)\b")
NUMBERED = re.compile(r"\b(?i:DNI|NIE|NIF|passport|pasaporte|passaporte|reisepass|passeport|passaporto|Steuer-?ID|PPSN?|codice fiscale|cart[aã]o de cidad[aã]o|identity (?:card|number))(?i:\s*(?:number|no\.?|n[ºo]\.?|num\.?))?\s*[:#]?\s*((?=(?:[A-Z -]*\d){6})[A-Z0-9][A-Z0-9 -]{4,14}[A-Z0-9])\b")
SAYS_NAME = re.compile(rf"\b(?i:my name is|name['’]s|me llamo|mi nombre es|mein name ist|ich heiße|je m['’]appelle|mi chiamo|chamo-me|o meu nome é|em dic|chámome|nire izena)\s+({FIRST})")
IS_NAME = re.compile(rf"\b(?i:it['’]s|this is|i am|i['’]m|soy|ich bin|hier ist|je suis|c['’]est|sono|sou o|sou a|sou|sóc en|sóc la|sóc|son|naiz)\s+({NAME})")
BY_ENDING = re.compile(rf"({NAME})[ ,(]{{1,3}}(?=(?i:(?:(?:my|the|with|con|la|mi|avec|mit)\s+)*{THING}\b[^.\n]{{0,25}}?{ENDS}))")
BY_EMAIL = re.compile(rf"({FIRST})\s*<[\w.+-]{1,64}@")
CUSTOMER = {"customer", "client", "customer name", "client name", "name of the customer", "account holder", "cardholder", "holder", "full name", "surname", "first name", "last name", "cliente", "titular", "nombre", "apellidos", "nombre del cliente",
            "kunde", "kundin", "kundenname", "inhaber", "nachname", "vorname", "titulaire", "nom", "prénom", "nom du client", "intestatario", "cognome", "nome", "nome e cognome", "apelido", "nome do cliente", "bezeroa"}
NOBODY = {"anonymous", "unknown", "none", "all", "any", "yes", "no", "n/a", "everyone", "anónimo", "desconocido", "unbekannt", "anonym", "anonyme", "anonimo", "anônimo", "customer", "client", "cliente", "agent"}


def find(passages, own=(), more=()):
    """[{kind, value, times, may_keep}]. `own`: names of the company, its teams and its products, which are nobody's. `more`: what a person asked to hide."""
    own, found = {x.casefold() for x in own if x}, {}

    def add(kind, value):
        value = value.strip(" ,;:")
        if value and not (kind == "name" and (value.casefold() in own | NOBODY or all(w.casefold() in own for w in value.split()))):
            found.setdefault((kind, value), 0)

    for p in passages:
        talk = p["kind"] in ("message", "row")
        for heading, value in p.get("cells") or []:
            if heading.strip().casefold() in CUSTOMER:
                name = re.match(rf"{FIRST}(?=$|[\s,(])", value)
                if name and len(name[0]) > 1:
                    add("name", name[0])
        for field, text in _texts(p):
            for pattern in (SAYS_NAME, BY_ENDING, BY_EMAIL, *((IS_NAME,) if talk else ())):
                for m in pattern.finditer(text):
                    add("name", m[1])
            if field == "author" and p["place"].keys() & {"minute", "row"} and re.fullmatch(NAME, text):      # who signs an email of the company is not a customer
                add("name", text)
            for m in ENDING.finditer(text):
                add("ending", m[1] or m[2])
            for kind, value in _numbers(text):
                add(kind, value)
    for value in more:
        add("other", tidy(value))
    texts = [text for p in passages for _, text in _texts(p)]
    found = {(kind, value): sum(len(_places(kind, value, text)) for text in texts) for kind, value in found}
    return [{"kind": kind, "says": KINDS[kind][0], "value": value, "times": times, "may_keep": KINDS[kind][1]} for (kind, value), times in found.items() if times or kind == "other"]


def hide(passages, findings):
    """The passages with a mark in the place of each thing found. The same person is always the same mark, so that a conversation can still be followed."""
    people, swaps = {}, []
    for value in (f["value"] for f in findings if f["kind"] == "name"):
        words = set(value.casefold().split())
        known = (m for name, m in people.items() if words <= (other := set(name.casefold().split())) or other <= words)
        people[value] = next(known, None) or f"[customer {len(set(people.values())) + 1}]"
    for f in sorted(findings, key=lambda f: -len(f["value"])):       # "Ana Ruiz" before "Ana"
        swaps.append((f["kind"], f["value"], people[f["value"]] if f["kind"] == "name" else MARKS[f["kind"]]))
    for name, mark in people.items():      # and later only by the first name, or the last
        swaps += [("word", w, mark) for w in name.split() if len(w) > 2 and w[0].isupper()]

    def clean(text):
        for kind, value, mark in swaps:
            for begins, ends in reversed(_places(kind, value, text)):
                text = text[:begins] + mark + text[ends:]
        return text

    return [{**p, "text": clean(p["text"]), "place": {k: clean(v) if isinstance(v, str) else v for k, v in p["place"].items()},
             "cells": p["cells"] and [[clean(h), clean(v)] for h, v in p["cells"]]} for p in passages]


def named(text, findings):
    """Whether a text, such as the name of the file, says something of what was found. Without accents or capitals, because names of files have neither."""
    text = _flat(text)
    return any(len(w) > 2 and w in text for f in findings for w in re.split(r"\W+", _flat(f["value"])))


def _flat(text):
    return "".join(x for x in unicodedata.normalize("NFKD", text.casefold()) if not unicodedata.combining(x))


def _texts(p):
    yield "text", p["text"]
    for k, v in p["place"].items():
        if isinstance(v, str) and k in ("author", "section", "sheet"):
            yield k, v


def _places(kind, value, text):
    """Where it is in a text: [(begins, ends)]."""
    places = [m.span() for m in re.finditer(rf"(?<!\w){re.escape(value)}(?!\w)", text, re.I if kind in ("name", "email", "other") else 0)] if kind != "ending" or len(value) > 3 else []
    if kind == "ending":      # three digits by themselves may be an amount
        places += [m.span(n) for m in ENDING.finditer(text) for n in (1, 2) if m[n] == value]
    return sorted(set(places))


def _numbers(text):
    """The numbers and addresses that have a form of their own. Those with a check digit only count if it is right."""
    def take(pattern, kind, right=lambda m: True):
        nonlocal text
        for m in pattern.finditer(text):
            if right(m):
                yield kind, m[1] if pattern is NUMBERED else m[0]
                text = text[:m.start()] + " " * len(m[0]) + text[m.end():]      # so that a card is not a phone too

    yield from take(EMAIL, "email")
    yield from take(IBAN, "account", lambda m: _iban(re.sub(r"[ -]", "", m[0])))
    yield from take(LONG, "card", lambda m: _luhn(re.sub(r"[ -]", "", m[0])))
    yield from take(NUMBERED, "identity")
    yield from take(SPANISH, "identity", lambda m: len(m[1] + m[2]) == 8 and "TRWAGMYFPDXBNJZSQVHLCKE"[int((m[1] and str("XYZ".index(m[1]))) + m[2]) % 23] == m[3])
    yield from take(ITALIAN, "identity")
    yield from take(IRISH, "identity", lambda m: "WABCDEFGHIJKLMNOPQRSTUV"[(sum(int(d) * n for d, n in zip(m[1], range(8, 1, -1))) + (ord(m[3]) - 64) * 9 * (m[3] not in ("", "W"))) % 23] == m[2])
    yield from take(PHONE, "phone", lambda m: 8 < len(re.sub(r"\D", "", m[0])) < 16)


def _iban(value):
    return 15 <= len(value) <= 34 and int("".join(str(int(x, 36)) for x in value[4:] + value[:4])) % 97 == 1


def _luhn(value):
    return sum(sum(divmod(int(d) * 2, 10)) if n % 2 else int(d) for n, d in enumerate(reversed(value))) % 10 == 0
