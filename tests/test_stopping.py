"""Stopping a piece or an action: what the chat does from the next message on, who may stop and who may bring it back, and the ways to do it. No key."""
import json
import re
import uuid

import pytest
from scripted import Scripted
from test_customer import LIMIT
from test_drafts import BANK, FEE, SHOP, TOPIC, Draft
from test_requests import passes
from test_signing import decide, desk, send  # noqa: F401 a fixture

from assistant import loading, stops
from assistant.chat import Conversation, start
from assistant.db import as_jsonb
from assistant.systems import Systems
from desk import api, drafts, stopping, testing

FEES, SAFE = "account-fees", {"kind": "article", "card": "asked-for-a-code"}
ACTION = {"kind": "action", "card": "change-limit"}
READ = [("open_topic", {"topic": FEES})]


@pytest.fixture
def stop(db, desk):
    """The calls of this feature, as anybody of the staff. Nothing stays stopped afterwards."""
    last = db.one("select coalesce(max(id), 0) as n from stop")["n"]

    def ask(name, /, who="marta", company=BANK, status=200, **given):
        got, reply = api.answer(db, f"stop_{name}", who, json.dumps({"company": company, **given}))
        assert got == status, reply
        return reply
    yield ask
    db.run("delete from stop where id > %s", last)


class Talk:
    """A conversation that looks at what is stopped, although its data are of the test."""

    def __init__(self, db, company, customer="lucia", **who):
        self.db, self.space, self.model = db, f"test-{uuid.uuid4().hex}", None
        loading.seed(db, company.folder, self.space)
        self.company, self.key = company, start(Systems(db, company, self.space), **({"customer": customer} | who))

    def say(self, words, *turns, call="send", language="es"):
        self.model = Scripted(*turns)
        with Conversation(self.db, self.key, self.model, lambda *_: self.company, lambda *_: {"signals": [], "language": language, "case_in_english": ""}, stopped=True) as c:
            return getattr(c, call)(*(words if isinstance(words, tuple) else (words,)))

    def told(self, n=-1):
        return json.dumps(self.model.seen[n]["messages"], ensure_ascii=False)

    def limit(self):
        return self.db.one("select body from thing where space = %s and id = 'c-lucia'", self.space)["body"]["daily_limit"]

    def end(self):
        loading.clear(self.db, self.space)


@pytest.fixture
def talk(db, companies):
    made = []

    def make(customer="lucia", **who):
        made.append(Talk(db, companies[BANK], customer, **who))
        return made[-1]
    yield make
    for t in made:
        t.end()


def answer_of(companies, id=FEE["card"]):
    return companies[BANK].group("ES", "customer", "article")[id]["answer"]


def tail(text):
    """Some words of a text, as they are inside JSON inside JSON."""
    return re.split(r'["\\]', text)[0][-40:]


# ---- 1, 2 and 10: a conversation that was open before

def test_the_next_message_of_an_open_conversation_does_not_have_the_answer(talk, stop, companies):
    chat, said = talk(), tail(answer_of(companies))
    chat.say("¿Qué cuesta?", READ, [("sources_used", {"ids": [FEE["card"]]}), "La cuota no se paga con la nómina."])
    assert said in chat.told()
    stop("now", "marta", **FEE)
    chat.say("¿Y ahora?", "Un momento.")
    assert said not in chat.told() and "La cuota no se paga" not in chat.told() and stops.GONE in chat.told()
    assert "vela-price" in chat.told(), "the rest of the topic is still there"


def test_a_stopped_article_is_in_its_topic_without_its_text(talk, stop, companies):
    stop("now", "marta", **FEE)
    chat = talk()
    r = chat.say("¿Qué cuesta?", READ, passes("accounts"), "Te paso.")
    seen = " ".join(chat.told(n) for n in range(len(chat.model.seen)))
    assert tail(answer_of(companies)) not in seen and stops.GONE in seen
    body = chat.db.one("select body from support_case where space = %s", chat.space)["body"]
    assert (body["department"], body["reason"]) == ("accounts", "stopped") and FEE["card"] in json.dumps(body)
    assert len(r["notices"]) >= 1 and "Te paso con" in r["notices"][0]


