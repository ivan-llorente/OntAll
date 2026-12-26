"""The part that decides. A Strands hook stops every action before it runs and asks the gate, which is plain code."""
import dataclasses
import math
import re

from strands.hooks import BeforeModelCallEvent, BeforeToolCallEvent, HookProvider

from . import autonomy, changes, stops
from .knowledge import as_json, check
from .loading import teams
from .systems import STILL, Refused

NUMBERS = {"amount", "number"}
CHANGED = {"result": "denied", "rule": "changed", "say": "It has changed meanwhile, so nothing was done.", "department": None}
NEEDS_COUNTRY = "The country is needed."
STOPPED = {"customer": "This cannot be done now, for anybody.", "agent": f"{stops.AGENTS}. This action is stopped now, so it does not run for anybody."}
WITHDRAWN = ("stopped", "not_available", "autonomy")      # what somebody of the company may decide while a question to the customer is waiting
CLOSED = "This cannot be done from this chat."      # a rule that is not for OntAll Assistant decided it: neither what it says nor its name is told
OWN = ("still_checking", "changed")       # refusals that say nothing about the request, so they do not count as one more without a solution


@dataclasses.dataclass
class Session:
    """What the application knows. The model can neither read nor change it."""
    id: str
    customer: str | None          # None: nobody has signed in
    market: str | None            # None: a visitor who has not said in which country
    language: str
    verification: str = "basic"   # none, basic (they have signed in) or strong
    agent: str | None = None      # the human agent, when the assistant is theirs
    last_words: str = ""
    counters: dict = dataclasses.field(default_factory=lambda: {"unresolved": 0, "failed_verifications": 0})
    signals: dict = dataclasses.field(default_factory=dict)       # messages in which each signal was seen
    offered: list = dataclasses.field(default_factory=list)       # rules that already offered a person
    escalated: list = dataclasses.field(default_factory=list)     # rules that already passed the conversation to one
    handed: bool = False                                          # somebody already has a case, for whatever reason
    unseen: list = dataclasses.field(default_factory=list)        # what was said without the agent, to tell it next time
    heard: int = 0                                                # how many of the sentences in conversation.aside have gone to `unseen`
    language_fixed: str | None = None                             # the one the customer chose. Without it, replies follow the one they write in
    opened: list = dataclasses.field(default_factory=list)        # every topic opened in the conversation
    looked: list = dataclasses.field(default_factory=list)        # those of the last message that opened any
    kind: str = "customer"        # or visitor, or representative: somebody who writes for another person. If they came in as a customer, `customer` is still that one
    cut: int = 0                  # the last event of when the customer was the one writing. Nothing of before is said again

    @property
    def assistant(self):
        return "agent" if self.agent else "customer" if self.kind == "customer" else "visitor"


def finite(value):
    return None if isinstance(value, float) and not math.isfinite(value) else value


def with_values(words, parameters):
    """The model words the confirmation, so code makes sure that the values that will really be used are in it."""
    def digits(text):
        return re.sub(r"(?<=\d)[.,\s\u00a0\u202f'](?=\d{3}(?!\d))", "", text).replace(",", ".")

    def there(value):
        if isinstance(value, str):
            return value.lower() in words.lower()
        if not isinstance(value, (int, float)):
            return True     # missing or of the wrong type: the gate answers needs_data
        return any(float(n) == value for n in re.findall(r"\d+(?:\.\d+)?", digits(words)))

    missing = [str(v) for v in parameters.values() if not there(v)]
    return f"{words} ({', '.join(missing)})" if missing else words


def failed(check_, left=None, op=None, right=None):
    """A check of the application that decided by itself, as gate_steps() writes the others."""
    return {"check": check_, "left": left, "op": op, "right": right, "holds": False}


