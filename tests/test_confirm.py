"""The card to confirm an action, and what really happened with it: read again, not known, and never done twice. No key."""
import concurrent.futures
import copy
import json
import uuid

import pytest

from scripted import Scripted
from test_customer import BANK, LIMIT, Page

import evaluate
import explain
import server
from assistant import changes, checking, loading
from assistant import systems as simulated
from assistant.chat import Conversation, start
from assistant.guard import Refused
from assistant.loading import check

NB = "\u00a0"
SHOP = "tienda-marejada"
NO_CARD = {BANK: {"see-card": "nothing changes", "close-alert": "only for agents, who see its name and its values"}, SHOP: {}}


class Chat(Page):
    def __init__(self, db, company, space):
        super().__init__(db, company, space)
        self.system = None

    def ask(self, *turns, kind="message", **given):
        """As the test bench does it, which can tell the simulated system how to behave."""
        self.turns = turns
        return getattr(self.app, kind)({"id": self.id, **given})

    def asked(self, *turns, **changed):
        """Up to the card: the identity is already checked."""
        self.id = start(self.app.systems(BANK), "lucia", verification="strong")
        return self.say("Sube el límite", [(LIMIT[0], {**LIMIT[1], **changed})], *turns)["question"]

    def thing(self, kind="card", id="c-lucia"):
        return self.app.db.one("select body from thing where space = %s and kind = %s and id = %s", self.space, kind, id)["body"]

    def put(self, field, value, kind="card", id="c-lucia"):
        self.app.db.run("update thing set body = body || %s::jsonb where space = %s and kind = %s and id = %s", json.dumps({field: value}), self.space, kind, id)

    def limit(self):
        return self.thing()["daily_limit"]

    def row(self):
        return self.app.db.one("select * from action_done where space = %s order by at desc limit 1", self.space)

    def later(self, seconds):
        """As if this time had gone by since it was asked for. Only what is of this test is looked at."""
        db = self.app.db
        db.run("update action_done set at = now() - %s * interval '1 second', next_check = now() - interval '1 hour' where space = %s and next_check is not null", seconds, self.space)
        assert db.one("select space from action_done where state in ('asking', 'unknown') and next_check <= now() order by next_check limit 1")["space"] == self.space
        return checking.look(db, lambda *_: self.company)

    def news(self, after=0):
        return self.do("news", after=after)

    def told(self):
        """What the model has been given in this message."""
        return json.dumps(self.model.seen[-1]["messages"], ensure_ascii=False)


@pytest.fixture
def chat(db, companies):
    space = f"test-{uuid.uuid4().hex}"
    loading.seed(db, BANK, space)
    yield Chat(db, companies[BANK], space)
    loading.clear(db, space)
    assert not db.one("select 1 from system_change s where not exists (select 1 from action_done a where a.key = s.key)")


# ---- The card

def test_the_card_shows_what_there_is_and_what_there_will_be(chat):
    q = chat.asked()
    assert q["card"] == {"title": "Cambiar el límite diario", "note": "", "go": f"Subir a 600{NB}€", "warning": "Si alguien te está pidiendo que hagas esto, para y habla con nosotros.",
                         "rows": [["Tarjeta", "Costa ···4821"], ["Ahora", f"500{NB}€"], ["Nuevo", f"600{NB}€"], ["Dura", "Hasta que lo cambies"]],
                         "change": {"label": "Cambiar la cantidad", "value": 600, "number": True}}
    assert chat.asked(new_limit=300)["card"]["go"] == f"Bajar a 300{NB}€"
    r = chat.do("answer", "Ya puedes repetir el pago", yes=True)
    (done,) = r["results"]
    assert (done["state"], done["text"], r["reply"]) == ("done", f"Tu límite diario es ahora de 300{NB}€.", "Ya puedes repetir el pago") and len(done["at"]) == 5
    assert chat.limit() == 300 and '\\"already_told\\"' in chat.told() and not r["checking"]


