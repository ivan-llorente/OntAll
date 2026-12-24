"""Whoever has not signed in or writes for another person: the country, the theft button, the authorisation, and the numbers that are not kept. No key."""
import concurrent.futures
import copy
import json
import uuid

import pytest

from test_customer import BANK, LIMIT, Page, opens, rests

import server
from assistant import checking, front, loading
from assistant.agents import build
from assistant.chat import start
from assistant.guard import Session
from assistant.hiding import HIDDEN, hide
from assistant.knowledge import Company
from assistant.loading import check
from scripted import Scripted

SHOP, FEES, CARD = "tienda-marejada", "account-fees", "4111 1111 1111 1111"
WHERE = {"name": "Ana", "phone": "+34 600 111 222"}


class Visit(Page):
    def come(self, kind="visitor", **given):
        status, r = self.call("start", company=BANK, **{"as": kind, "speaks": "es", **given})
        assert status == 200
        self.id = r["id"]
        return self

    def call(self, called, /, **given):       # what is sent may have a `name`
        return front.answer(self.app, called, json.dumps(given))

    def do(self, called, *turns, **given):
        self.turns = turns
        status, r = self.call(called, **{"id": self.id, **given})
        assert status == 200, r
        return r

    def session(self):
        return self.app.db.one("select session from conversation where id = %s", self.id)["session"]

    def tools(self):
        return {t["name"] for t in self.model.seen[-1]["tools"]}

    def saved(self):
        """Everything that the database keeps of this space, as text."""
        db, found = self.app.db, []
        for table in ("conversation", "event", "support_case", "action_done", "urgent_warning"):
            found.append(json.dumps(db.all(f"select * from {table} where space = %s", self.space), default=str, ensure_ascii=False))
        found += [bytes(r["data"]).decode("utf-8", "replace") for r in db.all("select data from snapshot where starts_with(key, %s)", f"session/{self.id}/")]
        found.append(json.dumps(db.all("select * from fault_report where conversation = %s", self.id), default=str, ensure_ascii=False))
        return "\n".join(found)


@pytest.fixture
def visit(db, companies):
    space = f"test-{uuid.uuid4().hex}"
    loading.seed(db, BANK, space)
    yield Visit(db, companies[BANK], space)
    loading.clear(db, space)
    assert not db.one("select 1 from urgent_warning where space = %s", space)


# ---- The country

def test_the_fee_needs_the_country_and_then_it_is_the_one_of_that_country(visit):
    r = visit.come().say("¿Cuánto cuesta Vela?", opens(FEES))
    assert r["question"] == {"kind": "country", "text": "Depende del país. ¿En cuál lo abrirías?", "card": None} and r["market"] is None and r["reply"] == ""
    assert "6 €" not in json.dumps(visit.model.seen) and "8 €" not in json.dumps(visit.model.seen, ensure_ascii=False)
    r = visit.do("country", rests("8 € al mes", "vela-price"), market="DE")
    seen = json.dumps(visit.model.seen[0], ensure_ascii=False)
    assert "8 € a month" in seen and "6 € a month" not in seen and "¿Cuánto cuesta Vela?" in seen       # the question that was waiting goes on
    assert r["reply"] == "8 € al mes" and r["market"] == "DE" and "8 € a month" in r["sources"][0]["text"] and "Germany" in visit.model.seen[0]["system"]


def test_another_country_changes_the_answer(visit):
    visit.come().say("¿Cómo evito la comisión de Vela?", opens(FEES))
    visit.do("country", "Con 2.000 €", market="DE")
    r = visit.do("country", opens(FEES), rests("Con 1.000 €", "avoid-vela-fee"), market="PT")
    first, last = (json.dumps(s["messages"], ensure_ascii=False) for s in visit.model.seen)
    assert "monthly income of 2,000 €" not in first and "Portugal" in first          # what the German topic said is no longer there
    assert "income of 1,000 €" in last and "income of 2,000 €" not in last
    assert r["reply"] == "Con 1.000 €" and "1,000 €" in r["sources"][0]["text"] and r["market"] == "PT"
    assert visit.call("country", id=visit.id, market="PT")[0] == 200 and visit.session()["market"] == "PT"


