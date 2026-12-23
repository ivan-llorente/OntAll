"""One conversation. It lives in the database, so any process can take the next message, also after a restart."""
import dataclasses
import datetime
import math
import uuid

from .agents import build, make_model
from .db import as_jsonb
from .guard import NUMBERS, Gate, Session, package
from .knowledge import Company, as_json, check
from .noticing import notice
from .systems import Systems


NOT_DONE = ("failed", "unknown")      # after these, nothing that the model writes is shown in that reply
SAME = object()     # the language of the replies stays as the customer left it
SIMPLER = ("The customer pressed a button to have your last reply said more simply. Say it again in easier words and short sentences, with the same facts and figures, "
           "and nothing new. Do not open anything or do anything else.")


class Busy(ValueError):
    """The assistant is still answering in this conversation."""


def choose_language(session, company, language):
    """`language`: the one the customer chose for the replies, None for the one they write in."""
    if language is SAME:
        return
    if language is not None and (not isinstance(language, str) or language not in company.languages["languages"]):
        raise ValueError("unknown language")
    session.language_fixed, session.language = language, language or session.language


def start(systems, customer=None, agent=None, case_id=None, verification="basic", language=SAME):
    """Opens a conversation and returns its id."""
    company, case = systems.company, systems.case(case_id) if case_id else None
    customer = case["customer"] if case else customer
    person = systems.customer_things(customer).get("customer", {}).get(customer) if customer else None
    if not person or (agent and not systems.agent(agent)):
        raise ValueError("unknown customer or agent")
    session = Session(id=uuid.uuid4().hex, customer=customer, market=person["market"], agent=agent,
                      language=case["customer_language"] if case else company.info["markets"][person["market"]]["main"],
                      verification=case["verification"] if case else verification)
    choose_language(session, company, language)
    systems.db.run("insert into conversation (id, space, release, session, case_id) values (%s, %s, %s, %s, %s)",
                   session.id, systems.space, company.release, as_jsonb(dataclasses.asdict(session)), case_id)
    return session.id


def to_a_person(db, key, teams, asked=None, unsure=False, urgent=False, companies=None, language=SAME):
    """The customer pressed the button to talk to a person. The model takes no part, and it does not wait for one that may be answering, or down.
    `teams`: those of settings.yaml, urgent and unsure. `asked`: the team that the customer picked. Returns the approved texts and the team, or no team if they have to pick one."""
    row = db.one("select c.*, r.company from conversation c join release r on r.id = c.release where c.id = %s", key)
    if not row or row["session"].get("agent"):
        raise ValueError("this conversation does not exist")
    company = companies(row["company"], row["release"]) if companies else Company(db, row["company"], row["release"])
    systems, session = Systems(db, company, row["space"]), Session(**row["session"])
    choose_language(session, company, language)
    there, topics = company.group(session.market, "customer", "department"), company.group(session.market, "customer", "topic")
    known = {topics[t]["_dep"] for t in session.looked if t in topics}
    to = teams.get("urgent") if urgent else asked if asked else teams.get("unsure") if unsure else next(iter(known)) if len(known) == 1 else None
    if to is None and not urgent and not unsure:      # not known: whoever already has the conversation, or the customer says it
        has = db.one("select body->>'department' as department from support_case where conversation = %s order by at desc limit 1", key)
        if not has:
            return {"to": None, "texts": []}
        to = has["department"]
    if to not in there:
        raise ValueError("there is no such team")
    gate = Gate(company, systems, session, {}, lambda kind, **what: systems.log(key, {"at": datetime.datetime.now().isoformat(timespec="seconds"), "kind": kind, **what}))
    about = ", ".join(topics[t]["name"] for t in session.looked if t in topics)
    case = package(company, session, to, "customer_asks", "The customer pressed " + ("“Theft or fraud”" if urgent else "the button to talk to a person") + ". Nobody has summed up the conversation."
                   + (f" The chat had looked at: {about}." if about else ""), escalation={"rule": None, "urgent": True} if urgent else None)
    new, has = systems.pass_once(key, as_json([to, "customer_asks", None, None, "urgent" if urgent else None]), case, urgent)
    if not new:
        return {"to": has, "already": True, "texts": []}
    gate.tell("handover", case=new, to=to, reason="customer_asks")
    texts = gate.passed(to, case)
    db.run("update conversation set aside = aside || %s where id = %s", as_jsonb([f"The customer asked for a person with a button, and the chat told them: {' '.join(texts)!r}."]), key)
    return {"to": to, "already": False, "texts": texts}