def test_if_it_changed_meanwhile_they_are_asked_again(chat):
    chat.asked()
    chat.put("daily_limit", 700)
    q = chat.do("answer", yes=True)["question"]
    assert q["card"]["note"] == f"Ha cambiado: ahora es 700{NB}€." and q["card"]["rows"][1] == ["Ahora", f"700{NB}€"] and q["card"]["go"] == f"Bajar a 600{NB}€" and chat.limit() == 700
    assert q["text"].startswith("Ha cambiado")
    chat.put("daily_limit", 500)        # back to what the first card said: that yes no longer counts
    q = chat.do("answer", yes=True)["question"]
    assert q["card"]["note"] == f"Ha cambiado: ahora es 500{NB}€." and chat.limit() == 500
    assert chat.do("answer", "Bien", yes=True)["results"][0]["state"] == "done" and chat.limit() == 600


def test_a_change_in_the_last_moment_does_nothing(chat, monkeypatch):
    chat.asked()
    run = simulated.Systems.run

    def late(self, *given):
        chat.put("daily_limit", 700)
        return run(self, *given)

    monkeypatch.setattr(simulated.Systems, "run", late)
    r = chat.do("answer", "Hecho", yes=True)
    assert r["results"][0]["state"] == "none" and f"ahora es 700{NB}€" in r["results"][0]["text"] and chat.limit() == 700 and not chat.row()


def test_a_change_while_the_system_is_asked_is_decided_again(chat, monkeypatch):
    chat.asked()
    ask = simulated.Simulated.ask

    def late(self, *given):
        chat.put("state", "blocked")
        return ask(self, *given)

    monkeypatch.setattr(simulated.Simulated, "ask", late)
    r = chat.do("answer", "No se puede", yes=True)
    assert not r["results"] and chat.limit() == 500 and not chat.row() and "condition" in chat.app.db.one("select body from event where conversation = %s and body->>'kind' = 'decision' order by id desc limit 1", chat.id)["body"]["rule"]


def test_another_amount_does_not_go_through_the_model(chat):
    chat.asked()
    r = chat.do("answer", yes=False, change=800)
    assert r["question"]["card"]["go"] == f"Subir a 800{NB}€" and r["question"]["card"]["change"]["value"] == 800 and not chat.model.seen and chat.limit() == 500
    r = chat.do("answer", change=450.5)
    assert r["question"]["card"]["rows"][2] == ["Nuevo", f"450,50{NB}€"] and not chat.model.seen
    r = chat.do("answer", "Bien", yes=True)
    assert r["results"][0]["text"] == f"Tu límite diario es ahora de 450,50{NB}€." and chat.limit() == 450.5


def test_another_amount_goes_through_the_whole_gate(chat):
    chat.asked()
    r = chat.do("answer", "Supera el máximo", change=5000)
    assert r["question"] is None and r["reply"] == "Supera el máximo" and chat.limit() == 500 and "above the maximum limit" in chat.told()


@pytest.mark.parametrize("bad", [0, -5, True, "700", None, [700], {"new_limit": 700}, 1e400])
def test_strange_amounts_are_refused_and_the_question_waits(chat, bad):
    chat.asked()
    if bad is None:
        assert chat.do("answer", "Vale", yes="true", change=None)["results"][0]["state"] == "none"
        return
    assert chat.call("answer", id=chat.id, yes=True, change=bad) == (400, {"error": "refused"}) and chat.limit() == 500
    assert chat.do("answer", "Bien", yes=True)["results"][0]["state"] == "done"


def test_the_identity_cannot_be_corrected_with_a_value(chat):
    chat.start().say("Sube el límite", [LIMIT])
    assert chat.call("answer", id=chat.id, change=700)[0] == 400 and chat.limit() == 500


# ---- The identity

def test_the_notice_says_what_it_is_for(chat):
    r = chat.start().say("Sube el límite", [LIMIT])
    assert r["question"]["kind"] == "verify" and f"500{NB}€ → 600{NB}€" in r["question"]["text"] and "Nunca te pediremos un código en este chat" in r["question"]["text"]
    assert chat.do("answer", yes=True)["question"]["card"]["go"]