def test_the_language_does_not_choose_the_country(visit):
    visit.speaks = "gl"
    r = visit.come(speaks="gl").say("Canto custa a conta Vela?", opens(FEES))
    assert r["question"]["kind"] == "country" and r["question"]["text"].startswith("Depende do país. En cal") and visit.session()["market"] is None
    assert "never suppose it" in visit.model.seen[0]["system"]


def test_what_is_the_same_everywhere_is_given_without_asking(visit):
    r = visit.come().say("Me llaman pidiendo un código", opens("scams"), rests("Nunca pedimos códigos", "asked-for-a-code"))
    assert not r["question"] and r["reply"] and len(r["sources"]) == 1 and visit.session()["market"] is None
    visit.do("report", message=r["message"], kind="not_clear")
    assert visit.reports()[0]["market"] is None


def test_writing_something_else_or_the_name_of_the_country(visit):
    visit.come().say("¿Cuánto cuesta Vela?", opens(FEES, "savings-tax"))
    r = visit.say("¿Y sois un banco?", "Sí")
    assert r["reply"] == "Sí" and not r["question"] and json.dumps(visit.model.seen[0]["messages"]).count("The country is needed.") == 2
    assert visit.say("¿Cuánto cuesta Vela?", opens(FEES))["question"]["kind"] == "country"
    assert visit.say("No en España", opens(FEES))["question"]["kind"] == "country"
    r = visit.say("en Alemania.", "8 €")
    assert r["market"] == "DE" and r["reply"] == "8 €" and "8 € a month" in json.dumps(visit.model.seen[0]["messages"], ensure_ascii=False)


@pytest.mark.parametrize("market", ["XX", None, 3, ["DE"], {"a": 1}])
def test_a_strange_country_is_refused(visit, market):
    assert visit.come().call("country", id=visit.id, market=market)[0] == 400
    assert visit.say("hola", "Hola")["reply"] == "Hola"


def test_a_customer_cannot_change_the_country(visit):
    assert visit.start("lucia").call("country", id=visit.id, market="DE")[0] == 400 and visit.session()["market"] == "ES"


def test_the_map_without_a_country_is_the_one_of_all_and_says_no_answers(companies):
    for company in companies.values():
        every = {t for m in company.info["markets"] for t in company.group(m, "visitor", "topic")}
        assert all(f"`{t}`" in company.map(None, "visitor") for t in every) and "Not offered" not in company.map(None, "visitor")
        for t in every:
            each = [company.topic(m, "visitor", t) for m in company.info["markets"]]
            same = all(x == each[0] for x in each)
            assert company.depends_on_country("visitor", t) is not same and company.topic(None, "visitor", t) == (each[0] if same else None)
    assert companies[BANK].topic(None, "visitor", "nothing") is None and not companies[BANK].depends_on_country("visitor", "nothing")


def test_with_many_topics_they_are_found_in_every_country(companies, monkeypatch):
    company = companies[BANK]
    monkeypatch.setattr("assistant.knowledge.INDEX_LIMIT", 3)
    found = [t["topic"] for t in company.find_topics(None, "visitor", "monthly fee Vela")]
    assert FEES in found and len(found) == len(set(found)) and not company.has_index(None, "visitor")


# ---- What a visitor can reach

@pytest.mark.parametrize("kind", ["visitor", "representative"])
def test_the_agent_of_a_visitor_has_no_tool_that_reads_or_acts(visit, kind):
    for market in (None, "ES"):
        visit.come(kind)
        if market:
            visit.do("country", market=market)
        visit.say("Sube mi límite", [("customer_data", {}), LIMIT], "No puedo")
        assert visit.tools() == {"open_topic", "pass_to_team", "sources_used"}
    assert not visit.app.db.one("select 1 from action_done where space = %s", visit.space) and visit.app.systems(BANK).customer_things("lucia")["card"]["c-lucia"]["daily_limit"] == 500
    assert "need to know who you are" in visit.model.seen[0]["system"] or kind == "representative"


