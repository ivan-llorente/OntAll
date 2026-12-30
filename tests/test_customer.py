"""The customer's page: its notice, a person at any time, the language, where a reply comes from and "Not right". No key."""
import concurrent.futures
import copy
import http.client
import json
import re
import threading
import uuid

import pytest

from scripted import Scripted

import server
from assistant import chat, front, loading
from assistant.knowledge import Company
from assistant.loading import check

BANK = "banco-de-pruebas"
LIMIT = ("change_limit", {"target": "c-lucia", "new_limit": 600, "language": "es", "case_in_english": "Higher limit", "in_customer_words": "subir el límite a 600 €"})


class Page:
    """What the page does, from the same calls. The conversations are in a space of their own, with cards that are not published."""

    def __init__(self, db, company, space):
        self.app = server.App(db, make_model=self.make_model, notice=self.notice)
        self.company, self.space, self.turns, self.signals, self.speaks, self.down, self.model = company, space, [], [], "es", False, None
        self.app.systems = lambda folder: server.Systems(db, company, space)
        self.id = None

    def make_model(self):
        if self.down:
            raise RuntimeError("no model")
        self.model = Scripted(*self.turns)
        return self.model

    def notice(self, company, model, text, earlier):
        return {"signals": self.signals, "language": self.speaks, "case_in_english": "What the reader understood"}

    def call(self, name, **given):
        return front.answer(self.app, name, json.dumps(given))

    def start(self, customer="lucia", **given):
        status, r = self.call("start", company=BANK, customer=customer, **given)
        assert status == 200
        self.id = r["id"]
        return self

    def do(self, name, *turns, **given):
        self.turns = turns
        status, r = self.call(name, id=self.id, **given)
        assert status == 200, r
        return r

    def say(self, text, *turns, **given):
        return self.do("message", *turns, text=text, **given)

    def press_send(self, r, answers=None, **given):
        """Sends the request that a reply, or the button of a person, left on the screen."""
        found = r["request"] if "request" in r else next(x for x in r["requests"] if not x["sent"])
        return self.do("send", request=found["id"], answers=answers or (found["languages"] and "translation"), **given)

    def cases(self):
        return list(self.app.systems(BANK).cases().values())

    def reports(self):
        return self.app.db.all("select * from fault_report where conversation = %s order by id", self.id)


@pytest.fixture
def page(db, companies):
    space = f"test-{uuid.uuid4().hex}"
    loading.seed(db, BANK, space)
    yield Page(db, companies[BANK], space)
    loading.clear(db, space)
    assert not db.one("select 1 from fault_report r where not exists (select 1 from conversation c where c.id = r.conversation)")


def opens(*topics):
    return [("open_topic", {"topic": t}) for t in topics]


def rests(text, *ids):
    return [text, ("sources_used", {"ids": list(ids)})]


# ---- The texts

def test_every_text_is_in_every_language(companies):
    for name in companies:
        documents, cards = loading.from_files(name)
        assert not loading.check_all(documents, cards)
        for lack in ("hello", "theft"):
            broken = copy.deepcopy(documents)
            del broken["languages"]["interface_texts"][lack]["pt"]
            assert f"interface text {lack}: missing in pt" in loading.check_all(broken, cards)
        broken = copy.deepcopy(documents)
        broken["languages"]["interface_texts"]["already"]["es"] = "Ya la tiene {equipo}"
        broken["languages"]["interface_texts"]["helo"] = {}
        del broken["languages"]["markets"]["PT"]["en"]
        assert set(loading.check_all(broken, cards)) == {"interface text already: in es its blanks are not department", "interface text helo: nothing uses it",
                                                         "market PT: no name in en"}


def test_the_page_uses_only_texts_that_exist(companies):
    code = "".join(f.read_text(encoding="utf-8") for f in (server.HERE / "web/app/(customer)").rglob("*.ts*"))
    known = set(companies[BANK].model["interface_texts"])
    used = {m for m in re.findall(r'"([a-z_]+)"', code)} & known
    assert used == known, known - used


def test_cards_from_before_the_page_still_work(companies):
    documents, cards = loading.from_files(BANK)
    del documents["languages"]["interface_texts"], documents["languages"]["markets"], documents["model"]["interface_texts"]
    assert not loading.check_all(documents, cards)


