"""What the web asks for of the demands: the list with its search, and one of them. Everybody in the company reads what is published; a draft is not even said to exist."""
import datetime

from demands import bringing, files, postgres
from demands.demand import Refused
from demands.reading import Reading
from assistant.loading import read

from . import days, people
from .errors import Missing, Mistake

LONGEST = 200      # letters of what is searched
MOST_WORDS, MOST_SAYING = 20, 8      # words in a question to `saying`, and demands in its reply: each goes whole, to a model that reads it


def today():
    return people.clock() or datetime.date.today()


def _said(day):
    return day and days.in_words(day, today())


def _reading(db):
    return Reading(postgres.Store(db), postgres.English(db))


def _stands(d, day):
    """How a demand stands, for a line of the list and for its page."""
    now = d.shown(day)
    return {"id": d.id, "standing": d.standing(day), "version": now.number, "since": _said(now.text.since), "retired_on": _said(d.retired_on), "approved": now.approved_by is not None, "changed": _said(d.changed(day))}


def list_(db, company, who, given):
    """The demands by area and, apart, the retired ones; all of them, or those that have some words."""
    people.need(who, people.PUBLISHED)
    typed = given.get("words", "")
    if not isinstance(typed, str):
        raise Mistake("The server did not understand what the page sent.", "words")
    typed, day, reading = typed.replace("\0", " ").strip()[:LONGEST], today(), _reading(db)
    found = reading.list(company, day, typed)
    lines = [(f.demand, {**_stands(f.demand, day), "title": f.title, "where": f.where}) for f in found]
    return {"words": typed, "none": not found and (not typed or not reading.readable(company, day)),
            "areas": [{"id": a.id, "name": a.name, "ask": a.ask, "demands": those} for a in reading.areas(company) if (those := [x for d, x in lines if d.area.id == a.id and not d.retired(day)])],
            "retired": [{**x, "area": d.area.name} for d, x in lines if d.retired(day)]}


def called(db, company, who, given):
    """The demands with a name, or with one like it, for whoever looks for them from another product."""
    people.need(who, people.PUBLISHED)
    typed = given.get("called")
    if not isinstance(typed, str):
        raise Mistake("Write the name to look for.", "called")
    day = today()
    return {"demands": [{"id": f.demand.id, "title": f.demand.shown(day).text.title, "area": f.demand.area.name, "standing": f.demand.standing(day), "since": _said(f.demand.shown(day).text.since),
                         "replaced_by": f.replaced_by and f.replaced_by.shown(day).text.title, "exactly": f.exactly} for f in _reading(db).called(company, day, typed[:LONGEST])]}


def saying(db, company, who, given):
    """The demands that say any of some words, whole, for the other web of the portal to answer a question with what they say."""
    people.need(who, people.PUBLISHED)
    words = given.get("words")
    if not isinstance(words, list) or not words or len(words) > MOST_WORDS or not all(isinstance(w, str) for w in words):
        raise Mistake(f"Give the words to look for, {MOST_WORDS} at most.", "words")
    found = _reading(db).saying(company, today(), [w[:LONGEST] for w in words])
    return {"demands": [get(db, company, who, {"id": d.id}) for d in found[:MOST_SAYING]], "matched": len(found)}


def get(db, company, who, given):
    """A demand: what it asks, why, when it applies and who answers for it. If it is retired, the one that replaces it."""
    people.need(who, people.PUBLISHED)
    day = today()
    d, by = _reading(db).one(company, given.get("id"), day)
    if not d:
        raise Missing("There is no such demand.", given.get("id"), "id")
    now, coming = d.shown(day), d.coming(day)
    return {**_stands(d, day), "title": now.text.title, "asks": now.text.asks, "why": now.text.why, "applies_when": now.text.applies_when, "area": {"name": d.area.name, "ask": d.area.ask},
            "approved_by": now.approved_by and (one.name if (one := people.person(db, company, now.approved_by)) else now.approved_by), "approved_on": _said(now.approved),
            "coming": coming and {"version": coming.number, "since": _said(coming.text.since)}, "replaced_by": by and {"id": by.id, "title": by.shown(day).text.title}}


def of_file(company):
    """The areas and the demands of the company's folder, checked."""
    try:
        return files.read(read(company, "demands", missing={}) or {})
    except Refused as error:
        raise ValueError(f"demands.yaml of {company}, {error}") from None


def seed(db, company):
    """Brings those of the company's folder. Returns how many are new or say something else."""
    areas, written = of_file(company)
    with db.tx() as c:
        c.execute("select pg_advisory_xact_lock(7276, hashtext(%s))", (company,))      # two at once take turns
        try:
            return bringing.bring(postgres.Store(c), company, areas, written, today())
        except Refused as error:
            raise ValueError(f"demands.yaml of {company}, {error}") from None


CALLS = {"demand_list": list_, "demand_get": get, "demand_called": called, "demand_saying": saying}
