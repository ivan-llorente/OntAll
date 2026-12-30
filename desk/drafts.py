"""Changing the content without customers noticing. A draft is a set of edits on top of what is published: whole cards, in the format of the files.
Saving never asks for a card to be right; building the release to test it, and signing, do."""
import contextlib
import datetime
import difflib
import functools
import re
import unicodedata

from psycopg.errors import ForeignKeyViolation

from assistant import loading, texts, variants
from assistant.db import as_jsonb
from assistant.knowledge import INDEX_LIMIT, Company
from assistant.loading import check

from . import languages, people, reserved, reviewing, wording
from .content import EDITED, ORDER, READER, may_change, number, one_of, place, text, title
from .errors import Changed, Mistake, NotAllowed
from .wording import OWN, called, label

NEW = ("article", "topic", "review")          # what can be written from nothing, and removed
FIXED = ("id", "_dep", "topic", "reviewed", "needs_market_answer", "only")      # not edited here: moving is another task, the review has the date of the publication, and whom a piece is for is in its file
OPEN = ("open", "returned")
WAITING = ("in_review", "scheduled")          # somebody has sent it: a change withdraws it
ALIVE = "('open', 'returned', 'in_review', 'scheduled')"      # it can still be published
WAITS = "This draft is waiting for a signature. If you change something, the request is withdrawn."
CLOSED = {"published": "This draft is already published.",
          "rejected": "This draft was rejected.", "discarded": "This draft was discarded."}
LONGEST, MOST = 10_000, 200                   # letters in a text, and items in a list
ODD = "The server did not understand what the page sent."


# ---- A card, taken apart: each field by itself, and in one more for each country, what it changes there and whether it exists

def plain(card):
    """As it is saved: JSON has no dates."""
    return card and {k: v.isoformat() if isinstance(v, datetime.date) else v for k, v in card.items()}


def parts(card, markets):
    if not card:
        return {}
    exists = card.get("markets", list(markets))
    return {**{f: v for f, v in card.items() if f not in ("id", "_dep", "reviewed", "markets", "by_market")},
            **{OWN + m: {"exists": m in exists, "own": card.get("by_market", {}).get(m, {}) if m in exists else {}} for m in markets}}


def joined(pieces, like, markets):
    """The card again. What is not a field that people write comes from `like`."""
    own = {m: pieces[OWN + m] for m in markets}
    changes = {m: x["own"] for m, x in own.items() if x["own"]}
    return {**{f: like[f] for f in ("id", "_dep", "reviewed") if f in like}, **{f: v for f, v in pieces.items() if not f.startswith(OWN)},
            **({} if all(x["exists"] for x in own.values()) else {"markets": [m for m, x in own.items() if x["exists"]]}),
            **({"by_market": changes} if changes else {})}


def differing(a, b, markets):
    """The parts that are not the same in two cards."""
    a, b = parts(a, markets), parts(b, markets)
    return [f for f in dict.fromkeys([*b, *a]) if a.get(f) != b.get(f)]


def rebased(before, now, mine, markets):
    """What somebody changed in `before`, on top of what there is now."""
    if not before or not now:
        return mine
    before, theirs, mine = (parts(x, markets) for x in (before, now, mine))
    chosen = {f: mine.get(f) if mine.get(f) != before.get(f) else theirs.get(f) for f in dict.fromkeys([*theirs, *mine])}
    return joined({f: v for f, v in chosen.items() if v is not None}, now, markets)


# ---- What the page sends, made into a card

def clean(value, one_line=True):
    if not isinstance(value, str) or len(value) > LONGEST:
        raise Mistake(f"That text is too long: {LONGEST:,} letters at most." if isinstance(value, str) else ODD)
    value = "".join(x for x in value if x in "\n\t" or unicodedata.category(x) not in ("Cc", "Cs"))
    return " ".join(value.split()) if one_line else value.strip()


def shaped(field, wanted, value):
    """The value of a field with the form that model.yaml wants. An empty text stays: it can be saved, and it is a problem until it is written."""
    def every(kind, work):
        if not isinstance(value, kind) or len(value) > MOST:
            raise Mistake(ODD, field)
        return work(value.items() if kind is dict else value)
    if wanted == "text" or wanted.startswith("ref "):
        return clean(value, field not in ("answer", "say", "internal", "definition", "description"))
    if wanted == "list" or wanted.startswith("refs "):
        return every(list, lambda all_: list(dict.fromkeys(x for x in map(clean, all_) if x)) if field != "questions" else [x for x in map(clean, all_) if x])
    if wanted == "map":
        return every(dict, lambda all_: {k.replace(" ", "_"): x if isinstance(x, (int, float)) else clean(x) for k, x in ((clean(k), x) for k, x in all_) if k})
    if wanted == "relations":
        if not isinstance(value, list) or not all(isinstance(r, dict) and r.keys() == {"verb", "to"} for r in value):
            raise Mistake(ODD, field)
        return every(list, lambda all_: [r for r in ({k: clean(v) for k, v in r.items()} for r in all_) if r["verb"] and r["to"]])
    if wanted == "opening":
        if not isinstance(value, list) or not all(isinstance(x, dict) and {"days", "from", "to"} <= x.keys() <= {"days", "from", "to", "holidays"} and isinstance(x["days"], list) for x in value):
            raise Mistake(ODD, field)
        return every(list, lambda all_: [{"days": [clean(d).lower() for d in x["days"]], "from": clean(x["from"]), "to": clean(x["to"]), **({"holidays": True} if x.get("holidays") is True else {})} for x in all_])
    if wanted == "source":
        if isinstance(value, str):
            return clean(value)
        if not isinstance(value, list) or not all(isinstance(x, dict) and x.keys() <= {"where", "proves", "sentence"} for x in value):
            raise Mistake(ODD, field)
        found = every(list, lambda all_: [x for x in ({k: v for k, v in {k: clean(v) for k, v in x.items()}.items() if v} for x in all_) if x])
        if any("where" not in x for x in found):
            raise Mistake("Say where the source is: an address, or the name of a document.", field)
        return found[0]["where"] if len(found) == 1 and found[0].keys() == {"where"} else found
    raise Mistake("This field cannot be changed here.", field)


def fields_of(model, kind):
    """The ones that are written here, with the form of each: {field: "text", "refs concept"...}."""
    wanted = {f: w for f, w in model["types"][kind]["fields"].items() if f not in FIXED}
    first = ["name", "questions", "answer"]
    order = sorted(wanted, key=lambda f: (first.index(f) if f in first else len(first), ORDER.index(wanted[f].split()[0].replace("refs", "ref")), f))
    return {**{f: wanted[f] for f in order}, "source": "source"}


