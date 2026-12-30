"""What is stopped: a piece whose answer the customer's assistant must not get any more, because somebody has stopped it or its review date has passed, or an action that must not run.
A stop is not in the release. It is looked up in every turn, so it also reaches the conversations that were already open."""
import datetime
import json

from . import hours
from .knowledge import ONE, Company, as_json, check

GONE = "This answer is withdrawn. Do not answer it from anything else: use pass_to_team."
AGENTS = "Stopped: do not use it with customers"
EXPIRED = "expired"      # who stops something when its review date passes, and the approved text that customers hear then
PASSED = "Its review date has passed: check it before you use it with customers"
NOT_SURE = "What the company says about this has to be checked first, so it is not explained now."
AGAIN = "This was withdrawn for a while and it can be used again. Open the topic again before you answer."
SAID = "What was said here rested on an answer that is withdrawn. Do not repeat it."
HELD = {"article": "answer", "product": "description", "service": "description", "reason": "say", "policy": "rule"}      # the pieces that a topic brings, and what tells that one is whole
KEPT = ("questions", "name")      # what is left of a stopped one, so that nobody fills the gap with a neighbour


def active(run, company, release=0):
    """The stops of a company that count now, with the texts prepared for them, as they are published now. `run`: what takes a statement and gives its rows.
    `release`: that of a conversation. A stop that ended with a later one still counts there, because the conversation goes on with the text that was stopped."""
    return run("""select s.*, l.body->'approved_texts'->s.text_key as texts from stop s left join release r on r.company = s.company and r.active
                  left join document l on l.release = r.id and l.name = 'languages' where s.company = %s and (s.ended_at is null or %s > 0 and s.solved_by_release > %s) order by s.id""", company, release, release)


def notice(stop):
    """What a human agent reads next to it."""
    return PASSED if stop["by"] == EXPIRED else AGENTS


def of(rows, kind, id, market):
    """The first stop of a piece in a country. Without a country, that of any of them."""
    return next((s for s in rows if s["kind"] == kind and s["card"] == id and (market is None or market in s["markets"])), None)


def text(stop, company, language):
    """What a customer hears of a stop, and whether a program translated it. Nothing if it is the general message, or if there is no text in their language."""
    own = stop["temporary"]
    if own and datetime.datetime.fromisoformat(own["until"]) > hours.clock() and (said := own["texts"].get(language)):
        return said, language != company.model["knowledge_language"]
    prepared = stop["texts"] or company.languages["approved_texts"].get(stop["text_key"]) or {}
    return (prepared.get(language), False) if stop["text_key"] != "handover" else (None, False)


