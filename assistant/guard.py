"""The part that decides. A Strands hook stops every action before it runs and asks the gate, which is plain code."""
import dataclasses
import math
import re

from strands.hooks import BeforeToolCallEvent, HookProvider

from .knowledge import as_json, check
from .systems import Refused

NUMBERS = {"amount", "number"}


@dataclasses.dataclass
class Session:
    """What the application knows. The model can neither read nor change it."""
    id: str
    customer: str
    market: str
    language: str
    verification: str = "basic"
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

    @property
    def assistant(self):
        return "agent" if self.agent else "customer"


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


def decide(company, state, session, action, target, parameters, confirmed):
    """Asks check.py's gate and adds what may be said about the result."""
    if target not in state.get(action["target"], {}):
        return {"result": "denied", "rule": "ownership", "say": "You can only help with this customer's own products.", "department": None}
    case = {"action": action["id"], "target": target, "customer": session.customer, "parameter": parameters, "confirmed": confirmed,
            "verification": session.verification, "language": session.language, **({"agent": session.agent} if session.agent else {})}
    try:
        result, rule, department = check.gate(company.model, company.cards, state, case)
    except (KeyError, TypeError):   # a datum the rules need is not there: never act on a guess
        return {"result": "denied", "rule": "missing_data", "say": "This cannot be checked right now, so it cannot be done from here.", "department": None}
    if rule in company.cards["policy"]:
        say = company.group(session.market, session.assistant, "policy")[rule]["if_fails"]
    elif result == "needs_data":
        say = f"Nothing is done yet. Ask the customer for this and nothing else: {rule.replace('_', ' ')}."
    elif rule.startswith("condition"):
        say = action["say_if_not"]
    else:
        say = {"ownership": "You can only help with this customer's own products.",
               "not_in_market": "This is not offered in the customer's country."}.get(rule) or {
               "to_the_app": "It is prepared. The customer has to sign it in the app.",
               "to_a_person": "A person has to do this."}.get(result, "This cannot be done from this chat.")
    return {"result": result, "rule": rule, "say": say, "department": department}


def package(company, session, department, reason, summary, attempt=None, target=None, said=(), escalation=None):
    """What the human agent receives. Code fills everything except the English summary."""
    spoken = company.info["markets"][session.market]["human_languages"]
    procedures = company.group(session.market, "agent", "procedure")
    return {"customer": session.customer, "market": session.market, "customer_language": session.language,
            "human_language": session.language if session.language in spoken else [*spoken, "translation"],
            "verification": session.verification, "original_words": session.last_words, "target": target, "reason": reason, "escalation": escalation,
            "attempt": attempt, "already_said": list(said), "department": department,
            "procedures": [k for k, p in procedures.items() if p["_dep"] == department], "summary_en": summary}