def test_a_stopped_topic_stops_all_its_articles(talk, stop, companies):
    stop("now", "marta", **TOPIC)
    chat = talk()
    chat.say("¿Qué cuesta?", READ, "Un momento.")
    there = list(companies[BANK].topic("ES", "customer", FEES)["articles"].values())
    assert len(there) > 1 and not any(tail(a["answer"]) in chat.told() for a in there)


def test_what_it_says_is_the_prepared_text_word_for_word(talk, stop):
    r = stop("preview", "nerea", **SAFE)
    assert r["prepared"] and r["says"]["en"] == "Never share codes or passwords. I am passing you to the fraud team."
    stop("now", "nerea", **SAFE)
    chat = talk()
    r = chat.say("Me piden un código", [("open_topic", {"topic": "scams"})], passes("customer-care"), "Vale.")
    assert "No compartas nunca códigos ni contraseñas. Te paso con el equipo de fraude." in r["notices"]
    assert chat.db.one("select body from support_case where space = %s", chat.space)["body"]["department"] == "security", "the team of what is stopped, whoever the model chose"


def test_when_it_goes_on_an_old_conversation_is_told_to_read_it_again(talk, stop, companies, db):
    chat = talk()
    chat.say("¿Qué cuesta?", READ, "Nada.")
    id = stop("now", "marta", **FEE)["stop"]
    chat.say("¿Seguro?", "Un momento.")
    db.run("update stop set ended_at = now(), ended_by = '{marta,luis}' where id = %s", id)
    chat.say("¿Y ahora?", READ, "Nada.")
    assert stops.GONE not in chat.told() and stops.AGAIN in chat.told() and tail(answer_of(companies)) in chat.told()


def test_a_human_agent_reads_it_with_a_notice(talk, stop, companies):
    stop("now", "marta", **FEE)
    chat = talk(agent="es-savings")
    r = chat.say("What does it cost?", READ, "It depends.", language="en")
    assert stops.AGENTS in chat.told() and tail(answer_of(companies)) in chat.told()
    assert r["stopped"] == {"kind": "article", "id": FEE["card"], "says": stops.AGENTS}


# ---- 3 and 4: actions

def up_to_the_card(talk):
    chat = talk(verification="strong")
    r = chat.say("Sube el límite", [LIMIT])
    assert r["question"]["kind"] == "confirm" or r["question"]["number"]
    return chat, chat.limit()


def test_a_yes_to_a_stopped_action_does_nothing(talk, stop):
    chat, was = up_to_the_card(talk)
    stop("now", "rui-a", **ACTION)
    r = chat.say((True,), "No se ha podido.", call="answer")
    assert chat.limit() == was and not chat.db.all("select * from action_done where space = %s", chat.space)
    body = chat.db.one("select body from support_case where space = %s", chat.space)["body"]
    assert body["reason"] == "stopped" and any("Te paso con" in x for x in r["notices"])
    decision = next(e for e in r["trace"] if e["kind"] == "decision")
    assert (decision["result"], decision["rule"]) == ("denied", "stopped")


def test_a_no_to_a_stopped_action_is_still_a_no(talk, stop):
    chat, was = up_to_the_card(talk)
    stop("now", "rui-a", **ACTION)
    chat.say((False,), "De acuerdo.", call="answer")
    assert chat.limit() == was and not chat.db.all("select * from support_case where space = %s", chat.space)