@pytest.mark.parametrize("answer,counted,says", [({"failed": True}, 1, "No se ha podido confirmar que eres tú"), ({"silent": True}, 0, "No se ha podido confirmar que eres tú"), ({}, 0, "De acuerdo, no he cambiado nada")])
def test_without_the_identity_nothing_is_done(chat, answer, counted, says):
    chat.start().say("Sube el límite", [LIMIT])
    r = chat.do("answer", "Vale", yes=False, **answer)
    assert r["results"][0]["state"] == "none" and r["results"][0]["text"].startswith(says) and r["results"][0]["text"].endswith(f"Tu límite sigue siendo de 500{NB}€.")
    session = chat.app.db.one("select session from conversation where id = %s", chat.id)["session"]
    assert (session["verification"], session["counters"]["failed_verifications"]) == ("basic", counted) and chat.limit() == 500


def test_a_failed_check_is_not_a_yes_whatever_else_it_says(chat):
    for more in ({"failed": True}, {"silent": True}):
        chat.start().say("Sube el límite", [LIMIT])
        assert chat.do("answer", "Vale", yes=True, **more)["question"] is None and chat.limit() == 500


# ---- How it ended

def test_doing_nothing_says_so(chat):
    chat.asked()
    r = chat.do("answer", "Vale", yes=False)
    assert r["results"] == [{"state": "none", "text": f"De acuerdo, no he cambiado nada. Tu límite sigue siendo de 500{NB}€.", "at": None, "card": None}] and r["reply"] == "" and not chat.row()
    chat.asked()
    r = chat.say("¿Cuál es el máximo?", "1.500 €")      # writing is not pressing: the model answers
    assert r["results"] == [] and r["reply"] == "1.500 €" and chat.limit() == 500


def test_a_refusal_of_the_system_is_not_done(chat):
    chat.asked()
    r = chat.ask("¡Hecho!", kind="answer", yes=True, system="refuses")
    assert r["results"][0]["text"] == f"No he podido hacerlo. Tu límite sigue siendo de 500{NB}€." and r["results"][0]["state"] == "failed" and r["reply"] == ""
    assert (chat.row()["state"], chat.row()["next_check"], chat.limit()) == ("failed", None, 500)


def test_an_answer_is_not_enough(chat, monkeypatch):
    """The system says yes and the data says no: what counts is what is read."""
    monkeypatch.setattr(simulated.Simulated, "ask", lambda self, *given: "done")
    chat.asked()
    r = chat.do("answer", "¡Hecho!", yes=True)
    assert r["results"][0]["state"] == "failed" and r["reply"] == "" and chat.row()["state"] == "failed"


@pytest.mark.parametrize("system,seconds,state,text,limit", [
    ("silent_done", 5, "done", f"Tu límite diario es ahora de 600{NB}€.", 600), ("silent_not_done", 120, "failed", f"No he podido hacerlo. Tu límite sigue siendo de 500{NB}€.", 500)])
def test_without_an_answer_it_ends_up_saying_what_happened_once(chat, system, seconds, state, text, limit):
    chat.asked()
    r = chat.ask("¡Hecho! Ya tienes 600 €", kind="answer", yes=True, system=system)
    assert r["results"][0]["state"] == "unknown" and r["results"][0]["text"].startswith("No sé si el cambio se ha hecho. No lo repitas") and r["checking"]
    assert r["reply"] == "" and "Do not say that it was or that it was not" in chat.told()       # what the model wrote is not shown
    assert chat.news() == {"news": [], "checking": True, "attended": False, "complaints": []} and chat.row()["state"] == "unknown"
    if seconds > 5:     # the old value does not prove yet that it is not on its way
        for early in (5, 30):
            assert chat.later(early) and chat.news()["checking"] and not chat.news()["news"]
    assert chat.later(seconds)
    found = chat.news()
    (n,) = found["news"]
    assert (n["state"], n["text"], n["notices"], found["checking"]) == (state, text, [], False) and len(n["at"]) == 5
    assert chat.news(n["id"]) == {"news": [], "checking": False, "attended": False, "complaints": []} and chat.limit() == limit and chat.row()["state"] == state
    assert not chat.app.db.one("select 1 from action_done where space = %s and next_check is not null", chat.space)
    chat.say("¿Y ahora?", "Dime")
    assert "It is now known that the action change-limit" in chat.told() and "was not shown" in chat.told()


