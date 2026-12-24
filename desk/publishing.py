"""From a signed draft to what customers get: a release made of what is published now plus the draft's edits. All of it is saved, or nothing is.
Those who should know about the change and did not sign it are told."""
import datetime
import zoneinfo

import items
from assistant import hours, loading, texts
from assistant.loading import FOLDER, check

from . import drafts, expiry, languages, people, risk, signing, stopping
from .content import text
from .errors import Mistake

PROGRAM = "The program"      # who publishes what was signed for a day


def today(company, now=None):
    """The day that it is for the company, which may not be the one of the server."""
    name = (check.read(FOLDER / "settings.yaml").get(company) or {}).get("timezone") or "UTC"
    try:
        zone = zoneinfo.ZoneInfo(name)
    except zoneinfo.ZoneInfoNotFoundError:      # a computer without the list of zones
        zone = datetime.UTC
    return (now or hours.clock()).astimezone(zone).date()


def in_words(day):
    return f"{day.day} {day:%B %Y}"


def waits(draft, now=None):
    """Whether the day on which it has to be published has not come yet."""
    return bool(draft["publish_on"]) and draft["publish_on"] > today(draft["company"], now)


def until(draft):
    """For what a signed draft waits."""
    return f"It will be published on {in_words(draft['publish_on'])}." if draft["publish_on"] else "It waits for the change that it is published with."


def locked(c, id):
    """A draft and those that are published with it, that nobody else can touch until the transaction ends: [the draft, *others]. Always in the same order, so that two people do not wait for each other."""
    rows = c.execute("""select d.* from draft d, (select id, coalesce(with_draft, id) as first from draft where id = %s) x
                        where d.id = x.id or d.state = any(%s) and (d.id = x.first or d.with_draft = x.first) order by d.id for update of d""", (id, list(drafts.WAITING))).fetchall()
    return sorted(rows, key=lambda d: d["id"] != id)


def _joined(db, all_, markets):
    """The edits of several drafts as one. Each changes its part of a piece: the original, or what a country says."""
    result = {}
    for draft, *_ in all_:
        for key, e in drafts._edits(db, draft["id"]).items():
            if other := result.get(key):
                if not e["body"] or not other["body"] or set(drafts.differing(e["before"], e["body"], markets)) & set(drafts.differing(other["before"], other["body"], markets)):
                    raise Mistake("It could not be published. Two of the drafts that go together change the same thing.")
                e = {**e, "body": drafts.rebased(e["before"], other["body"], e["body"], markets)}
            result[key] = e
    return result


def publish(c, db, who, all_):
    """Inside the caller's transaction, that has the drafts locked. `all_`: [(draft, its request, who signed it)], in one release. Raises Mistake, with the reason, if they cannot be published as they are."""
    all_ = sorted(all_, key=lambda x: (x[0]["with_draft"] is not None, x[0]["id"]))      # the one of the original gives its name
    first, company, today = all_[0][0], all_[0][0]["company"], datetime.date.today()
    loading.take_turn(c, company)      # from here on, nobody else publishes: what is active now is what this goes on top of
    for draft, *_ in all_:
        found, which = drafts.signable(db, draft["id"]), f"“{draft['title']}”: " if len(all_) > 1 else ""
        if not found["ok"]:
            raise Mistake(f"It could not be published. {which}" + " ".join(found["reasons"][:3]))
    base = drafts.active(db, company)
    documents, published = drafts._cards(db, base)
    edits = _joined(db, all_, documents["company"]["markets"])
    documents, cards = drafts._papers(documents, edits), drafts._with(published, edits)
    if len(all_) > 1 and (wrong := drafts._problems(documents, cards, edits, company)):
        raise Mistake("They could not be published together. " + " ".join(p["text"] for p in wrong[:3]))
    for (kind, id), e in edits.items():
        if kind == "article" and e["op"] == "put":
            cards[kind][id]["reviewed"] = today      # somebody has just read it and signed it. `cards` has its own copy of what is edited
    release = loading.insert_release(c, company, documents, cards, first["title"][:200], "draft", base)
    c.execute("update release set draft = %s, draft_revision = %s where id = %s", (first["id"], first["revision"], release))
    loading.activate(c, company, release, "draft")
    for draft, request, signers in all_:
        mine = drafts._edits(db, draft["id"])
        items.apply(c, company, draft["id"], who.id)      # the tests of what was split or joined
        _reviewed(c, db, draft, mine, documents, release, signers)
        c.execute("update draft set state = 'published', release = %s, updated = now() where id = %s", (release, draft["id"]))
        drafts.end_request(c, draft["id"], who, "published")
        drafts._clear(c, draft["id"], release)      # those that were built to test it
        people.note(c, company, who, "published a change", "draft", draft["id"], {"release": release, "parent": base, "request": request["id"], "signed by": signers, **({"with": [d["id"] for d, *_ in all_ if d is not draft]} if len(all_) > 1 else {})})
        expiry.signed(c, company, draft, request, signers)
        for p, keys, _ in told(db, draft, mine, documents, cards, signers):
            c.execute("insert into change_told (draft, person, keys) values (%s, %s, %s)", (draft["id"], p.id, keys))
    stopping.solved(c, company, who, [(request, signers) for _, request, signers in all_], release)
    expiry.settle(c, db, company, documents, cards, who, list(dict.fromkeys(p for *_, signers in all_ for p in signers)), release)
    for draft, request, _ in reversed(all_):      # which countries have decided with this, and who: first the drafts of the countries
        for (kind, id), e in drafts._edits(db, draft["id"]).items():
            c.execute("""update variant_review set draft = %s, by = %s where publication = (select max(id) from publication where company = %s) and state = 'decided' and draft is null and kind = %s and card = %s and market = any(%s)""",
                      (draft["id"], request["asked_by"], company, kind, id, risk.affected(e["before"], e["body"], documents["company"]["markets"]) if kind != texts.KIND else []))
    return release