def test_stopped_between_the_decision_and_the_execution(talk, stop, monkeypatch):
    """The gate looks again with the data locked."""
    chat, was = up_to_the_card(talk)
    begin, done = Systems._begin, []

    def late(self, *given, **named):
        if not done:
            done.append(stop("now", "rui-a", **ACTION))
        return begin(self, *given, **named)
    monkeypatch.setattr(Systems, "_begin", late)
    r = chat.say((True,), "No se ha podido.", call="answer")
    assert done and chat.limit() == was and not chat.db.all("select * from action_done where space = %s", chat.space)
    assert chat.db.one("select body from support_case where space = %s", chat.space)["body"]["reason"] == "stopped" and any("Te paso con" in x for x in r["notices"])


def test_somebody_elses_card_is_still_not_theirs(talk, stop):
    """Ownership goes before the stop, so nobody learns with it that something exists."""
    stop("now", "rui-a", **ACTION)
    chat = talk(verification="strong")
    r = chat.say("Sube el límite", [(LIMIT[0], {**LIMIT[1], "target": "c-bruno"})], "No.")
    assert next(e for e in r["trace"] if e["kind"] == "decision")["rule"] == "ownership"


def test_a_stopped_action_does_not_run_for_an_agent_either(talk, stop):
    stop("now", "rui-a", **ACTION)
    chat = talk(agent="es-cards", verification="strong")
    r = chat.say("Raise it", [LIMIT], "No.", language="en")
    assert not chat.db.all("select * from action_done where space = %s", chat.space) and not chat.db.all("select * from support_case where space = %s", chat.space)
    assert [e["rule"] for e in r["trace"] if e["kind"] == "decision"] == ["stopped"]


# ---- 5: only in some countries

def test_stopping_in_italy_does_not_touch_spain(talk, stop, companies):
    stop("now", "elena", **FEE, markets=["IT"])
    spain, italy = talk(), talk("paolo")
    for chat, there in ((spain, True), (italy, False)):
        chat.say("¿Qué cuesta?", READ, "Un momento.")
        assert (stops.GONE not in chat.told()) is there, chat.told()[:3000]


# ---- 8: tests ignore it

def test_the_tests_of_a_draft_ignore_what_is_stopped_unless_asked(companies, stop, monkeypatch):
    stop("now", "marta", **FEE)
    company = companies[BANK]
    monkeypatch.setattr(testing.evaluate, "language_of", lambda *_: "es")
    seen = []

    class Model(Scripted):
        """Stands in for the reader and for the assistant, that are made in any order."""

        async def stream(self, messages, tool_specs=None, system_prompt=None, **named):
            reads = "Noticed" in [t["name"] for t in tool_specs or []]
            self.turns = [[("Noticed", {"signals": [], "language": "es", "case_in_english": "x"})]] if reads else ["Vale."] if "toolResult" in json.dumps(messages) else [READ]
            async for event in super().stream(messages, tool_specs, system_prompt, **named):
                yield event
            seen.append(json.dumps(messages))
    for heeds in (False, True):
        seen.clear()
        r = testing.ask(company, "ES", "¿Qué cuesta?", Model, heeds)
        assert FEES in r["opened"] and any(stops.GONE in x for x in seen) is heeds


# ---- 6 and 7: who may do what

ALONE = "gorka"      # only on call


def test_whoever_is_on_call_only_stops_and_signs_a_restore(desk, stop, db):
    id = stop("now", ALONE, **FEE)["stop"]
    assert db.one("select markets, by from stop where id = %s", id) == {"markets": ["DE", "ES", "FR", "IT", "PT"], "by": ALONE}
    for name, given in (("resume", {"reason": "Fine"}), ("restore", {"version": 1, "reason": "Fine"}), ("temporary", {"text": "Wait"}), ("take", {})):
        stop(name, ALONE, status=403, stop=id, **given)
    asked = stop("resume", "marta", stop=id, reason="Fixed")["request"]
    stop("sign", ALONE, status=403, request=asked, decision="approve")
    desk("open", ALONE, status=403, **FEE)
    draft = Draft(desk, **FEE)
    draft.put(FEE, answer="Ask us.")
    send(draft)
    decide(desk, draft, ALONE, status=403)