def with_the_rest(model, state, case, action, steps):
    """The values of the checks that were not reached, too. With them it can be said later what another rule would have decided (desk/replaying.py). They are those of the same rules, never who the customer is."""
    places = {action["target"]: state[action["target"]][case["target"]], "customer": state["customer"][case["customer"]], "parameter": case["parameter"], "conversation": {k: case[k] for k in model["conversation"] if k != "customer"},
              **({"agent": state["agent"][case["agent"]]} if "agent" in case else {})}
    for s in steps:
        if s["holds"] is None and s["check"] in ("condition", "policy", "verification", "level", "second_signature"):
            names = [f"agent.{k}" for k in ("department", "market") if "agent" in places] if s["check"] == "level" else [x for x in (s["left"], s["right"]) if check.is_datum(x, places)]
            s["values"] = {x: v for x in names if (v := places[x.split(".", 1)[0]].get(x.split(".", 1)[1])) is not None}


def decide(company, state, session, action, target, parameters, confirmed):
    """Asks check.py's gate and adds what may be said about the result. `steps`: what was checked, in order."""
    if target not in state.get(action["target"], {}):
        return {"result": "denied", "rule": "ownership", "say": "You can only help with this customer's own products.", "department": None, "steps": [failed("ownership", f"{action['target']}.owner", "=", "customer")]}
    case = {"action": action["id"], "target": target, "customer": session.customer, "parameter": parameters, "confirmed": confirmed,
            "verification": session.verification, "language": session.language, **({"agent": session.agent, "exception": state.get("exception"), "signed": state.get("signed")} if session.agent else {}), **({"stopped": bool(state["stop"])} if "stop" in state else {}),
            **({"autonomy": autonomy.of(state["autonomy"], session.customer, action["id"], session.market)} if "autonomy" in state else {})}
    steps = []
    try:
        result, rule, department, _ = check.gate_steps(company.model, company.cards, state, case, steps)
    except (KeyError, TypeError):   # a datum the rules need is not there: never act on a guess
        broken = next((s for s in steps if s["holds"] is None and not s.get("waits")), None)
        if broken:
            broken.update(holds=False, unknown=True)
        return {"result": "denied", "rule": "missing_data", "say": "This cannot be checked right now, so it cannot be done from here.", "department": None, "steps": steps}
    with_the_rest(company.model, state, case, action, steps)
    if rule in company.cards["policy"]:
        say = company.group(session.market, session.assistant, "policy").get(rule, {}).get("if_fails", CLOSED)
        if not session.agent and (stop := stops.of(company.stops, "policy", rule, session.market)):      # its review date has passed: it is still met or not, but what it says is not told
            return {"result": result, "rule": rule, "say": stops.NOT_SURE, "department": stop["department"], "steps": steps, "stop": stop}
    elif result == "needs_data":
        say = f"Nothing is done yet. Ask the customer for this and nothing else: {rule.replace('_', ' ')}."
    elif rule == "stopped":
        say, department = STOPPED["agent" if session.agent else "customer"], None if session.agent else department      # an agent already has the case
    elif rule.startswith("condition"):
        say = action["say_if_not"]
    else:
        say = {"ownership": "You can only help with this customer's own products.",
               "not_in_market": "This is not offered in the customer's country.", "not_available": "This is not available in the customer's country."}.get(rule) or {
               "needs_second_signature": "Nothing is done yet. It needs the signature of a second person, and that is asked for in the page of the case.",
               "to_the_app": "It is prepared. The customer has to sign it in the app.",
               "to_a_person": "A person has to do this."}.get(result, CLOSED)
    return {"result": result, "rule": rule, "say": say, "department": department, "steps": steps}


def with_own(d, steps):
    """What was checked, with what the application decided by itself after the gate, or instead of it."""
    return [*steps, failed(d["rule"])] if d["rule"] in ("escalated", *OWN) else steps


def package(company, session, department, reason, summary, attempt=None, target=None, said=(), escalation=None):
    """What the human agent receives. Code fills everything except the English summary."""
    markets = company.info["markets"]
    spoken = list(dict.fromkeys(x for m in ([session.market] if session.market else markets) for x in markets[m]["human_languages"]))
    procedures = company.group(session.market, "agent", "procedure")
    return {"customer": session.customer, "contact": None, "market": session.market, "customer_language": session.language,
            "human_language": session.language if session.language in spoken else [*spoken, "translation"],
            "language_chosen": None, "customer_note": None, "explained": None, "complaint": None,
            "verification": session.verification, "original_words": session.last_words, "target": target, "reason": reason, "escalation": escalation,
            "attempt": attempt, "already_said": list(said), "department": department,
            "procedures": [k for k, p in procedures.items() if p["_dep"] == department], "summary_en": summary}