def _reviewed(c, db, draft, edits, documents, release, signers):
    """What is known from now on of each fixed text that was signed: whether somebody who reviews that language wrote it or signed it."""
    e = edits.get((texts.KIND, texts.CARD))
    staff = {p.id: p for p in people.staff(db, draft["company"])}
    authors = [r["person"] for r in db.all("select person from draft_author where draft = %s order by person", draft["id"])]
    now, original = texts.flat(documents["languages"]), documents["model"]["knowledge_language"]
    made = c.execute("select max(id) as id from publication where company = %s and release = %s", (draft["company"], release)).fetchone()["id"]
    for address in e["body"] if e else ():
        text, language = texts.split(address)
        if address in now and not address.startswith("words."):
            def reviews(id, language=language):
                return id in staff and people.may(staff[id], "sign_language", language=language)
            reader = next((id for id in signers if reviews(id)), None) or (authors[0] if authors and all(map(reviews, authors)) else None)
            texts.remember(c, draft["company"], "reviewed" if reader else "signed", text, language, now[address], now.get(f"{text}.{original}", now[address]), reader or signers[-1], draft["id"], made)


def told(db, draft, edits, documents, cards, done):
    """Who has to know of a change: [(person, permissions, what is theirs in it)]. The owners of its departments, the reviewers of the countries where something
    changes and, if the risk is high, Risk. Not those in `done`: who signs it, nor who wrote it."""
    markets, found = documents["company"]["markets"], []
    done = {*done, *(r["person"] for r in db.all("select person from draft_author where draft = %s", draft["id"]))}
    touched = signing._touched(edits, markets, languages.Texts(documents, cards, draft["company"]))
    for p in people.staff(db, draft["company"]):
        theirs = {key: [(dep, m) for kind, dep, where, _ in touched for m in (where if where or key == "market" else [None]) if people.may(p, f"sign_as_{key}", dep, m, kind)]
                  for key in ("owner", "market", *(["risk"] if draft["risk"] == "high" else []))}
        theirs = {key: at for key, at in theirs.items() if at}
        if theirs and p.id not in done:
            names = {"owner": lambda at: [cards["department"][dep]["name"] for dep, _ in at], "market": lambda at: [markets[m]["name"] for m in markets if m in {x for _, x in at}], "risk": lambda at: ["Risk and compliance"]}
            found.append((p, list(theirs), people.listed(list(dict.fromkeys(n for key, at in theirs.items() for n in names[key](at))))))
    return found


def to_look_at(db, company, who):
    """The published changes that are theirs and that they did not sign, the last one first."""
    return db.all("""select d.id, d.title, d.risk, d.release, q.ended_at as at, q.reason, t.keys from change_told t join draft d on d.id = t.draft
                     join signature_request q on q.draft = d.id and q.ended = 'published'
                     where d.company = %s and t.person = %s and t.seen is null order by q.ended_at desc limit 100""", company, who.id)


def seen(db, company, who, given):
    """They have looked at a published change. `reason`: why they leave it as it is, if they say it."""
    id, why = given.get("draft"), drafts.clean(given.get("reason") or "", one_line=False)
    with db.tx() as c:
        if not isinstance(id, int) or isinstance(id, bool) or not c.execute("""update change_told t set seen = now() from draft d
                where d.id = t.draft and d.company = %s and t.draft = %s and t.person = %s and t.seen is null""", (company, id, who.id)).rowcount:
            raise Mistake("There is nothing for you to look at in this change.")
        people.note(c, company, who, "looked at a change", "draft", id, {"why": why} if why else None)
    return {}


def history(db, company, who, given):
    """The changes of a piece that were published from the console, the last one first."""
    people.need(who, "read")
    names = {p.id: p.name for p in people.staff(db, company)}
    rows = db.all("""select d.id, d.title, d.release, q.reason, q.asked_by, q.ended_at as at, exists (select 1 from change_told where draft = d.id and person = %s and seen is null) as look,
                     (select array_agg(distinct person) from signature where request = q.id and decision = 'approve') as signed
                     from draft d join draft_edit e on e.draft = d.id join signature_request q on q.draft = d.id and q.ended = 'published'
                     where d.company = %s and e.kind = %s and e.card = %s order by q.ended_at desc limit 20""", who.id, company, text(given, "kind"), text(given, "card"))
    return {"changes": [{**r, "at": r["at"].isoformat(), "asked_by": names.get(r["asked_by"], r["asked_by"]), "signed": [names.get(p, p) for p in r["signed"] or []]} for r in rows]}


CALLS = {"review_seen": seen, "review_history": history}