@pytest.mark.parametrize(("who", "piece", "markets", "status"), [
    ("marta", FEE, None, 200), ("nuria", FEE, None, 403), ("elena", FEE, ["IT"], 200), ("joana", FEE, None, 200), ("joana", FEE, ["ES"], 403), ("elena", FEE, ["IE"], 400), ("andres", FEE, None, 200), ("lena", FEE, None, 403), ("claire", FEE, None, 403),
    ("rui-a", FEE, None, 403), ("rui-a", ACTION, None, 200), ("andres", ACTION, None, 200), ("karl", ACTION, ["ES"], 403)])
def test_who_may_stop_what(stop, who, piece, markets, status):
    stop("now", who, status=status, **piece, **({"markets": markets} if markets else {}))


def test_nobody_resumes_alone(stop, db):
    id = stop("now", "marta", **FEE)["stop"]
    asked = stop("resume", "marta", stop=id, reason="It was a wrong figure, and it is right now.")["request"]
    assert "somebody else" in stop("sign", "marta", status=403, request=asked, decision="approve")["error"]
    stop("sign", "nuria", status=403, request=asked, decision="approve")
    stop("sign", "luis", request=asked, decision="approve")
    row = db.one("select * from stop where id = %s", id)
    assert row["ended_at"] and row["ended_by"] == ["marta", "luis"] and row["solved_by_release"] is None
    assert not stop("list", "marta", **FEE)["stops"]
    stop("sign", "luis", status=409, request=asked, decision="approve")
    stop("resume", "marta", status=409, stop=id, reason="Again")


def test_an_action_comes_back_when_its_owner_asks_and_risk_signs(stop, db):
    id = stop("now", "andres", **ACTION)["stop"]
    asked = stop("resume", "rui-a", stop=id, reason="The system is back")["request"]
    stop("sign", "teresa", status=403, request=asked, decision="approve")
    stop("sign", "birgit", request=asked, decision="approve")
    assert db.one("select ended_by from stop where id = %s", id)["ended_by"] == ["rui-a", "birgit"]


def test_a_request_can_be_rejected_or_withdrawn_and_asked_again(stop, desk):
    id = stop("now", "marta", **FEE)["stop"]
    asked = stop("resume", "marta", stop=id, reason="Fixed")["request"]
    stop("resume", "andres", status=409, stop=id, reason="Me too")
    stop("sign", "luis", status=400, request=asked, decision="reject")
    stop("sign", "luis", request=asked, decision="reject", reason="It still says 50 €")
    back = [r for r in desk("inbox_list", "marta")["back"] if r.get("what") == "stop_request"]
    assert [r["reason"] for r in back] == ["It still says 50 €"]
    again = stop("resume", "marta", stop=id, reason="Now it is")["request"]
    stop("withdraw", "luis", status=403, request=again)
    stop("withdraw", "marta", request=again)
    assert stop("list", "marta", **FEE)["stops"][0]["requests"] == []


def test_stopping_needs_nothing_else(stop, db, monkeypatch):
    """Neither a reason, nor a time that makes sense, nor the figures of the panel."""
    monkeypatch.setattr(stopping, "SLOW", 1)
    monkeypatch.setattr(stopping.stops, "text", None)
    r = stop("preview", "rui-a", **ACTION)
    assert r["can"] and "waiting" in r
    r = stop("now", "rui-a", **ACTION, until="next week", reason=3)
    assert db.one("select until, reason from stop where id = %s", r["stop"]) == {"until": None, "reason": None}


