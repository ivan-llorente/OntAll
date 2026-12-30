"""One conversation. It lives in the database, so any process can take the next message, also after a restart."""
import copy
import dataclasses
import datetime
import math
import re
import uuid

from . import attending, complaints, hours, requests, stops, tracing
from .agents import build, make_model, opening
from .db import as_jsonb
from .guard import NUMBERS, OWN, Gate, Session, package
from .hiding import hide
from .knowledge import Company, as_json, check
from .loading import teams
from .noticing import notice
from .systems import Systems


SAME = object()     # the language of the replies stays as the customer left it
SIMPLER = ("The customer pressed a button to have your last reply said more simply. Say it again in easier words and short sentences, with the same facts and figures, "
           "and nothing new. Do not open anything or do anything else.")


KINDS = ("customer", "visitor", "representative")       # who writes: a customer who has signed in, somebody who has not, or somebody who writes for another person
ON_BEHALF = "on_behalf"
FOR_ANOTHER = ("Whoever writes now is not the customer, or writes for another person. Code has told them that you can explain how things work in general, and that a person has to check their authorisation. "
               "If a topic says which documents prove it, tell them in one sentence. The conversation is being passed to a person and they are told so after your message: do not announce it.")
ANOTHER_COUNTRY = "They changed the country to {market}. What you said before was for another one: open the topics again, and answer their last question once more, for {market}."
BLANK = "[From the system] Your turn ended without any text, so they have read nothing. Write the answer to their last message now."
BEFORE = "This was of another country. Open the topic again."
IN = {"en", "in", "em", "au", "a", "à", "i"}       # what may go before the name of a country when it is the answer


class Busy(ValueError):
    """The assistant is still answering in this conversation."""


def choose_language(session, company, language):
    """`language`: the one the customer chose for the replies, None for the one they write in."""
    if language is SAME:
        return
    if language is not None and (not isinstance(language, str) or language not in company.languages["languages"]):
        raise ValueError("unknown language")
    session.language_fixed, session.language = language, language or session.language


def start(systems, customer=None, agent=None, case_id=None, verification="basic", language=SAME, kind="customer", speaks=None, test=False):
    """Opens a conversation and returns its id. `kind`: one of KINDS. Only a customer has data. `speaks`: the language of the page, until a visitor writes. `test`: nobody is really asking."""
    company, case = systems.company, systems.case(case_id) if case_id else None
    if kind != "customer" or case and case["customer"] is None:
        return _without_customer(systems, kind, customer, agent, case_id, case, language, speaks, test)
    customer = case["customer"] if case else customer
    person = systems.customer_things(customer).get("customer", {}).get(customer) if customer else None
    if not person or (agent and not systems.agent(agent)):
        raise ValueError("unknown customer or agent")
    session = Session(id=uuid.uuid4().hex, customer=customer, market=person["market"], agent=agent,
                      language=case["customer_language"] if case else company.info["markets"][person["market"]]["main"],
                      verification=case["verification"] if case else verification, unseen=[] if agent else attending.agreed(systems, customer))
    return _open(systems, session, case_id, language, test)


def _without_customer(systems, kind, customer, agent, case_id, case, language, speaks, test):
    """A visitor, a representative, or the human agent who has the case of one."""
    company = systems.company
    if case:
        if not agent or not systems.agent(agent):
            raise ValueError("unknown agent")
        session = Session(id=uuid.uuid4().hex, customer=None, market=case["market"] or systems.agent(agent)["market"], agent=agent, language=case["customer_language"], verification="none")
    else:
        if kind not in KINDS or customer or agent or "visitor" not in company.model["assistants"]:
            raise ValueError("nobody can come in like that")
        session = Session(id=uuid.uuid4().hex, customer=None, market=None, verification="none", kind=kind,
                          language=speaks if isinstance(speaks, str) and speaks in company.languages["languages"] else company.model["knowledge_language"])
    return _open(systems, session, case_id, language, test)


def _open(systems, session, case_id, language, test):
    company = systems.company
    choose_language(session, company, language)
    systems.db.run("insert into conversation (id, space, release, session, case_id, test) values (%s, %s, %s, %s, %s, %s)",
                   session.id, systems.space, company.release, as_jsonb(dataclasses.asdict(session)), case_id, test or systems.space != company.folder)      # a space of its own is that of an experiment
    return session.id