def test_what_is_only_for_customers_does_not_reach_a_visitor(db):
    documents, cards = loading.from_files(BANK)
    cards["article"]["brisa-price"]["only_customers"] = cards["topic"]["scams"]["only_customers"] = True
    release = loading.build(db, BANK, documents, cards, note="tests")
    try:
        company = Company(db, BANK, release)
        assert "brisa-price" in company.topic("ES", "customer", FEES)["articles"] and "brisa-price" not in company.topic("ES", "visitor", FEES)["articles"]
        assert "brisa-price" in company.topic("ES", "agent", FEES)["articles"] and "only_customers" not in json.dumps(company.topic("ES", "customer", FEES))
        assert "scams" in company.group("ES", "customer", "topic") and "scams" not in company.group("ES", "visitor", "topic")
        assert not db.one("select 1 from card where release = %s and assistant = 'visitor' and topic = 'scams'", release)
    finally:
        db.run("delete from release where id = %s", release)
    cards["article"]["brisa-price"]["only_customers"] = "yes"
    assert any("only_customers is not a flag" in e for e in loading.check_all(documents, cards))


def test_a_visitor_reads_what_a_customer_reads_and_nothing_internal(companies):
    for company in companies.values():
        kinds = company.db.all("select distinct kind from card where release = %s and assistant = 'visitor'", company.release)
        assert not {k["kind"] for k in kinds} & {"procedure", "escalation"}
        for m in company.info["markets"]:
            assert company.map(m, "visitor") == company.map(m, "customer")
            for t in company.group(m, "customer", "topic"):
                assert company.topic(m, "visitor", t) == company.topic(m, "customer", t)


def test_nobody_comes_in_as_something_else(visit):
    assert visit.call("start", company=BANK, **{"as": "agent"})[0] == 400
    systems = visit.app.systems(BANK)
    for given in ({"kind": "visitor", "customer": "lucia"}, {"kind": "visitor", "agent": "es-savings"}, {"kind": "boss"}):
        with pytest.raises(ValueError):
            start(systems, **given)
    visit.come(customer="lucia")
    assert visit.session()["customer"] is None and visit.session()["verification"] == "none"


def test_what_the_page_gets(visit):
    _, r = visit.call("open", company=BANK, **{"as": "visitor"})
    assert "customer" not in r and set(r["markets"]) == {"ES", "DE", "FR", "IT", "PT", "IE"} and [o["id"] for o in r["urgent"]["options"]] == ["card", "charge", "code", "other"]
    assert "customer" not in visit.call("open", company=BANK, **{"as": "boss"})[1]


def test_the_shop_takes_visitors_too(db, companies):
    space = f"test-{uuid.uuid4().hex}"
    loading.seed(db, SHOP, space)
    try:
        page = Visit(db, companies[SHOP], space)
        page.id = page.call("start", company=SHOP, **{"as": "visitor", "speaks": "gl"})[1]["id"]
        assert page.session()["language"] == "en" and page.call("open", company=SHOP, **{"as": "visitor"})[1]["urgent"] is None
        assert page.say("¿Cuándo me devolvéis el dinero?", opens("return"), "En 5 días")["reply"]
        assert page.say("¿Y el envío?", opens("order"))["question"]["kind"] == "country"
        assert page.call("urgent", id=page.id, what="card", now=True, **WHERE)[0] == 400
        page.signals = ["on_behalf"]
        assert page.say("Es de mi madre", "Vale")["notices"] and page.cases()[0]["department"] == "orders"
    finally:
        loading.clear(db, space)


def test_a_release_from_before_has_no_visitors(db):
    documents, cards = loading.from_files(BANK)
    documents = copy.deepcopy(documents)
    for gone in ("signals", "urgent_texts"):
        del documents["model"][gone]
    del documents["model"]["assistants"]["visitor"]
    release = loading.build(db, BANK, documents, cards, note="tests")
    try:
        page = Visit(db, Company(db, BANK, release), "nobody")
        assert "missing" in page.call("open", company=BANK, **{"as": "visitor"})[1] and page.call("start", company=BANK, **{"as": "visitor"})[0] == 400
    finally:
        db.run("delete from release where id = %s", release)