def test_what_the_page_sends_is_checked(stop):
    for given, status in (({"kind": "policy", "card": "no-fraud-alert"}, 400), ({"kind": "article", "card": "nothing"}, 400), ({**FEE, "markets": []}, 400), ({**FEE, "markets": "ES"}, 400), ({**FEE, "markets": ["XX"]}, 400), ({"card": "x"}, 400)):
        stop("now", "marta", status=status, **given)
    for name in ("reason", "take", "resume", "restore", "temporary", "versions"):
        assert stop(name, "marta", status=409 if name == "versions" else 400, stop=10**8, reason="x", text="x", version=1)["error"]
    for name in ("sign", "withdraw"):
        stop(name, "marta", status=400, request=10**8, decision="approve")
    stop("seen", "marta", status=409, request=10**8)


def test_two_people_who_stop_the_same(stop, db):
    stop("now", "elena", **FEE, markets=["IT"])
    assert stop("list", "marta", **FEE)["can"] == ["DE", "ES", "FR", "PT"]
    id = stop("now", "marta", **FEE)["stop"]
    assert db.one("select markets from stop where id = %s", id)["markets"] == ["DE", "ES", "FR", "PT"]
    assert "has already stopped it" in stop("now", "andres", status=409, **FEE)["error"]


def test_a_stop_of_one_company_is_not_of_another(stop, db):
    id = stop("now", "marta", **FEE)["stop"]
    stop("reason", "olga", SHOP, 400, stop=id, reason="x")
    assert not stop("list", "olga", SHOP)["stops"]


def test_a_topic_that_the_program_makes_can_be_stopped_too(stop):
    """The shop has no written topics."""
    r = stop("preview", "olga", SHOP, kind="topic", card="order")
    assert r["can"] and stop("now", "olga", SHOP, kind="topic", card="order")["stops"]


# ---- The temporary text

def test_a_temporary_text_needs_another_person_and_lasts_a_day(talk, stop, db, now, monkeypatch):
    monkeypatch.setattr(stopping, "_translated", lambda said, languages: {"es": "Lo estamos corrigiendo."})
    id = stop("now", "marta", **FEE)["stop"]
    r = stop("temporary", "marta", stop=id, text="We are correcting this.")
    assert "de" in r["missing"] and "es" not in r["missing"]
    stop("sign", "marta", status=403, request=r["request"], decision="approve")

    def hears(language):
        chat = talk()
        return chat.say("¿Qué cuesta?", READ, passes("accounts", language), "Vale.", language=language)["notices"]
    assert not any("corrigiendo" in x for x in hears("es")), "nobody has signed it yet"
    stop("sign", "andres", request=r["request"], decision="approve")
    assert "Lo estamos corrigiendo.\n(Traducción automática)" in hears("es") and "We are correcting this." in hears("en")
    assert not any("correct" in x for x in hears("de")) and any("Ich verbinde Sie" in x for x in hears("de")), "a language without it hears the general message"
    shown = stop("list", "marta", **FEE)["stops"][0]
    assert shown["temporary"]["signed_by"] == "Andrés Vidal" and shown["says"] == "We are correcting this."
    now("2026-12-17T11:01+00:00")
    assert any("Te paso con" in x for x in hears("es")) and not stop("list", "marta", **FEE)["stops"][0]["temporary"]


def test_without_a_model_the_temporary_text_is_only_in_english(stop, monkeypatch):
    monkeypatch.setattr(stopping, "provider", lambda: {"ready": False})
    id = stop("now", "marta", **FEE)["stop"]
    r = stop("temporary", "marta", stop=id, text="We are correcting this.")
    assert len(r["missing"]) == 8
    stop("temporary", "marta", status=400, stop=id, text="x" * 301)


