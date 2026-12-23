"""The authorised exceptions to a policy. Each one is for one action, one thing, some values and an hour, and is used once. The gate decides whether it is enough, and still checks all the rest.
Who may authorise is looked at before, in desk/shift.py."""
import datetime

from . import hours
from .db import as_jsonb

LASTS = datetime.timedelta(hours=1)
COUNTS = "state = 'authorised' and expires > %s"


def _given(row):
    return row and {"policy": row["policy"], "by": row["decided_by"], "id": row["id"]}


def find(db, case, action, target, parameters, person):
    """The one that this person may use now for exactly that, as the gate wants it, or None. Nobody uses what they have authorised themselves."""
    return _given(db.one(f"""select * from exception_request where case_id = %s and action = %s and target = %s and parameters = %s and decided_by <> %s and {COUNTS} order by id desc limit 1""",
                         case, action, target, as_jsonb(parameters), person, hours.clock()))


def still(db, id):
    """The same one, if it still counts."""
    return id and _given(db.one(f"select * from exception_request where id = %s and {COUNTS}", id, hours.clock()))


def locked(c, id, action, target, parameters):
    """The same, when the action is going to run: nobody else can use it meanwhile, and it has to be for that action, thing and values."""
    return id and _given(c.execute(f"select * from exception_request where id = %s and action = %s and target = %s and parameters = %s and {COUNTS} for update", (id, action, target, as_jsonb(parameters), hours.clock())).fetchone())


def use(c, given, key):
    c.execute("update exception_request set state = 'used', key = %s where id = %s", (key, given["id"]))


def give_back(c, key):
    """Nothing was asked of the system with it, so it still counts until its hour."""
    c.execute("update exception_request set state = 'authorised', key = null where key = %s", (key,))