class Stopped(Company):
    """A release as a conversation gets it now: without what is stopped. The release itself is shared by all of them and never changes."""

    def __init__(self, whole, rows):
        self.__dict__.update(whole.__dict__)
        self.whole, self.stops = whole, rows

    def depends_on_country(self, assistant, key):
        return self.whole.depends_on_country(assistant, key)

    def topic(self, market, assistant, key):
        found = self.whole.topic(market, assistant, key)
        return found and self.held_back(market, assistant, key, found)[0]

    def customer_data(self, things, market, assistant):
        return self.without_reasons(self.whole.customer_data(things, market, assistant), market, assistant)[0]

    def usable(self, market, assistant, topics):
        """A reply cannot rest on what is stopped."""
        known = {}
        for key in topics:
            for id, kinds in self.whole.usable(market, assistant, [key]).items():
                known.setdefault(id, set()).update(k for k in kinds if not self.stop_of(k, id, key, market))
        return {id: sorted(kinds) for id, kinds in known.items() if kinds}

    def stop_of(self, kind, id, topic, market):
        """An article is also stopped if its topic is."""
        return of(self.stops, kind, id, market) or (of(self.stops, "topic", topic, market) if kind == "article" else None)

    def met(self, market, assistant, topics):
        """The first stop of what those topics bring, or nothing."""
        for key in topics if self.stops else ():
            for kind, group in (self.whole.topic(market, assistant, key) or {}).items():
                if ONE[kind] in HELD:
                    for id in group:
                        if stop := self.stop_of(ONE[kind], id, key, market):
                            return stop
        return None

    def under(self, market, assistant, reply):
        """The stop of what a reply rested on, or nothing. If it did not say it, of whatever it had opened."""
        said = [(u["kind"], u["id"], key) for u in reply["used"] for key in reply["looked"] or [None]]
        return next((stop for x in said if (stop := self.stop_of(*x, market))), None) if said else self.met(market, assistant, reply["looked"])

    def met_in(self, things, market):
        """The stop of a reason that the customer's data have, or nothing."""
        return next((stop for group in things.values() for thing in group.values() if thing.get("explanation") == GONE for v in thing.values() if isinstance(v, str) and (stop := of(self.stops, "reason", v, market))), None)

    def held_back(self, market, assistant, topic, found):
        """What a topic gives, with the notice in the place of what is stopped, and the ids of those that still had their text. An agent keeps the text, with a notice.
        One that is not stopped any more says so: its text is in the topic."""
        tells, result, now = self.model["assistants"][assistant]["sees_internal"], dict(found), []
        for kind, whole in HELD.items():
            group = {}
            for id, piece in (found.get(check.PLURAL[kind]) or {}).items():
                stop = self.stop_of(kind, id, topic, market)
                if stop and tells:
                    piece = {**piece, "notice": notice(stop)}
                elif stop:
                    now += [id] if whole in piece else []
                    piece = {**{k: piece[k] for k in KEPT if k in piece}, "notice": GONE}
                elif piece.get("notice") in (AGENTS, PASSED):
                    piece = {k: v for k, v in piece.items() if k != "notice"}
                elif piece.get("notice") == GONE:
                    piece = {**piece, "notice": AGAIN}
                group[id] = piece
            if group:
                result[check.PLURAL[kind]] = group
        return result, now

    def without_reasons(self, things, market, assistant):
        """The customer's data, without the explanation of a code whose reason is stopped, and the ids of those that still had it."""
        tells, now, result = self.model["assistants"][assistant]["sees_internal"], [], {}
        for kind, group in things.items():
            result[kind] = {}
            for key, thing in group.items():
                code, stop = next(((v, stop) for f, v in thing.items() if f != "explanation" and isinstance(v, str) and (stop := of(self.stops, "reason", v, market))), (None, None))
                if "explanation" in thing and code:
                    now += [code] if not tells and thing["explanation"] != GONE else []
                    thing = {**thing, "explanation_notice": notice(stop)} if tells else {**thing, "explanation": GONE}
                elif thing.get("explanation") == GONE:
                    thing = {**thing, "explanation": AGAIN}
                result[kind][key] = {k: v for k, v in thing.items() if k != "explanation_notice" or code}
        return result, now

    def scrub(self, messages, market, assistant):
        """Takes what is stopped out of what a conversation has already read, before the model gets it again: the answers and the replies that rested on them. Returns whether something was there."""
        uses, turn, gone, where = {}, 0, {}, []
        for m in messages:
            turn += m["role"] == "user" and any("text" in b for b in m["content"])
            for b in m["content"]:
                if "toolUse" in b:
                    uses[b["toolUse"]["toolUseId"]] = b["toolUse"]
                elif "toolResult" in b and (use := uses.get(b["toolResult"]["toolUseId"])):
                    if now := self._scrubbed(use, b["toolResult"], market, assistant):
                        gone.setdefault(turn, set()).update(now)
            where.append(turn)
        every = set().union(*gone.values()) if gone else ()
        for m, turn in zip(messages, where, strict=True) if gone else ():
            if m["role"] != "assistant":
                continue
            named = [str(x) for b in m["content"] if b.get("toolUse", {}).get("name") == "sources_used" and isinstance(b["toolUse"]["input"], dict) for x in b["toolUse"]["input"].get("ids") or []]
            if every & set(named) or turn in gone and not named:      # it says that it rested on one of them, or it read it in that turn and says nothing
                for b in m["content"]:
                    if "text" in b:
                        b["text"] = SAID
        return bool(gone)

    def _scrubbed(self, use, result, market, assistant):
        """The same for the result of a tool. Returns the ids of what still had its text."""
        if use["name"] not in ("open_topic", "customer_data"):
            return []
        try:
            read = json.loads("".join(c.get("text", "") for c in result["content"]))
        except ValueError:      # it was already emptied for another cause
            return []
        if not isinstance(read, dict):
            return []
        topic = use["input"].get("topic") if isinstance(use["input"], dict) else None
        found, now = self.held_back(market, assistant, topic, read) if use["name"] == "open_topic" else self.without_reasons(read, market, assistant)
        if found != read:
            result["content"] = [{"text": as_json(found)}]
        return now