def checks_authorisation(company, market):
    """The team that looks at whether somebody may act for another person, or None."""
    own = teams(company.folder)
    team = own.get("representative") or own.get("unsure")
    return team if team in company.group(market, "visitor", "department") else None


def _at(db, key, companies, language):
    """A conversation of a customer or a visitor, for a button that does not wait for the assistant."""
    row = db.one("update conversation c set last_at = now(), forgotten = null from release r where r.id = c.release and c.id = %s returning c.*, r.company", key)
    if not row or row["session"].get("agent"):
        raise ValueError("this conversation does not exist")
    company = companies(row["company"], row["release"]) if companies else Company(db, row["company"], row["release"])
    systems, session = Systems(db, company, row["space"]), Session(**row["session"])
    choose_language(session, company, language)
    return company, systems, session, Gate(company, systems, session, {}, lambda kind, **what: systems.log(key, {"at": datetime.datetime.now().isoformat(timespec="seconds"), "kind": kind, **what}))


def _tells(systems, session, texts):
    """Writes down what a button has shown the customer. texts: [(origin, text)]"""
    for event in tracing.shown(systems.company, session.language, texts):
        systems.log(session.id, event)


def _pressed(systems, session, button):
    systems.log(session.id, {"at": hours.clock().isoformat(timespec="seconds"), "kind": "pressed", "button": button})


def urgent(db, key, team, happened, now, contact, browser, companies=None, language=SAME):
    """An urgent warning, such as a theft, from somebody who is not identified. Nothing is blocked and no model takes part: the team gets the case, with the telephone to call.
    `happened`: one of the options of `urgent` in languages.yaml. Returns None if there have been too many from the same browser."""
    company, systems, session, gate = _at(db, key, companies, language)
    options = {o["id"]: o for o in (company.languages.get("urgent") or {}).get("options", [])}
    if session.kind == "customer" or happened not in options:
        raise ValueError("this is not a warning that can be given here")
    number = systems.warn(browser, key)
    if number is None:
        return None
    _pressed(systems, session, "urgent")
    what = options[happened]["label"]["en"]
    case = package(company, session, team, "urgent_visitor", f"They pressed “Theft or fraud” without proving who they are. What happened: {what}. It is {'happening now' if now else 'not happening now'}. "
                   "The chat has blocked nothing.", escalation={"rule": None, "urgent": True})
    new, has = systems.pass_once(key, as_json([team, "urgent_visitor", None, None, "urgent"]), {**case, "contact": contact}, True)
    if not new:         # they already had one: it is not another warning, but the telephone may be
        db.run("delete from urgent_warning where id = %s", number)
        systems.leave_contact(key, contact)
        return {"to": has, "already": True, "texts": []}
    gate.tell("handover", case=new, to=team, reason="urgent_visitor")
    systems.leave_contact(key, contact)
    after = company.languages["urgent"]["after"]
    texts = [after.get(session.language) or after["en"], *gate.passed(team)]
    _tells(systems, session, [("approved_text", x) for x in texts])
    db.run("update conversation set aside = aside || %s where id = %s", as_jsonb([f"They warned of this with a button: {what}. The chat told them: {' '.join(texts)!r}."]), key)
    return {"to": team, "already": False, "texts": texts, "request": _shown(company, systems, session, new)}


def _shown(company, systems, session, id):
    """The card of a request, or None if it is no longer there."""
    if body := systems.waiting(session.id, id):
        return requests.card(company, systems, session, id, body, True)
    row = systems.db.one("select body from support_case where conversation = %s and id = %s", session.id, id)
    return row and requests.card(company, systems, session, id, row["body"], False)


def send_request(db, key, id, note=None, answers=None, companies=None, language=SAME):
    """The customer sends the request that they have in front of them, or says in which language they want to go on once somebody has it.
    `note`: what they want, if they wrote it again. `answers`: the language, or `translation`. Returns the team, and the number if it is theirs."""
    company, systems, session, gate = _at(db, key, companies, language)

    def change(body, waiting):
        if not waiting:      # sent before: only what was not asked then
            return body if body["language_chosen"] or answers is None else {**body, "language_chosen": requests.chosen(body, answers)}
        return {**body, "language_chosen": requests.chosen(body, answers), "customer_note": note if note and note != body["original_words"] else None}

    done = systems.send_case(key, id, change)
    if not done:
        raise ValueError("there is no such request")
    to = done["body"]["department"]
    if done["new"]:
        gate.tell("sent", case=id, to=to)
        _tells(systems, session, [("interface", gate.page_text("sent").replace("{number}", requests.number(id)))])
        by = systems.answer_by(id)
        told = f" The page has told them that they will be answered before {by['at']}: say no other time." if by else ""
        db.run("update conversation set aside = aside || %s where id = %s", as_jsonb([f"The customer sent the request to {to} with its button, and somebody has it now.{told}"]), key)
    return {"to": to, "number": requests.number(id) if done["mine"] else None, "contact": session.kind != "customer" and not systems.contact(key)}