def test_what_the_model_translates_is_read_with_care(monkeypatch):
    monkeypatch.setattr(stopping, "provider", lambda: {"ready": True, "provider": "anthropic", "model": "claude"})
    reply = [("Translations", {"texts": [{"language": "es", "text": " Hola "}, {"language": "xx", "text": "?"}, {"language": "de", "text": ""}]})]
    monkeypatch.setattr(stopping.evaluate, "make_model", lambda *_: Scripted(reply))
    assert stopping._translated("Hello", {"es": "Spanish", "de": "German"}) == {"es": "Hola"}
    monkeypatch.setattr(stopping.evaluate, "make_model", lambda *_: Scripted(ValueError("down")))
    assert stopping._translated("Hello", {"es": "Spanish"}) == {}


# ---- Coming back with a new version

def corrected(desk, who="marta", **piece):
    draft = Draft(desk, who, **(piece or FEE))
    draft.put(piece or FEE, answer="Ask us in the app.")
    send(draft)
    return draft


def test_a_new_version_ends_the_stop_if_whoever_signs_says_so(desk, stop, db):
    id = stop("now", "marta", **FEE)["stop"]
    draft = corrected(desk)
    shown = desk("review_get", "luis", draft=draft.id)["stops"]
    assert [(s["id"], s["asks"], s["same"]) for s in shown] == [(id, True, ["Germany", "Portugal"])], "those two have a text of their own"
    assert "Does this version solve it?" in decide(desk, draft, "luis", status=400)["error"]
    release = decide(desk, draft, "luis", solves={str(id): True})["release"]
    row = db.one("select * from stop where id = %s", id)
    assert (row["ended_by"], row["solved_by_release"]) == (["marta", "luis"], release)


def test_a_conversation_from_before_the_correction_does_not_get_the_old_text_back(talk, desk, stop, companies):
    """It goes on with its release, which still has the text that was stopped."""
    chat, said = talk(), tail(answer_of(companies))
    chat.say("¿Qué cuesta?", READ, "Nada.")
    id = stop("now", "marta", **FEE)["stop"]
    decide(desk, corrected(desk), "luis", solves={str(id): True})
    r = chat.say("¿Y ahora?", READ, passes("accounts"), "Te paso.")
    assert said not in chat.told() and stops.GONE in chat.told() and stops.AGAIN not in chat.told()
    assert chat.db.one("select body from support_case where space = %s", chat.space)["body"]["reason"] == "stopped" and "Te paso con" in r["notices"][0]


def test_a_new_version_that_does_not_solve_it_leaves_it_stopped(desk, stop, db):
    id = stop("now", "marta", **FEE)["stop"]
    draft = corrected(desk)
    assert decide(desk, draft, "luis", solves={str(id): False})["release"]
    assert not db.one("select ended_at from stop where id = %s", id)["ended_at"]


def test_a_draft_that_was_not_asked_about_the_stop_does_not_end_it(desk, stop, db):
    """Somebody stops it after the only signature was asked for: the answer is needed all the same."""
    draft = corrected(desk)
    id = stop("now", "marta", **FEE)["stop"]
    decide(desk, draft, "luis", status=400)
    decide(desk, draft, "luis", solves={str(id): True, "999": True})
    assert db.one("select ended_at from stop where id = %s", id)["ended_at"]


def test_whoever_signs_for_some_countries_is_not_asked_about_a_stop_of_more(desk, stop, db):
    id = stop("now", "marta", **FEE)["stop"]
    draft = Draft(desk, "elena", **FEE)
    draft.put(FEE, by_market={**draft.body(**FEE).get("by_market", {}), "IT": {"answer": "Chiedici."}})
    send(draft)
    assert [[s["asks"] for s in desk("review_get", who, draft=draft.id)["stops"]] for who in ("julien", "luis")] == [[False], [True]], "nobody decides about Portugal without being of there"
    decide(desk, draft, "julien")
    assert not db.one("select ended_at from stop where id = %s", id)["ended_at"]


# ---- 11: the emergency restore

@pytest.fixture
def signed(desk, db):
    """Two signed versions of the article on top of the one of the files."""
    for text in ("First correction.", "Second correction."):
        draft = Draft(desk, **FEE)
        draft.put(FEE, answer=text)
        send(draft)
        decide(desk, draft, "luis")
    return db.one("select max(version) as n from piece_version where kind = 'article' and card = %s", FEE["card"])["n"]