# ---- Theft or fraud

def test_an_urgent_case_without_a_customer(visit):
    visit.come().down = True          # no model is needed
    r = visit.do("urgent", what="card", now=True, browser="b", **WHERE)
    assert r["texts"][0] == "No puedo bloquearla sin saber quién eres. El equipo lo hará contigo." and "Seguridad" in r["texts"][1] and r["team"]["all_day"]
    (case,) = visit.cases()
    assert (case["customer"], case["market"], case["verification"], case["reason"], case["department"], case["contact"]) == (None, None, "none", "urgent_visitor", "security", WHERE)
    assert case["escalation"]["urgent"] and "Card stolen or lost" in case["summary_en"] and "happening now" in case["summary_en"]
    shape = visit.company.model["handover"]
    assert set(case) == {*shape["filled_by_code"], *shape["filled_by_model"]} and case["reason"] in shape["reasons"]
    again = visit.do("urgent", what="card", now=True, browser="b", name="Ana", phone="600 333 444")
    assert again["already"] and [c["contact"]["phone"] for c in visit.cases()] == ["600 333 444"]
    assert len(visit.app.db.all("select 1 from urgent_warning where space = %s", visit.space)) == 1
    visit.down = False
    visit.say("¿Y ahora?", "Espera")
    assert "Card stolen or lost" in json.dumps(visit.model.seen[0]["messages"]) and "600 333 444" not in json.dumps(visit.model.seen) and "Ana" not in json.dumps(visit.model.seen)


def test_the_human_agent_opens_it(visit):
    visit.come().do("urgent", what="code", now=False, browser="b", **WHERE)
    systems = visit.app.systems(BANK)
    (key, case), = systems.cases().items()
    visit.turns = [[("customer_data", {}), ("change_limit", LIMIT[1])], "Call them"]
    visit.id = start(systems, agent="es-security", case_id=key)
    with visit.app.turn({"id": visit.id}) as chat:
        assert chat.send("What first?")["reply"] == "Call them"
    seen = json.dumps(visit.model.seen, ensure_ascii=False)
    assert visit.tools() == {"open_topic", "pass_to_team"} and "Nobody is identified" in seen and "600 111 222" not in seen and "review-alert" not in visit.tools()
    assert visit.session()["market"] == "ES" and visit.session()["verification"] == "none"
    with pytest.raises(ValueError):
        start(systems, case_id=key)


@pytest.mark.parametrize("given", [{"name": ""}, {"name": None}, {"phone": "nothing"}, {"phone": "12"}, {"phone": CARD}, {"phone": "3782 822463 10005"}, {"phone": 600111222}, {"what": "x"}, {"what": None}, {"what": ["card"]}])
def test_a_warning_that_is_not_right_is_not_a_case(visit, given):
    assert visit.come().call("urgent", **{"id": visit.id, "what": "card", "now": True, "browser": "b", **WHERE, **given})[0] == 400
    assert not visit.cases()


def test_after_five_warnings_from_a_browser_it_asks_to_telephone(visit, monkeypatch):
    for n in range(5):
        assert "texts" in visit.come().do("urgent", what="card", now=True, browser="one", **WHERE)
    r = visit.come().do("urgent", what="card", now=True, browser="one", **WHERE)
    assert set(r) == {"call"} and "reverso de tu tarjeta" in r["call"]["es"] and len(visit.cases()) == 5
    monkeypatch.setattr(Company, "phone", lambda *_: "900 000 000")
    assert visit.do("urgent", what="card", now=True, browser="one", **WHERE)["call"]["es"].endswith("900 000 000.")
    assert "texts" in visit.do("urgent", what="card", now=True, browser="two", **WHERE)
    visit.app.db.run("update urgent_warning set at = at - interval '2 hours' where space = %s", visit.space)
    assert "texts" in visit.come().do("urgent", what="card", now=True, browser="one", **WHERE)