def written(documents, kind, given, current):
    """The card that the page sent. What it may not change is taken from the current one."""
    markets, fields = documents["company"]["markets"], fields_of(documents["model"], kind)
    if not isinstance(given, dict) or given.keys() - {*fields, *FIXED, "markets", "by_market"}:
        raise Mistake(ODD)
    optional = {"source", *documents["model"]["types"][kind].get("optional", [])}

    def values(part):
        if not isinstance(part, dict) or part.keys() - fields.keys():
            raise Mistake(ODD)
        found = {f: shaped(f, fields[f], v) for f, v in part.items()}
        return {f: v for f, v in found.items() if v or f not in optional or isinstance(v, bool)}

    exists, own = given.get("markets", list(markets)), given.get("by_market", {})
    if not isinstance(exists, list) or not isinstance(own, dict) or any(m not in markets for m in [*exists, *own]):
        raise Mistake(ODD, "markets")
    own = {m: x for m, v in own.items() if (x := values(v))}
    for m in own:
        if m not in exists:
            raise Mistake(f"This {kind} does not exist in {markets[m]['name']}, so it cannot have its own text there. Say first that it exists there.", OWN + m)
    result = {**{f: current[f] for f in FIXED if f in current}, **values({f: v for f, v in given.items() if f in fields})}
    return joined({**parts(result, markets), **{OWN + m: {"exists": m in exists, "own": own.get(m, {})} for m in markets}}, current, markets)


# ---- The content of a draft

@functools.lru_cache(maxsize=4)
def _cards(db, release):
    return loading.cards_of(db, release)     # it never changes, and nobody here changes what this returns


def authors(db, draft):
    return {r["person"] for r in db.all("select person from draft_author where draft = %s", draft)}


def may_ask(who, draft, authors):
    """Whether it is theirs, to have it checked and to ask for its signature."""
    return (people.somewhere(who, "propose") or people.somewhere(who, "sign_language")) and (who.id in authors or who.id == draft["author"] or not authors)      # one written by the AI has none


def active(db, company):
    return db.one("select id from release where company = %s and active", company)["id"]


def _edits(db, draft):
    return {(r["kind"], r["card"]): r for r in db.all("select * from draft_edit where draft = %s order by at, kind, card", draft)}


def _with(cards, edits):
    cards = {kind: dict(group) for kind, group in cards.items()}
    for (kind, id), e in edits.items():
        if kind == texts.KIND:
            continue      # it is not a card: _papers
        if e["op"] == "remove":
            cards[kind].pop(id, None)
        else:
            cards[kind][id] = {**e["body"], **({"reviewed": datetime.date.fromisoformat(e["body"]["reviewed"])} if "reviewed" in e["body"] else {})}
    return cards


def _papers(documents, edits):
    """The documents of a release with the words and the fixed texts that the edits change."""
    e = edits.get((texts.KIND, texts.CARD))
    return {**documents, "languages": texts.applied(documents["languages"], e["body"])} if e else documents


def _published(documents, cards, kind, id, edit=None):
    """A piece as customers get it. Of the texts, only those that the edit changes."""
    if kind != texts.KIND:
        return plain(cards[kind].get(id))
    there = texts.flat(documents["languages"])
    return {a: there[a] for a in {**((edit or {}).get("before") or {}), **((edit or {}).get("body") or {})} if a in there}


@functools.lru_cache(maxsize=4)
def texts_of(db, company, release):
    """The words and the fixed texts of a release. It never changes."""
    return languages.Texts(*_cards(db, release), company)


def cards_with(db, draft, release):
    """The documents and cards of a release with the edits of the draft on top. What is not edited is the same."""
    (documents, cards), edits = _cards(db, release), _edits(db, draft)
    return _papers(documents, edits), _with(cards, edits)


def _problems(documents, cards, edits, company=""):
    """`documents` and `cards`: with the edits already on them."""
    info, model, errors = documents["company"], documents["model"], {}
    for error in check.check_variants(model, cards, info["markets"]) + check.check_languages(cards, info, documents["languages"], model):
        errors[error] = []
    for market in info["markets"]:
        for error in check.check_cards(model, check.in_market(cards, market)):
            errors.setdefault(error, []).append(market)
    found = wording.in_words(errors, cards, info, edits)
    if e := edits.get((texts.KIND, texts.CARD)):
        t = languages.Texts(documents, cards, company)
        found += [{"kind": texts.KIND, "card": texts.CARD, "field": a, "name": t.named(a), "text": f"{t.named(a)}: {wrong}"} for a, value in e["body"].items()
                  if (wrong := t.wrong(a, value) if a in t.flat else "it is not used any more. Undo this change.")]
    return found + [{"kind": kind, "card": id, "field": "markets", "name": called(kind, e["body"]), "text": "It does not exist in any country. Say where it does, or remove it."}
                    for (kind, id), e in edits.items() if e["op"] == "put" and e["body"].get("markets") == []]


def problems(db, draft):
    """What check_all finds in the draft, in words, with the piece and the field where each can be corrected."""
    company = db.one("select company from draft where id = %s", draft)["company"]
    documents, cards = cards_with(db, draft, active(db, company))
    return _problems(documents, cards, _edits(db, draft), company)


def _moved(edit, published, markets):
    """Whether what is published has changed since the edit began."""
    return bool(differing(edit["before"], published, markets)) or bool(edit["before"]) != bool(published)


def alternative(db, draft):
    """Version A of one of its topics, while somebody writes another wording, or nothing."""
    return db.one("select * from draft_alternative where draft = %s", draft)


def with_alternative(edits, a):
    """The edits as they would be with version A instead of the wording that is being written now."""
    return {**edits, ("topic", a["card"]): {**a, "kind": "topic", "op": "put"}}


def unsettled(db, company, edits):
    """The pieces that say something on which the documents do not agree, until somebody answers, whatever draft they are in: {(kind, id): the question}."""
    rows = db.all(f"""select u.kind, u.card, min(k.question) as question from clash_use u join clash k on k.id = u.clash join draft d on d.id = u.draft join draft_edit e on (e.draft, e.kind, e.card) = (u.draft, u.kind, u.card)
                      where k.company = %s and k.state in ('open', 'asked') and d.state in {ALIVE} group by 1, 2""", company)
    return {(r["kind"], r["card"]): r["question"] for r in rows if (r["kind"], r["card"]) in edits}


def unopened(db, draft, who, edits):
    """The pieces that the AI wrote and that this person has not opened since."""
    seen = {(r["kind"], r["card"]): r["at"] for r in db.all("select kind, card, at from piece_opened where draft = %s and person = %s", draft["id"], who.id)}
    return [k for k, e in edits.items() if draft["origin"] == "ai" and e["by"] == "ai" and not (k in seen and seen[k] >= e["at"])]


def opened(db, draft, who, kind, id):
    db.run("""insert into piece_opened (draft, kind, card, person) select draft, kind, card, %s from draft_edit where (draft, kind, card) = (%s, %s, %s) and by = 'ai'
              on conflict (draft, kind, card, person) do update set at = now()""", who.id, draft, kind, id)