def test_an_emergency_restore_publishes_a_signed_version_at_once(desk, stop, signed, db, talk):
    id = stop("now", "marta", **FEE)["stop"]
    offered = stop("versions", "marta", stop=id)["versions"]
    assert [(v["version"], v["text"]) for v in offered] == [(signed - 1, "First correction.")] and offered[0]["signed"] == ["Luis Otero"], "not the one of the files, that nobody signed, nor the one in use"
    stop("restore", "marta", status=400, stop=id, version=signed - 2, reason="Better")
    stop("restore", "elena", status=403, stop=id, version=signed - 1, reason="Better")
    asked = stop("restore", "marta", stop=id, version=signed - 1, reason="It was right")["request"]
    stop("sign", "luis", status=403, request=asked, decision="approve")
    release = stop("sign", ALONE, request=asked, decision="approve")["release"]
    assert drafts.active(db, BANK) == release and drafts._cards(db, release)[1]["article"][FEE["card"]]["answer"] == "First correction."
    row = db.one("select * from stop where id = %s", id)
    assert (row["ended_by"], row["solved_by_release"]) == (["marta", ALONE], release)
    assert db.one("select how from publication order by id desc limit 1")["how"] == "emergency"
    for who, sees in (("luis", True), ("elena", True), ("marta", False), ("nuria", False)):
        assert any(r["what"] == "restored" for r in desk("inbox_list", who)["look"]) is sees, who
    stop("seen", "luis", request=asked)
    assert not any(r["what"] == "restored" for r in desk("inbox_list", "luis")["look"])
    assert "restored in an emergency" in api.answer(db, "version_list", "marta", json.dumps({"company": BANK, **FEE}))[1]["versions"][0]["who"]


def test_a_version_that_names_something_gone_is_not_offered(desk, stop, signed, db, monkeypatch):
    id = stop("now", "marta", **FEE)["stop"]
    asked = stop("restore", "marta", stop=id, version=signed - 1, reason="It was right")["request"]
    monkeypatch.setattr(drafts, "lost", lambda *_: ["concept"])
    assert stop("versions", "marta", stop=id)["versions"] == []
    assert "cannot be restored any more" in stop("sign", ALONE, status=400, request=asked, decision="approve")["error"]
    assert not db.one("select ended_at from stop where id = %s", id)["ended_at"]


def test_only_what_is_stopped_can_be_restored(stop, signed, db):
    id = stop("now", "marta", **FEE)["stop"]
    db.run("update stop set ended_at = now(), ended_by = '{marta,luis}' where id = %s", id)
    stop("restore", "marta", status=409, stop=id, version=signed - 1, reason="x")
    stop("versions", "marta", status=409, stop=id)
    action = stop("now", "rui-a", **ACTION)["stop"]
    assert stop("versions", "andres", stop=action)["versions"] == []
    stop("restore", "andres", status=403, stop=action, version=1, reason="x")


# ---- What people are told

def look(desk, who):
    return [r for r in desk("inbox_list", who)["look"] if r["what"] == "stop"]


def test_its_owner_sees_it_at_once_and_the_deputy_after_fifteen_minutes(desk, stop, now):
    id = stop("now", ALONE, **FEE)["stop"]
    row, = look(desk, "marta")
    assert row["by"] == "Gorka Ibarra" and row["department"] and not row["late"]
    assert not look(desk, "luis") and not look(desk, "nuria")
    now("2026-12-16T11:14+00:00")
    assert not look(desk, "luis")
    now("2026-12-16T11:15+00:00")
    assert look(desk, "luis")[0]["late"]
    stop("take", "marta", stop=id)
    assert not look(desk, "luis") and look(desk, "marta")[0]["taken"]["by"] == "Marta Ríos"
    stop("take", "marta", status=409, stop=id)