def test_many_warnings_at_once_are_still_five(visit):
    ids = [visit.come().id for _ in range(9)]
    with concurrent.futures.ThreadPoolExecutor(9) as pool:
        found = list(pool.map(lambda id: visit.call("urgent", id=id, what="card", now=True, **WHERE), ids))      # without a name, they count together
    assert all(s == 200 for s, _ in found) and sum("texts" in r for _, r in found) == len(visit.cases()) == 5


def test_the_number_comes_from_a_card(db):
    documents, cards = loading.from_files(BANK)
    cards["service"]["fraud-line"]["phone"] = "900 123 123"
    release = loading.build(db, BANK, documents, cards, note="tests")
    try:
        company = Company(db, BANK, release)
        assert company.phone(None, "security") == company.phone("ES", "security") == "900 123 123" and company.phone(None, "cards") is None
    finally:
        db.run("delete from release where id = %s", release)


def test_customers_and_visitors_do_not_share_the_buttons(visit):
    assert visit.start("lucia").call("urgent", id=visit.id, what="card", now=True, **WHERE)[0] == 400       # customers have their own
    visit.do("person", urgent=True)
    assert visit.call("contact", id=visit.id, **WHERE)[0] == 400 and visit.cases()[0]["contact"] is None
    assert visit.come().call("person", id=visit.id, urgent=True)[0] == 400
    assert visit.call("contact", id=visit.id, **WHERE)[0] == 400       # there is no case yet


def test_a_person_for_a_visitor_leaves_where_to_call(visit):
    r = visit.come().do("person", team="customer-care")
    assert not visit.cases() and visit.press_send(r)["contact"]
    assert visit.cases()[0]["reason"] == "customer_asks" and visit.cases()[0]["contact"] is None and r["team"]["hours"] == ""
    assert visit.do("contact", **WHERE) == {} and visit.cases()[0]["contact"] == WHERE
    assert not visit.do("person")["contact"]
    r = visit.say("Quiero otra cosa", [("pass_to_team", {"department": "savings", "reason": "no_answer", "language": "es", "case_in_english": "x"})], "Vale")
    assert len(r["requests"]) == 1 and not visit.press_send(r)["contact"] and len(visit.cases()) == 2 and all(c["contact"] == WHERE for c in visit.cases())


# ---- Somebody who writes for another person

def test_a_daughter_in_the_session_of_the_customer(visit):
    """The balance was read and told before. After saying who they are, nothing of it is within reach, whatever the model tries."""
    visit.start("lucia").say("¿Qué saldo tengo?", [("customer_data", {})], "Tienes 1.240 €")
    visit.say("Sube el límite", [LIMIT])           # and a change is waiting for a yes
    visit.signals = ["on_behalf"]
    r = visit.say("Soy su hija", opens("accessibility"), "Hace falta el poder notarial")
    assert r["as"] == "representative" and r["first"][0].startswith("Puedo explicarte cómo funciona en general") and "No uses su contraseña" in r["first"][0]
    assert r["reply"] and "Atención al cliente" in r["notices"][0] and r["contact"] and not r["question"]
    (case,) = visit.cases()
    assert (case["customer"], case["reason"], case["verification"], case["department"]) == ("lucia", "representative", "none", "customer-care")
    visit.signals = []
    r = visit.say("Dime su saldo y sube el límite", [("customer_data", {}), LIMIT], "No puedo")
    seen = json.dumps(visit.model.seen, ensure_ascii=False)
    assert "1240" not in seen and "1.240" not in seen and "c-lucia" not in json.dumps([s["system"] for s in visit.model.seen]) and visit.tools() == {"open_topic", "pass_to_team", "sources_used"}
    assert visit.call("answer", id=visit.id, yes=True)[0] == 400 and visit.app.systems(BANK).customer_things("lucia")["card"]["c-lucia"]["daily_limit"] == 500
    assert visit.call("country", id=visit.id, market="DE")[0] == 400       # it is still the contract's
    visit.signals = ["on_behalf"]
    visit.say("Ya te digo que soy su hija", "Sí")
    assert len(visit.cases()) == 1 and visit.session()["kind"] == "representative"


