"""Who looks at each incident. The cards say it: a role resolves incidents, and a review, which is a policy, says which roles look at one, in which departments and countries.
Only the rules are here, without a database or a page. What the cards do not say is as it was before there were cards, so an incident is never without a rule."""
import dataclasses

from assistant.loading import FOLDER, check

from . import people
from .content import in_market

INCIDENTS = check.read(FOLDER / "model.yaml")["incidents"]      # those that this program finds. An older release may not know them


@dataclasses.dataclass(frozen=True)
class Why:
    """Why somebody gets it: with which role, and the review that says so, if one does."""
    key: str
    role: str
    review: str | None = None
    rule: str | None = None

    def shown(self):
        return dataclasses.asdict(self)


def rules(cards, incident, department=None, market=None):
    """What applies there, the most precise first: the review that names the department, the one that names none, and how it starts. [(review or None, the roles)]."""
    there = [x for r in cards.get("review", {}).values() if r["incident"] == incident and (x := in_market(r, market) if market else None if "markets" in r else r)]
    named, general = [r for r in there if department in r.get("departments", ())], [r for r in there if "departments" not in r]
    return [*((r, r["reviewed_by"]) for r in (*named[:1], *general[:1])), (None, INCIDENTS[incident]["starts"])]


class Reviewing:
    """`cards`: those of the release. `staff`: everybody, with today's permissions."""

    def __init__(self, cards, staff):
        self.cards, self.staff = cards, staff

    def role(self, key):
        return self.cards.get("role", {}).get(key, {}).get("name") or people.NAMES.get(key, key)

    def _in(self, incident, department, market, kind, holds):
        """{person: why} in one country. A rule that nobody can follow today does not lose the incident: it goes to the next one."""
        for review, keys in rules(self.cards, incident, department, market):
            found = {p.id: Why(key, self.role(key), review and review["id"], review and review["rule"]) for p in self.staff for key in reversed(keys) if holds(p, key, department, market, kind)}
            if found:
                return found
        return {}

    def of(self, incident, department=None, markets=(), kind=None, holds=people.holds):
        """{person: why} of whoever looks at it. If it is about several countries, whoever does in all of them. If nobody does, whoever did before there were reviews."""
        each = [self._in(incident, department, m, kind, holds) for m in markets or [None]]
        all_ = {id: why for id, why in each[0].items() if all(id in x for x in each)}
        starts = INCIDENTS[incident]["starts"]
        return all_ or {p.id: Why(key, self.role(key)) for p in self.staff for key in reversed(starts) if all(holds(p, key, department, m, kind) for m in markets or [None])}

    def named(self, incident, department=None, markets=()):
        """The roles that look at it, in words, whoever has them today."""
        found = self.of(incident, department, markets)
        keys = {why.key for why in found.values()} or {k for m in markets or [None] for k in rules(self.cards, incident, department, m)[0][1]}
        return people.listed([self.role(k) for k in dict.fromkeys([*people.KEYS, *self.cards.get("role", {})]) if k in keys])