def test_a_time_that_arrives_warns_and_the_stop_goes_on(desk, stop, now, talk):
    stop("now", "marta", **FEE, until="2026-12-16T13:00+00:00")
    assert not look(desk, "marta")[0]["over"]
    now("2026-12-16T13:00+00:00")
    assert look(desk, "marta")[0]["over"]
    chat = talk()
    chat.say("¿Qué cuesta?", READ, "Nada.")
    assert stops.GONE in chat.told()


def test_what_waits_for_a_signature_is_in_the_inbox_of_whoever_signs(desk, stop):
    id = stop("now", "marta", **FEE)["stop"]
    stop("resume", "marta", stop=id, reason="Fixed")
    for who, mine, sent in (("luis", 1, 0), ("marta", 0, 1), ("nuria", 0, 0)):
        r = desk("inbox_list", who)
        assert (sum(x.get("what") == "stop_request" for x in r["sign"]), sum(x.get("what") == "stop_request" for x in r["sent"])) == (mine, sent), who


def test_the_reason_can_come_later(stop):
    id = stop("now", "marta", **FEE)["stop"]
    stop("reason", "nuria", status=403, stop=id, reason="x")
    stop("reason", "marta", stop=id, reason="It says 50 €")
    assert stop("list", "marta", **FEE)["stops"][0]["reason"] == "It says 50 €"


def test_an_article_shows_the_stop_of_its_topic(stop):
    stop("now", "marta", **TOPIC)
    r = stop("list", "marta", **FEE)
    assert [s["kind"] for s in r["stops"]] == ["topic"] and r["can"], "the article can still be stopped by itself"


# ---- Already sent, and waiting for a yes

def test_the_panel_counts_what_waits_and_what_was_sent(db, stop, companies):
    space, release = BANK, companies[BANK].release
    keys = [f"test-{uuid.uuid4().hex}" for _ in range(2)]
    try:
        for n, k in enumerate(keys):
            db.run("insert into conversation (id, space, release, session, pending) values (%s, %s, %s, %s, %s)", k, space, release, as_jsonb({"market": "ES", "customer": "lucia"}), as_jsonb({"id": "x", "reason": {"kind": "confirm", "action": ACTION["card"]}}) if not n else None)
        db.run("insert into action_done (key, space, conversation, action, target, parameters, state, next_check) values (%s, %s, %s, %s, 'c-lucia', '{}', 'unknown', now() + interval '1 hour')", keys[1], space, keys[1], ACTION["card"])
        before = stop("preview", "rui-a", **ACTION)["waiting"]["ES"]
        db.run("insert into support_case (id, space, conversation, same, body) values (%s, %s, %s, 'x', '{}')", keys[1], space, keys[1])
        db.run("insert into case_action (case_id, action, target, parameters, by, agent) values (%s, %s, 'c-lucia', '{}', 'oscar', 'x')", keys[1], ACTION["card"])      # a person prepared it for them
        r = stop("preview", "rui-a", **ACTION)
        assert r["waiting"]["ES"] == before + 1 and r["sent"] == {"ES": 1} and r["hours"]
        assert stop("now", "rui-a", **ACTION, markets=["IT"])["checked"] == 0
        assert stop("now", "rui-a", **ACTION)["checked"] == 1
        assert db.one("select next_check <= now() as due from action_done where key = %s", keys[1])["due"]
    finally:
        db.run("delete from action_done where key = any(%s)", keys)
        db.run("delete from conversation where id = any(%s)", keys)


def test_what_waits_for_a_yes_says_which_action_it_is(talk, db):
    """The count of the panel reads this."""
    chat, _ = up_to_the_card(talk)
    assert db.one("select pending->'reason'->>'action' as action from conversation where id = %s", chat.key)["action"] == ACTION["card"]