class Gate(HookProvider):
    def __init__(self, company, systems, session, actions, tell):
        self.company, self.systems, self.session, self.actions, self.tell = company, systems, session, actions, tell
        self.permits, self.notices, self.told, self.denied, self.done = {}, [], {}, False, False

    def register_hooks(self, registry, **kwargs):
        registry.add_callback(BeforeToolCallEvent, self.before)

    def text(self, name, **blanks):
        texts = self.company.languages["approved_texts"].get(name)
        if not texts:
            return ""
        text = texts.get(self.session.language) or texts["en"]
        for blank, value in blanks.items():
            text = text.replace("{" + blank + "}", value)
        return text

    def before(self, event):
        action = self.actions.get(event.tool_use["name"])
        if not action:
            return
        given, key = event.tool_use["input"], f"{self.session.id}:{event.tool_use['toolUseId']}"
        given = given if isinstance(given, dict) else {}
        target, parameters = str(given.get("target", "")), {p: finite(given.get(p)) for p in action["parameters"]}
        self.use_language(given.get("language"))
        shown, confirmed = with_values(str(given.get("in_customer_words") or action["name"]), parameters), False
        what = {"action": action["id"], "target": target, "parameters": parameters}
        while True:    # the state is read again every time: it may have changed while the customer was thinking
            d = self.taken_over(action) or decide(self.company, self.systems.state(self.session, action, target), self.session, action, target, parameters, confirmed)
            decision = {**what, "result": d["result"], "rule": d["rule"], "to": d["department"]}
            if self.told.get(key) != decision:    # after a pause Strands calls this again from the top
                self.tell("decision", **decision)
                self.told[key] = decision
            if d["result"] == "allowed":
                self.permits[event.tool_use["toolUseId"]] = (key, target, parameters)
                return
            if d["result"] == "needs_verification":
                # event.interrupt stops the agent here; when the application resumes it, it returns the answer.
                answer = event.interrupt("verify", reason={**what, "kind": "verify", "text": self.text("verify") if not self.session.agent else "Has the customer proved who they are?"})
                if self.session.verification != "strong":
                    return self.stop(event, d, f"The customer did not verify their identity. {self.said(answer)}")
            elif d["result"] == "needs_confirmation":
                answer = event.interrupt("confirm", reason={**what, "kind": "confirm", "text": self.text("confirm", action=shown) if not self.session.agent else f"Has the customer confirmed this? {shown}"})
                if answer.get("confirmed") is not True:
                    return self.stop(event, d, f"The customer did not confirm. {self.said(answer)}")
                confirmed = True
            else:
                break
        if d["result"] == "to_the_app":
            self.systems.to_sign(key, action, target, parameters)
        if d["department"]:
            reason = "policy" if d["rule"] in self.company.cards["policy"] else d["rule"] if d["rule"] == "not_in_market" else "reserved_action"
            attempt = {"action": action["id"], "result": d["result"], "rule": d["rule"]}
            self.hand_over(d["department"], reason, str(given.get("case_in_english") or ""), attempt, target, [d["say"]])
        self.denied = self.denied or d["result"] == "denied" and not d["department"] and d["rule"] != "escalated"
        self.stop(event, d, d["say"])

    def taken_over(self, action):
        """Once a rule has passed the conversation to a person, the chat only does what that rule still allows."""
        rules = [self.company.cards["escalation"][r] for r in self.session.escalated]
        if rules and not all(action["id"] in r.get("still_allows", []) for r in rules):
            return {"result": "denied", "rule": "escalated", "say": "A person is taking care of this now, so it cannot be done from this chat.", "department": None}

    @staticmethod
    def said(answer):
        return f"Instead they wrote: {answer['said']!r}. Answer that." if answer.get("said") else "Do not insist."

    @staticmethod
    def stop(event, d, say):
        event.cancel_tool = as_json({"done": False, "decision": d["result"], "tell_the_customer": say, "passed_to": d["department"]})

    def use_language(self, language):
        if not self.session.language_fixed and language in self.company.languages["languages"]:
            self.session.language = language

    def carry_out(self, action, use_id):
        """The tool itself. Without the permit that `before` gives nothing runs, and the gate looks once more at the locked data."""
        if use_id not in self.permits:
            raise PermissionError("not allowed by the gate")
        key, target, parameters = self.permits.pop(use_id)
        try:
            now = self.systems.run(key, self.session, action, target, parameters,
                                   lambda state: decide(self.company, state, self.session, action, target, parameters, True))
        except Refused as refused:
            d = refused.decision
            self.tell("decision", action=action["id"], target=target, parameters=parameters, result=d["result"], rule=d["rule"], to=d["department"])
            return {"done": False, "decision": d["result"], "tell_the_customer": d["say"]}
        self.done = True
        self.tell("done", action=action["id"], target=target)
        hidden = self.company.hidden(self.session.assistant)
        return {"done": True, "effect": action["effect"], "now": {k: v for k, v in now.items() if f"{action['target']}.{k}" not in hidden}}

    def hand_over(self, department, reason, summary, attempt=None, target=None, said=(), escalation=None):
        case = package(self.company, self.session, department, reason, summary, attempt, target, said, escalation)
        key = self.systems.save_case(self.session.id, as_json([department, reason, target, (attempt or {}).get("action"), (escalation or {}).get("rule")]), case)
        if not key:     # already passed in this conversation
            return
        self.session.handed = True
        self.tell("handover", case=key, to=department, reason=reason)
        if not self.session.agent:    # word for word, added by code after the model's own message
            self.notices += self.passed(department, case)

    def passed(self, department, case):
        """The approved texts for whoever has just been passed to a person."""
        texts = [self.text("handover", department=self.company.department(department, self.session.language))]
        return texts + ([self.text("human_language")] if isinstance(case["human_language"], list) else [])
