"""Finds the next step of a case from its cards alone: what each action needs, what it changes and the goal. It names no process, no concept and no action.
Whether a step may be done, and by whom, is only decided by the gate (knowledge/check.py)."""
import collections
import dataclasses

from assistant.loading import check

PROGRAM = "program"                 # the id of the program when it is the one that acts
PERSON_DECIDES = "person.decide"    # what is never done by the program, whatever the cards say
ASKS = {"mail.ask", "app.ask"}       # what asks somebody outside, and waits for the answer
CAN = ("allowed", "needs_second_signature")
STRONG = "strong"


class Unknown:
    """What will only be known when it is looked up. The forecast takes it as favourable: it meets any condition, but it is not empty."""
    def _yes(self, _):
        return True
    __le__ = __ge__ = __gt__ = __lt__ = _yes

    def __eq__(self, other):
        return other is not None

    def __ne__(self, _):
        return True
    __hash__ = None

    def __repr__(self):
        return "?"


UNKNOWN = Unknown()


@dataclasses.dataclass
class Case:
    """What is known of a case. `customer`: None if there is none, or nobody knows who it is. `verification`: none (only what they say), basic (somebody of the team vouches for them) or strong (they have proved it)."""
    id: str
    flow: str
    market: str
    facts: dict
    customer: str | None = None
    verification: str = "none"
    took_part: list = dataclasses.field(default_factory=list)


@dataclasses.dataclass(frozen=True)
class Step:
    """`action` None: the customer has to prove who they are. `who`: the first who may do it. `signature`: somebody else has to sign. `maybe`: it depends on something that is not known yet."""
    action: dict | None
    who: str | None = None
    signature: bool = False
    maybe: bool = False


def value_of(x, context):
    """A datum of the cards, or the same text if it is not one."""
    if not check.is_datum(x, context):
        return x
    origin, _, field = x.partition(".")
    return context[origin].get(field)


def changes(action, answer, context, choice=None):
    """What the case has when a step is done. `answer`: what the connector said."""
    def one(v):
        if v == "$choice":
            return choice
        return answer.get(v[1:]) if isinstance(v, str) and v.startswith("$") else value_of(v, context)
    return {k: one(v) for k, v in action["sets"].items()}