def with_own_text(edits, markets):
    """The countries that have their own text where the edits change the common one, so it will not change there: [{"kind", "id", "name", "markets"}]."""
    found = []
    for (kind, id), e in edits.items():
        if kind != texts.KIND and e["before"] and e["body"]:
            mine = {m: variants.own(e["before"], m) for m in markets}
            if there := [m for m, x in mine.items() if x == variants.own(e["body"], m) and variants.touched(e["before"], e["body"], x)]:
                found.append({"kind": kind, "id": id, "name": title(kind, e["body"]), "markets": [{"id": m, "name": markets[m]["name"]} for m in there]})
    return found


def left_empty(published, cards):
    """The topics that lose their last article and are still there. Nobody would find them, and what they describe is not written anywhere."""
    had, have = ({a.get("topic") for a in x["article"].values()} for x in (published, cards))
    return [t for id, t in cards["topic"].items() if id in published["topic"] and id in had and id not in have]


def differs(db, draft, edits):
    """What an article of the draft says against what is already said, without an answer yet."""
    from . import disagreements      # it reads the drafts, and they ask it what is left
    return disagreements.left(db, draft, edits)


def _signable(draft, edits, found, documents, published, two=None, waits=(), against=()):
    """Why it cannot be signed yet, or an empty list. `two`: version A of a topic, if there is one. `waits`: the pieces of `unsettled`. `against`: what `differs` says."""
    info = documents["company"]
    reasons = [CLOSED[draft["state"]]] if draft["state"] in CLOSED else [] if edits else ["Nothing has been changed yet."]
    reasons += [f"{name[0].upper()}{name[1:]}: the published version has changed since you began." for (kind, id), e in edits.items()
                if _moved(e, _published(documents, published, kind, id, e), info["markets"]) for name in [called(kind, e["body"] or e["before"])]]
    reasons += [f"{called('topic', t)} is left with no articles. Remove it, or move an article into it." for t in left_empty(published, _with(published, edits))]
    reasons += [f"There are two wordings of {called('topic', two['body'])}. Choose one."] if two else []
    reasons += [f"{name[0].upper()}{name[1:]} waits for an answer, because the documents do not agree. {waits[k]}" for k in waits for name in [called(k[0], edits[k]["body"] or edits[k]["before"])]]
    return reasons + list(against) + [p["text"] for p in found] + [g["text"] for k, e in edits.items() if e["body"] for g in wording.gaps(e["body"], info) if k not in waits or not g["what"].startswith("which one is right")]


def signable(db, draft):
    row = db.one("select * from draft where id = %s", draft)
    documents, published = _cards(db, active(db, row["company"]))
    edits = _edits(db, draft)
    reasons = _signable(row, edits, _problems(_papers(documents, edits), _with(published, edits), edits, row["company"]), documents, published, alternative(db, draft), unsettled(db, row["company"], edits), differs(db, row, edits))
    return {"ok": not reasons, "reasons": reasons}


# ---- The release to test it

def release_for(db, draft, a=None):
    """The release of the current revision, on top of what is published now. It is built once; those of earlier revisions go.
    With `a`, the one that has version A of a topic: that one is not kept for later."""
    with db.tx() as c:
        row = c.execute("select * from draft where id = %s for update", (draft,)).fetchone()      # nobody edits it meanwhile
        if not row:
            raise Mistake("There is no such draft.")
        base, revision = active(db, row["company"]), None if a else row["revision"]
        built = c.execute("select id from release where draft = %s and draft_revision = %s and parent = %s order by id desc limit 1", (draft, revision, base)).fetchone()
        if built:
            return built["id"]
        documents, published = _cards(db, base)
        edits = with_alternative(_edits(db, draft), a) if a else _edits(db, draft)
        documents, cards = _papers(documents, edits), _with(published, edits)
        found = _problems(documents, cards, edits, row["company"])
        if found:
            raise Mistake(f"{'Version A' if a else 'It'} cannot be tested yet. " + " ".join(p["text"] for p in found[:3]))
        release = loading.insert_release(c, row["company"], documents, cards, f"Draft {draft}{', version A' if a else ''}: {row['title']}"[:200], "draft", base)
        c.execute("update release set draft = %s, draft_revision = %s where id = %s", (draft, revision, release))
        if not a:
            _clear(c, draft, release)
    return release


def _clear(c, draft, keep=None):
    """Deletes the test releases of a draft that no longer count, except those that a conversation or a run that has not finished is using."""
    for r in c.execute("""select id from release r where draft = %s and id is distinct from %s and not active and activated is null
                          and not exists (select 1 from conversation where release = r.id)
                          and not exists (select 1 from experiment where release = r.id and finished is null and started > now() - interval '1 day')
                          and not exists (select 1 from finding_run where release = r.id and finished is null and started > now() - interval '1 day')
                          and not exists (select 1 from draft_test where release = r.id and finished is null and started > now() - interval '1 day')
                          and not exists (select 1 from rehearsal_run where release = r.id and finished is null and started > now() - interval '1 day')""", (draft, keep)).fetchall():
        with contextlib.suppress(ForeignKeyViolation), c.transaction():     # a conversation began meanwhile
            c.execute("delete from release where id = %s", (r["id"],))


# ---- Writing

def _names(db, company):
    return {r["id"]: r["name"] for r in db.all("select id, name from person where company = %s", company)}


def _named(given, write=True):
    """The piece that the page names. Those that are not written here yet can be seen in a draft that goes back to an earlier version, and undone."""
    kind = one_of(given, "kind", [*check.PLURAL, "department", texts.KIND], "There is no such kind of piece.")
    if not kind or write and kind not in EDITED:
        raise Mistake(f"{check.PLURAL.get(kind, 'pieces' if kind != texts.KIND else 'words and fixed texts').capitalize()} cannot be changed here yet.", "kind")
    return kind, text(given, "card")


@contextlib.contextmanager
def _editing(db, company, given):
    """The draft, locked. If somebody has changed it since the page read it, nothing is written."""
    id = given.get("id")
    if not isinstance(id, int) or isinstance(id, bool):
        raise Mistake(ODD, "id")
    with db.tx() as c:
        row = c.execute("select * from draft where company = %s and id = %s for update", (company, id)).fetchone()
        if not row:
            raise Mistake("There is no such draft.", "id")
        if row["state"] in CLOSED:      # one that waits for a signature can be changed: _save ends the request
            raise Mistake(CLOSED[row["state"]])
        if "revision" not in given:
            raise Mistake(ODD, "revision")
        if number(given, "revision") != row["revision"]:
            raise Changed(f"{_names(db, company).get(row['updated_by'], 'Somebody')} has changed this draft meanwhile.",
                          {"by": row["updated_by"], "name": _names(db, company).get(row["updated_by"]), "at": row["updated"].isoformat(), "revision": row["revision"]})
        yield c, row


