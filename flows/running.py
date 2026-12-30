"""Carries a case of a flow forward: it does what the program may do, and stops when it needs somebody.
Before each step the way is worked out again and the gate is asked again, with the data of that moment: what somebody could do yesterday counts for nothing today."""
import datetime
import hmac
import secrets

from .planning import CAN, PERSON_DECIDES, PROGRAM, STRONG, Planner, changes, value_of
from .reading import checked

TRIES = 3        # codes that the customer may get wrong
MOST = 50        # steps that the program does in a row. More would mean that the cards go round in circles
FAILED = "The system did not answer. Nothing is lost: when it is tried again, the same request is never done twice."


class Refused(Exception):
    """It was not done, and why, for whoever asked."""


class Runner:
    """`staff(department, market)`: ({id: what a rule may read of them}, who may sign), with the program first. `read(text, reads)`: who takes data out of a text. `market`: that of a case without a customer."""

    def __init__(self, store, model, cards, staff, systems, read, market, clock=lambda: datetime.datetime.now(datetime.UTC)):
        self.store, self.model, self.cards, self.staff, self.systems, self.read, self.market, self.clock = store, model, cards, staff, systems, read, market, clock

    def planner(self, case):
        staff, signers = self.staff(self.cards["concept"][case.flow]["_dep"], case.market)
        return Planner(self.model, self.cards, case, self.store.world(case.customer), staff, signers)

    # ---- How a case begins

    def start(self, flow, starter, by, customer, said):
        """`starter`: who begins it. An operator says for whom, so the customer is known; what a customer writes only says who they claim to be."""
        card = self.cards["concept"][flow]
        asks = card["starts"].get(starter)
        if asks is None:
            raise Refused("This flow does not begin like that.")
        if starter == "operator" and customer is None:
            raise Refused("Say for which customer it is.")
        if starter == "schedule":
            customer = None
        world = self.store.world(customer)
        if customer is not None and customer not in world.get("customer", {}):
            raise Refused("There is no such customer.")
        values = {}
        for field, name in asks.items():
            values[field] = str(said.get(field) or "").strip()[:2000]
            if not values[field]:
                raise Refused(f"{name}: it is missing.")
            if field in (card.get("about") or []) and values[field] not in world.get(field, {}):
                raise Refused(f"{name}: this customer has no such one.")
        operator = starter == "operator"
        facts = {**dict.fromkeys(card["data"]), **values, "owner": customer, **({"registered_by": by if starter != "customer" else None} if "registered_by" in card["data"] else {})}
        id = self.store.create(flow, world["customer"][customer]["market"] if customer else self.market, starter, by if starter != "customer" else None, customer, "basic" if operator else "none", facts, [by] if operator else [])
        with self.store.open(id) as work:
            if operator:
                work.note("person", f"Started it for {world['customer'][customer]['name']}. The customer is known, because somebody of the team says who it is for.", by)
            elif starter == "customer":
                work.note("data", "It arrived by email. " + (f"It says that it is from {world['customer'][customer]['name']}, and nobody has checked it." if customer else "The address is of nobody that we know."))
            else:
                work.note("code", "It began by itself, on its date. It has no customer.")
            self.advance(work)
        return id

    # ---- The way

    def advance(self, work):
        for _ in range(MOST):
            planner = self.planner(work.case)
            if planner.finished():
                work.state, work.now = "finished", {}
                return work.note("code", "It is finished.")
            plan = planner.plan()
            if self.nobody_knows_who(work.case, plan):
                return self.stuck(work, "who")
            if plan is None:
                return self.stuck(work, "rules", [{"action": a["name"], "says": says} for a, _, says in planner.obstacles()])
            step = plan[0]
            if step.action is None:
                return self.ask_who_they_are(work, planner)
            if step.who != PROGRAM:
                work.state, work.now = "person", {"action": step.action["id"], "who": [who for who, _ in planner.who_may(step.action)]}
                return
            if step.signature:
                return self.to_sign(work, planner, step.action, PROGRAM, None)
            if not self.carry_out(work, planner, step.action, PROGRAM):
                return
        self.stuck(work, "rules", [{"action": "", "says": "The cards go round in circles."}])

    def nobody_knows_who(self, case, plan):
        """Whether the customer is missing for what comes now: there is no way without knowing what the rules say of them, or the step speaks to them."""
        if case.customer is not None or list(self.cards["concept"][case.flow]["starts"]) == ["schedule"]:
            return False
        return plan is None or bool(plan and plan[0].action) and any(str(v).startswith("customer.") for v in (plan[0].action.get("with") or {}).values())

    @staticmethod
    def stuck(work, why, says=(), **more):
        work.state, work.now = "stuck", {"why": why, "says": list(says), **more}
        work.note("code", {"rules": "Nobody can go on with the rules that there are.", "who": "Nobody knows which customer it is.", "read": "What was needed is not in the text.",
                           "identity": f"The code was wrong {TRIES} times.", "system": "The system did not answer."}[why])

    def carry_out(self, work, planner, action, who, choice=None, signed_by=None):
        """Does a step that the gate has allowed. Returns whether the case can go on by itself."""
        case, context = work.case, planner.context(work.case.facts)
        told, by = {k: value_of(v, context) for k, v in (action.get("with") or {}).items()}, None if who == PROGRAM else who
        extra = f" {planner.staff[signed_by]['name']} signed it." if signed_by else ""
        case.took_part = list(dict.fromkeys([*case.took_part, *(x for x in (by, signed_by) if x)]))
        try:
            answer = self.read(told["text"], action["reads"]) if action["uses"] == "model.read" else {} if action["uses"] == PERSON_DECIDES else self.systems.do(action["uses"], f"{case.id}:{action['id']}", case.id, told)
        except Exception:
            self.stuck(work, "system", [{"action": action["name"], "says": FAILED}])
            return False
        if action.get("wait"):
            work.state, work.now = "waiting", {"action": action["id"], "until": (self.clock() + datetime.timedelta(days=action["wait"]["days"])).isoformat()}
            work.note("person" if by else "code", f"{action['name']}. It waits {action['wait']['days']} days for an answer.{extra}", by, action["id"])
            return False
        found = changes(action, answer, context, choice)
        case.facts.update(found)
        if action["uses"] == "model.read":
            lacks = [k for k, v in found.items() if v is None]
            work.note("model", f"{action['name']}. {'. '.join(f'{k.replace('_', ' ')}: {v}' for k, v in found.items() if v is not None) or 'It found nothing'}.", None, action["id"])
            if lacks:
                self.stuck(work, "read", fields={k: action["reads"][action["sets"][k][1:]] for k in lacks})
                return False
        else:
            learnt = [str(v) for k, v in found.items() if str(action["sets"][k]).startswith("$")]
            work.note("person" if by else "code", f"{action['name']}{': ' + ', '.join(learnt) if learnt else ''}.{extra}", by, action["id"])
        return True

    # ---- Who the customer is

    def ask_who_they_are(self, work, planner):
        """A code goes to the telephone or the address that we already had, never to one that came in the message."""
        case = work.case
        if case.customer is None:
            return self.stuck(work, "who")
        code = f"{secrets.randbelow(10**6):06}"
        them = planner.world["customer"][case.customer]
        self.systems.do("identity.send", f"{case.id}:identity:{secrets.token_hex(4)}", case.id, {"to": them["name"], **({"telephone": them["phone"]} if them.get("phone") else {}), "says": f"Your code is {code}"})
        work.state, work.now = "identity", {"code": code, "left": TRIES}
        work.note("code", "The next step needs to know that it is really them, so a code was sent to the contact that we already had.")

    def prove(self, id, code):
        with self._in(id, "identity") as work:
            if hmac.compare_digest(work.now["code"].encode(), str(code or "").strip().encode()):
                work.case.verification = STRONG
                work.note("data", "The customer gave the right code: it is them.")
                return self.advance(work)
            work.now = {**work.now, "left": work.now["left"] - 1}
            work.note("data", "The code was wrong.")
            if not work.now["left"]:
                self.stuck(work, "identity")

    def identify(self, id, by, customer):
        """Somebody of the team says whose message it is. It is still not proved."""
        with self._in(id, "stuck", "who") as work:
            world = self.store.world(customer)
            if customer not in world.get("customer", {}):
                raise Refused("There is no such customer.")
            work.case.customer, work.case.market, work.case.facts["owner"] = customer, world["customer"][customer]["market"], customer
            work.note("person", f"Said that it is from {world['customer'][customer]['name']}. It still has to be proved.", by)
            self.advance(work)

    # ---- What people do

    def _in(self, id, state, why=None):
        return _Waits(self.store.open(id), state, why)

    def do(self, id, by, action, choice=None):
        """A person does the step that waits for them. If it needs a second signature, it waits for it with nothing done."""
        with self._in(id, "person") as work:
            card = self.cards["action"].get(action)
            if not card or work.now["action"] != action:
                raise Refused("That is not the step that it waits for now.")
            planner = self.planner(work.case)
            card = planner.cards["action"][action]
            if bool(card.get("choices")) != (choice is not None) or choice is not None and choice not in card["choices"]:
                raise Refused("Choose one of the answers.")
            result, rule = planner.asks(card, by) if by in planner.staff and by != PROGRAM else ("denied", "team")
            if result not in CAN:
                raise Refused(planner.cards["policy"][rule]["if_fails"] if rule in planner.cards["policy"] else "The rules do not let you do this step.")
            if result != "allowed":
                return self.to_sign(work, planner, card, by, choice)
            if self.carry_out(work, planner, card, by, choice):
                self.advance(work)

    def to_sign(self, work, planner, action, by, choice):
        if not (signers := planner.may_sign(by)):
            raise Refused("It needs a second signature, and nobody of the team can give it.")
        work.state, work.now = "signature", {"action": action["id"], "by": by, "choice": choice, "who": signers}
        work.note("code" if by == PROGRAM else "person", f"{action['name']}: asked for a second signature.", None if by == PROGRAM else by, action["id"])

    def sign(self, id, by, yes):
        with self._in(id, "signature") as work:
            planner, now = self.planner(work.case), work.now
            action = planner.cards["action"][now["action"]]
            if now["by"] not in planner.staff or by not in planner.may_sign(now["by"]):
                raise Refused("You cannot sign this: it has to be somebody else of the team, who may sign and has not taken part.")
            if not yes:
                work.note("person", f"{action['name']}: did not sign it.", by, action["id"])
                return self.advance(work)
            if planner.asks(action, now["by"], signed={"by": by, "id": id})[0] != "allowed":      # something has changed since it was asked for
                work.note("code", f"{action['name']}: the rules do not let it any more, so nothing was done.", None, action["id"])
                return self.advance(work)
            if self.carry_out(work, planner, action, now["by"], now["choice"], by):
                self.advance(work)

    def fill(self, id, by, values):
        """What the model did not find, written by a person. It has to have the same shape."""
        with self._in(id, "stuck", "read") as work:
            for field, x in work.now["fields"].items():
                text = str(values.get(field) or "").strip()
                if (value := checked(x["type"], text, text)) is None:
                    raise Refused(f"This is not {x['says']}: write it as it is on the original.")
                work.case.facts[field] = value
            work.case.took_part = list(dict.fromkeys([*work.case.took_part, by]))
            work.note("person", "Wrote what was missing: " + ", ".join(str(work.case.facts[f]) for f in work.now["fields"]) + ".", by)
            self.advance(work)

    def again(self, id):
        """Once more, after a system that did not answer or a rule that has changed."""
        with self._in(id, "stuck") as work:
            if work.now["why"] not in ("system", "rules"):
                raise Refused("Trying again would change nothing.")
            self.advance(work)

    def close(self, id, by, why):
        with self.store.open(id) as work:
            if work.state in ("finished", "closed"):
                raise Refused("It has already ended.")
            if not (why := str(why or "").strip()[:500]):
                raise Refused("Say how it ended.")
            work.state, work.now = "closed", {}
            work.note("person", f"Closed it by hand: {why}", by)

    # ---- What comes from outside

    def answered(self, id, yes=True, says=None):
        """Whoever was asked answers, or the days have passed and nobody did. `says`: which of the answers of the card, if it has them."""
        with self._in(id, "waiting") as work:
            planner = self.planner(work.case)
            action = planner.cards["action"][work.now["action"]]
            answers = action["wait"].get("answers") or [None]
            if yes and says not in answers:
                raise Refused("Choose one of the answers.")
            work.case.facts.update(changes(action, {"answer": says}, planner.context(work.case.facts)) if yes else action["wait"]["if_silent"])
            work.note("data", (f"They answered: {says}." if says else "They answered.") if yes else f"Nobody answered in {action['wait']['days']} days.", None, action["id"])
            self.advance(work)

    def overdue(self):
        """The cases whose days have passed. It is looked at when somebody opens the list."""
        for id in self.store.overdue():
            try:
                self.answered(id, False)
            except Refused:      # somebody else has just done it
                pass


class _Waits:
    """Opens a case only if it is waiting for this. Two people at once: the second one is told."""

    def __init__(self, opened, state, why):
        self.opened, self.state, self.why = opened, state, why

    def __enter__(self):
        work = self.opened.__enter__()
        if work.state != self.state or self.why and work.now.get("why") != self.why:
            error = Refused("Somebody has already done this, or the case has moved on.")
            self.opened.__exit__(type(error), error, None)
            raise error
        return work

    def __exit__(self, *error):
        return self.opened.__exit__(*error)