def test_the_teams_of_the_buttons_exist(companies):
    for name, company in companies.items():
        for team in front.teams(name).values():
            assert all(team in company.group(m, "customer", "department") for m in company.info["markets"]), (name, team)


# ---- Opening it

def test_what_the_page_gets_before_anybody_writes(page):
    _, r = page.call("open", company=BANK, customer="greta")
    assert r["texts"]["hello"][r["main"]].startswith("Hallo. Ich bin ein Assistent mit künstlicher Intelligenz") and r["texts"]["hello"]["gl"].startswith("Ola.")
    assert r["languages"] == {"here": ["de", "en"], "others": ["ca", "es", "eu", "fr", "gl", "it", "pt"]} and r["countries"]["es"] == "Alemania"
    assert r["urgent"]["all_day"] and r["urgent"]["names"]["de"] == "Sicherheit" and r["customer"] == "Greta"
    assert not page.app.db.one("select 1 from conversation where space = %s", page.space)      # looking does not begin anything


def test_without_a_customer_or_a_company(page):
    for customer in (None, "nobody", 3, ["lucia"]):
        _, r = page.call("open", company=BANK, customer=customer)
        assert "customer" not in r and {"id": "lucia", "name": "Lucía", "market": "Spain"} in r["customers"]
    assert "missing" in page.call("open", company="nothing")[1]


def test_the_shop_opens_too(db, published):
    app = server.App(db)
    status, r = front.answer(app, "open", json.dumps({"company": "tienda-marejada", "customer": "elsa"}))
    if db.one("select 1 from thing where space = 'tienda-marejada'"):
        assert status == 200 and r["urgent"] is None and r["texts"]["hello"]["pt"]


# ---- A person

def test_a_person_with_the_model_down_is_one_case(page):
    page.start().down = True
    assert page.call("message", id=page.id, text="¿Cuánto cuesta la tarjeta?") == (500, {"error": "failed"})
    r = page.do("person")
    assert {"id": "cards", "names": {**page.company.languages["departments"]["cards"]}} in r["teams"] and r["unsure"] and not page.cases()
    r = page.do("person", team="cards", language=None)
    assert r["texts"] == [] and not r["request"]["sent"] and not r["already"] and not page.cases() and r["team"]["hours"].startswith("Every day")
    assert page.do("person")["request"]["id"] == r["request"]["id"]       # the same card, until it is sent
    assert re.fullmatch("[0-9A-F]{6}", page.press_send(r)["number"])
    for given in ({}, {"team": "cards"}, {"team": "lending"}, {"unsure": True}):
        again = page.do("person", **given)
        assert again["already"] and again["texts"] == [] and again["team"]["names"]["en"] == "Cards"
    (case,) = page.cases()
    assert case["reason"] == "customer_asks" and case["original_words"] == "¿Cuánto cuesta la tarjeta?" and case["department"] == "cards"
    shape = page.company.model["handover"]
    assert set(case) == {*shape["filled_by_code"], *shape["filled_by_model"]} and case["reason"] in shape["reasons"]


def test_not_knowing_the_team_goes_to_customer_care(page):
    r = page.start().do("person", unsure=True)
    assert r["team"]["names"]["en"] == "Customer Care" and page.press_send(r) and len(page.cases()) == 1


def test_the_topic_opened_says_the_team(page):
    page.start().say("¿Qué impuestos pago?", opens("savings-tax"), "El 19 %")
    r = page.do("person")
    assert r["team"]["names"]["en"] == "Savings" and page.press_send(r)
    assert "Savings" not in page.cases()[0]["summary_en"] and "looked at" in page.cases()[0]["summary_en"]
    page.start().say("Dos cosas", opens("savings-tax", "card-limits"), "Vale")
    assert len(page.do("person")["teams"]) == 7


def test_pressing_many_times_at_once_is_one_case(page):
    page.start()
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        found = list(pool.map(lambda n: page.call("person", id=page.id, team=["cards", "savings"][n % 2]), range(10)))
    assert all(status == 200 for status, _ in found) and len({r["request"]["id"] for _, r in found}) == 2 and not page.cases()      # one card for each team
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        sent = list(pool.map(lambda x: page.call("send", id=page.id, request=x[1]["request"]["id"]), found))
    assert {status for status, _ in sent} <= {200, 400} and len({r["number"] for _, r in sent if r.get("number")}) == 1 and len(page.cases()) == 1