def to_a_person(db, key, teams, asked=None, unsure=False, urgent=False, companies=None, language=SAME, manager=False):
    """The customer pressed the button to talk to a person. The model takes no part, and it does not wait for one that may be answering, or down.
    `teams`: those of settings.yaml, urgent and unsure. `asked`: the team that the customer picked. `manager`: they want to talk to whoever is in charge.
    Returns the approved texts and the team, or no team if they have to pick one, and the card of the request. What is not urgent waits until they send it."""
    company, systems, session, gate = _at(db, key, companies, language)
    who = session.kind
    if urgent and who != "customer":
        raise ValueError("without knowing who they are, an urgent warning needs a telephone")
    there, topics = company.group(session.market, session.assistant, "department"), company.group(session.market, session.assistant, "topic")
    known = {topics[t]["_dep"] for t in session.looked if t in topics}
    to = teams.get("urgent") if urgent else asked if asked else teams.get("unsure") if unsure else next(iter(known)) if len(known) == 1 else None
    if who == "representative" and not asked and not systems.had(key):
        to = checks_authorisation(company, session.market) or to
    if to is None and not urgent and not unsure:      # not known: whoever already has the conversation, or the customer says it
        has = db.one("select body->>'department' as department from support_case where conversation = %s and closed is null and body->>'reason' <> 'complaint' order by waiting, at desc limit 1", key)
        if not has:
            return {"to": None, "texts": []}
        to = has["department"]
    if to not in there:
        raise ValueError("there is no such team")
    _pressed(systems, session, "urgent" if urgent else "manager" if manager else "person")
    reason, writer = "representative" if who == "representative" else "customer_asks", {"customer": "The customer", "visitor": "Somebody who has not signed in", "representative": "Somebody who writes for another person"}[who]
    about = ", ".join(topics[t]["name"] for t in session.looked if t in topics)
    case = package(company, session, to, reason, f"{writer} pressed " + ("“Theft or fraud”" if urgent else "the button to talk to a person") + "." + (" They want to talk to a manager." if manager else "") + " Nobody has summed up the conversation."
                   + (f" The chat had looked at: {about}." if about else ""), escalation={"rule": None, "urgent": True} if urgent else None)
    same = as_json([to, reason, None, None, "urgent" if urgent else None])
    if not urgent and who != "representative":
        case["explained"] = (systems.last_reply(key, session.cut) or {}).get("reply")
        new, has = systems.prepare_once(key, same, case)
        if not new:
            return {"to": has, "already": True, "texts": []}
        gate.tell("handover", case=new, to=to, reason=reason, waiting=True)
        db.run("update conversation set aside = aside || %s where id = %s", as_jsonb([{"says": f"The customer asked for a person with a button, and has a request for {to} on their screen. It is sent when they press its button."}]), key)
        return {"to": to, "already": False, "texts": [], "request": _shown(company, systems, session, new)}
    new, has = systems.pass_once(key, same, case, urgent)
    if not new:
        return {"to": has, "already": True, "texts": []}
    gate.tell("handover", case=new, to=to, reason=reason)
    texts = gate.passed(to)
    _tells(systems, session, [("approved_text", x) for x in texts])
    db.run("update conversation set aside = aside || %s where id = %s", as_jsonb([f"The customer asked for a person with a button, and the chat told them: {' '.join(texts)!r}."]), key)
    return {"to": to, "already": False, "texts": texts, "request": _shown(company, systems, session, new)}