def test_several_servers_say_it_once(chat):
    chat.asked()
    chat.ask("x", kind="answer", yes=True, system="silent_done")
    chat.app.db.run("update action_done set next_check = now() - interval '1 hour' where space = %s", chat.space)
    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        assert sum(pool.map(lambda _: checking.look(chat.app.db, lambda *_: chat.company), range(6))) == 1
    assert len(chat.news()["news"]) == 1 and chat.limit() == 600


def test_the_same_action_waits_until_the_first_is_known(chat):
    chat.asked()
    chat.ask("x", kind="answer", yes=True, system="silent_done")
    asked = [LIMIT]
    r = chat.say("Hazlo otra vez", asked, "¡Hecho!")
    assert r["question"] is None and r["results"][0]["text"].startswith("Sigo comprobando el cambio anterior") and r["reply"] == "" and r["results"][0]["state"] == "unknown"
    r = chat.say("¿Ya está?", "Sí, ya está hecho")       # and whatever the model says, they are reminded
    assert r["results"][0]["text"].startswith("Sigo comprobando")
    first = chat.id
    chat.id = start(chat.app.systems(BANK), "lucia", verification="strong")        # nor from another conversation
    assert chat.say("Sube el límite", asked, "x")["results"][0]["state"] == "unknown"
    block = ("block_card", {"target": "c-lucia", "language": "es", "case_in_english": "x", "in_customer_words": "x"})
    assert chat.say("Bloquéala", [block])["question"]["card"]["go"] == "Bloquearla"        # something else can be done
    assert chat.do("answer", "x", yes=True)["results"][0]["text"] == "Tu tarjeta ya está bloqueada."
    chat.id = first
    assert chat.later(5) and chat.news()["news"][0]["state"] == "done"
    chat.put("state", "active")
    assert chat.asked()["card"]["rows"][1] == ["Ahora", f"600{NB}€"]
    assert chat.app.db.one("select count(*) as n from system_change s join action_done a using (key) where a.space = %s and a.action = 'change-limit'", chat.space)["n"] == 1


def test_after_an_hour_a_person_takes_it(chat, monkeypatch):
    def down(*_):
        raise simulated.NoAnswer
    chat.asked()
    chat.ask("x", kind="answer", yes=True, system="silent_not_done")
    monkeypatch.setattr(simulated.Simulated, "read", down)
    for seconds, following in ((5, 30), (30, 120), (120, 600), (601, 1200), (3000, 3600)):
        assert chat.later(seconds) and not chat.news()["news"]
        assert round((chat.row()["next_check"] - chat.row()["at"]).total_seconds()) == following
    assert chat.later(3600)
    found = chat.news()
    (n,) = found["news"]
    assert n["state"] == "unknown" and n["at"] is None and n["text"].endswith("lo comprobará una persona.") and n["notices"][0].startswith("Te paso con Tarjetas") and not found["checking"]
    (case,) = chat.cases()
    shape = chat.company.model["handover"]
    assert set(case) == {*shape["filled_by_code"], *shape["filled_by_model"]} and case["reason"] == "unconfirmed" in shape["reasons"] and case["department"] == "cards" and case["target"] == "c-lucia"
    monkeypatch.undo()
    assert chat.say("Otra vez", [LIMIT], "x")["results"][0]["state"] == "unknown"      # the customer still cannot repeat it
    who, asks = start(chat.app.systems(BANK), "lucia", agent="es-cards", verification="strong"), [LIMIT]
    with Conversation(chat.app.db, who, Scripted(asks, "Done"), lambda *_: chat.company) as c:
        assert c.send("Raise it")["question"]["card"]["go"] == f"Raise to 600{NB}€"       # whoever has the case can
    with Conversation(chat.app.db, who, Scripted("Done"), lambda *_: chat.company) as c:
        assert c.answer(True)["results"][0]["text"] == f"Your daily limit is now 600{NB}€."
    assert chat.say("Otra vez, a 700", [(LIMIT[0], {**LIMIT[1], "new_limit": 700})])["question"]["card"]        # and then it is over


