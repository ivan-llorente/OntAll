"""How long there is to answer a case. The terms are in settings.yaml, `deadlines`, and count in the hours of its team. Those of a complaint are the ones of its country."""
import datetime

from . import hours
from .loading import about

COMPLAINT = "complaint"


def within(company, body):
    """The term of a case that is not a complaint, such as {"hours": 4}, or None if the company has not written it. company: its folder."""
    own, escalation = about(company).get("deadlines") or {}, body["escalation"] or {}
    if escalation.get("urgent"):
        return own.get("urgent")
    return (own.get("by_escalation") or {}).get(escalation.get("rule")) or own.get("others")


def of(company, body, begins, day=None):
    """When it has to be answered and when little time is left: (due, hurry), or (None, None). `day`: the last one of a complaint."""
    if body["reason"] == COMPLAINT:
        where = hours.zone(company.folder, body["market"])
        if not day or not where:
            return None, None
        due = datetime.datetime.combine(day + datetime.timedelta(1), datetime.time(), tzinfo=where).astimezone(datetime.UTC)
        return due, begins + (due - begins) * (1 - hours.LEFT)
    length = within(company.folder, body)
    if not length:
        return None, None
    if (body["escalation"] or {}).get("urgent"):      # at any hour, and always in a hurry
        return begins + datetime.timedelta(**length), begins
    return hours.term(company, body["department"], body["market"], length, begins)


def start(c, company, id):
    """The time to answer a case begins to count now. Inside the caller's transaction. Returns when it ends, or None."""
    row = c.execute("select body, due from support_case where id = %s", (id,)).fetchone()
    due, hurry = of(company, row["body"], hours.clock(), row["due"])
    c.execute("update support_case set answer_by = %s, hurry = %s where id = %s", (due, hurry, id))
    return due


def missed(c, id):
    """Notes that its term was not met, if it has gone by. The case has to be closed or left waiting afterwards."""
    c.execute("update support_case set late = answer_by where id = %s and answer_by < %s", (id, hours.clock()))