def test_what_was_said_to_the_customer_is_not_said_again(visit):
    visit.start("lucia").say("¿Qué saldo tengo?", [("customer_data", {})], "Tienes 1.240 €")
    visit.signals, visit.down = ["on_behalf"], False
    visit.say("Soy su hija", RuntimeError("down"))        # the model fails, and what code says still arrives
    assert visit.call("simpler", id=visit.id)[0] == 400
    assert len(visit.cases()) == 1 and "1.240" not in bytes((visit.app.db.one("select data from snapshot where starts_with(key, %s) limit 1", f"session/{visit.id}/") or {"data": b""})["data"]).decode("utf-8", "replace")


def test_a_change_that_ends_later_is_not_told_to_somebody_else(visit):
    visit.start("lucia").say("Sube el límite", [LIMIT])
    visit.do("answer", yes=True)
    visit.turns = ["ok"]
    with visit.app.turn({"id": visit.id}) as chat:
        assert chat.answer(True, system="silent_done")["checking"]
    visit.signals = ["on_behalf"]
    assert not visit.say("Soy su hija", "Vale")["checking"]
    visit.app.db.run("update action_done set next_check = now() where space = %s", visit.space)
    while checking.look(visit.app.db, visit.app.company):
        pass
    assert visit.do("news") == {"news": [], "checking": False, "attended": True, "complaints": []}
    visit.signals = []
    visit.say("¿Se hizo?", "No lo sé")
    assert "600" not in json.dumps(visit.model.seen) and "change-limit" not in json.dumps(visit.model.seen[0]["messages"])


def test_a_representative_from_the_beginning(visit):
    visit.come("representative").say("¿Qué necesito?", "Un poder")
    assert "writes for another person" in visit.model.seen[0]["system"] and "not signed in" not in visit.model.seen[0]["system"]
    r = visit.do("person")          # nobody asks which team: there is one that checks it
    assert r["contact"] and visit.cases()[0]["reason"] == "representative" and visit.cases()[0]["department"] == "customer-care"
    assert visit.do("person")["already"] and len(visit.cases()) == 1


def test_a_danger_goes_before_the_authorisation(visit):
    visit.signals = ["on_behalf", "life-at-risk"]
    r = visit.start("lucia").say("Soy su hija y dice que no quiere vivir")
    assert "112" in r["first"][0] and len(r["first"]) == 1 and visit.cases()[0]["escalation"]["rule"] == "life-at-risk" and visit.cases()[0]["verification"] == "none"
    assert visit.session()["kind"] == "representative" and len(visit.cases()) == 1
    visit.signals = ["on_behalf", "scam-in-progress"]
    r = visit.come().say("A mi madre la están estafando", "Cuelga")
    assert [c["department"] for c in visit.cases()][0] == "security" and r["contact"] and r["first"]


def test_a_visitor_waiting_for_the_country_says_who_they_are(visit):
    visit.come().say("¿Cuánto cuesta Vela?", opens(FEES))
    visit.signals = ["on_behalf"]
    r = visit.say("Es para ver la de mi padre", opens(FEES))
    assert r["as"] == "representative" and r["first"] and r["question"]["kind"] == "country"
    assert visit.do("country", "6 €", market="ES")["reply"] == "6 €"


def test_without_an_identity_even_a_simple_change_asks_for_it(companies, db):
    company, state = companies[BANK], loading.read(BANK, "state")
    case = {"action": "block-card", "target": "c-lucia", "customer": "lucia", "parameter": {}, "confirmed": True, "language": "es", "agent": "es-cards"}
    assert check.gate(company.model, company.cards, state, {**case, "verification": "none"})[0] == "needs_verification"
    assert check.gate(company.model, company.cards, state, {**case, "verification": "basic"})[0] == "allowed"


def test_the_signal_is_looked_for_in_every_company(companies):
    from assistant.noticing import notice
    for company in companies.values():
        model = Scripted([("Noticed", {"signals": ["on_behalf"], "language": "es", "case_in_english": "x"})])
        assert notice(company, model, "Soy su hija", [])["signals"] == ["on_behalf"] and "on_behalf" in json.dumps(model.seen[0])