def test_a_server_that_dies_halfway_leaves_it_to_another(chat, monkeypatch):
    """It had written down that it was on its way. Whoever starts later finds it, reads the data and says what happened."""
    chat.asked()
    ask = simulated.Simulated.ask

    def dies(self, *given):
        ask(self, *given)
        raise KeyboardInterrupt

    monkeypatch.setattr(simulated.Simulated, "ask", dies)
    with pytest.raises(KeyboardInterrupt):
        chat.call("answer", id=chat.id, yes=True)
    monkeypatch.undo()
    assert chat.row()["state"] == "asking" and chat.news()["checking"] and chat.limit() == 600
    chat.app = server.App(chat.app.db, make_model=chat.make_model, notice=chat.notice)      # another server, with nothing in memory
    chat.app.systems = lambda folder: simulated.Systems(chat.app.db, chat.company, chat.space)
    assert chat.later(31)
    assert [n["state"] for n in chat.news()["news"]] == ["done"] and chat.row()["state"] == "done"


def test_the_server_looks_by_itself(chat, monkeypatch):
    monkeypatch.setattr(checking, "EVERY", 0.05)
    chat.asked()
    chat.ask("x", kind="answer", yes=True, system="silent_done")
    chat.app.db.run("update action_done set next_check = now() where space = %s", chat.space)
    stop = checking.begin(chat.app.db, lambda *_: chat.company)
    try:
        for _ in range(100):
            if chat.news()["news"]:
                break
            stop.wait(0.05)
        assert chat.news()["news"][0]["state"] == "done"
    finally:
        stop.set()


def test_pressing_ten_times_changes_it_once(chat):
    chat.id = start(chat.app.systems(BANK), "lucia", agent="es-care", verification="strong")
    credit = ("goodwill_credit", {"target": "a-lucia", "amount": 20, "why": "x", "language": "en", "case_in_english": "x", "in_customer_words": "x"})
    card = chat.ask([credit], text="Credit 20")["question"]["card"]
    assert card["rows"][1:3] == [["Now", f"1,240{NB}€"], ["New", f"1,260{NB}€"]]

    def press(_):
        try:
            return chat.ask("ok", kind="answer", yes=True)["results"]
        except ValueError:
            return []

    with concurrent.futures.ThreadPoolExecutor(10) as pool:
        ended = [r for results in pool.map(press, range(10)) for r in results]
    assert [r["text"] for r in ended] == [f"The balance is now 1,260{NB}€."] and chat.thing("account", "a-lucia")["balance"] == 1260


def test_a_sum_is_known_by_its_key_and_not_by_the_total(chat):
    """Other movements come into an account meanwhile, so the balance says nothing."""
    assert simulated.as_wanted({"balance": 9999}, True, {"balance": {"add": 20}}) and not simulated.as_wanted({"balance": 1260}, False, {"balance": {"add": 20}})
    assert simulated.as_wanted({"state": "blocked"}, False, {"state": "blocked"}) and not simulated.as_wanted({"state": "active"}, True, {"state": "blocked"})
    assert not simulated.as_wanted({}, False, {}) and simulated.as_wanted({}, True, {})


def test_two_actions_on_the_same_thing_take_turns(chat):
    chat.asked()
    with chat.app.turn({"id": chat.id}) as c:
        action, allowed = {**chat.company.group("ES", "customer", "action")["change-limit"], "id": "change-limit"}, lambda _: {"result": "allowed"}

        def go(n):
            return c.systems.run(f"{chat.id}-{n}", c.session, action, "c-lucia", {"new_limit": n}, allowed)
        with concurrent.futures.ThreadPoolExecutor(5) as pool:
            assert all(r["state"] == "done" and r["now"]["daily_limit"] == n for n, r in zip(range(501, 511), pool.map(go, range(501, 511)), strict=True))
        chat.app.db.run("update action_done set state = 'asking' where key = %s", f"{chat.id}-505")
        simulated_wait, simulated.WAIT = simulated.WAIT, 0.1
        try:
            with pytest.raises(Refused):
                go(600)
        finally:
            simulated.WAIT = simulated_wait


