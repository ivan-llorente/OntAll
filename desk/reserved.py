"""The reserved questions: whoever writes the content does not see them, so that nobody writes only to pass the questions that they know.
Here is who may read them and what the others get in their place. Whatever sends a test, its results or its phrases to a page asks here first."""
import items
from assistant.settings import setting

from . import people
from .errors import Missing

AIM = 2                       # for each topic with questions
READERS = ("quality", "risk", "audit")
NAME = "Reserved question"
ROW = {"about": None, "language": None, "asked": NAME, "reply": "", "problems": [], "trace": [], "item": None, "item_version": None, "market": None, "card": None, "expected_topic": None, "opened": [], "only_topic": False}


def sees(db, company, who):
    """Whether they may read them. Without a person, only if the company does not hide them."""
    return bool(who and who.active and any(p["key"] in READERS for p in who.permissions)) or not setting(db, company, "tests.hide_reserved")


def ids(db, company):
    return {k for k, m in items.marks(db, company).items() if m["reserved"]}


def texts(db, company):
    """What they ask, in any of their versions: {(country, language, text)}. A phrase may keep it from before it was reserved."""
    return {(r["market"], r["language"], r["asks"].lower()) for r in db.all("""select distinct t.body->>'market' as market, t.body->>'language' as language, t.body->>'asks' as asks
            from test_item t join test_mark m on m.company = t.company and m.item = t.id and m.reserved where t.company = %s and t.kind = 'questions'""", company)}


def hidden(db, company, who):
    """The tests that this person may not read."""
    return set() if sees(db, company, who) else ids(db, company)


def need(db, company, who, item):
    """For them, it is as if it did not exist."""
    if item in hidden(db, company, who):
        raise Missing("There is no such test in this company.", item, "item")


def masked(db, report, who):
    """An experiment as this person may read it: of a reserved question, only how it ended."""
    company = report["company"]
    if sees(db, company, who) or not (mine := ids(db, company)):
        return report
    asked = {words for _, _, words in texts(db, company)}      # the earliest results do not say which test they are of
    return {**report, "results": [{**r, **ROW, "reserved": True} if r["item"] in mine or r["item"] is None and r["asked"].lower() in asked else r for r in report["results"]]}


def many(db, company, release):
    """How many there are, and how many topics have the two that are the aim."""
    topics = {r["topic"]: r["n"] for r in db.all("""select a.topic, count(*) filter (where coalesce(m.reserved, false)) as n from test_item i join source_card a on a.release = %s and a.kind = 'article' and a.id = i.body->>'card'
            left join test_mark m on m.company = i.company and m.item = i.id where i.company = %s and i.current and i.state = 'active' and i.kind = 'questions' and a.topic is not null group by 1""", release, company)}
    return {"n": sum(topics.values()), "topics": len(topics), "enough": sum(n >= AIM for n in topics.values()), "aim": AIM}


def may_mark(who):
    return people.somewhere(who, "sign_test") or people.somewhere(who, "sign_as_risk")
