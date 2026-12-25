"""What the other web of the portal asks for: a demand, to show it beside the work that has to meet it. It has a key of its own, PORTAL_KEY, and it says for which person it asks.
Nothing else can be asked with that key, and the permissions of that person count as in any other call."""
import os

import jwt

from . import api

FROM, TO = "hive-ui", "ontall"
SHORTEST = 32      # bytes of the key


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