class Conversation:
    """One turn of a conversation: use it with `with`. Meanwhile nobody else can answer in it."""

    def __init__(self, db, key, model=None, companies=None, notice=notice, language=SAME):
        self.db, self.key, self.model, self.companies, self.notice, self.language = db, key, model, companies, notice, language

    def __enter__(self):
        row = self.db.one("""update conversation c set busy_until = now() + interval '5 minutes' from release r
            where c.id = %s and r.id = c.release and (busy_until is null or busy_until < now()) returning c.*, r.company""", self.key)
        if not row:
            raise Busy("this conversation does not exist, or is still answering")
        try:
            company = self.companies(row["company"], row["release"]) if self.companies else Company(self.db, row["company"], row["release"])
            self.systems = Systems(self.db, company, row["space"])
            self.session, self.pending, self.trace = Session(**row["session"]), row["pending"], []
            choose_language(self.session, company, self.language)
            if aside := row["aside"][self.session.heard:]:      # somebody was called with the button meanwhile, or it is known at last how a change ended: {"says": ...}
                self.session.unseen, self.session.heard = [*self.session.unseen, *(x["says"] if isinstance(x, dict) else x for x in aside)], len(row["aside"])
                self.session.handed = self.session.handed or any(not isinstance(x, dict) for x in aside)
            case = self.systems.case(row["case_id"]) if row["case_id"] else None
            self.agent, self.gate = build(company, self.systems, self.session, self.tell, self.model or make_model(), case)
            self.gate.told, self.gate.asked = (self.pending or {}).get("told", {}), (self.pending or {}).get("reason", {}).get("number", 0)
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

    def answer(self, yes, failed=False, silent=False, change=None, system=None):
        """The person pressed a button. In a real channel the identity check arrives from the app, never from the chat.
        `failed` and `silent`: the check failed, or its service did not answer. `change`: another value for what can be corrected on the card.
        `system`: how the simulated system will behave, which only the test pages choose."""
        if not self.pending:
            raise ValueError("nothing is waiting for an answer")
        question = self.pending["reason"]
        if system is not None:
            if system not in self.systems.outside.MODES:
                raise ValueError("the simulated system cannot behave like that")
            self.systems.outside.mode = system
        if question["kind"] == "verify" and (yes or failed or silent):
            if silent:
                self.tell("no_answer")
            elif failed:
                self.session.counters["failed_verifications"] += 1
                self.tell("not_verified")
            else:
                self.session.verification = "strong"
                self.tell("verified")
        if change is not None:
            return self._run({"confirmed": False, "change": self._corrected(question, change)})
        return self._run({"confirmed": bool(yes) and not failed and not silent, "failed": bool(failed), "silent": bool(silent), "seen": question.get("seen")})

    def _corrected(self, question, value):
        """The parameter that the card lets them correct, with its new value. The gate still has to allow it."""
        action = self.gate.company.cards["action"][question["action"]]
        if question["kind"] != "confirm" or not (question.get("card") or {}).get("change"):
            raise ValueError("this cannot be changed here")
        name = action["shows"]["change"]
        if action["parameters"][name] in NUMBERS:
            good = isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and value > 0
        else:
            good = isinstance(value, str) and "\0" not in value and 0 < len(value.strip()) <= 1000
        if not good:
            raise ValueError("that is not a value for it")
        return {name: value.strip() if isinstance(value, str) else value}

    def simpler(self):
        """The last reply again, in easier words. It rests on the same pieces."""
        last = self.systems.last_reply(self.key)
        if self.session.agent or self.pending or not last:
            raise ValueError("there is no reply to say again")
        self.session.unseen.append(SIMPLER)
        return self._run(None, same=last)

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

    def _run(self, given, summary="", same=None):
        begin, escalated = len(self.agent.messages), len(self.gate.notices) > 0
        if self.pending:    # forgotten first: if the model fails now, the next message starts afresh
            given, self.pending = [{"interruptResponse": {"interruptId": self.pending["id"], "response": given}}], None
        elif self.session.unseen:
            given, self.session.unseen = [{"text": f"[From the system] {' '.join(self.session.unseen)}"}, *([{"text": given}] if given else [])], []
        self._save()
        try:
            result = self.agent(given)
        except Exception as error:
            if not escalated and not self.gate.results:
                raise
            self.tell("error", error=str(error))    # the customer still has to know that a person is coming, or how what they confirmed ended
            return self._result([], "")
        if result.stop_reason == "interrupt":   # tools run one after another, so there is never more than one question
            self.pending = {"id": result.interrupts[0].id, "reason": result.interrupts[0].reason, "told": self.gate.told}
        elif not self.session.agent:
            self._count()
            if not self._escalate("pass", summary) and not self.gate.notices:
                self._escalate("offer")
        texts = [b["text"].strip() for m in self.agent.messages[begin:] if m["role"] == "assistant" for b in m["content"] if b.get("text", "").strip()]
        return self._result([], "\n\n".join(texts), same)

    def _result(self, first, reply, same=None):
        notices, self.gate.notices = [n for n in self.gate.notices if n], []
        results, self.gate.results = self.gate.results, []
        trace, self.trace = self.trace, []
        checking = self.systems.checking(self.key)
        if reply and any(r["state"] in NOT_DONE for r in results):      # the model cannot be left to say how it ended
            self.session.unseen.append("Your last message was not shown. They only read what code told them.")
            reply = ""
        elif reply and checking and not results and (text := self.gate.words().fixed("still_checking")):      # whatever it says, they are reminded that it is not known
            results = [{"state": "unknown", "text": text, "at": None, "card": None}]
        if first or notices:
            self.session.unseen.append(f"After that, the chat told the customer: {' '.join([*first, *notices])!r}.")
        looked = list(dict.fromkeys(e["topic"] for e in trace if e["kind"] == "topic" and e["cards"]))
        used = next((e["used"] for e in reversed(trace) if e["kind"] == "sources"), []) if reply else []
        if same and not used:
            used, looked = same["used"], same["looked"]
        self.session.looked = looked or self.session.looked
        self._save()
        result = {"first": first, "results": results, "checking": checking, "reply": reply, "notices": notices, "question": self.pending["reason"] if self.pending and not first else None}
        if self.session.agent:
            return {**result, "verification": self.session.verification, "trace": trace}
        about = {"used": used, "looked": looked, "language": self.session.language}       # kept with the reply, so that a report about it says what it rested on
        message = self.systems.log(self.key, {"kind": "reply", "first": first, "results": results, "reply": reply, "notices": notices, "question": result["question"] and result["question"]["kind"], **about})
        return {**result, **about, "message": message, "verification": self.session.verification, "trace": trace}
