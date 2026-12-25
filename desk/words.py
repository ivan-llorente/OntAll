"""The page "Words and texts": the words of customers for each concept, the fixed texts with what is known of each language, and the review of a language.
What somebody writes goes to a draft (desk/drafts.py), the one of the people who sign it. Nothing here changes what customers get."""
from assistant import texts

from . import drafts, people
from .content import text
from .errors import Changed, Missing, Mistake, NotAllowed
from .languages import CARD, GROUPS, KIND, known
from .people import listed

WAITING = ("open", "returned", "in_review")


def _at(db, company):
    """What customers get now, and its texts."""
    release = drafts.active(db, company)
    return drafts._cards(db, release)[0], drafts.texts_of(db, company, release)


def _value(t, address, value):
    """What the page sent, clean. Misspelled words stay as they are: customers write them."""
    if not t.is_word(address):
        return drafts.clean(value)
    if not isinstance(value, list) or len(value) > drafts.MOST:
        raise Mistake(drafts.ODD, "value")
    return list({w.lower(): w for w in reversed([x for x in map(drafts.clean, value) if x])}.values())[::-1]      # the first of those that are the same


# ---- What there is of each one

def _states(db, company, t):
    """{address: what is known of it}. Those that nobody has signed or reviewed, and code has not seen change, are not there."""
    said, names, found = texts.known(db, company), drafts._names(db, company), {}
    for address, value in t.flat.items():
        if t.is_word(address):
            continue
        id, language = texts.split(address)
        row = said.get((id, language, texts.print_of(value), texts.print_of(t.source(address))))
        if row:
            found[address] = {"state": row["state"], "by": names.get(row["person"], row["person"]), "at": row["at"].isoformat()}
    return found


def _state(t, states, address):
    """`state`: original, reviewed (by somebody of that language), signed (by somebody else), changed (the original has) or ai."""
    known_ = states.get(address) or {"state": "ai"}
    return {**known_, "state": "original", **({"signed": True} if known_["state"] != "ai" else {})} if t.is_original(address) else known_


def _drafts(db, company, who):
    """The drafts with each text: {address: [{"id", "by", "mine", "state", "value"}]}."""
    names, found = drafts._names(db, company), {}
    for r in db.all("""select d.id, d.state, d.author, e.body from draft d join draft_edit e on e.draft = d.id
                       where d.company = %s and d.state = any(%s) and e.kind = %s order by d.updated desc""", company, list(WAITING), KIND):
        for address, value in r["body"].items():
            found.setdefault(address, []).append({"id": r["id"], "by": names.get(r["author"], r["author"]), "mine": r["author"] == who.id, "state": r["state"], "value": value})
    return found


def _reviews(who, t):
    """The languages whose texts this person may review."""
    return [x for x in t.names if x != t.original and people.may(who, "sign_language", language=x)]


def words_list(db, company, who, given):
    people.need(who, "read")
    documents, t = _at(db, company)
    pending = _drafts(db, company, who)
    rows = []
    for id, c in t.cards["concept"].items():
        by = {x: f"words.{id}.{x}" for x in t.names}
        rows.append({"id": id, "name": c["name"], "department": t.cards["department"][c["_dep"]]["name"], "words": {x: t.flat.get(a, []) for x, a in by.items()},
                     "drafts": {x: pending[a] for x, a in by.items() if a in pending}})
    return {"languages": t.names, "concepts": sorted(rows, key=lambda r: r["name"].lower()), "write": bool(rows) and drafts.may_write(who, f"words.x.{t.original}", documents), "reviews": _reviews(who, t)}


def _texts(t):
    """The fixed texts, each with its languages: {id: [languages]}."""
    found = {}
    for address in t.flat:
        if not t.is_word(address):
            id, language = texts.split(address)
            found.setdefault(id, []).append(language)
    return found


def words_texts(db, company, who, given):
    people.need(who, "read")
    documents, t = _at(db, company)
    states, pending, rows = _states(db, company, t), _drafts(db, company, who), []
    for id, languages in _texts(t).items():
        first = f"{id}.{t.original}"
        rows.append({"id": id, "name": t.called(first), "group": GROUPS[id.split(".")[0]], "seen": t.seen(id), "original": t.flat.get(first, ""), "emergency": t.is_emergency(first), "department": t.cards["department"][t.department(first)]["name"],
                     "states": {x: _state(t, states, f"{id}.{x}")["state"] for x in t.names if x in languages}, "drafts": [x for x in languages if f"{id}.{x}" in pending]})
    return {"languages": t.names, "original": t.original, "texts": rows, "reviews": _reviews(who, t)}