def may_write(who, address, documents):
    """The words and the fixed texts are the same in every country, so whoever proposes pieces of any kind may propose any of them. A reviewer of a language, its texts."""
    language, original = address.rpartition(".")[2], documents["model"]["knowledge_language"]
    return people.proposes(who, texts.KIND) or not address.startswith("words.") and language != original and people.may(who, "sign_language", language=language)


def _allowed(who, kind, card, changes, markets, documents=None):
    """Each part that changes needs its permission: what is common belongs to every country."""
    if kind == texts.KIND:
        if not all(may_write(who, address, documents) for address in changes):
            raise NotAllowed(people.NO)
        return
    for f in changes:
        market = f.removeprefix(OWN) if f.startswith(OWN) else None
        if not people.may(who, "propose", card["_dep"], market, kind):
            mine = [m["name"] for k, m in markets.items() if people.may(who, "propose", card["_dep"], k, kind)]
            raise NotAllowed(f"You can only change what is said in {people.listed(mine)}." if mine else people.NO)


def end_request(c, draft, who, how="withdrawn"):
    """The request for a signature that is waiting, if there is one, waits no more. If it is not published, the countries that were going to be published with it go back to whoever wrote them."""
    for r in c.execute("""update draft d set state = 'returned', updated = now() from draft o where o.id = %s and d.with_draft = o.id and d.state = any(%s) returning d.id, o.title""", (draft, list(WAITING))).fetchall() if how != "published" else ():
        c.execute("update signature_request set stuck = %s where draft = %s and ended is null", (f"It was going to be published with “{r['title']}”, and that change does not wait to be published any more. Look at what it says now and send yours again.", r["id"]))
        end_request(c, r["id"], who, "returned")
    if how != "published":
        c.execute("update draft set with_draft = null where id = %s", (draft,))
    return c.execute("update signature_request set ended = %s, ended_by = %s, ended_at = now() where draft = %s and ended is null", (how, who.id, draft)).rowcount


def _save(c, who, draft, kind, id, op, body=None, before=None):
    """One edit, or none if op is empty, with all that goes with it."""
    if op and c.execute("select 1 from draft_edit where draft = %s and (kind = %s) <> %s", (draft["id"], texts.KIND, kind == texts.KIND)).fetchone():
        raise Mistake("Pieces go in one draft, and words and fixed texts in another: they are not signed by the same people.")
    if op and kind == texts.KIND:      # only the texts that are not as they were
        before = before or {}
        body = {a: v for a, v in body.items() if v != before.get(a)}
        op, before = op if body else None, {a: before[a] for a in body if a in before}
    if op:
        c.execute("""insert into draft_edit (draft, kind, card, op, body, before, by) values (%s, %s, %s, %s, %s, %s, %s)
                     on conflict (draft, kind, card) do update set op = excluded.op, body = excluded.body, before = excluded.before, by = excluded.by, at = now()""",
                  (draft["id"], kind, id, op, as_jsonb(body) if body else None, as_jsonb(before) if before else None, who.id))
    else:
        c.execute("delete from draft_edit where draft = %s and kind = %s and card = %s", (draft["id"], kind, id))
    _touched(c, who, draft, {"kind": kind, "card": id, "op": op or "undo"})


def _touched(c, who, draft, what):
    """All that goes with a change of a draft, whatever it is."""
    c.execute("insert into draft_author values (%s, %s) on conflict do nothing", (draft["id"], who.id))
    c.execute("""update draft set revision = revision + 1, state = 'open', updated = now(), updated_by = %s, author = coalesce(author, %s) where id = %s""", (who.id, who.id, draft["id"]))
    end_request(c, draft["id"], who)      # what was going to be signed is not this any more
    _clear(c, draft["id"])
    people.note(c, draft["company"], who, "changed a draft", "draft", draft["id"], {**what, "revision": draft["revision"] + 1})


def _now(db, company, draft, kind, id):
    """The card as the draft leaves it, the published one, and the one from which the edit began."""
    documents, cards = _cards(db, active(db, company))
    edit = _edits(db, draft).get((kind, id))
    published = _published(documents, cards, kind, id, edit)
    if not published and not edit:
        raise Mistake("There is no such piece.", "card")
    return documents, published, edit, edit["body"] if edit else published, edit["before"] if edit else published


def _view_of(given, kind=None, id=None):
    """The piece that the page has open, which may not be the one that changed: an article shows its topic too."""
    at = given.get("page")
    if at is None:
        return kind, id
    if not isinstance(at, dict):
        raise Mistake(ODD, "page")
    return _named(at, write=False)


def write(c, who, draft, kind, id, body, published, current, before, markets):
    """Saves a piece as somebody wants it, if they may and if it changes something. A text that is again as it was is no edit."""
    changes = differing(current, body, markets)
    _allowed(who, kind, current or before, changes, markets)
    if changes:
        same = before and not differing(before, body, markets) or published and not differing(published, body, markets)
        _save(c, who, draft, kind, id, None if same else "put", body, before)


def put(db, company, who, given):
    kind, id = _named(given)
    try:
        with _editing(db, company, given) as (c, draft):
            documents, published, edit, current, before = _now(db, company, draft["id"], kind, id)
            markets, like = documents["company"]["markets"], current or before
            body = written(documents, kind, given.get("body"), like)
            write(c, who, draft, kind, id, body, published, current, before, markets)
    except Changed as error:
        documents, _, _, current, before = _now(db, company, given["id"], kind, id)
        markets = documents["company"]["markets"]
        body = written(documents, kind, given.get("body"), current or before)
        cards = cards_with(db, given["id"], active(db, company))[1]
        error.now |= {"body": current, "differences": [{"field": f, "name": _field_name(f, markets), "theirs": a, "yours": b}
                                                       for f in differing(current, body, markets) for a, b in [_two(documents, cards, kind, f, current, body)]]}
        raise
    return get(db, company, who, {"id": draft["id"], "edit": True, "page": given.get("page") or {"kind": kind, "card": id}})


def steps(db, draft):
    """How the content was organised in a draft, in order. Each step is several edits that go together."""
    return db.all("select * from draft_step where draft = %s order by id", draft)


def _alone(c, draft, kind, id):
    """Undoing a whole piece also undoes the steps that only touch it. One that touches others is undone whole, so that no text is left out of both."""
    for s in c.execute("select id, body from draft_step where draft = %s order by id", (draft,)).fetchall():
        there = {(p["kind"], p["card"]) for p in s["body"]["pieces"]}
        if (kind, id) in there and len(there) > 1:
            raise Mistake(f"This piece is part of a bigger change: {s['body']['says']} Undo that change whole, in “How it was organised”.")
        if (kind, id) in there:
            c.execute("delete from draft_step where id = %s", (s["id"],))


