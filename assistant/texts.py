"""The words of customers and the fixed texts of a release, one by one: languages.yaml as {address: value}, such as "words.account.ca" or "approved_texts.handover.gl".
Also what is known of each text: who has reviewed it, and whether its original changed after it was written."""
import copy
import hashlib
import re

from .db import as_jsonb

SECTIONS = ("words", "approved_texts", "interface_texts", "urgent", "action_texts", "departments", "markets")      # what people change. The rest says how the languages are, not what is said
KIND, CARD = "document", "languages"      # how a draft calls all of this
STOP, PIECES = "stop_", ("article", "topic", "product", "reason", "action")      # approved_texts.stop_<card>: what is said when that piece is stopped
BLANK = re.compile(r"\{(\w+)\}")


def places(languages):
    """Where each text is: {address: the keys that lead to it}. The last key is always the language. In a list, each thing goes by its id."""
    known, found = languages["languages"].keys(), {}

    def walk(value, keys):
        if isinstance(value, list):
            for x in value:
                walk({k: v for k, v in x.items() if k != "id"}, (*keys, x["id"]))
        elif isinstance(value, dict):
            wanted = list if keys[0] == "words" else str
            if value and value.keys() <= known and all(isinstance(x, wanted) for x in value.values()):
                found.update({".".join((*keys, x)): (*keys, x) for x in value})
            else:
                for k, v in value.items():
                    walk(v, (*keys, k))
    for section in SECTIONS:
        walk(languages.get(section) or {}, (section,))
    return found


def _down(value, keys):
    for k in keys:
        value = next(x for x in value if x["id"] == k) if isinstance(value, list) else value[k]
    return value


def flat(languages):
    return {address: _down(languages, keys) for address, keys in places(languages).items()}


def applied(languages, changes):
    """The document with those texts. One that is not there any more is left out."""
    where, result = places(languages), copy.deepcopy(languages)
    for address, value in changes.items():
        if address in where:
            *keys, language = where[address]
            _down(result, keys)[language] = value
    return result


def blanks(text):
    return sorted(set(BLANK.findall(text)))


# ---- Which department looks after each one

def department(keys, cards, about):
    """`cards`: the departments of the concepts and actions, {(kind, id): department}. `about`: the company's part of settings.yaml."""
    first, second, third = (*keys, None, None)[:3]
    if first == "approved_texts" and second and second.startswith(STOP):
        return next((cards[kind, second.removeprefix(STOP)] for kind in PIECES if (kind, second.removeprefix(STOP)) in cards), about["maintains"])
    own = (cards.get(("concept", second)) if first == "words" else second if first == "departments"
           else cards.get(("action" if second == "actions" else "concept", third)) if first == "action_texts" and second in ("actions", "states")
           else (about.get("chat") or {}).get("urgent") if first == "urgent" else None)
    return own or about["maintains"]


# ---- What is known of each text

def print_of(text):
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def split(address):
    text, _, language = address.rpartition(".")
    return text, language


def known(db, company):
    """What people said, or code saw, of each text with that original: {(text, language, print, print of the original): row}. The last one counts."""
    return {(r["text"], r["language"], r["said"], r["original"]): r for r in db.all("select * from text_review where company = %s order by id", company)}


def remember(c, company, state, text, language, said, original, person=None, draft=None, publication=None):
    c.execute("insert into text_review (company, text, language, said, original, state, person, draft, publication) values (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
              (company, text, language, print_of(said), print_of(original), state, person, draft, publication))


def published(c, company, publication, release, before, how, about):
    """Whoever activates a release calls this: each text that changes has a new version, and the translations of an original that changes are not up to date any more.
    `before`: the release that was in use, if there was one."""
    def of(release):
        row = c.execute("select d.body, m.body->>'knowledge_language' as original from document d join document m on m.release = d.release and m.name = 'model' where d.release = %s and d.name = 'languages'", (release,)).fetchone()
        return row["body"], row["original"]
    languages, original = of(release)
    was = flat(of(before)[0]) if before else {}
    now, where = flat(languages), places(languages)
    begun = c.execute("select 1 from piece_version where company = %s and kind = %s limit 1", (company, KIND)).fetchone()
    if before and not begun:      # what was in use before texts had versions is their first one
        last = c.execute("select id, at from publication where company = %s and id < %s order by id desc limit 1", (company, publication)).fetchone()
        if last:
            _versions(c, company, last["id"], before, was, places(of(before)[0]), about)
    _versions(c, company, publication, release, now, where, about)
    if how == "restored":      # it goes back to texts that were there together
        return
    seen = {(r["text"], r["language"], r["said"], r["original"]) for r in c.execute("select text, language, said, original from text_review where company = %s and state <> 'changed'", (company,)).fetchall()}
    for address, said in now.items():
        text, language = split(address)
        source = f"{text}.{original}"
        if where[address][0] != "words" and language != original and was.get(address) == said and source in was and was[source] != now.get(source, was[source]):
            if (text, language, print_of(said), print_of(now[source])) not in seen:
                remember(c, company, "changed", text, language, said, now[source], publication=publication)


def _versions(c, company, publication, release, now, where, about):
    last = {r["card"]: r for r in c.execute("select distinct on (card) card, version, body, department from piece_version where company = %s and kind = %s order by card, version desc", (company, KIND)).fetchall()}
    cards = {(r["kind"], r["id"]): r["department"] for r in c.execute("select kind, id, department from source_card where release = %s and kind in ('concept', 'action', 'article', 'topic', 'product', 'reason')", (release,)).fetchall()}
    rows = []
    for address in dict.fromkeys([*now, *last]):
        body, old = {address: now[address]} if address in now else None, last.get(address)
        if body != (old and old["body"]):
            rows.append((company, KIND, address, old["version"] + 1 if old else 1, department(where[address], cards, about) if body else old["department"], body, publication))
    if rows:
        with c.cursor() as cur:
            cur.executemany("""insert into piece_version (company, kind, card, version, department, body, publication, release, draft, at)
                               select %s, %s, %s, %s, %s, %s, p.id, p.release, p.draft, p.at from publication p where p.id = %s""", [(*r[:5], r[5] and as_jsonb(r[5]), r[6]) for r in rows])