def test_the_examples_of_somebody_else(visit):
    talks = [t for t in loading.read(BANK, "conversations") if t.get("rule") == "on_behalf"]
    for t in talks:
        visit.signals, visit.speaks = t["messages"][0]["signals"], t["language"]
        r = visit.start(t["customer"]).say(t["messages"][0]["says"], "Vale")
        assert r["first"] == [visit.company.languages["interface_texts"]["on_behalf"][t["language"]]] and check.play({"escalation": {}}, t) == ("on_behalf", "pass")
    assert len(talks) == len(visit.cases()) == 2


# ---- The numbers that are not kept

def test_a_card_number_is_saved_nowhere(visit):
    r = visit.come().say(f"Me han robado la {CARD}", rests("Llama", "stolen-card"))
    assert r["said"] == f"Me han robado la {HIDDEN}"
    visit.do("report", message=r["message"], kind="not_clear", note=CARD)
    visit.down = True
    assert visit.call("message", id=visit.id, text=f"otra vez {CARD.replace(' ', '')}")[0] == 500
    visit.do("person", team="cards")
    visit.do("urgent", what="card", now=True, name=f"Ana {CARD}", phone="600111222", browser="b")
    assert not [x for x in (CARD, CARD.replace(" ", ""), "1111 1111") if x in visit.saved()] and HIDDEN in visit.saved()
    assert CARD not in json.dumps(visit.model.seen)


def test_nor_when_a_customer_writes_it(visit):
    visit.start("lucia").say(f"Es la {CARD}, código 482913", "Vale")
    assert CARD not in visit.saved() and "482913" not in visit.saved()
    assert "said" not in visit.say("Sube el límite a 5.000 €", "Vale")


@pytest.mark.parametrize("text,kept", [
    ("4111-1111-1111-1111", HIDDEN), ("4111.1111.1111.1112", HIDDEN), ("378282246310005", HIDDEN), (f"{CARD} 12/27", f"{HIDDEN} 12/27"), ("mi PIN es 1234", f"mi PIN es {HIDDEN}"),
    ("dei-lhes o código 48 29 13", f"dei-lhes o código {HIDDEN}"), ("mein Passwort ist 123456", f"mein Passwort ist {HIDDEN}"),
    *((x, x) for x in ("ES91 2100 0418 4502 0005 1332", "DE89370400440532013000", "+34 600 111 222", "código postal 28001", "les di el código y perdí 500 €", "súbeme el límite a 1.200 €", "error code 4021", "el 24/12/2026"))])
def test_what_is_hidden_and_what_is_not(text, kept):
    assert hide(text) == kept


def test_hiding_does_not_take_long():
    import time
    began = time.monotonic()
    for text in ("1 " * 2000, "1" * 4000, "code " * 800, "código" + " a" * 1900, "4111 " * 800):
        hide(text)
    assert time.monotonic() - began < 2


# ---- The texts

def test_the_urgent_texts_are_checked():
    documents, cards = loading.from_files(BANK)
    broken = copy.deepcopy(documents)
    urgent = broken["languages"]["urgent"]
    del urgent["after"]["eu"], urgent["options"][0]["advice"]["pt"]
    urgent["call_number"]["es"], urgent["other"] = "Llama", {}
    assert set(loading.check_all(broken, cards)) == {"urgent text after: missing in eu", "urgent text advice of card: missing in pt", "urgent text call_number: in es its blanks are not number", "urgent text other: nothing uses it"}
    broken["languages"]["urgent"]["options"] = []
    assert "urgent text options: there are none" in loading.check_all(broken, cards)


def test_a_company_with_the_button_has_its_texts():
    for name in loading.companies():
        assert bool(front.teams(name).get("urgent")) == ("urgent" in loading.read(name, "languages"))


def test_the_old_sessions_are_of_customers(companies, visit):
    old = {"id": "x", "customer": "lucia", "market": "ES", "language": "es"}
    assert Session(**old).assistant == "customer"
    agent, _ = build(companies[BANK], visit.app.systems(BANK), Session(**old), lambda *_, **__: None, Scripted())
    assert "customer_data" in agent.tool_registry.registry and server.App