def undo(db, company, who, given):
    """Gives back a field, or the whole piece, as it was when the edit began."""
    (kind, id), field = _named(given, write=False), text(given, "field", needed=False)
    with _editing(db, company, given) as (c, draft):
        documents, _, edit, current, before = _now(db, company, draft["id"], kind, id)
        markets = documents["company"]["markets"]
        if edit and (not field or not before or not current):
            if field:
                raise Mistake("This piece is new or removed, so there is no earlier text to go back to.", "field")
            _allowed(who, kind, before or current, differing(current, before, markets), markets, documents)
            _alone(c, draft["id"], kind, id)
            _save(c, who, draft, kind, id, None)
        elif edit and field in differing(before, current, markets):
            _allowed(who, kind, before, [field], markets, documents)
            was, now = parts(before, markets), parts(current, markets)
            now = {f: v for f, v in {**now, field: was.get(field)}.items() if v is not None}
            body = joined(now, before, markets)
            _save(c, who, draft, kind, id, "put" if differing(before, body, markets) else None, body, before)
    return get(db, company, who, {"id": draft["id"], "edit": True, "page": given.get("page") or {"kind": kind, "card": id}})


def _refers(company, cards, model, kind, id):
    """The pieces and the test questions that name this one."""
    found = []
    for other, definition in model["types"].items():
        fields = [f for f, wanted in definition["fields"].items() if wanted in (f"ref {kind}", f"refs {kind}")]
        for card in cards[other].values() if fields else []:
            values = [part.get(f) for part in (card, *card.get("by_market", {}).values()) for f in fields]
            if any(v == id or isinstance(v, list) and id in v for v in values):
                found.append({"kind": other, "id": card["id"], "name": title(other, card)})
    asks = [q for q in loading.read(company, "questions", missing=[]) if q.get("card") == id] if company in loading.companies() and kind != "topic" else []
    return found, asks


def remove(db, company, who, given):
    """Removes an article or a topic. If something names it, it says what, and does it only when the page insists with `sure`."""
    kind, id = _named(given)
    if kind not in NEW:
        raise Mistake("Only articles, topics and reviews can be removed.", "kind")
    with _editing(db, company, given) as (c, draft):
        documents, published, _, current, before = _now(db, company, draft["id"], kind, id)
        markets = documents["company"]["markets"]
        if current:
            _allowed(who, kind, current, differing(current, None, markets), markets)
            pieces, asks = _refers(company, cards_with(db, draft["id"], active(db, company))[1], documents["model"], kind, id)
            asks = [q["asks"] for q in asks if q["id"] not in reserved.hidden(db, company, who)]
            if (pieces or asks) and given.get("sure") is not True:
                return {"refers": pieces[:20], "more": max(0, len(pieces) - 20), "questions": asks}
            if not before:
                _alone(c, draft["id"], kind, id)
            _save(c, who, draft, kind, id, "remove" if before else None, None, before)
    return get(db, company, who, {"id": draft["id"], "edit": True, "page": given.get("page") or {"kind": kind, "card": id}})


def settle(db, company, who, given):
    """The published piece changed after the edit began: `keep` says what stays, "mine" (each field that the draft changed, on the new one) or "published"."""
    (kind, id), keep = _named(given, write=False), one_of(given, "keep", ["mine", "published"], ODD)
    with _editing(db, company, given) as (c, draft):
        documents, published, edit, current, before = _now(db, company, draft["id"], kind, id)
        markets = documents["company"]["markets"]
        if not keep or not edit:
            raise Mistake("There is nothing to settle in this piece.")
        body = rebased(before, published, current, markets) if current and keep == "mine" else current if keep == "mine" else published
        _allowed(who, kind, current or before, differing(published, body, markets) if keep == "mine" else differing(current, published, markets), markets, documents)
        if body:
            _save(c, who, draft, kind, id, "put" if differing(published, body, markets) else None, body, published)
        else:
            _save(c, who, draft, kind, id, "remove" if keep == "mine" and published else None, None, published)
    return get(db, company, who, {"id": draft["id"], "edit": True, "page": given.get("page") or {"kind": kind, "card": id}})


def _create(c, db, company, who, name, kind, id, version=None):
    """`version`: the earlier one that it goes back to, if that is what it is for."""
    row = c.execute("""insert into draft (company, title, kind, card, author, base_release, updated_by, origin, from_version) values (%s, %s, %s, %s, %s, %s, %s, %s, %s) returning *""",
                    (company, name[:200], kind, id, who.id, active(db, company), who.id, "version" if version else "person", version)).fetchone()
    people.note(c, company, who, "opened a draft", "draft", row["id"], {"kind": kind, "card": id, **({"version": version} if version else {})})
    return row


def open_(db, company, who, given):
    """The person's open draft with this piece, or a new one."""
    kind, id = _named(given)
    documents, cards = _cards(db, active(db, company))
    card, markets = cards[kind].get(id), documents["company"]["markets"]
    if not card:
        raise Mistake("This topic is made from its concept. Change the concept instead." if kind == "topic" and id in cards["concept"] and not cards["topic"]
                      else "There is no such piece in what customers get now.", "card")
    if not may_change(who, kind, card["_dep"], markets):
        raise NotAllowed(people.NO)
    with db.tx() as c:
        c.execute("select pg_advisory_xact_lock(7264, hashtext(%s))", (company,))      # two clicks open the same one
        mine = c.execute("""select d.id from draft d left join draft_edit e on e.draft = d.id and e.kind = %s and e.card = %s
                            where d.company = %s and d.author = %s and d.state in ('open', 'returned') and (e.draft is not null or (d.kind, d.card) = (%s, %s))
                            order by (e.draft is not null) desc, d.updated desc limit 1""", (kind, id, company, who.id, kind, id)).fetchone()
        return {"id": (mine or _create(c, db, company, who, title(kind, card), kind, id))["id"]}


def _id_for(c, company, cards, name):
    """From the name, and not used by any other piece, published or in a draft. It never changes afterwards."""
    letters = unicodedata.normalize("NFKD", name.lower().replace("'", "").replace("’", "")).encode("ascii", "ignore").decode()
    base = "-".join(re.findall("[a-z0-9]+", letters)[:8])[:60].strip("-") or "piece"
    used = {id for group in cards.values() for id in group}
    used |= {r["card"] for r in c.execute("select e.card from draft_edit e join draft d on d.id = e.draft where d.company = %s and starts_with(e.card, %s)", (company, base)).fetchall()}
    used |= {r["card"] for r in c.execute("select distinct card from piece_version where company = %s and starts_with(card, %s)", (company, base)).fetchall()}      # one that was removed keeps its history
    return next(x for x in (base, *(f"{base}-{n}" for n in range(2, len(used) + 3))) if x not in used)