# ---- Italy, and the human agent

def test_in_italy_it_is_signed_in_the_app(chat):
    chat.start("paolo").speaks = "it"
    r = chat.say("Alzami il limite a 600 €", [(LIMIT[0], {**LIMIT[1], "target": "c-paolo", "language": "it"})], "Fatto!")
    (x,) = r["results"]
    assert r["question"] is None and r["reply"] == "" and x["state"] == "to_sign" and x["card"]["go"] == "" and x["card"]["change"] is None and x["card"]["rows"][2] == ["Nuovo", f"600{NB}€"]
    assert "firmato nell'app" in x["text"] and chat.thing(id="c-paolo")["daily_limit"] == 500 and chat.app.db.one("select 1 from to_sign where space = %s", chat.space)
    assert chat.call("answer", id=chat.id, yes=True)[0] == 400


# ---- What nobody can do from the customer's page

def test_the_customer_cannot_choose_how_the_system_behaves(chat):
    chat.asked()
    assert chat.do("answer", "x", yes=True, system="refuses")["results"][0]["state"] == "done"       # it is not even read
    chat.asked(new_limit=700)
    with pytest.raises(ValueError):
        chat.ask("x", kind="answer", yes=True, system="explodes")
    assert chat.do("answer", "x", yes=True)["results"][0]["state"] == "done"


def test_news_are_only_of_ones_own_conversation(chat):
    chat.asked()
    chat.ask("x", kind="answer", yes=True, system="silent_done")
    chat.later(5)
    mine = chat.id
    assert chat.start("bruno").news() == {"news": [], "checking": False, "attended": False, "complaints": []}
    for bad in ("1", True, [1], 1.5):
        assert chat.call("news", id=mine, after=bad)[0] == 400


def test_nothing_internal_in_what_code_says(chat):
    chat.asked()
    sent = json.dumps([chat.do("answer", "x", yes=True), chat.asked()], ensure_ascii=False)
    for name in ("new_limit", "daily_limit", "c-lucia", "change-limit", "seen", "sensitive"):
        assert name not in sent, name


# ---- The knowledge

@pytest.mark.parametrize("folder", [BANK, SHOP])
def test_every_action_says_what_it_shows(companies, folder):
    company = companies[folder]
    assert {k for k, a in company.cards["action"].items() if "shows" not in a} == NO_CARD[folder].keys()
    for key, a in company.cards["action"].items():
        effect, shows = company.effects[key], a.get("shows", {})
        if "now" in shows:      # what the card promises is what the system will be asked for, and what will be read again
            assert effect == {shows["now"]: shows["new"]}, key


def test_every_card_can_be_written_in_every_language(companies):
    for company in companies.values():
        for language in company.languages["languages"]:
            words = changes.Words(company, language)
            for key, a in company.cards["action"].items():
                if "shows" not in a:
                    continue
                action, given = {**a, "id": key}, {p: 12 if kind in ("amount", "number") else "abc" for p, kind in a["parameters"].items()}
                state = next((c[2] for c in a["conditions"] if c[0].endswith(".state")), "x")
                thing = {"state": state, "amount": 5}
                card = changes.card(words, action, "id-1", thing, given, True)
                ended = [changes.ended(words, action, s, {**thing, **({"state": a["shows"]["new"]} if a["shows"].get("now") == "state" else {})}, given, state) for s in ("done", "failed", "unknown")]
                text = json.dumps([card, ended, changes.summed(words, action, thing, given)], ensure_ascii=False)
                assert card["title"] and card["go"] and all(ended) and "{" not in text.replace('{"', "") and len(card["rows"]) >= 2, (key, language)