def _asked(db, company, t, id):
    """The questions about this original, with their answers. Those about an earlier one do not count."""
    names = drafts._names(db, company)
    return [{"by": names.get(r["by"], r["by"]), "at": r["at"].isoformat(), "note": r["note"], "language": t.names.get(r["language"], r["language"]), "answer": r["answer"], "answered_by": names.get(r["answered_by"], r["answered_by"])}
            for r in db.all("select * from text_question where company = %s and text = %s and original = %s order by id desc limit 10", company, id, texts.print_of(t.source(f"{id}.{t.original}")))]


def words_text(db, company, who, given):
    """A fixed text in all its languages."""
    people.need(who, "read")
    documents, t = _at(db, company)
    id, all_ = text(given, "text"), _texts(t)
    if id not in all_:
        raise Missing("There is no such text in what customers get now.", id, "text")
    states, pending, first = _states(db, company, t), _drafts(db, company, who), f"{id}.{t.original}"
    return {"id": id, "name": t.called(first), "group": GROUPS[id.split(".")[0]], "seen": t.seen(id), "emergency": t.is_emergency(first), "department": t.cards["department"][t.department(first)]["name"],
            "blanks": texts.blanks(t.source(first)), "asked": _asked(db, company, t, id), "original": t.original,
            "languages": [{"id": x, "name": t.names[x], "path": f"{id}.{x}", "text": t.flat[f"{id}.{x}"], **_state(t, states, f"{id}.{x}"), "drafts": pending.get(f"{id}.{x}", []),
                           "write": drafts.may_write(who, f"{id}.{x}", documents), "review": x in _reviews(who, t)} for x in sorted(all_[id], key=lambda x: (x != t.original, list(t.names).index(x)))]}


ORDER = {"changed": 0, "ai": 1, "signed": 2}


def words_review(db, company, who, given):
    """What is left to review in a language, one by one: what is said in an emergency first, and then what is out of date."""
    people.need(who, "read")
    documents, t = _at(db, company)
    language = text(given, "language")
    if language not in t.names or language == t.original:
        raise Mistake("There is nothing to review in that language.", "language")
    states, pending, left, done = _states(db, company, t), _drafts(db, company, who), [], 0
    for id, languages in _texts(t).items():
        address = f"{id}.{language}"
        if language not in languages:
            continue
        now = _state(t, states, address)
        if now["state"] == "reviewed":
            done += 1
            continue
        left.append({"id": id, "path": address, "name": t.called(address), "seen": t.seen(id), "emergency": t.is_emergency(address), "original": t.source(address), "text": t.flat[address], **now, "drafts": pending.get(address, []), "blanks": texts.blanks(t.source(address))})
    asked = {r["text"]: r for r in db.all("select * from text_question where company = %s and language = %s order by id", company, language)}      # the last one of each
    for x in left:
        q = asked.get(x["id"])
        if q and q["original"] == texts.print_of(x["original"]):
            x["asked"] = {"note": q["note"], "answer": q["answer"], "answered_by": drafts._names(db, company).get(q["answered_by"], q["answered_by"])}
    left.sort(key=lambda x: (not x["emergency"], ORDER[x["state"]]))
    return {"language": language, "name": t.names[language], "left": left, "done": done, "may": language in _reviews(who, t)}


# ---- Writing

def _change(db, company, who, given):
    """What somebody wants to say, checked: (documents, texts, address, value)."""
    documents, t = _at(db, company)
    address = known(given.get("path"), t.flat)
    return documents, t, address, _value(t, address, given.get("value"))


def words_check(db, company, who, given):
    """What would happen with this text or these words, before saving anything."""
    people.need(who, "read")
    _, t, address, value = _change(db, company, who, given)
    found = {"value": value, "same": value == t.flat[address], "wrong": t.wrong(address, value)}
    if not t.is_word(address):
        return found
    return {**found, "before": t.line(address), "after": t.line(address, value), "also": [f"«{x['word']}» is already in {listed([f'«{n}»' for n in x['in']])}." for x in t.also(address, value)]}