def new(db, company, who, given):
    """An article in a topic, a topic in a department, or who looks at an incident of a department: in a draft of its own, or in the one that the page has open."""
    kind = one_of(given, "kind", NEW, "Only articles, topics and reviews can be written here.")
    if not kind:
        raise Mistake(ODD, "kind")
    name = clean(text(given, "name"))
    documents, cards = _cards(db, active(db, company))
    if "id" in given:
        cards = cards_with(db, given["id"] if isinstance(given["id"], int) else 0, active(db, company))[1]
    if kind == "topic":
        if not cards["topic"]:
            raise Mistake("This company has no topics of its own: they are made from its concepts.", "kind")
        dep = one_of(given, "department", cards["department"], "There is no such department.")
        if not dep:
            raise Mistake("Say which department it belongs to.", "department")
        body = {"_dep": dep, "name": name, "covers": "", "concepts": []}
    elif kind == "review":
        dep, incident = one_of(given, "department", cards["department"], "There is no such department."), one_of(given, "incident", cards["incident"], "There is no such incident.")
        if not dep or not incident:
            raise Mistake("Say which incident it is about, and of which department.", "department" if not dep else "incident")
        if there := next((r for r in cards["review"].values() if r["incident"] == incident and dep in r.get("departments", ())), None):
            raise Mistake(f"“{there['rule']}” already says it for {cards['department'][dep]['name']}. Change that one.", "incident")
        body = {"_dep": dep, "rule": name, "incident": incident, "departments": [dep], "reviewed_by": list(reviewing.rules(cards, incident, dep)[0][1])}      # it begins with who looks at it today
    else:
        topic = text(given, "topic")
        found = cards["topic"].get(topic) or (None if cards["topic"] else cards["concept"].get(topic))
        if not found:
            raise Mistake("There is no such topic.", "topic")
        body = {"_dep": found["_dep"], **({"topic": topic} if cards["topic"] else {}), "questions": [name], "answer": "", "concepts": found["concepts"] if cards["topic"] else [topic],
                "reviewed": datetime.date.today().isoformat()}
    people.need(who, "propose", body["_dep"], kind=kind)

    def begin(c, draft=None):
        c.execute("select pg_advisory_xact_lock(7264, hashtext(%s))", (company,))      # two at once cannot take the same id
        id = _id_for(c, company, cards, name)
        draft = draft or _create(c, db, company, who, name, kind, id)
        _save(c, who, draft, kind, id, "put", {"id": id, **body})
        return {"id": draft["id"], "kind": kind, "card": id}

    if "id" in given:
        with _editing(db, company, given) as (c, draft):
            return begin(c, draft)
    with db.tx() as c:
        return begin(c)


def discard(db, company, who, given):
    row = db.one("select revision, author from draft where company = %s and id = %s", company, number(given, "id"))
    if row and (row["author"] != who.id if row["author"] else not people.somewhere(who, "propose")):
        raise NotAllowed(f"Only {_names(db, company).get(row['author'], 'its author')} can discard this draft.")
    with _editing(db, company, {"id": given.get("id"), "revision": row["revision"] if row else 0}) as (c, draft):
        c.execute("update draft set state = 'discarded', updated = now(), updated_by = %s where id = %s", (who.id, draft["id"]))
        end_request(c, draft["id"], who)
        _clear(c, draft["id"])
        people.note(c, company, who, "discarded a draft", "draft", draft["id"])
    return {}


def list_(db, company, who, given):
    """Those that somebody is working on, the last changed first. One where nothing has been changed is not shown."""
    people.need(who, "read")
    names = _names(db, company)
    rows = db.all("""select d.id, d.title, d.state, d.author, d.updated, d.publish_on as "on", d.with_draft, count(*) as pieces from draft d join draft_edit e on e.draft = d.id
                     where d.company = %s and d.state in ('open', 'returned', 'in_review', 'scheduled')
                       and (not %s or d.author = %s or exists (select 1 from draft_author where draft = d.id and person = %s))
                     group by d.id order by d.updated desc limit 100""", company, given.get("mine") is True, who.id, who.id)
    return {"drafts": [{**r, "author": names.get(r["author"], r["author"]), "mine": r["author"] == who.id, "updated": r["updated"].isoformat(), "on": r["on"] and r["on"].isoformat()} for r in rows]}


# ---- What the page shows

def part_name(documents, cards, kind, field):
    """How to call a part of a piece, or one of the texts."""
    return languages.Texts(documents, cards, "").named(field) if kind == texts.KIND else _field_name(field, documents["company"]["markets"])


def _field_name(field, markets):
    return markets[field.removeprefix(OWN)]["name"] if field.startswith(OWN) else label(field)


def _said(documents, cards, kind, field, value):
    """The value of a part of a card as text, to compare it."""
    if kind == texts.KIND:
        return "" if value is None else ", ".join(value) if isinstance(value, list) else value
    fields = {**fields_of(documents["model"], kind), "topic": "ref topic"}
    if value is None:
        return ""
    if field.startswith(OWN):
        if not value["exists"]:
            return "It does not exist here."
        return "\n".join(f"{label(f)}: {_said(documents, cards, kind, f, v)}" for f, v in value["own"].items()) or "The same as the common one."
    wanted = fields.get(field, "text")
    if wanted == "opening":
        return "\n".join(check.hours_text([x]) for x in value)
    if wanted == "source":
        return "\n".join(". ".join(filter(None, (x["where"], x.get("proves") and f"It proves: {x['proves']}", x.get("sentence") and f"It says: {x['sentence']}"))) for x in check.sources({"source": value}))
    if wanted.startswith("ref"):
        other = wanted.split()[1]
        return "\n".join(title(other, cards[other][x]) if x in cards[other] else "One that is no longer there" for x in (value if isinstance(value, list) else [value]))
    if wanted == "conditions":
        return "\n".join(f"{datum} {operator} {', '.join(map(str, x)) if isinstance(x, list) else x}" for datum, operator, x in value)
    if wanted == "signature":
        return f"When {' '.join(map(str, value))}" if isinstance(value, list) else "Always" if value else "Never"
    if wanted == "exception":
        return f"{value['by'].capitalize()}, up to: " + ", ".join(f"{a} {op} {b}" for a, op, b in value["up_to"])
    if wanted == "relations":
        return "\n".join(f"{r['verb']} {cards['concept'].get(r['to'], {}).get('name', 'one that is no longer there')}" for r in value)
    if isinstance(value, dict):
        return "\n".join(f"{label(k)}: {v}" for k, v in value.items())
    return "\n".join(map(str, value)) if isinstance(value, list) else str(value)


def _two(documents, cards, kind, field, a, b):
    """Two versions of a part, each as pieces of text: the odd ones are what the other does not have."""
    markets = documents["company"]["markets"]
    return marks(*(_said(documents, cards, kind, field, parts(x, markets).get(field)) for x in (a, b)))


def marks(a, b):
    """Two texts, each as pieces: the odd ones are what the other does not have."""
    a, b = (re.findall(r"\s+|\w+|[^\w\s]", x) for x in (a, b))
    if len(a) + len(b) > 3000:
        return ["", "".join(a)], ["", "".join(b)]
    left, right = [""], [""]
    for op, i, j, k, m in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        for side, words in ((left, a[i:j]), (right, b[k:m])):
            if words:
                changed = op != "equal" or not "".join(words).strip()      # a space alone between two changes is not worth keeping apart
                if (len(side) % 2 == 0) != changed:      # the last one is of the other sort
                    side.append("")
                side[-1] += "".join(words)
    return left, right


