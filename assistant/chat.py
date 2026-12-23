"""One conversation. It lives in the database, so any process can take the next message, also after a restart."""
import dataclasses
import datetime
import uuid

from .agents import build, make_model
from .db import as_jsonb
from .guard import Session
from .knowledge import Company, check
from .noticing import notice
from .systems import Systems


def start(systems, customer=None, agent=None, case_id=None, verification="basic"):
    """Opens a conversation and returns its id."""
    company, case = systems.company, systems.case(case_id) if case_id else None
    customer = case["customer"] if case else customer
    person = systems.customer_things(customer).get("customer", {}).get(customer) if customer else None
    if not person or (agent and not systems.agent(agent)):
        raise ValueError("unknown customer or agent")
    session = Session(id=uuid.uuid4().hex, customer=customer, market=person["market"], agent=agent,
                      language=case["customer_language"] if case else company.info["markets"][person["market"]]["main"],
                      verification=case["verification"] if case else verification)
    systems.db.run("insert into conversation (id, space, release, session, case_id) values (%s, %s, %s, %s, %s)",
                   session.id, systems.space, company.release, as_jsonb(dataclasses.asdict(session)), case_id)
    return session.id


class Conversation:
    """One turn of a conversation: use it with `with`. Meanwhile nobody else can answer in it."""

    def __init__(self, db, key, model=None, companies=None, notice=notice):
        self.db, self.key, self.model, self.companies, self.notice = db, key, model, companies, notice

    def __enter__(self):
        row = self.db.one("""update conversation c set busy_until = now() + interval '5 minutes' from release r
            where c.id = %s and r.id = c.release and (busy_until is null or busy_until < now()) returning c.*, r.company""", self.key)
        if not row:
            raise ValueError("this conversation does not exist, or is still answering")
        try:
            company = self.companies(row["company"], row["release"]) if self.companies else Company(self.db, row["company"], row["release"])
            self.systems = Systems(self.db, company, row["space"])
            self.session, self.pending, self.trace = Session(**row["session"]), row["pending"], []
            case = self.systems.case(row["case_id"]) if row["case_id"] else None
            self.agent, self.gate = build(company, self.systems, self.session, self.tell, self.model or make_model(), case)
            self.gate.told = (self.pending or {}).get("told", {})
        except BaseException:
            self.__exit__()
            raise
        return self

    def __exit__(self, *_):
        self.db.run("update conversation set busy_until = null where id = %s", self.key)

    def tell(self, kind, **what):
        event = {"at": datetime.datetime.now().isoformat(timespec="seconds"), "kind": kind, **what}
        self.trace.append(event)
        self.systems.log(self.key, event)

    def send(self, text):
        """A message from the person. If a question was waiting, writing something else means it is not confirmed."""
        self.session.last_words = text
        first, summary = [], ""
        if not self.session.agent:
            seen = self.notice(self.gate.company, self.model or make_model(), text, self._earlier())
            self.gate.use_language(seen["language"])
            rules, summary = self.gate.company.cards["escalation"], seen["case_in_english"]
            signals = [s for s in dict.fromkeys(seen["signals"]) if "signal" in rules.get(s, {})]
            for s in signals:
                self.session.signals[s] = self.session.signals.get(s, 0) + 1
            if signals:
                self.tell("signals", signals=signals)
            rule = self._escalate("pass", summary)      # before the agent, so before any action
            if rule and "say_first" in rule:            # what is said here is not left to the model
                first = [self.gate.text(rule["say_first"])]
                self.session.unseen.append(f"The customer wrote: {text!r}.")
                return self._result(first, "")
            if rule:
                self.session.unseen.append("The conversation is being passed to a person and the customer is told so after your message. Do not announce it.")
        return self._run({"confirmed": False, "said": text} if self.pending else text, summary)

    def answer(self, yes, failed=False):
        """The person pressed a button. In a real channel the identity check arrives from the app, never from the chat."""
        if not self.pending:
            raise ValueError("nothing is waiting for an answer")
        if self.pending["reason"]["kind"] == "verify" and (yes or failed):
            if failed:
                self.session.counters["failed_verifications"] += 1
            else:
                self.session.verification = "strong"
            self.tell("not_verified" if failed else "verified")
        return self._run({"confirmed": bool(yes) and not failed})

    def _earlier(self):
        return [f"{m['role']}: {b['text']}" for m in self.agent.messages for b in m["content"] if b.get("text")][-6:]

    def _escalate(self, how, summary=""):
        """Asks check.py whether a rule offers a person or passes the conversation, and does it. Each rule does each thing once."""
        s, company = self.session, self.gate.company
        cards = check.in_market({**dict.fromkeys(company.cards, {}), "escalation": company.cards["escalation"]}, s.market)["escalation"]
        used = {"pass": s.escalated, "offer": [*s.offered, *s.escalated]}[how]
        open_rules = {k: {f: v for f, v in r.items() if f != ("offer_when" if how == "pass" else "pass_when")} for k, r in cards.items()
                      if k not in used and (r.get("urgent") or not s.handed)}      # once somebody has the case, only what is urgent goes again
        found = check.escalate({"escalation": open_rules}, s.counters, s.signals)
        if not found:
            return None
        rule = cards[found[0]]
        self.tell("escalation", rule=found[0], how=how, to=rule["hands_over_to"])
        if how == "offer":
            s.offered.append(found[0])
            self.gate.notices.append(self.gate.text("offer_person"))
        else:
            s.escalated.append(found[0])
            self.gate.hand_over(rule["hands_over_to"], "escalation", summary or f"{rule['name']}. Last message: {s.last_words}",
                                escalation={"rule": found[0], "urgent": bool(rule.get("urgent"))})
        return rule

    def _count(self):
        """At the end of a turn: was this another request without a solution?"""
        if self.gate.done:
            self.session.counters["unresolved"] = 0
        elif self.gate.denied:
            self.session.counters["unresolved"] += 1

    def _save(self):
        self.db.run("update conversation set session = %s, pending = %s where id = %s",
                    as_jsonb(dataclasses.asdict(self.session)), as_jsonb(self.pending) if self.pending else None, self.key)

    def _run(self, given, summary=""):
        begin, escalated = len(self.agent.messages), len(self.gate.notices) > 0
        if self.pending:    # forgotten first: if the model fails now, the next message starts afresh
            given, self.pending = [{"interruptResponse": {"interruptId": self.pending["id"], "response": given}}], None
        elif self.session.unseen:
            given, self.session.unseen = [{"text": f"[From the system] {' '.join(self.session.unseen)}"}, {"text": given}], []
        self._save()
        try:
            result = self.agent(given)
        except Exception as error:
            if not escalated:
                raise
            self.tell("error", error=str(error))    # the customer still has to know that a person is coming
            return self._result([], "")
        if result.stop_reason == "interrupt":   # tools run one after another, so there is never more than one question
            self.pending = {"id": result.interrupts[0].id, "reason": result.interrupts[0].reason, "told": self.gate.told}
        elif not self.session.agent:
            self._count()
            if not self._escalate("pass", summary) and not self.gate.notices:
                self._escalate("offer")
        texts = [b["text"].strip() for m in self.agent.messages[begin:] if m["role"] == "assistant" for b in m["content"] if b.get("text", "").strip()]
        return self._result([], "\n\n".join(texts))

    def _result(self, first, reply):
        notices, self.gate.notices = [n for n in self.gate.notices if n], []
        trace, self.trace = self.trace, []
        if first or notices:
            self.session.unseen.append(f"After that, the chat told the customer: {' '.join([*first, *notices])!r}.")
        self._save()
        return {"first": first, "reply": reply, "notices": notices, "question": self.pending["reason"] if self.pending and not first else None,
                "verification": self.session.verification, "trace": trace}