class Planner:
    """The steps of one case. `world`: {customer: {id: ...}, order: {id: ...}...}, only of the customer of the case. `staff`: {id: what a rule may read of them}, with the program first."""

    def __init__(self, model, cards, case, world, staff, signers=()):
        self.model, self.case, self.world, self.staff, self.signers = model, case, world, staff, set(signers)
        steps = {k: a for k, a in cards["action"].items() if a["target"] == case.flow}
        rules = {p for a in steps.values() for x in (a, *a.get("by_market", {}).values()) for p in x.get("policies", [])}
        cards = {**dict.fromkeys(cards, {}), "department": cards["department"], "concept": cards["concept"], "action": steps, "policy": {k: p for k, p in cards["policy"].items() if k in rules}}      # only what this flow uses: the gate goes through all that it is given, at each question
        self.gate_cards = {**cards, "department": {}, "concept": {}}
        self.cards = check.in_market(cards, case.market)
        self.concept = self.cards["concept"][case.flow]
        self.actions = [a for a in self.cards["action"].values() if a["target"] == case.flow]

    # ---- The gate

    def asks(self, action, who, facts=None, verification=None, signed=None, steps=None):
        """(result, rule) of OntAll's gate. If something that a rule needs is missing, the answer is no."""
        facts, about = self.case.facts if facts is None else facts, {}
        for kind in self.concept.get("about") or []:
            if (id := facts.get(kind)) is not None:
                about[kind] = id
        customer, verification = self.case.customer, verification or self.case.verification
        state = {**self.world, self.case.flow: {self.case.id: facts}, "agent": self.staff}
        if customer is None and verification == STRONG:      # only in a forecast: once somebody has proved who they are, there is a customer
            customer, facts = "?", {**facts, "owner": "?"}
            state |= {"customer": {"?": _Anything(market=self.case.market)}, self.case.flow: {self.case.id: facts}}
        asked = {"action": action["id"], "target": self.case.id, "customer": customer, "market": self.case.market, "about": about, "agent": who, "parameter": {}, "confirmed": False,
                 "verification": verification, "language": "en", "signed": signed}
        if action["uses"] == PERSON_DECIDES and self.staff[who]["kind"] != "person":
            return "denied", PERSON_DECIDES
        try:
            return check.gate_steps(self.model, self.gate_cards, state, asked, steps)[:2]
        except (KeyError, TypeError):
            return "denied", "missing_data"

    def signer(self, actor):
        """Somebody else of the team who may sign and has not taken part, or None."""
        return next((x for x in self.may_sign(actor)), None)

    def may_sign(self, actor):
        mine = self.staff[actor]
        return [k for k, p in self.staff.items() if k in self.signers and k != actor and k not in self.case.took_part and (p["department"], p["market"]) == (mine["department"], mine["market"])]

    def who_may(self, action, facts=None, verification=None):
        """[(who, whether it needs a second signature)], in the order of the staff. Whoever needs a signature that nobody can give is not there."""
        found = []
        for who in self.staff:
            result, rule = self.asks(action, who, facts, verification)
            if rule.startswith("condition [") and not any(str(x).startswith("agent.") for c in action["conditions"] for x in c):
                break      # it is not its moment, whoever asks
            if result == "allowed" or result == "needs_second_signature" and self.signer(who):
                found.append((who, result != "allowed"))
        return found

    # ---- The way

    def finished(self, facts=None):
        context = {self.case.flow: self.case.facts if facts is None else facts}
        return all(check.holds(c, context) for c in self.concept["goal"])

    def next_ones(self, facts, verification):
        """Each step that may come now, with what there would be after it."""
        context = self.context(facts)
        for a in self.actions:
            results = {who: self.asks(a, who, facts, verification)[0] for who in self.staff}
            found = next(((who, r) for who, r in results.items() if r == "allowed" or r == "needs_second_signature" and self.signer(who)), None)
            if found:
                after = changes(a, _Anything(), context, (a.get("choices") or [UNKNOWN])[0]) | (a.get("expects") or {})
                yield Step(a, found[0], found[1] != "allowed", self._open(a, "second_signature", context)), {**facts, **after}, verification
            elif "needs_verification" in results.values() and verification != STRONG:
                yield Step(None, maybe=self._open(a, "proof", context)), facts, STRONG

    def plan(self):
        """The shortest way to the goal. If there is none, the one to a step that is done `anyway`, because it protects somebody. None: neither. Only its first step is ever done: after each one, it is worked out again with what there is."""
        return self._way(lambda facts, _: self.finished(facts)) or self._way(lambda _, steps: bool(steps and steps[-1].action and steps[-1].action.get("anyway")))

    def _way(self, ends):
        begin = (self.case.facts, self.case.verification)
        seen, queue = {repr(begin)}, collections.deque([(*begin, [])])
        while queue:
            facts, verification, steps = queue.popleft()
            if ends(facts, steps):
                return steps
            for step, then, proved in self.next_ones(facts, verification):
                if (key := repr((then, proved))) not in seen:
                    seen.add(key)
                    queue.append((then, proved, [*steps, step]))
        return None

    def context(self, facts):
        """What a card can name in `with` and `sets`."""
        found = {self.case.flow: facts, "customer": self.world.get("customer", {}).get(self.case.customer) or {}}
        for kind in self.concept.get("about") or []:
            found[kind] = self.world.get(kind, {}).get(facts.get(kind)) or {}
        return found

    @staticmethod
    def _open(action, field, context):
        """Whether what makes a step need this is not known yet."""
        return any(value_of(c[0], context) is UNKNOWN for c in check.signature_when(action, field))

    # ---- Why it does not go on

    def obstacles(self):
        """What the rules say of the first action that nobody may do, now or further on: [(action, rule, what to say)]. None: no card says how to go on."""
        begin = (self.case.facts, self.case.verification)
        seen, queue = {repr(begin)}, collections.deque([begin])
        while queue:
            facts, verification = queue.popleft()
            if found := self._stopped(facts, verification):
                return found
            for _, *then in self.next_ones(facts, verification):
                if (key := repr(tuple(then))) not in seen:
                    seen.add(key)
                    queue.append(then)
        return []

    def _stopped(self, facts, verification):
        found = {}
        for a in self.actions:
            if self.who_may(a, facts, verification):
                continue
            for who in self.staff:
                result, rule = self.asks(a, who, facts, verification)
                if result == "needs_second_signature" and not self.signer(who):
                    rule, says = "second_signature", "It needs a second signature, and nobody of the team can give it."
                elif rule in self.cards["policy"]:
                    says = self.cards["policy"][rule]["if_fails"]
                else:
                    continue
                if self.staff[who]["kind"] == "person" or a["uses"] != PERSON_DECIDES:
                    found.setdefault((a["id"], rule), (a, rule, says, set()))[3].add(who)
        by_person = [x for x in found.values() if any(self.staff[w]["kind"] == "person" for w in x[3])]
        return [x[:3] for x in by_person or found.values()]


class _Anything(dict):
    """What nobody has looked up yet: the answer of a connector, or the customer that somebody will turn out to be."""
    def __missing__(self, _):
        return UNKNOWN

    def get(self, key, _=None):
        return self[key]