def complain(db, key, text=None, companies=None, language=SAME, most=4000, answers=None):
    """Without a text, what is proposed for the complaint and what may be promised. With it, the complaint is made, letter for letter. No model takes part."""
    company, systems, session, gate = _at(db, key, companies, language)
    if session.kind != "customer":
        raise ValueError("only the customer can complain here")
    if text is None:
        return {"text": complaints.proposal(db, key, session, most), "language": session.language, "languages": complaints.ways(company, session), **complaints.shown(complaints.terms(company, session.market, complaints.about(db, company, session), hours.clock()))}
    done = complaints.file(db, company, systems, session, text, answers=answers)
    _pressed(systems, session, "complaint")
    _tells(systems, session, [("interface", gate.page_text("complaint_number").replace("{number}", done["number"]))])
    return done


class Conversation:
    """One turn of a conversation: use it with `with`. Meanwhile nobody else can answer in it."""

    def __init__(self, db, key, model=None, companies=None, notice=notice, language=SAME, opened=None, stopped=None):
        """`stopped`: whether what is stopped counts, as in Systems. `opened`: a topic that the assistant finds already open in the first turn. Only the tests that look for where a failure broke use it."""
        self.db, self.key, self.model, self.companies, self.notice, self.language, self.opened = db, key, model, companies, notice, language, opened
        self.stopped = stopped

    def __enter__(self):
        row = self.db.one("""update conversation c set busy_until = now() + interval '5 minutes', last_at = now(), forgotten = null from release r
            where c.id = %s and r.id = c.release and (busy_until is null or busy_until < now()) returning c.*, r.company""", self.key)
        if not row:
            raise Busy("this conversation does not exist, or is still answering")
        try:
            company = self.companies(row["company"], row["release"]) if self.companies else Company(self.db, row["company"], row["release"])
            self.systems = Systems(self.db, company, row["space"], self.stopped)
            self.stops = self.systems.stops()      # once in each turn. What an action needs is looked up again when it is decided
            self.session, self.pending, self.trace = Session(**row["session"]), row["pending"], []
            choose_language(self.session, company, self.language)
            mine = self.session.kind != "representative"        # what was changed is only told to the customer
            # Somebody was called with the button meanwhile, or it is known at last how a change ended: {"says": ...}. With "everybody", whoever writes has read it, and with "free", nobody has the case any more
            for x in row["aside"][self.session.heard:]:
                note = x if isinstance(x, dict) else {"says": x, "everybody": True, "handed": True}
                if mine or note.get("everybody"):
                    self.session.unseen = [*self.session.unseen, note["says"]]
                if note.get("free"):
                    self.session = dataclasses.replace(self.session, **copy.deepcopy(attending.FREE))
                self.session.handed = self.session.handed or bool(note.get("handed"))
            self.session.heard = len(row["aside"])
            self.case = self.systems.case(row["case_id"]) if row["case_id"] else None
            self._build(company)
            self.gate.told, self.gate.asked = (self.pending or {}).get("told", {}), (self.pending or {}).get("reason", {}).get("number", 0)
        except BaseException:
            self.__exit__()
            raise
        return self

    def _build(self, company):
        """The agent with what this session may see and do. Again, if that changes in the middle of a turn. What it had read and is stopped now is taken out before anybody uses it."""
        company = stops.Stopped(getattr(company, "whole", company), self.stops)
        self.agent, self.gate = build(company, self.systems, self.session, self.tell, self.model or make_model(), self.case)
        company.scrub(self.agent.messages, self.session.market, self.session.assistant)
        if self.session.assistant == "customer":
            self.gate.after = {complaints.ACTION: self._complained}

    def _complained(self, parameters):
        """The assistant opened the complaint, with the words that the customer read on the card and confirmed. It is one like those of the button."""
        text = next((x for x in parameters.values() if isinstance(x, str)), "")
        done = complaints.file(self.db, self.gate.company, self.systems, self.session, text, act=False)
        return self.gate.page_text("complaint_number").replace("{number}", done["number"])

    def __exit__(self, *_):
        self.db.run("update conversation set busy_until = null, last_at = now() where id = %s", self.key)

    def tell(self, kind, **what):
        event = {"at": datetime.datetime.now().isoformat(timespec="seconds"), "kind": kind, **what}
        self.trace.append({k: v for k, v in event.items() if k not in ("steps", "pieces", "release")})      # they are read in the trace of the conversation
        self.systems.log(self.key, event)

    def send(self, text):
        """A message from the person. If a question was waiting, writing something else means it is not confirmed."""
        text = text if self.session.agent else hide(text)
        if self._waits_country() and (market := self._named(text)):
            return self.choose(market)
        self.session.last_words = text
        first, summary, someone = [], "", False
        if not self.session.agent:
            self.systems.log(self.key, {"at": hours.clock().isoformat(timespec="seconds"), "kind": "said", "text": text})
            seen = self.notice(self.gate.company, self.model or make_model(), text, self._earlier())
            self.gate.use_language(seen["language"])
            rules, summary = self.gate.company.cards["escalation"], seen["case_in_english"]
            signals = [s for s in dict.fromkeys(seen["signals"]) if "signal" in rules.get(s, {}) or s in self.gate.company.model.get("signals", {})]
            for s in signals:
                self.session.signals[s] = self.session.signals.get(s, 0) + 1
            if signals:
                self.tell("signals", signals=signals)
            someone = ON_BEHALF in signals and self.session.kind != "representative"
            if someone:                                 # before anything else is read or said
                self._for_another()
                first = [self.gate.page_text("on_behalf")]
            rule = self._escalate("pass", summary)      # before the agent, so before any action
            if rule and "say_first" in rule:            # what is said here is not left to the model
                first = [self.gate.text(rule["say_first"])]
                self.session.unseen.append(f"The customer wrote: {text!r}.")
                return self._result(first, "")
            if someone:
                self.session.unseen.append(FOR_ANOTHER)
                if not rule:
                    self._pass_representative(summary)
            elif rule:
                self.session.unseen.append("The conversation is being passed to a person and the customer is told so after your message. Do not announce it.")
        return self._run({"confirmed": False, "said": text} if self.pending else text, summary, first=first)

    # ---- Who is not identified

    def _waits_country(self):
        return bool(self.pending) and self.pending["reason"]["kind"] == "country"

    def _named(self, text):
        """The country, if the message is only its name in any language. Anything longer is for the assistant, and the buttons are still there."""
        words = re.sub(r"[^\w\s-]", " ", text).lower().split()
        said = {" ".join(words), " ".join(words[1:]) if len(words) > 1 and words[0] in IN else ""}
        names = {m: {n.lower() for n in by.values()} for m, by in (self.gate.company.languages.get("markets") or {}).items()}
        found = [m for m, called in names.items() if said & called and m in self.gate.company.info["markets"]]
        return found[0] if len(found) == 1 else None

    def choose(self, market):
        """A visitor says in which country, or changes it. What was waiting for it goes on, and what was said for another one is answered again."""
        s, company = self.session, self.gate.company
        if s.agent or s.customer or not isinstance(market, str) or market not in company.info["markets"]:
            raise ValueError("the country cannot be chosen here")
        before, waiting = s.market, self._waits_country()
        if market == before:
            return self._result([], "")
        s.market = market
        self.tell("country", market=market)
        if before:
            s.opened, s.looked = [], []
        self._build(company)
        if waiting:
            return self._run({"market": market})
        if before and self.agent.messages:
            self._forget_topics()
            s.unseen.append(ANOTHER_COUNTRY.format(market=company.info["markets"][market]["name"]))
            return self._run(None)
        return self._result([], "")

    def _forget_topics(self):
        """What the topics said in another country is taken out of the conversation, so that the model cannot answer with it."""
        opened = {b["toolUse"]["toolUseId"] for m in self.agent.messages for b in m["content"] if b.get("toolUse", {}).get("name") in ("open_topic", "find_topics")}
        for m in self.agent.messages:
            for b in m["content"]:
                if b.get("toolResult", {}).get("toolUseId") in opened:
                    b["toolResult"]["content"] = [{"text": BEFORE}]

    def _for_another(self):
        """From here on, nobody is identified. If it was a customer's session, what was said and read in it is put away: the assistant cannot tell what it does not have."""
        s = self.session
        if s.customer:
            self.pending, s.unseen, s.opened, s.looked, s.cut = None, [], [], [], self.systems.last_event(self.key)
        self.systems.forget_waiting(self.key)       # nor can they send what the customer was going to
        s.kind, s.verification = "representative", "none"
        self._save()
        if s.customer:
            self.db.run("delete from snapshot where starts_with(key, %s)", f"session/{self.key}/")
        self._build(self.gate.company)
        self.gate.told = (self.pending or {}).get("told", {})

    def _pass_representative(self, summary):
        if team := checks_authorisation(self.gate.company, self.session.market):
            self.tell("escalation", rule=ON_BEHALF, how="pass", to=team)
            self.gate.hand_over(team, "representative", summary or f"Somebody writes for another person. Last message: {self.session.last_words}")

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
        elif not self.session.agent:
            _pressed(self.systems, self.session, "change" if change is not None else "yes" if yes else "no")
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
            value = hide(value) if isinstance(value, str) else value
            good = isinstance(value, str) and "\0" not in value and 0 < len(value.strip()) <= 1000
        if not good:
            raise ValueError("that is not a value for it")
        return {name: value.strip() if isinstance(value, str) else value}

    def simpler(self):
        """The last reply again, in easier words. It rests on the same pieces."""
        last = self.systems.last_reply(self.key, self.session.cut)
        if self.session.agent or self.pending or not last:
            raise ValueError("there is no reply to say again")
        _pressed(self.systems, self.session, "simpler")
        if stop := self.gate.company.under(self.session.market, self.session.assistant, last):      # it cannot be said again in any words
            self.gate.hand_over(stop["department"], "stopped", "They asked to have the last reply said more simply.", stop=stop)
            return self._result([], "")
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
        to = self._who_takes(rule) if how == "pass" else rule["hands_over_to"]
        self.tell("escalation", rule=found[0], how=how, to=to)
        if how == "offer":
            s.offered.append(found[0])
            self.gate.notices.append(self.gate.text("offer_person"))
        else:
            s.escalated.append(found[0])
            self.gate.hand_over(to, "escalation", summary or f"{rule['name']}. Last message: {s.last_words}",
                                escalation={"rule": found[0], "urgent": bool(rule.get("urgent"))})
        return rule

    def _who_takes(self, rule):
        """The team of the rule. If it is urgent and nobody is there now, the one that the rule says for that, or any that surely has somebody."""
        s, company, to = self.session, self.gate.company, rule["hands_over_to"]
        if not rule.get("urgent"):
            return to
        there = hours.there(company, s.market, hours.clock()) if s.market else [d for d in company.cards["department"] if hours.when(company, d, None, hours.clock())["open"]]
        if to in there or not there:
            return to
        return rule["if_closed"] if rule.get("if_closed") in there else there[0]

    def _count(self):
        """At the end of a turn: was this another request without a solution?"""
        if self.gate.done:
            self.session.counters["unresolved"] = 0
        elif self.gate.denied:
            self.session.counters["unresolved"] += 1

    def _save(self):
        self.db.run("update conversation set session = %s, pending = %s where id = %s",
                    as_jsonb(dataclasses.asdict(self.session)), as_jsonb(self.pending) if self.pending else None, self.key)

    def _run(self, given, summary="", same=None, first=()):
        begin, escalated = len(self.agent.messages), len(self.gate.notices) > 0
        if self.pending:    # forgotten first: if the model fails now, the next message starts afresh
            self.gate.waited = (self.pending["id"], given)
            given, self.pending = [{"interruptResponse": {"interruptId": self.pending["id"], "response": given}}], None
        elif self.session.unseen:
            given, self.session.unseen = [{"text": f"[From the system] {' '.join(self.session.unseen)}"}, *([{"text": given}] if given else [])], []
        if self.opened and not self.agent.messages:
            given = self._already_open(given)
        self._save()
        try:
            result = self.agent(given)
            if self._blank(result, begin, first):       # some models say their sources first, and end without the answer
                result = self.agent(BLANK)
                if self._blank(result, begin, first):
                    raise RuntimeError("the model ended twice without writing an answer")
        except Exception as error:
            if not escalated and not self.gate.results and not self.gate.requests:
                raise
            self.tell("error", error=str(error))    # the customer still has to know that a person is coming, or how what they confirmed ended
            return self._result([*first], "")
        if result.stop_reason == "interrupt":   # tools run one after another, so there is never more than one question
            self.pending = {"id": result.interrupts[0].id, "reason": result.interrupts[0].reason, "told": self.gate.told}
        elif not self.session.agent:
            self._count()
            if not self._escalate("pass", summary) and not self.gate.notices and not self.gate.requests:
                self._escalate("offer")
        return self._result([*first], "\n\n".join(self._texts(begin)), same, asks=True)

    def _texts(self, begin):
        """What the model has written since that message."""
        return [b["text"].strip() for m in self.agent.messages[begin:] if m["role"] == "assistant" for b in m["content"] if b.get("text", "").strip()]

    def _blank(self, result, begin, first):
        """Whether the turn has ended and they would read nothing: no answer, no question and no text of code."""
        return not (result.stop_reason == "interrupt" or first or self.gate.results or self.gate.notices or self._texts(begin))

    def _already_open(self, given):
        """The first message followed by a call to open_topic with its answer, as if the model had chosen that topic."""
        found, use = opening(self.gate.company, self.session, self.tell, self.opened, given=True), {"toolUseId": "opened-before", "name": "open_topic", "input": {"topic": self.opened}}
        return [{"role": "user", "content": given if isinstance(given, list) else [{"text": given}]}, {"role": "assistant", "content": [{"toolUse": use}]},
                {"role": "user", "content": [{"toolResult": {"toolUseId": use["toolUseId"], "status": "success", "content": [{"text": as_json(found)}]}}]}]

    def _result(self, first, reply, same=None, asks=False):
        notices, self.gate.notices = [n for n in self.gate.notices if n], []
        results, self.gate.results = self.gate.results, []
        made, self.gate.requests = self.gate.requests, []
        trace, self.trace = self.trace, []
        checking = self.session.kind == "customer" and self.systems.checking(self.key)
        if reply and any(r["state"] != "done" for r in results):      # nothing changed, or it is not known: the model could still write that it did
            self.session.unseen.append("Your last message was not shown. They only read what code told them.")
            reply = ""
        elif reply and checking and not results and (text := self.gate.words().fixed("still_checking")):      # whatever it says, they are reminded that it is not known
            results = [{"state": "unknown", "text": text, "at": None, "card": None}]
        if first or notices:
            self.session.unseen.append(f"After that, the chat told the customer: {' '.join([*first, *notices])!r}.")
        if waits := [e["to"] for e in trace if e["kind"] == "handover" and e.get("waiting")]:
            self.session.unseen.append(f"They have a request for {', '.join(waits)} on their screen. Nobody has it until they press its button.")
        looked = list(dict.fromkeys(e["topic"] for e in trace if e["kind"] == "topic" and e["cards"]))
        used = next((e["used"] for e in reversed(trace) if e["kind"] == "sources"), []) if reply else []
        if same and not used:
            used, looked = same["used"], same["looked"]
        self.session.looked = looked or self.session.looked
        self._save()
        result = {"first": first, "results": results, "checking": checking, "reply": reply, "notices": notices, "question": self.pending["reason"] if self.pending and (asks or not first) else None, "requests": []}
        if self.session.agent:
            company, s = self.gate.company, self.session
            stop = self.gate.met or company.met(s.market, s.assistant, s.looked)
            return {**result, "verification": s.verification, "trace": trace, "stopped": stop and {"kind": stop["kind"], "id": stop["card"], "says": stops.notice(stop)}}
        about = {"used": used, "looked": looked, "language": self.session.language, "market": self.session.market}       # kept with the reply, so that a report about it says what it rested on
        message = self.systems.log(self.key, {"kind": "reply", "first": first, "results": results, "reply": reply, "notices": notices, "question": result["question"] and result["question"]["kind"], **about})
        question, own = result["question"], (self.gate.company.languages.get("interface_texts") or {}).get("on_behalf", {}).values()
        _tells(self.systems, self.session, [*(("interface" if x in own else "approved_text", x) for x in first), *(("approved_text", r["text"]) for r in results), ("model", reply), *(("approved_text", n) for n in notices),
                                            *([("interface" if question["kind"] == "country" else "approved_text", question["text"])] if question else [])])
        for id in made:
            self.systems.explain(self.key, id, reply or " ".join(r["text"] for r in results) or (self.systems.last_reply(self.key, self.session.cut) or {}).get("reply"))
        result["requests"] = [x for x in (_shown(self.gate.company, self.systems, self.session, id) for id in made) if x]
        disagrees = any(e["kind"] == "signals" and "disagrees" in e["signals"] or e["kind"] == "decision" and e["result"] == "denied" and e["rule"] not in OWN for e in trace)
        result["options"] = disagrees and self.session.kind == "customer" and not result["question"]
        return {**result, **about, "message": message, "kind": self.session.kind, "contact": self.session.kind != "customer" and self.session.handed and not self.systems.contact(self.key), "verification": self.session.verification, "trace": trace}