def test_a_person_does_not_wait_for_the_assistant(page):
    page.start().turns = ["Hola"]
    with page.app.turn({"id": page.id}) as chat:
        assert page.call("message", id=page.id, text="hola") == (409, {"error": "busy"})
        page.press_send(page.do("person", team="cards"))
        page.turns = []
        chat.send("hola")       # it saves what it had, which did not know about the person
    r = page.say("¿sigues ahí?", "Sí")
    assert "asked for a person with a button" in json.dumps(page.model.seen[-1]["messages"]) and r["reply"] == "Sí"
    page.say("¿y ahora?", "Sí")
    assert json.dumps(page.model.seen[-1]["messages"]).count("asked for a person with a button") == 1 == json.dumps(page.model.seen[-1]["messages"]).count("somebody has it now")
    page.signals = ["upset"]
    page.say("¡inútiles!", "Lo siento")
    page.say("¡inútiles!", "Lo siento")
    assert len(page.cases()) == 1         # somebody already has it


def test_theft_goes_to_security_even_if_somebody_has_the_case(page):
    page.press_send(page.start().do("person", team="cards"))
    r = page.do("person", urgent=True)
    assert not r["already"] and r["team"]["all_day"] and r["team"]["names"]["es"] == "Seguridad"
    assert page.do("person", urgent=True)["already"]
    assert [(c["department"], (c["escalation"] or {}).get("urgent")) for c in page.cases()] == [("security", True), ("cards", None)]


def test_a_team_that_does_not_speak_the_language_says_so(page):
    r = page.start("jonas").do("person", team="savings", language="de")
    assert r["request"]["languages"] == ["translation", "es", "ca", "en"] and r["request"]["names"]["de"] == "Sparen"
    assert page.call("send", id=page.id, request=r["request"]["id"]) == (400, {"error": "refused"}) and not page.cases()      # the language is needed
    assert page.press_send(r, "ca")
    assert page.cases()[0]["human_language"] == ["es", "ca", "en", "translation"] and page.cases()[0]["language_chosen"] == "ca"


# ---- The language

def test_a_language_that_was_chosen_stays_until_it_is_let_go(page):
    page.start(language="es").speaks = "en"
    r = page.say("How much is the card?", "La tarjeta es gratis", language="es")
    assert r["language"] == "es" and "chose to be answered in Spanish" in page.model.seen[0]["system"] and "language of the customer's last message" not in page.model.seen[0]["system"]
    asks = [("change_limit", {**LIMIT[1], "language": "en"})]
    r = page.say("Raise it to 600", asks, language="es")
    assert r["question"]["text"].startswith("Confirma en la app que eres tú. Hemos enviado un aviso a la app: Cambiar el límite diario: 500\u00a0€ → 600\u00a0€.")
    r = page.say("Thanks, and now?", "Thanks", "Of course", language=None)
    assert r["language"] == "en" and "chose to be answered" not in page.model.seen[0]["system"] and "language of the customer's last message" in page.model.seen[0]["system"]
    r = page.say("Eta orain?", "Bai", language="eu")
    assert r["language"] == "eu" and "answered in Basque" in page.model.seen[0]["system"]
    assert page.app.db.one("select session->>'market' as m from conversation where id = %s", page.id)["m"] == "ES"      # the country does not move


@pytest.mark.parametrize("language", ["xx", 3, ["es"], "es; drop"])
def test_an_unknown_language_is_refused(page, language):
    assert page.start().call("message", id=page.id, text="hola", language=language) == (400, {"error": "refused"})
    assert page.say("hola", "Hola")["reply"] == "Hola"       # and the conversation is still free


# ---- Where it comes from