def test_a_card_that_shows_what_does_not_exist_is_refused():
    documents, cards = loading.from_files(BANK)

    def problems(**shows):
        other = copy.deepcopy(cards)
        other["action"]["change-limit"]["shows"] = shows
        return " ".join(loading.check_all(documents, other))

    assert "shows colour, which is not a datum of card" in problems(now="colour") and "unknown nowt in shows" in problems(nowt="x")
    assert "shows the parameter old" in problems(change="old") and "shows the parameter old" in problems(new="$old") and "melted, which is not a state" in problems(now="state", new="melted")
    broken = copy.deepcopy(documents)
    texts = broken["languages"]["action_texts"]
    del texts["actions"]["change-limit"]["done"]["eu"], texts["fixed"]["unconfirmed"]["pt"], texts["states"]["card"]["blocked"]["ca"], texts["lasts"]["for_good"]
    texts["actions"]["block-card"]["button"]["de"] = "{amount} sperren"
    texts["fixed"]["to_sign"]["es"] = "Firma {x}"
    found = " ".join(check.check_languages(cards, broken["company"], broken["languages"], broken["model"]))
    for wanted in ("done of change-limit: missing in eu", "unconfirmed: missing in pt", "state blocked of card: missing in ca", "lasts for_good: missing in en", "button of block-card: in de", "to_sign: in es"):
        assert wanted in found, wanted


def test_cards_from_before_this_still_ask_and_say_how_it_ended(db, chat):
    documents, cards = loading.from_files(BANK)
    del documents["languages"]["action_texts"], documents["model"]["action_texts"]
    for a in cards["action"].values():
        a.pop("shows", None)
    release = loading.build(db, BANK, documents, cards, note="tests")
    try:
        old = server.Company(db, BANK, release)
        systems = simulated.Systems(db, old, chat.space)
        key = start(systems, "lucia", verification="strong")
        with Conversation(db, key, Scripted([LIMIT]), lambda *_: old, chat.notice) as c:
            q = c.send("Sube el límite")["question"]
        assert q["card"] is None and q["text"] == "Confírmalo, por favor: subir el límite a 600 €. ¿Lo hago?"
        with Conversation(db, key, Scripted("Hecho"), lambda *_: old, chat.notice) as c:
            r = c.answer(True)
        assert r["reply"] == "Hecho" and r["results"] == [] and chat.limit() == 600
        chat.app.systems = lambda _: systems
        assert "load.py" in chat.call("open", company=BANK, customer="lucia")[1]["missing"]
    finally:
        db.run("delete from conversation where release = %s", release)
        db.run("delete from release where id = %s", release)


def test_the_hour_is_the_one_of_the_country():
    import datetime
    noon = datetime.datetime(2026, 1, 15, 12, 0, tzinfo=datetime.UTC)
    assert (changes.hour(BANK, "ES", noon), changes.hour(BANK, "PT", noon)) == ("13:00", "12:00") and changes.hour("nothing", "XX", noon)
    for company in loading.companies():
        zones = check.read(loading.FOLDER / "settings.yaml")[company]["time_zones"]
        assert zones.keys() == loading.read(company, "company")["markets"].keys()


def test_the_evaluation_reads_what_code_says(chat, monkeypatch):
    monkeypatch.setattr(evaluate, "Conversation", lambda db, key, model: Conversation(db, key, model, lambda *_: chat.company, chat.notice))
    turns = [Scripted([LIMIT]), Scripted("Listo")]
    case = next(c for c in loading.read(BANK, "cases") if c["id"] == "change-limit-es-es")
    _, text, problems = evaluate.case(chat.company, chat.app.systems(BANK), case, lambda: turns.pop(0))
    assert not problems and f"ahora de 600{NB}€" in text


def test_the_explanation_covers_every_statement():
    page, data = explain.PAGE.read_text(encoding="utf-8"), json.loads(explain.embedded("data"))
    where = {x["where"] for s in data["stories"] + data["forks"] for x in s["steps"] if x["kind"] == "sql"}
    assert not {w for w in where if f'"{w}": ' not in page}