class Gate(HookProvider):
    def __init__(self, company, systems, session, actions, tell):
        self.company, self.systems, self.session, self.actions, self.tell = company, systems, session, actions, tell
        self.permits, self.notices, self.told, self.denied, self.done = {}, [], {}, False, False
        self.refused = -1         # how long the conversation was when they wrote something else instead of the country
        self.results, self.just, self.asked = [], "", 0      # what code says of how each action ended, the last of them, and which of the questions about one action is being answered
        self.requests, self.after = [], {}       # the cases of this turn that the customer has to see, and what else has to be done after an action: {id: function}, which may add a sentence
        self.met = None           # the stop of something that was read in this turn
        self.waited = (None, {})  # the question that was waiting when the turn began, and what they answered
        self.words = lambda: changes.Words(company, "en" if session.agent else session.language)

    def register_hooks(self, registry, **kwargs):
        registry.add_callback(BeforeToolCallEvent, self.before)
        registry.add_callback(BeforeModelCallEvent, self.take_out)

    def take_out(self, event):
        """What a tool had read before the conversation stopped to ask something arrives now, and it may be stopped since."""
        if self.company.stops:
            self.company.scrub(event.agent.messages, self.session.market, self.session.assistant)

    def text(self, name, **blanks):
        texts = self.company.languages["approved_texts"].get(name)
        if not texts:
            return ""
        text = texts.get(self.session.language) or texts["en"]
        for blank, value in blanks.items():
            text = text.replace("{" + blank + "}", value)
        return text

    def page_text(self, name):
        """One of the texts of the customer's page, when it is the server that has to say it."""
        texts = self.company.languages["interface_texts"][name]
        return texts.get(self.session.language) or texts["en"]

    def country(self, event):
        """A visitor's topic that is not the same in every country is not opened until they say which one. Code asks: the language they write in never decides it."""
        topic = event.tool_use["input"].get("topic") if isinstance(event.tool_use["input"], dict) else None
        if not isinstance(topic, str) or not self.company.depends_on_country(self.session.assistant, topic):
            return
        key = f"{self.session.id}:{event.tool_use['toolUseId']}"
        if self.told.get(key) != topic:
            self.tell("country", topic=topic)
            self.told[key] = topic
        said, at = {}, len(event.agent.messages)
        if self.refused != at:       # with two topics at once, it is asked only once
            said = event.interrupt("country", reason={"kind": "country", "action": None, "text": self.page_text("which_country"), "card": None})
            self.refused = at
        event.cancel_tool = f"{NEEDS_COUNTRY} They have not said which one. " + (f"Instead they wrote: {said['said']!r}. Answer that." if said.get("said") else "")

    def before(self, event):
        if event.tool_use["name"] == "open_topic" and not self.session.market:
            return self.country(event)
        action = self.actions.get(event.tool_use["name"])
        if not action:
            return
        given, key = event.tool_use["input"], f"{self.session.id}:{event.tool_use['toolUseId']}"
        given = given if isinstance(given, dict) else {}
        target, parameters = str(given.get("target", "")), {p: finite(given.get(p)) for p in action["parameters"]}
        self.use_language(given.get("language"))
        in_words, confirmed, seen, note, questions = str(given.get("in_customer_words") or action["name"]), False, None, "", 0
        while True:    # the state is read again every time: it may have changed while the customer was thinking
            what, state = {"action": action["id"], "target": target, "parameters": parameters}, self.systems.state(self.session, action, target)
            self.met = self.met or state.get("stop") if self.session.agent else self.met
            thing, words = state[action["target"]].get(target) or {}, self.words()
            d = self.taken_over(action) or decide(self.company, state, self.session, action, target, parameters, confirmed)
            steps = d.get("steps", [])
            if d["result"] not in ("denied", "to_a_person") and self.systems.not_known(action["id"], target, self.session.agent):
                d = STILL
            decision = {**what, "result": d["result"], "rule": d["rule"], "to": d["department"]}
            if self.told.get(key) != decision:    # after a pause Strands calls this again from the top
                self.tell("decision", **decision, steps=with_own(d, steps))
                self.told[key] = decision
            if d["rule"] in WITHDRAWN and (answer := self.answered(event)) and not self.session.agent:      # somebody stopped it, or took it from the chat, while the question was waiting
                if answer.get("confirmed") is not True and "change" not in answer:
                    return self.not_wanted(event, d, words, action, thing, answer, "not_proved" if answer.get("failed") or answer.get("silent") else "not_wanted", f"The customer did not confirm. {self.said(answer)}")
                self.ended("none", words.fixed("not_done"))
            if d["result"] == "allowed":
                self.permits[event.tool_use["toolUseId"]] = (key, target, parameters, seen)
                return
            if d["result"] == "needs_verification":
                # event.interrupt stops the agent here; when the application resumes it, it returns the answer.
                answer = event.interrupt("verify", reason={**what, "kind": "verify", "text": self.asks_identity(words, action, thing, parameters), "card": None})
                if self.session.verification != "strong":
                    return self.not_wanted(event, d, words, action, thing, answer, "not_proved" if answer.get("failed") or answer.get("silent") else "not_wanted",
                                           f"The customer did not verify their identity. {self.said(answer)}")
            elif d["result"] == "needs_confirmation":
                questions += 1
                now = thing.get(action.get("shows", {}).get("now"))
                answer = event.interrupt("confirm" if questions == 1 else f"confirm-{questions}", reason=self.asks_yes(words, what, action, thing, parameters, in_words, note, now, questions))
                note = ""
                if "change" in answer:                                  # another value: it goes through the whole gate, and is asked again
                    parameters = {**parameters, **answer["change"]}
                elif questions < self.asked:                            # it was already asked again after this one, and only the last answer counts
                    continue
                elif answer.get("confirmed") is not True:
                    return self.not_wanted(event, d, words, action, thing, answer, "not_wanted", f"The customer did not confirm. {self.said(answer)}")
                elif answer.get("seen") != now:                         # what they said yes to is no longer how things are
                    note = words.fixed("it_changed", now=words.now(action, thing)) if changes.known(self.company, action) else ""
                else:
                    confirmed, seen = True, now
            else:
                break
        if d["result"] == "to_the_app":
            self.systems.to_sign(key, action, target, parameters)
            if changes.known(self.company, action):
                self.ended("to_sign", words.fixed("to_sign"), card={**self.card(words, action, target, thing, parameters), "go": "", "change": None})
        if d is STILL:
            self.ended("unknown", words.fixed("still_checking"))
        if d["department"]:
            reason = "policy" if d["rule"] in self.company.cards["policy"] else d["rule"] if d["rule"] in ("not_in_market", "stopped", "not_available") else "reserved_action"
            attempt = {"action": action["id"], "result": d["result"], "rule": d["rule"]}
            self.hand_over(d["department"], reason, str(given.get("case_in_english") or ""), attempt, target, [d["say"]], stop=d.get("stop") or state.get("stop"))
            if d["rule"] == "autonomy" and state["autonomy"]["state"] == "shadow":
                self.systems.propose(self.session, action, target, parameters)
        self.denied = self.denied or d["result"] == "denied" and not d["department"] and d["rule"] not in ("escalated", *OWN)
        self.stop(event, d, d["say"])

    def answered(self, event):
        """What they answered to the question about this action that was waiting when the turn began, or nothing."""
        id, answer = self.waited
        return answer if id and f":{event.tool_use['toolUseId']}:" in id else None

    def stopped(self, reason):
        """The stop because of which the assistant passes the case, or nothing: something that it could not read, now or, if it did not find an answer, the last time that it opened a topic."""
        if self.session.agent or not self.company.stops:
            return None
        return self.met or (self.company.met(self.session.market, self.session.assistant, self.session.looked) if reason == "no_answer" else None)

    def card(self, words, action, target, thing, parameters, note=""):
        if not changes.known(self.company, action):
            return None
        return changes.card(words, action, target, thing, parameters, self.company.model["levels"][action["level"]]["verification"] == "strong", note)

    def asks_identity(self, words, action, thing, parameters):
        if self.session.agent:
            return "Has the customer proved who they are?"
        return changes.known(self.company, action) and words.fixed("app_notice", change=changes.summed(words, action, thing, parameters)) or self.text("verify")

    def asks_yes(self, words, what, action, thing, parameters, in_words, note, now, number):
        """The question with the card that code writes. Without one, the model words the action and code makes sure that its values are there."""
        card = self.card(words, action, what["target"], thing, parameters, note)
        shown = changes.summed(words, action, thing, parameters) if card else with_values(in_words, parameters)
        text = f"Has the customer confirmed this? {shown}" if self.session.agent else self.text("confirm", action=shown)
        return {**what, "kind": "confirm", "text": f"{note} {text}".strip(), "card": card, "seen": now, "number": number}

    def not_wanted(self, event, d, words, action, thing, answer, text, say):
        """Nothing is done. If they pressed a button, code says so. If they wrote something else, the model answers that."""
        if not answer.get("said"):
            text = words.fixed(text)
            self.ended("none", text and " ".join(x for x in (text, changes.is_now(words, action, thing, thing.get(action.get("shows", {}).get("now")))) if x))
        self.stop(event, d, say)

    def ended(self, state, text, at=None, card=None):
        """What code tells of an action. It goes before anything that the model writes."""
        if text:
            self.results.append({"state": state, "text": text, "at": at, "card": card})
            self.just = text

    def taken_over(self, action):
        """Once a rule has passed the conversation to a person, the chat only does what that rule still allows."""
        rules = [self.company.cards["escalation"][r] for r in self.session.escalated]
        if rules and not all(action["id"] in r.get("still_allows", []) for r in rules):
            return {"result": "denied", "rule": "escalated", "say": "A person is taking care of this now, so it cannot be done from this chat.", "department": None}

    @staticmethod
    def said(answer):
        return f"Instead they wrote: {answer['said']!r}. Answer that." if answer.get("said") else "Do not insist."

    def stop(self, event, d, say):
        event.cancel_tool = as_json({"done": False, "decision": d["result"], "tell_the_customer": say, "passed_to": d["department"], **self.already()})

    def already(self):
        """For the model to know what they have just read."""
        told, self.just = self.just, ""
        return {"already_told": told} if told else {}

    def use_language(self, language):
        if not self.session.language_fixed and language in self.company.languages["languages"]:
            self.session.language = language

    def carry_out(self, action, use_id):
        """The tool itself. Without the permit that `before` gives nothing runs, and the gate looks once more at the locked data."""
        if use_id not in self.permits:
            raise PermissionError("not allowed by the gate")
        key, target, parameters, seen = self.permits.pop(use_id)
        words, field, asked = self.words(), action.get("shows", {}).get("now"), self.company.model["levels"][action["level"]]["confirmation"]
        read, last, stopped = {}, [], {}

        def still_so(state):
            """The gate again, and that what they said yes to is what there is."""
            read.update(state[action["target"]].get(target) or {})
            d = decide(self.company, state, self.session, action, target, parameters, True)
            last[:] = d["steps"]
            stopped.update(stop=state.get("stop"))
            return CHANGED if d["result"] == "allowed" and asked and read.get(field) != seen else d

        try:
            r = self.systems.run(key, self.session, action, target, parameters, still_so, seen)
        except Refused as refused:
            d = refused.decision
            self.tell("decision", action=action["id"], target=target, parameters=parameters, result=d["result"], rule=d["rule"], to=d["department"], steps=with_own(d, last))
            if d is STILL:
                self.ended("unknown", words.fixed("still_checking"))
            elif d is CHANGED:
                self.ended("none", " ".join(x for x in (words.fixed("not_done"), changes.is_now(words, action, read, seen)) if x))
            elif (d["rule"] in WITHDRAWN or d.get("stop")) and d["department"]:      # somebody has stopped it, or taken it from the chat, since the gate let it through
                self.ended("none", words.fixed("not_done") if asked else "")
                reason, why = {"stopped": ("stopped", "it was stopped"), "not_available": ("not_available", "it was turned off in the country"), "autonomy": ("reserved_action", "it became something that a person does")}.get(d["rule"], ("policy", "a policy did not let it"))
                self.hand_over(d["department"], reason, f"{action['name']}, and {why} before it was done.", {"action": action["id"], "result": d["result"], "rule": d["rule"]}, target, [d["say"]], stop=d.get("stop") or stopped["stop"])
                return {"done": False, "decision": d["result"], "tell_the_customer": d["say"], "passed_to": d["department"], **self.already()}
            return {"done": False, "decision": d["result"], "tell_the_customer": d["say"], **(self.already() if d in (STILL, CHANGED) else {})}
        self.tell(r["state"], action=action["id"], target=target)
        self.done, self.denied = self.done or r["state"] == "done", self.denied or r["state"] == "failed"
        if asked:
            at = r["checked_at"] and changes.hour(self.company.folder, self.session.market, r["checked_at"])
            more = self.after[action["id"]](parameters) if r["state"] == "done" and action["id"] in self.after else ""
            self.ended(r["state"], " ".join(x for x in (changes.ended(words, action, r["state"], r["now"], parameters, seen), more) if x), at)
        if r["state"] == "unknown":
            return {"done": False, "state": "unknown", "tell_the_customer": "It is not known whether it was done. Do not say that it was or that it was not.", **self.already()}
        hidden = self.company.hidden(self.session.assistant)
        now = {k: v for k, v in r["now"].items() if f"{action['target']}.{k}" not in hidden}
        if r["state"] == "failed":
            return {"done": False, "state": "failed", "tell_the_customer": "It could not be done.", "now": now, **self.already()}
        return {"done": True, "effect": action["effect"], "now": now, **(self.already() if asked else {})}

    def hand_over(self, department, reason, summary, attempt=None, target=None, said=(), escalation=None, stop=None):
        """`stop`: what is stopped and brings them here. The customer hears its text, which says that they are being passed, so it does not wait for a button."""
        if stop:
            reason, summary = "stopped", f"The {stop['kind']} {stop['card']} {'had to be reviewed and nobody has done it' if stop['by'] == stops.EXPIRED else 'is stopped'}, so the chat could not go on with it. {summary}".strip()
            if text := self.of_stop(stop, department):
                self.notices += [x for x in text if x not in self.notices]
        if self.session.kind == "representative" and reason in ("no_answer", "customer_asks"):
            reason = "representative"
        case = package(self.company, self.session, department, reason, summary, attempt, target, said, escalation)
        waits = not self.session.agent and not escalation and not stop and reason != "representative" and department != teams(self.company.folder).get("urgent")      # what a rule passes, or cannot wait, does not depend on a button
        key = self.systems.save_case(self.session.id, as_json([department, reason, target, (attempt or {}).get("action"), (escalation or {}).get("rule")]), case, waits)
        if not key:     # already passed in this conversation
            return
        self.session.handed = self.session.handed or not waits
        self.tell("handover", case=key, to=department, reason=reason, **({"waiting": True} if waits else {}))
        if self.session.agent:
            return
        if key not in self.requests:
            self.requests.append(key)
        if not waits and not stop:    # word for word, added by code after the model's own message
            self.notices += self.passed(department)

    def of_stop(self, stop, department):
        """What the customer hears of something stopped: its own text if there is one in their language and, if not, that of whoever is passed to a person."""
        if self.session.agent:
            return []
        text, translated = stops.text(stop, self.company, self.session.language)
        if not text:
            return self.passed(department)
        marks = self.company.languages["approved_texts"].get("automatic") or {}
        return [f"{text}\n({marks.get(self.session.language, 'Automatic translation')})" if translated else text]

    def passed(self, department):
        """The approved text for whoever has just been passed to a person."""
        return [self.text("handover", department=self.company.department(department, self.session.language))]