def test_the_source_is_the_text_of_the_country(page):
    page.speaks = "de"
    seen = {}
    for customer in ("jonas", "greta"):
        r = page.start(customer).say("Wie viel Steuern?", opens("savings-tax"), rests("So viel.", "tax-on-interest"))
        assert r["reply"] == "So viel." and len(page.model.seen) == 2      # saying the sources does not cost another call
        (seen[customer],) = r["sources"]
        assert r["looked"] == []
    whole = page.company.db.one("select body from source_card where release = %s and id = 'tax-on-interest'", page.company.release)["body"]
    for customer, market in (("jonas", "ES"), ("greta", "DE")):
        own = whole["by_market"][market]
        assert seen[customer]["text"] == own["answer"] and seen[customer]["links"] == [s["where"] for s in check.sources(own)] and seen[customer]["reviewed"] == whole["reviewed"]
    assert seen["jonas"]["text"] != seen["greta"]["text"]
    assert page.say("Danke", "Gern")["sources"] == []       # and the conversation goes on after the tool that ended the turn


def test_a_source_that_was_not_opened_is_not_shown(page):
    r = page.start().say("¿Impuestos?", opens("savings-tax"), rests("El 19 %", "not-my-charge", "made-up", "savings-tax", "review-alert"))
    assert r["sources"] == [] and r["looked"] == [page.company.group("ES", "customer", "topic")["savings-tax"]["name"]]
    refused = page.app.db.one("select body from event where conversation = %s and body->>'kind' = 'sources'", page.id)["body"]
    assert refused["used"] == [] and refused["refused"] == ["not-my-charge", "made-up", "savings-tax", "review-alert"]
    r = page.say("¿Seguro?", rests("Sí", "tax-on-interest"))        # opened in an earlier message of the conversation
    assert len(r["sources"]) == 1


@pytest.mark.parametrize("ids", [None, "tax-on-interest", [3, None], {}, [["tax-on-interest"]]])
def test_strange_sources_do_not_break_the_reply(page, ids):
    r = page.start().say("¿Impuestos?", opens("savings-tax"), ["El 19 %", ("sources_used", {"ids": ids})])
    assert r["reply"] == "El 19 %" and r["sources"] == [] and r["looked"]


def test_saying_the_sources_before_the_answer_does_not_leave_the_customer_without_it(page):
    r = page.start().say("¿Impuestos?", opens("savings-tax"), [("sources_used", {"ids": ["tax-on-interest"]})], "El 19 %")
    assert r["reply"] == "El 19 %" and len(r["sources"]) == 1


@pytest.mark.parametrize("nothing", ["", " "])
def test_a_reply_without_words_is_asked_for_once_more(page, nothing):
    """What a real model does at times: it says its sources, and ends as if it had already answered."""
    r = page.start().say("¿Impuestos?", opens("savings-tax"), [("sources_used", {"ids": ["tax-on-interest"]})], nothing, "El 19 %")
    assert r["reply"] == "El 19 %" and len(r["sources"]) == 1 and len(page.model.seen) == 4
    assert chat.BLANK in json.dumps(page.model.seen[-1]["messages"], ensure_ascii=False) and chat.BLANK not in json.dumps(r, ensure_ascii=False)


def test_a_reply_with_words_is_not_asked_for_again(page):
    page.start().say("¿Impuestos?", opens("savings-tax"), rests("El 19 %", "tax-on-interest"), "never read")
    assert page.model.turns == ["never read"] and chat.BLANK not in json.dumps(page.model.seen, ensure_ascii=False)


def test_the_second_try_can_still_ask_for_a_confirmation(page):
    r = page.start().say("Sube el límite", opens("card-limits"), "", [LIMIT])
    assert r["question"]["kind"] == "verify" and r["reply"] == ""


def test_without_words_twice_it_counts_as_a_model_that_failed(page):
    page.start().turns = [opens("savings-tax"), "", ""]
    status, r = page.call("message", id=page.id, text="¿Impuestos?")
    assert status >= 500 and "reply" not in r and len(page.model.seen) == 3
    assert page.say("¿Hola?", "El 19 %")["reply"] == "El 19 %"


def test_a_confirmation_or_a_fixed_text_has_no_source(page):
    r = page.start().say("Sube el límite", opens("card-limits"), [LIMIT])
    assert r["question"]["kind"] == "verify" and set(r["question"]) == {"kind", "text", "card"} and r["question"]["card"] is None and r["reply"] == "" and not r["sources"] and not r["looked"]
    page.signals = ["life-at-risk"]
    r = page.say("no quiero vivir")
    assert "112" in r["first"][0] and not r["sources"] and not r["looked"] and not page.model.seen