def _mine(c, company, who, t, lot):
    """This person's open draft for what the same people sign, if there is one."""
    for d in c.execute("""select d.*, e.body, e.before from draft d join draft_edit e on e.draft = d.id
                          where d.company = %s and d.author = %s and d.state in ('open', 'returned') and e.kind = %s order by d.updated desc for update of d""", (company, who.id, KIND)).fetchall():
        if all(t.lot(a) == lot for a in d["body"]):
            return d
    return None


def put(db, company, who, given):
    """Saves a text or some words in this person's draft, or in a new one. The value that customers get takes it out of there. `was`: what the page showed, to see whether it is still so."""
    documents, t, address, value = _change(db, company, who, given)
    if not drafts.may_write(who, address, documents):
        raise NotAllowed(people.NO)
    if wrong := t.wrong(address, value):
        raise Mistake(wrong, "value")
    with db.tx() as c:
        c.execute("select pg_advisory_xact_lock(7264, hashtext(%s))", (company,))      # two clicks go to the same draft
        now, draft = t.flat[address], _mine(c, company, who, t, t.lot(address))
        body, before = (draft["body"], draft["before"]) if draft else ({}, {})
        if "was" in given and given["was"] not in (body.get(address, now), value):
            raise Changed("It has changed since you opened this page.", {"value": body.get(address, now)})
        if value == body.get(address, now):
            return {"draft": draft["id"] if draft and address in body else None, "value": value}
        body, before = {a: v for a, v in {**body, address: value}.items() if (a, v) != (address, now)}, {**before, address: now}
        draft = draft or drafts._create(c, db, company, who, t.title(address), KIND, CARD)
        drafts._save(c, who, draft, KIND, CARD, "put" if body else None, body, {a: before[a] for a in body})
    return {"draft": draft["id"] if body else None, "value": value}


def words_say(db, company, who, given):
    """"Well said": somebody who reviews the language has read it as customers get it."""
    _, t = _at(db, company)
    address = known(given.get("path"), t.flat)
    language = t.keys(address)[-1]
    if t.is_word(address) or language not in _reviews(who, t):
        raise NotAllowed(f"Only a reviewer of {t.names[language]} can say it." if not t.is_word(address) and language != t.original else people.NO)
    if given.get("said") != t.flat[address] or given.get("original") != t.source(address):
        raise Changed("The text or its original has changed since you opened this page. Read it again.", {"value": t.flat[address]})
    with db.tx() as c:
        texts.remember(c, company, "reviewed", texts.split(address)[0], language, t.flat[address], t.source(address), who.id)
        people.note(c, company, who, "reviewed a text", "text", address, {"text": t.flat[address]})
    return {"ok": True}


def words_ask(db, company, who, given):
    """"I do not understand the original": the department that looks after it sees it in its inbox."""
    _, t = _at(db, company)
    address, note = known(given.get("path"), t.flat), drafts.clean(text(given, "note"))
    id, language = texts.split(address)
    if t.is_word(address) or language not in _reviews(who, t):
        raise NotAllowed(people.NO)
    if len(note) > 1000:
        raise Mistake("Write it in 1,000 letters at most.", "note")
    with db.tx() as c:
        c.execute("select pg_advisory_xact_lock(7264, hashtext(%s))", (company,))
        original = texts.print_of(t.source(address))
        if c.execute("select 1 from text_question where company = %s and text = %s and language = %s and original = %s and answer is null", (company, id, language, original)).fetchone():
            raise Mistake("Somebody has already asked about this original, and it has no answer yet.", "note")
        c.execute("insert into text_question (company, text, language, original, note, by) values (%s, %s, %s, %s, %s, %s)", (company, id, language, original, note, who.id))
        people.note(c, company, who, "did not understand an original", "text", address, {"note": note})
    return {"ok": True, "department": t.cards["department"][t.department(f"{id}.{t.original}")]["name"]}


CALLS = {"words_list": words_list, "words_texts": words_texts, "words_text": words_text, "words_review": words_review, "words_check": words_check, "words_put": put, "words_say": words_say, "words_ask": words_ask}