def _piece(db, who, draft, documents, published, cards, edits, kind, id):
    """A piece of the draft with all that the page says about it, or nothing."""
    info, model, edit = documents["company"], documents["model"], edits.get((kind, id))
    markets, now, texts_ = info["markets"], _published(documents, published, kind, id, edit), kind == texts.KIND
    if not now and not edit:
        return None
    before, body = (edit["before"], edit["body"]) if edit else (now, now)
    shown = body or before
    editable = draft["state"] in OPEN and bool(body)
    names, moved = _names(db, draft["company"]), edit and _moved(edit, now, markets)
    others = db.all("""select d.id, d.author from draft d join draft_edit e on e.draft = d.id where d.company = %s and d.id <> %s and e.kind = %s and e.card = %s
                       and d.state in ('open', 'returned', 'in_review', 'scheduled') and (e.kind <> %s or e.body ?| %s::text[]) order by d.id""", draft["company"], draft["id"], kind, id, texts.KIND, list(shown))
    changes = []
    if edit and body and before:
        for f in differing(before, body, markets):
            was, is_ = _two(documents, cards, kind, f, before, body)
            changes.append({"field": f, "name": part_name(documents, cards, kind, f), "before": was, "after": is_})
    if texts_:
        t = languages.Texts(documents, published, draft["company"])
        mine = bool(edit) and draft["state"] in OPEN and all(may_write(who, a, documents) for a in body)
        department = " and ".join(dict.fromkeys(cards["department"][t.department(a)]["name"] for a in shown))
        maps = [{"name": t.called(a), "before": t.line(a), "after": t.line(a, body[a])} for a in body if t.is_word(a) and a in t.flat]
        extra = {"written_here": False, "department": department, "can": {"common": mine, "markets": []}, "undo": mine, "fields": [], "maps": maps}
    else:
        extra = {"written_here": kind in EDITED, "department": cards["department"][shown["_dep"]]["name"],
                 "can": {"common": editable and people.may(who, "propose", shown["_dep"], kind=kind), "markets": [m for m in markets if editable and people.may(who, "propose", shown["_dep"], m, kind)]},
                 "undo": bool(edit) and draft["state"] in OPEN and all(people.may(who, "propose", shown["_dep"], f.removeprefix(OWN) if f.startswith(OWN) else None, kind) for f in differing(body, before, markets)),
                 "fields": [{"name": f, "label": label(f), "wanted": w, "internal": f in model["internal"]["fields"] or kind in model["internal"]["types"]} for f, w in fields_of(model, kind).items()
                            if not ("opening" in shown and f == check.HOURS.get(kind))]}      # code writes it
    return {**extra, "kind": kind, "id": id, "name": title(kind, shown), "body": shown,
            "state": "published" if not edit else "removed" if not body else "new" if not before else "changed",
            "changes": changes, "gaps": wording.gaps(body, info) if body else [], "notices": wording.without_source(body, info) if body and kind == "article" else [],
            "others": [{"id": r["id"], "text": "You also have another draft with this piece." if r["author"] == who.id else f"{names.get(r['author'], 'Somebody')} also has a draft with this piece."} for r in others],
            "moved": {"gone": not now, "differences": [
                {"name": part_name(documents, cards, kind, f), **{k: _said(documents, cards, kind, f, parts(x, markets).get(f)) for k, x in (("began", before), ("published", now), ("yours", body))}}
                for f in differing(before, now, markets)]} if moved else None}


def lost(documents, cards, kind, card):
    """The kinds of piece that it names and that are not there any more."""
    fields, found = documents["model"]["types"][kind]["fields"], []
    for part in (card, *card.get("by_market", {}).values()):
        for f, wanted in fields.items():
            other = "concept" if wanted == "relations" else wanted.split()[1] if wanted.startswith("ref") else None
            if other and f in part:
                ids = [r["to"] for r in part[f]] if wanted == "relations" else part[f] if isinstance(part[f], list) else [part[f]]
                found += [other] if any(x not in cards[other] and not (other == "topic" and not cards["topic"]) for x in ids) else []
    return list(dict.fromkeys(found))


def _a(kind):
    return f"{'an' if kind[0] in 'aeiou' else 'a'} {kind}"


def _goes_back(db, draft, documents, cards, edits):
    """What the page says of a draft that began as an earlier version, or nothing."""
    if not draft["from_version"] or draft["state"] not in OPEN:
        return None
    last = db.one("select version, body is null as gone from piece_version where company = %s and kind = %s and card = %s order by version desc limit 1", draft["company"], draft["kind"], draft["card"])
    says = f"A draft has been created with the text of version {draft['from_version']}. Test it and ask for a signature. Meanwhile, customers " + (
        f"still see version {last['version']}." if last and not last["gone"] else "do not get this piece, because it was removed.")
    body = (edits.get((draft["kind"], draft["card"])) or {}).get("body")
    gone = lost(documents, cards, draft["kind"], body) if body else []
    began = db.one("select body from piece_version where (company, kind, card, version) = (%s, %s, %s, %s)", draft["company"], draft["kind"], draft["card"], draft["from_version"])
    if body and began and began["body"].get("topic") not in (None, body.get("topic"), *cards["topic"]):
        says += " The topic that it had no longer exists, so it stays in the one that it has now."
    return {"says": says, "wrong": f"It mentions {people.listed([_a(k) for k in gone])} that no longer exist{'s' if len(gone) == 1 else ''}. Correct it before testing." if gone else None}


def _topic_of(card):
    return card.get("topic") or next(iter(card["concepts"]), None)


def _words(db, texts):
    """The words of each text by their root, without those that say nothing. As the search of topics counts them."""
    return [set(r["w"]) for r in db.all("select tsvector_to_array(to_tsvector('english', t)) as w from unnest(%s::text[]) with ordinality as x(t, n) order by n", texts)]