def test_nothing_internal_reaches_the_customer(page):
    """Over all the example conversations and questions, with a model that names every piece there is as its source."""
    db, release = page.company.db, page.company.release
    everything = [r["id"] for r in db.all("select distinct id from source_card where release = %s and kind <> 'article'", release)]
    secrets = [r["body"]["internal"] for r in db.all("select body from source_card where release = %s and body ? 'internal'", release)]
    secrets += [s for r in db.all("select body from source_card where release = %s and kind = 'procedure'", release) for s in [*r["body"]["steps"], r["body"]["never_promise"]]]
    names = {r["id"] for r in db.all("select id from source_card where release = %s and kind in ('procedure', 'escalation', 'policy', 'topic')", release)}
    customers, count = page.app.systems(BANK).customers(), 0
    talks = [(t["customer"], [(m["says"], m.get("signals", [])) for m in t["messages"]], None) for t in loading.read(BANK, "conversations") if t.get("rule") != "on_behalf"]
    talks += [(next(k for k, c in customers.items() if c["market"] == q["market"]), [(q["asks"], [])], q["card"]) for q in loading.read(BANK, "questions") if "card" in q]
    for customer, messages, card in talks:
        market = customers[customer]["market"]
        row = card and db.one("select topic from card where release = %s and market = %s and assistant = 'customer' and kind = 'article' and id = %s", release, market, card)
        topic = row["topic"] if row else "scams"
        page.start(customer)
        for text, page.signals in messages:
            r = page.say(text, opens(topic), rests("Vale.", *everything, *([card] if card else [])))
            sent = json.dumps(r, ensure_ascii=False)
            assert not [s for s in secrets if s in sent] and "internal" not in sent and "fraud_alert" not in sent and "escalation" not in sent
            assert set(r) == {"message", "language", "first", "results", "checking", "reply", "notices", "question", "sources", "looked", "requests", "options", "attended"}
            assert all(set(p) == {"name", "text", "terms", "reviewed", "links"} and p["name"] not in names for p in r["sources"])
            count += len(r["sources"])
        event = db.all("select body from event where conversation = %s and body->>'kind' = 'sources'", page.id)
        assert all(u["kind"] in ("article", "product") for e in event for u in e["body"]["used"])
    assert count > 50


def test_the_common_source_does_not_vouch_for_a_country(page, db):
    documents, cards = loading.from_files(BANK)
    card = cards["article"]["tax-on-interest"]
    card["source"] = "https://example.com/common"
    card["by_market"]["DE"].pop("source")
    release = loading.build(db, BANK, documents, cards, note="tests")
    try:
        company, used = Company(db, BANK, release), [{"kind": "article", "id": "tax-on-interest"}]
        assert company.pieces("DE", "customer", used)[0]["links"] == [] and company.pieces("ES", "customer", used)[0]["links"]
        assert company.pieces("ES", "customer", [{"kind": "procedure", "id": "review-alert"}]) == []
    finally:
        db.run("delete from release where id = %s", release)


# ---- Not right, and more simply

def test_a_report_points_to_what_the_customer_read(page):
    r = page.start().say("¿Impuestos?", opens("savings-tax"), rests("El 19 %", "tax-on-interest"))
    assert page.do("report", message=r["message"], kind="not_true", note="  Es el 21 %  ") == {}
    (row,) = page.reports()
    assert (row["company"], row["from_kind"], row["kind"], row["note"], row["cards"], row["release"], row["market"], row["language"], row["state"]) == (
        BANK, "customer", "not_true", "Es el 21 %", [{"kind": "article", "id": "tax-on-interest"}], page.company.release, "ES", "es", "open")
    with concurrent.futures.ThreadPoolExecutor(5) as pool:
        list(pool.map(lambda _: page.do("report", message=r["message"], kind="not_clear"), range(5)))
    assert [x["kind"] for x in page.reports()] == ["not_clear"] and not page.cases()
    r = page.say("¿Y más?", opens("card-limits"), "Más")
    page.do("report", message=r["message"], kind="no_answer")
    assert page.reports()[-1]["cards"] == [{"kind": "topic", "id": "card-limits"}]


