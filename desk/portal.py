"""What the other web of the portal asks for: a demand, to show it beside the work that has to meet it, the ones with a name, for whoever looks for it there, and the ones that say some words, to answer a question. It has a key of its own, PORTAL_KEY, and it says for which person it asks.
Nothing else can be asked with that key, and the permissions of that person count as in any other call."""
import os

import jwt

from . import api

FROM, TO = "hive-ui", "ontall"
SHORTEST = 32      # bytes of the key
MOST = 50      # demands in a reply


class Portal:
    def __init__(self, key=None):
        self.key = key or os.environ.get("PORTAL_KEY") or ""
        if self.key and len(self.key.encode()) < SHORTEST:
            raise ValueError(f"PORTAL_KEY is too short: it needs {SHORTEST} bytes")

    def who(self, header):
        """The id and the name of the person for whom the other web asks, or None if it is not that web, or its minute is over."""
        kind, _, token = (header or "").partition(" ")
        if not self.key or kind != "Bearer":
            return None
        try:
            said = jwt.decode(token, self.key, algorithms=["HS256"], audience=TO, issuer=FROM, options={"require": ["sub", "exp"]})
        except jwt.PyJWTError:
            return None
        return said["sub"], said.get("name") or said["sub"]


def demand(db, who, body):
    """Status and reply: the demand as its page has it, with its company. The other web knows no companies, so it is looked for in each one."""
    person, called = who
    status, reply = 404, {"error": "There is no such demand."}
    for company in api.companies(db):
        status, reply = api.answer(db, "demand_get", person, api.within(body, company), called)
        if "missing" not in reply:
            return status, reply if "error" in reply else {**reply, "company": company}
    return 404, reply


def demands(db, who, body):
    """Status and reply: the demands with a name, or with one like it, of every company where this person may read them. First the ones with exactly that name, and last the retired ones."""
    status, reply = _of_every_company(db, who, "demand_called", body)
    if status == 200:
        reply["demands"].sort(key=lambda d: (not d["exactly"], d["standing"] == "retired", d["title"], d["company"]))
        reply["demands"] = reply["demands"][:MOST]
    return status, reply


def saying(db, who, body):
    """Status and reply: the demands that say any of some words, whole, of every company where this person may read them. In each one, first those that have more of the words."""
    return _of_every_company(db, who, "demand_saying", body)


def _of_every_company(db, who, call, body):
    person, called = who
    found, matched, wrong = [], 0, None
    for company in api.companies(db):
        status, reply = api.answer(db, call, person, api.within(body, company), called)
        if status == 200:
            found += [{**d, "company": company} for d in reply["demands"]]
            matched += reply.get("matched", len(reply["demands"]))
        else:
            wrong = wrong or (status, reply)
    if wrong and (wrong[0] != 403 or not found):      # where they may not read, there is nothing to say if another company has it
        return wrong
    return 200, {"demands": found, "matched": matched}