def _sees(db, who, documents, cards, release, topic):
    """What the assistant would get of a topic with the draft: its line in the map, those of the two that look most like it, and how many articles open.
    Made by the functions that build a release, so that it is the real thing."""
    model, info = documents["model"], documents["company"]
    light = {k: group if k in ("topic", "concept") else {i: a for i, a in group.items() if a["concepts"]} if k == "article" else {} for k, group in cards.items()}
    rows = {m: list(loading.seen(model, light, m, READER)) for m in info["markets"]}
    count = {m: sum(r[2] == "article" and r[5] == topic for r in all_) for m, all_ in rows.items()}
    where = next((m for m in (place(_Place(info), who), *info["markets"]) if count[m]), None)
    result = {"topic": topic, "own": bool(cards["topic"]), "limit": INDEX_LIMIT, "articles": [{"id": m, "name": x["name"], "n": count[m]} for m, x in info["markets"].items()]}
    topics = {r[3]: {**r[7].obj, "_concepts": r[6]} for r in rows[where] if r[2] == "topic"} if where else {}
    if topic not in topics:      # no article of it is left, or the draft removes it
        return {**result, "line": None, "near": [], "notices": [], "listed": True}
    mine, listed = topics.pop(topic), len(topics) < INDEX_LIMIT
    says = lambda t: f"{t['name']}. {t['covers']}"  # noqa: E731
    if not listed:      # too many to compare them all: those that the search finds
        found = [r["topic"] for r in Company(db, "", release).find_topics(where, READER, says(mine))]
        topics = {k: topics[k] for k in found if k in topics}
    pieces = {k: [t["name"], *filter(None, (x.strip() for x in re.split("[,;]", t["covers"])))] for k, t in {topic: mine, **topics}.items()}
    roots = iter(_words(db, [p for all_ in pieces.values() for p in all_]))
    roots = {k: [(p, next(roots)) for p in all_] for k, all_ in pieces.items()}
    words = {k: set().union(*(w for _, w in all_)) for k, all_ in roots.items()}
    rare = {w: 1 / sum(w in x for x in words.values()) for w in words[topic]}
    like = {k: sum(rare[w] for w in words[topic] & words[k]) + len(set(mine["_concepts"]) & set(topics[k]["_concepts"])) / 2 for k in topics}
    near = sorted((k for k in topics if like[k]), key=lambda k: (-like[k], k))[:2]
    also = [f"The topic «{topics[k]['name']}» also uses «{p}»." for p, w in roots[topic][1:] if w for k in topics if any(w <= x for _, x in roots[k])] if cards["topic"] else []
    return {**result, "market": info["markets"][where]["name"], "listed": listed, "line": Company.map_line(topic, mine), "near": [Company.map_line(k, topics[k]) for k in near], "notices": also[:3]}


class _Place:
    """What `content.place` reads of a company."""
    def __init__(self, info):
        self.info = info


def _conversation(db, row, who):
    """The number of the conversation where it began, for whoever may read them."""
    found = row["turn"] and people.somewhere(who, "see_conversation") and db.one("select c.number from event e join conversation c on c.id = e.conversation where e.id = %s", row["turn"])
    return found["number"] if found else None


def _signal(db, row):
    """What customers wrote, in a draft that began with what is seen in their conversations: {id, phrases}."""
    found = row["origin"] == "signal" and db.one("select id, invented from signal_group where draft = %s order by id limit 1", row["id"])
    return {**found, "phrases": db.all("select text, language, market from phrase where company = %s and article = %s and state = 'kept' order by id", row["company"], row["card"])} if found else None


def get(db, company, who, given):
    """The draft and one of its pieces: the one of `page`, or the one it was opened for. `edit`: also to change it while it waits for a signature."""
    from . import disagreements      # it reads the drafts, and they ask it what is left
    people.need(who, "read")
    id = given.get("id")
    row = db.one("select * from draft where company = %s and id = %s", company, id) if isinstance(id, int) and not isinstance(id, bool) else None
    if not row:
        raise Mistake("There is no such draft.", "id")
    waits = row["state"] in WAITING
    on = f"will be published on {row['publish_on'].day} {row['publish_on']:%B %Y}" if row["publish_on"] else "waits for the change that it is published with"
    says = f"This draft is signed, and it {on}. If you change something, its signatures no longer count." if row["state"] == "scheduled" else WAITS if waits else CLOSED.get(row["state"])
    if waits and given.get("edit") is True:      # they have said that they want to change it, although it is waiting
        row["state"] = "open"
    kind, card = _view_of(given, row["kind"], row["card"])
    release, names, edits = active(db, company), _names(db, company), _edits(db, id)
    documents, published = _cards(db, release)
    cards, info = _with(published, edits), documents["company"]
    show = functools.partial(_piece, db, who, row, documents, published, cards, edits)
    piece, topic, sees = show(kind, card), None, None
    if not piece and "page" not in given and edits:
        (kind, card), piece = next(iter(edits)), show(*next(iter(edits)))
    key = piece and (card if kind == "topic" else _topic_of(piece["body"]) if kind == "article" else None)
    if key:
        shared = sum(_topic_of(a) == key for a in cards["article"].values())
        topic = show("topic", key) if kind == "article" and (key in cards["topic"] or ("topic", key) in edits) else None
        made = not topic and kind == "article" and cards["concept"].get(key)
        sees = _sees(db, who, documents, cards, release, key)
        piece["topic"] = {"id": key, "name": topic["name"] if topic else made["name"] if made else piece["name"], "made": bool(made), "articles": shared}
    if row["origin"] == "ai" and (kind, card) in edits:
        opened(db, id, who, kind, card)
    found = _problems(_papers(documents, edits), cards, edits, company)
    wanted = {f["wanted"].split()[1] if " " in f["wanted"] else "concept" for p in (piece, topic) if p for f in p["fields"] if " " in f["wanted"] or f["wanted"] == "relations"}
    authors = [r["person"] for r in db.all("select person from draft_author where draft = %s order by person", id)]
    return {"draft": {"id": id, "title": row["title"], "state": row["state"], "says": says, "on": row["publish_on"] and row["publish_on"].isoformat(), "waits": waits, "revision": row["revision"], "updated": row["updated"].isoformat(),
                      "author": names.get(row["author"], row["author"]), "mine": row["author"] == who.id, "conversation": _conversation(db, row, who), "signal": _signal(db, row), "goes_back": _goes_back(db, row, documents, cards, edits), "authors": [names.get(a, a) for a in authors],
                      "write": row["state"] in OPEN and people.may(who, "propose", kind="article") and (texts.KIND, texts.CARD) not in edits},
            "pieces": [{"kind": k, "id": i, "name": title(k, e["body"] or e["before"]), "state": "removed" if e["op"] == "remove" else "changed" if e["before"] else "new"} for (k, i), e in edits.items()],
            "variants": with_own_text(edits, info["markets"]), "steps": [{"id": s["id"], "says": s["body"]["says"], "by": names.get(s["by"], s["by"]), "lost": s["body"]["lost"], "unsure": len(s["body"]["unsure"]), "into": s["body"].get("from") or s["body"].get("into")} for s in steps(db, id)],
            "piece": piece, "disagree": disagreements.of_piece(db, row, edits, who, kind, card) if piece and piece["body"] else None, "topic": topic, "sees": sees, "problems": found, "left": _signable(row, edits, found, documents, published, alternative(db, id), unsettled(db, company, edits), differs(db, row, edits) if row["state"] not in CLOSED else ()),
            "markets": {k: m["name"] for k, m in info["markets"].items()},
            "choices": {k: [{"id": i, "name": title(k, c)} for i, c in cards[k].items()] for k in wanted}}


CALLS = {"draft_open": open_, "draft_new": new, "draft_get": get, "draft_put": put, "draft_undo": undo, "draft_remove": remove, "draft_settle": settle, "draft_discard": discard, "draft_list": list_}