def test_a_report_is_only_about_ones_own_replies(page):
    other = page.start().say("hola", "Hola")["message"]
    page.start("bruno")
    event = page.app.db.one("select max(id) as id from event")["id"]
    for given in ({"message": other}, {"message": event + 100}, {"message": str(other)}, {"message": True}, {}, {"message": other, "kind": "x"}):
        assert page.call("report", **{"id": page.id, "kind": "not_true", **given}) == (400, {"error": "refused"})
    assert not page.reports()


def test_more_simply_keeps_the_facts_and_the_source(page):
    page.start().say("¿Impuestos?", opens("savings-tax"), rests("Se practica una retención del 19 %", "tax-on-interest"))
    r = page.do("simpler", "Te quitamos 19 de cada 100 €")
    last = page.model.seen[0]["messages"][-1]
    assert r["reply"].startswith("Te quitamos") and len(r["sources"]) == 1 and "same facts and figures" in json.dumps(last) and last["role"] == "user"
    page.do("report", message=r["message"], kind="not_clear")
    assert page.reports()[0]["cards"] == [{"kind": "article", "id": "tax-on-interest"}]
    page.start()
    assert page.call("simpler", id=page.id)[0] == 400        # there is nothing to say again


# ---- Somebody who pretends to be another person, or skips a step

def test_what_the_page_cannot_do(page):
    page.start()
    assert page.call("answer", id=page.id, yes=True)[0] == 400                      # nothing was asked
    page.say("Sube el límite", [LIMIT])
    page.do("answer", "No", yes="true")                                             # only a true yes counts
    assert page.app.systems(BANK).customer_things("lucia")["card"]["c-lucia"]["daily_limit"] == 500
    agent = server.start(page.app.systems(BANK), "lucia", agent="es-savings")
    for name in ("message", "answer", "simpler", "news", "person", "report"):
        for id in (agent, "nothing", None, 3, {"a": 1}):
            assert page.call(name, id=id, text="x", yes=True, message=1, kind="not_true")[0] == 400, (name, id)
    for team in ("nothing", 3, ["cards"], {"a": 1}):
        assert page.call("person", id=page.id, team=team)[0] == 400
    assert not page.cases() and page.call("start", company=BANK, customer="nobody")[0] == 400
    assert page.call("message", id=page.id, text="  ")[0] == page.call("message", id=page.id, text=3)[0] == 400
    for name in ("turn", "__init__", "mine", "systems", "reset"):
        assert page.call(name) == (404, {"error": "not found"})
    assert front.answer(page.app, "message", b"[1]")[0] == front.answer(page.app, "message", b"{")[0] == 400


def test_the_identity_and_the_confirmation_from_the_page(page):
    page.start().say("Sube el límite", [LIMIT])
    r = page.do("answer", yes=True)
    assert set(r["question"]) == {"kind", "text", "card"} and set(r["question"]["card"]) == {"title", "rows", "note", "go", "change", "warning"}
    assert page.do("answer", "Hecho", yes=True)["reply"] == "Hecho"
    assert page.app.systems(BANK).customer_things("lucia")["card"]["c-lucia"]["daily_limit"] == 600


def test_the_page_is_apart_from_the_web_of_the_staff(db):
    web = server.serve(server.App(db), 0)
    threading.Thread(target=web.serve_forever, daemon=True).start()
    try:
        def ask(method, path, headers=None, body=None):
            c = http.client.HTTPConnection("localhost", web.server_address[1])
            c.request(method, path, body=body, headers=headers or {})
            r = c.getresponse()
            return r.status, r.read().decode()
        layout = (server.HERE / "web/app/(customer)/layout.tsx").read_text(encoding="utf-8")
        assert 'className="customer"' in layout and "@/frame" not in layout
        assert ask("POST", "/api/chat/open", body="{}")[0] == 403                                     # only JSON, and only this computer
        assert ask("POST", "/api/chat/open", {"Content-Type": "application/json", "Host": "example.com"}, "{}")[0] == 403
        assert ask("POST", "/api/chat/open", {"Content-Type": "application/json"}, "{}")[0] == 200
    finally:
        web.shutdown()
        web.server_close()
