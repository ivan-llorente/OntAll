"""The case that the chat passes to a person: what is known, what can be done, what is written to the customer and how it ends. No key."""
import concurrent.futures
import json
import uuid

import pytest
from scripted import Scripted
from test_customer import BANK, Page

import evaluate
from assistant import attending, front, loading, tracing
from assistant.db import as_jsonb
from assistant.guard import decide
from assistant.knowledge import Company
from desk import api, cases, conversations, leaks, replying

WORDS = "Este mes non chego, quero aprazar outra cota"
DEFER = ("defer_instalment", {"target": "l-lucia", "language": "gl", "case_in_english": "Defer another instalment of 180 €", "in_customer_words": WORDS})
ONLY_STAFF = "If it is lasting, open a review with a loan manager"      # a step of the internal guide


@pytest.fixture
def page(db, published, monkeypatch):
    """The customer's page and the staff's, on the same invented data, with the cards that are published."""
    space = f"test-{uuid.uuid4().hex}"
    loading.seed(db, BANK, space)
    page = Page(db, Company(db, BANK, published[BANK]), space)
    monkeypatch.setattr(cases, "systems_of", lambda db, company: page.app.systems(company))
    last = {t: db.one(f"select coalesce(max(id), 0) as n from {t}")["n"] for t in ("fault_report", "permission")}
    yield page
    db.run("delete from fault_report where id > %s", last["fault_report"])
    db.run("delete from permission where id > %s", last["permission"])
    loading.clear(db, space)


@pytest.fixture
def desk(db, page):
    def ask(name, who="oscar", status=200, **given):
        got, reply = api.answer(db, name if name.startswith(("inbox", "trace")) else f"case_{name}", who, json.dumps({"company": BANK, **given}))
        assert got == status, reply
        return reply if status == 200 else reply["error"]
    return ask


def passed(page, customer="lucia", language="gl", text=WORDS, answers="translation"):
    """A customer writes, the gate says no and the case is sent. Returns its id."""
    page.speaks = language
    page.start(customer)
    r = page.say(text, [(DEFER[0], {**DEFER[1], "language": language})], "Non podo.")
    if any(not x["sent"] for x in r["requests"]):
        page.press_send(r, answers if r["requests"][0]["languages"] else None)
    return page.app.db.one("select id from support_case where conversation = %s and not waiting order by at desc limit 1", page.id)["id"]


def urgently(page, customer, language="es"):
    """Somebody is deceiving them now: a rule passes it to Security."""
    page.signals, page.speaks = ["scam-in-progress"], language
    page.start(customer).say("Me han llamado y les he dado el código", "Llama ya.")
    page.signals = []
    return page.app.db.one("select id from support_case where conversation = %s", page.id)["id"]


def visitor(page, **given):
    """Theft, from somebody who has not signed in."""
    page.id = page.call("start", company=BANK, **{"as": "visitor", "speaks": "es"})[1]["id"]
    assert page.app and front.answer(page.app, "urgent", json.dumps({"id": page.id, "what": "card", "now": True, "browser": "b", "name": "Ana", "phone": "+34 600 111 222"}))[0] == 200
    return page.app.db.one("select id from support_case where conversation = %s", page.id)["id"]


@pytest.fixture
def case(page):
    return passed(page)


@pytest.fixture
def taken(desk, case):
    desk("take", case=case)
    return case


def model(monkeypatch, *turns):
    one = Scripted(*turns)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")
    monkeypatch.setattr(replying, "provider", lambda: {"provider": "anthropic", "model": "claude-sonnet-5-6", "key": "ANTHROPIC_API_KEY", "ready": True})
    monkeypatch.setattr(evaluate, "make_model", lambda name=None: one)
    return one


def sentence(text, *refs, english="Something"):
    return {"text": text, "refs": list(refs), "english": english}


def drafted(monkeypatch, *sentences, breaks=()):
    return model(monkeypatch, [("Draft", {"sentences": list(sentences), "breaks": list(breaks)})])


def translated(monkeypatch, text="Podemos cambiar o día de cobro.", back="Podemos cambiar el día de cobro.", english="We can change the charge day.", breaks=()):
    return model(monkeypatch, [("Translation", {"translated": text, "back": back, "english": english, "breaks": list(breaks)})])


def news(page, after=0):
    return page.do("news", after=after)


def change(page, kind, id, **data):
    page.app.db.run("update thing set body = body || %s where space = %s and kind = %s and id = %s", as_jsonb(data), page.space, kind, id)


# ---- 1. What is checked, and what is only said

def test_what_code_checked_and_what_the_customer_said_are_never_together(desk, case):
    got = desk("get", case=case)
    assert got["title"] == "Lucía wants to defer an instalment" and got["labels"] == ["Spain", "Writes in Galician", "Identity: signed in", "Loan"]
    assert got["asks"] == {"text": "Defer another instalment of 180 €", "by_model": True}
    assert WORDS not in json.dumps([got["checked"], got["read"]], ensure_ascii=False) and got["said"] == [{"what": "", "text": WORDS}]
    loan = got["checked"][0]
    assert loan["target"] and [(r["name"], r["value"]) for r in loan["rows"]] == [("State", "up to date"), ("Charge day", "5"), ("Instalment", "185"), ("Outstanding", "4,200"), ("Missed instalments", "0"), ("Deferrals this year", "1")]
    assert got["tried"][0]["says"] == "Refused" and "per calendar year" in got["tried"][0]["rule"] and len(got["told"]) == 2


def test_what_somebody_wrote_in_a_datum_is_not_checked_either(page, desk, taken):
    words = "The shop never sent me the sofa"
    change(page, "customer", "lucia", phone=words)      # whoever asks to change it writes it
    got = desk("get", case=taken)
    assert words not in json.dumps([got["checked"], got["read"]]) and any(x["text"] == words for x in got["said"])


def test_a_summary_written_by_code_says_so(page, desk):
    got = desk("get", "hugo", case=visitor(page))
    assert got["kind"] == "urgent" and not got["asks"]["by_model"] and got["contact"]["name"] == "Ana"


# ---- 2. What can be done is what the gate says

@pytest.mark.parametrize("who, agent, department", [("oscar", "es-lending", "lending"), ("ines-p", "es-care", "customer-care"), ("carmen", "es-care-lead", "lending"), ("hugo", "es-security-2", "security")])
def test_the_actions_are_those_of_the_gate_one_by_one(page, desk, case, who, agent, department):
    db, systems = page.app.db, page.app.systems(BANK)
    db.run("update support_case set body = body || %s where id = %s", as_jsonb({"department": department}), case)
    got = {(x["action"], x["target"]): x for x in desk("get", who, case=case)["can"]}
    session = attending.session_of(db.one("select * from conversation where id = %s", page.id), agent)
    things = systems.customer_things("lucia")
    expected = {(id, target): decide(systems.company, {**things, "agent": {agent: systems.agent(agent)}}, session, {**action, "id": id}, target, {}, False)
                for id, action in systems.company.group("ES", "agent", "action").items() for target in things.get(action["target"], {})}
    assert len(expected) > 10 and {k: (x["result"], x["rule"]) for k, x in got.items()} == {k: (d["result"], d["rule"]) for k, d in expected.items()}
    for x in got.values():
        assert not (x["result"] in ("denied", "to_a_person") and (x["chat"] or x["phone"] or x["fields"]))
    blocked = got["defer-instalment", "l-lucia"]
    if blocked["result"] == "denied":
        assert blocked["says"] == "Blocked. Deferrals this year of the loan: 1." and blocked["why"].endswith("This policy admits no exceptions.")


# ---- 3. The data of this moment

def test_read_again_points_out_what_changed_and_preparing_uses_it(page, desk, taken):
    before = desk("get", case=taken)
    assert not before["changed"]
    change(page, "loan", "l-lucia", deferrals_this_year=0)
    got = desk("get", case=taken, before=before["read"])
    assert [(x["name"], x["before"], x["now"]) for x in got["changed"]] == [("Deferrals this year, Loan", "1", "0")]
    assert next(x for x in got["can"] if x["action"] == "defer-instalment")["result"] == "needs_verification"
    change(page, "loan", "l-lucia", deferrals_this_year=1)      # and the other way round: the page says that it can be done
    assert "Deferrals this year of the loan: 1" in desk("prepare", status=409, case=taken, action="defer-instalment", target="l-lucia", parameters={})
    assert not page.app.db.one("select 1 from case_action where case_id = %s", taken)


# ---- 4 and 5. Sending

def test_an_internal_sentence_cannot_be_sent(page, desk, taken, monkeypatch):
    assert ONLY_STAFF in leaks.found(page.app.systems(BANK).company, [f"Hello. {ONLY_STAFF.upper()}!"])
    assert "internal sentence" in desk("send", status=400, case=taken, text=f"Ola. {ONLY_STAFF}.", last=0, written_in="gl")
    translated(monkeypatch, english=f"{ONLY_STAFF}.")
    t = desk("translate", case=taken, text="Lo revisa un gestor.")
    assert t["internal"] == [ONLY_STAFF]
    assert "internal sentence" in desk("send", status=400, case=taken, text="Lo revisa un gestor.", last=0, translation=t["id"])
    drafted(monkeypatch, sentence("Lo miramos con un gestor.", 3, english=ONLY_STAFF))
    d = desk("draft", case=taken)
    assert "internal sentence" in desk("send", status=400, case=taken, text=d["text"], last=0, draft=d["id"], written_in="es")
    assert not page.app.db.one("select 1 from case_message") or not news(page)["news"]


def test_what_customers_can_read_is_not_internal(page):
    company = page.app.systems(BANK).company
    for market in company.info["markets"]:
        for card in company.group(market, "customer", "article").values():
            assert not leaks.found(company, [card["answer"]]), card


def test_only_whoever_has_the_case_sends(page, desk, case):
    message = dict(case=case, text="Podemos cambiar o día de cobro.", last=0, written_in="gl")
    assert desk("send", status=403, **message) == "Take the case first."
    desk("take", case=case)
    assert "has this case" in desk("send", "carmen", 403, **message)
    for who in ("ines-p", "marta", "joana"):      # another team, an owner, another country
        desk("send", who, 403, **message)
    assert api.answer(page.app.db, "case_send", None, json.dumps({"company": BANK, **message}))[0] in (401, 403)
    assert not news(page)["news"]
    got = desk("send", **message)
    assert got["messages"][-1]["text"] == message["text"] and got["messages"][-1]["who"] == "person"
    assert "newer message" in desk("send", status=409, **message)      # the same press, twice
    assert len(news(page)["news"]) == 1
    page.app.db.run("update person set human_agent = null where company = %s and id = 'oscar'", BANK)
    try:
        assert "not a human agent" in desk("send", status=403, **{**message, "last": got["last"]}) and not desk("get", case=case)["acts"]
    finally:
        page.app.db.run("update person set human_agent = 'es-lending' where company = %s and id = 'oscar'", BANK)


def test_two_people_cannot_take_the_same_case(page, desk, case):
    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        got = list(pool.map(lambda who: api.answer(page.app.db, "case_take", who, json.dumps({"company": BANK, "case": case}))[0], ("oscar", "carmen")))
    assert sorted(got) == [200, 409]


@pytest.mark.parametrize("text", ["", "   ", None, 3, "x" * 4001, "a\0b", "The card is 4111 1111 1111 1111"])
def test_what_is_not_a_message(desk, taken, text):
    desk("send", status=400, case=taken, text=text, last=0, written_in="gl")


# ---- The draft

def test_the_draft_says_what_each_sentence_is_based_on(page, desk, taken, monkeypatch):
    one = drafted(monkeypatch, sentence("Este año ya aplazaste 1 cuota.", 1, 99), sentence("Son 45 € de comisión.", 2), sentence("Te entiendo."))
    d = desk("draft", case=taken)
    assert [(s["refs"], s["sourced"], s["lost"]) for s in d["sentences"]] == [([1], True, []), ([2], False, ["45 €"]), ([], False, [])]
    asked = json.dumps(one.seen[0], ensure_ascii=False)
    assert "That a new payment plan will be approved" in asked and WORDS in asked and "Spanish" in one.seen[0]["system"]
    assert not news(page)["news"]      # nothing goes by itself
    got = desk("send", case=taken, text=f"{d['sentences'][0]['text']} Un saludo.", last=0, draft=d["id"], written_in="es")
    m = page.app.db.one("select * from case_message where case_id = %s", taken)
    assert got["last"] == m["id"] and m["sources"] == [{"text": "Este año ya aplazaste 1 cuota.", "refs": [{"kind": "data", "card": "l-lucia", "version": None}]}]
    assert page.app.db.one("select used, cost from case_help where case_id = %s", taken)["used"]


def test_what_must_never_be_promised_needs_a_reason(page, desk, taken, monkeypatch):
    drafted(monkeypatch, sentence("Tu nuevo plan de pagos va a ser aprobado.", 3), breaks=["Tu nuevo plan de pagos va a ser aprobado.", "This is not in it"])
    d = desk("draft", case=taken)
    assert d["breaks"] == ["Tu nuevo plan de pagos va a ser aprobado."]
    given = dict(case=taken, text=d["text"], last=0, written_in="es")
    assert "never be promised" in desk("send", status=400, **given)      # also without saying that it comes from the draft
    desk("send", **{**given, "reason": "Lending approved it this morning."})
    assert page.app.db.one("select reason from case_message where case_id = %s", taken)["reason"] == "Lending approved it this morning."
    desk("send", **{**given, "text": "Un gestor lo mira.", "last": desk("get", case=taken)["last"]})      # changed, it needs nothing


def test_without_a_key_or_when_the_model_fails(page, desk, taken, monkeypatch):
    monkeypatch.setattr(replying, "provider", lambda: {"key": "ANTHROPIC_API_KEY", "ready": False})
    assert "ANTHROPIC_API_KEY is not set" in desk("draft", status=400, case=taken)
    model(monkeypatch, RuntimeError("down"))
    assert "did not answer" in desk("draft", status=400, case=taken)
    drafted(monkeypatch)
    assert "nothing that can be used" in desk("draft", status=400, case=taken)
    assert desk("send", case=taken, text="Escríboche eu.", last=0, written_in="gl")


# ---- 8. The original and its translation

def test_the_original_is_never_lost(page, desk, taken, monkeypatch):
    first = desk("get", case=taken)["messages"]
    model(monkeypatch, [("Messages", {"messages": [{"n": m["id"], "text": f"es: {m['text']}"} for m in first] + [{"n": 10**9, "text": "nobody asked"}]})])
    got = desk("translate_talk", case=taken)["messages"]
    assert [m["text"] for m in got] == [m["text"] for m in first] and got[0]["translated"] == f"es: {WORDS}"
    assert "nothing to translate" in desk("translate_talk", status=400, case=taken)
    translated(monkeypatch)
    text = "Podemos cambiar el día de cobro."
    t = desk("translate", case=taken, text=text)
    assert "changed since" in desk("send", status=409, case=taken, text=f"{text} Hoy.", last=0, translation=t["id"])
    sent = desk("send", case=taken, text=text, last=0, translation=t["id"])["messages"][-1]
    assert (sent["text"], sent["translated"], sent["wrote"], sent["language"]) == ("Podemos cambiar o día de cobro.", text, "es", "gl")
    m = news(page)["news"][0]
    assert m["message"] == {"text": "Podemos cambiar o día de cobro.", "language": "gl", "original": text, "written_in": "es"} and m["names"]["gl"] == "Préstamos"


def test_a_figure_that_the_translation_changes_is_pointed_out(desk, taken, monkeypatch):
    translated(monkeypatch, "Son 18 €.", "Son 18 €.")
    assert desk("translate", case=taken, text="Son 180 €.")["differs"]
    translated(monkeypatch, "Son 180 €.", "Son 180 €.")
    assert not desk("translate", case=taken, text="Son 180 €.")["differs"]


def test_whoever_reads_the_language_of_the_team_needs_no_translation(page, desk, monkeypatch):
    id = passed(page, "lucia", "es")
    desk("take", case=id)
    assert desk("get", case=id)["language"]["to"] == "es"
    assert "reads the language" in desk("translate", status=400, case=id, text="Hola.")
    desk("send", case=id, text="Hola, Lucía.", last=0)
    assert news(page)["news"][0]["message"]["original"] is None


# ---- Preparing an action

def prepared(page):
    return next(n for n in reversed(news(page)["news"]) if n.get("prepared"))


def test_the_customer_confirms_what_a_person_prepares(page, desk, taken):
    got = desk("prepare", case=taken, action="change-charge-day", target="l-lucia", parameters={"day": 12})
    assert got["prepared"][0]["state"] == "waiting" and page.app.systems(BANK).customer_things("lucia")["loan"]["l-lucia"]["charge_day"] == 5
    n = prepared(page)
    if n["question"]["kind"] == "verify":
        r = page.do("prepared", prepared=n["prepared"], kind="verify", yes=True)
        assert not r["results"]
        n = {**n, "question": r["question"]}
    assert n["question"]["kind"] == "confirm" and "12" in json.dumps(n["question"]["card"])
    r = page.do("prepared", prepared=n["prepared"], kind="confirm", yes=True)
    assert r["results"][0]["state"] == "done" and "12" in r["results"][0]["text"]
    assert page.app.systems(BANK).customer_things("lucia")["loan"]["l-lucia"]["charge_day"] == 12
    assert desk("get", case=taken)["prepared"][0]["state"] == "done"
    again = page.do("prepared", prepared=n["prepared"], kind="confirm", yes=True)["results"][0]
    assert again["text"] == r["results"][0]["text"] and page.app.db.one("select count(*) as n from action_done where key like %s", f"{page.id}%")["n"] == 1


def test_no_and_a_failed_check_change_nothing(page, desk, taken):
    for given in ({}, {"failed": True}, {"silent": True}):
        desk("prepare", case=taken, action="change-charge-day", target="l-lucia", parameters={"day": 12})
        n = prepared(page)
        r = page.do("prepared", prepared=n["prepared"], kind=n["question"]["kind"], **given)
        assert r["results"][0]["state"] == "none" and desk("get", case=taken)["prepared"][-1]["state"] == "declined"
    assert page.app.systems(BANK).customer_things("lucia")["loan"]["l-lucia"]["charge_day"] == 5
    late = page.do("prepared", prepared=n["prepared"], kind="confirm", yes=True)["results"][0]
    assert late["state"] == "none" and "espera" in late["text"]


def test_what_changed_before_they_confirmed_is_not_done(page, desk):
    id = passed(page, "lucia", "es")
    desk("take", "carmen", case=id)
    desk("prepare", "carmen", case=id, action="block-card", target="c-lucia", parameters={})
    n = prepared(page)
    change(page, "card", "c-lucia", state="blocked")
    r = page.do("prepared", prepared=n["prepared"], kind=n["question"]["kind"], yes=True)
    assert r["results"][0]["state"] == "none" and not page.app.db.one("select 1 from action_done where key like %s", f"{page.id}%")


def test_an_action_of_somebody_elses_conversation_is_not_there(page, desk, taken):
    desk("prepare", case=taken, action="change-charge-day", target="l-lucia", parameters={"day": 12})
    n = prepared(page)
    page.start("greta")
    assert page.call("prepared", id=page.id, prepared=n["prepared"], kind="confirm", yes=True)[0] == 400
    assert not news(page)["news"]


def test_confirmed_by_telephone_is_noted(page, desk, taken):
    assert "prove who they are" in desk("prepare", status=400, case=taken, action="change-charge-day", target="l-lucia", parameters={"day": 5}, phone=True)
    page.app.db.run("update conversation set session = session || %s where id = %s", as_jsonb({"verification": "strong"}), page.id)
    got = desk("prepare", case=taken, action="change-charge-day", target="l-lucia", parameters={"day": 5}, phone=True)["prepared"][0]
    assert got["state"] == "done" and got["by_phone"] and got["says"].startswith("Done by telephone")
    assert page.app.db.one("select by_phone, by from case_action where case_id = %s", taken) == {"by_phone": True, "by": "oscar"}
    assert page.app.db.one("select what from record where what like '%%by telephone' order by id desc limit 1")
    assert news(page)["news"][-1]["result"]["state"] == "done"


def test_the_day_that_cannot_be(desk, taken):
    for day in (None, "12", -1, 0, True):
        desk("prepare", status=400, case=taken, action="change-charge-day", target="l-lucia", parameters={"day": day})
    assert "between 1 and 28" in desk("prepare", status=409, case=taken, action="change-charge-day", target="l-lucia", parameters={"day": 31})


# ---- 6. Reports

def test_equal_reports_are_grouped_and_those_of_another_country_are_not(page, desk, taken, db):
    given = dict(case=taken, kind="policy", card="one-deferral-a-year", fault="missing")
    first = desk("report", **given, note="Nobody says when the year begins")
    assert first["equal"] == 0 and "It changes nothing for customers. Lending will review it." in first["says"]
    assert "already 1 equal report and" in desk("report", "carmen", **given)["says"]
    assert desk("report", "carmen", **given)["equal"] == 1      # the same person, twice, is one
    db.run("insert into fault_report (company, conversation, from_kind, kind, note, cards, release, market, language, by, case_id) select company, conversation, 'care', kind, '', cards, release, 'PT', language, 'joana', case_id from fault_report where case_id = %s and by = 'oscar'", taken)
    assert desk("report", "carmen", **given)["equal"] == 1
    mine = [r for r in desk("inbox_list", "alba")["look"] if r.get("card") == "one-deferral-a-year"]
    assert sorted((r["country"], r["n"]) for r in mine) == [("Portugal", 1), ("Spain", 2)] and next(r for r in mine if r["n"] == 2)["notes"] == ["Nobody says when the year begins"]


def test_harm_reaches_whoever_is_on_call_and_the_decision_comes_back(page, desk, taken, db):
    given = dict(case=taken, kind="policy", card="one-deferral-a-year", fault="not_true", note="Wrong")
    look = lambda: [r for r in desk("inbox_list", "nerea")["look"] if r.get("card") == "one-deferral-a-year"]      # noqa: E731
    desk("report", **given)
    before = len(look())
    assert "on call has been told" in desk("report", **given, harm=True)["says"] and len(look()) >= before and any(r["harm"] for r in look())
    one = next(r for r in desk("inbox_list", "alba")["look"] if r.get("card") == "one-deferral-a-year")
    key = {k: one[k] for k in ("what", "kind", "card", "market", "fault", "reports")}
    status, reply = api.answer(db, "inbox_nothing", "alba", json.dumps({"company": BANK, **key, "reason": "It is as Risk wrote it"}))
    assert status == 200, (reply, one)
    assert "It is as Risk wrote it" in desk("get", case=taken)["reports"][0]["decided"] and "decided to change nothing" in desk("list")["reports"][0]["decided"]


# ---- 7. Whose it is

def test_a_case_of_another_country_exists_and_nothing_else(page, desk):
    id = urgently(page, "ines", "pt")
    for who in ("hugo", "carmen", "oscar"):
        assert desk("get", who, 403, case=id) == cases.ELSEWHERE and desk("list", who)["elsewhere"] == 1 and not desk("list", who)["cases"]
        for name in ("take", "prepare", "close", "report", "draft", "translate", "translate_talk", "send"):
            desk(name, who, 403, case=id)
    desk("list", "marta", 403)


def test_the_list_puts_the_urgent_ones_first_and_filters(page, desk):
    first = passed(page)
    urgent = urgently(page, "bruno")
    assert [c["id"] for c in desk("list", "carmen")["cases"]] == [urgent, first] and [c["id"] for c in desk("list", "oscar")["cases"]] == [first]
    desk("take", "carmen", case=first)
    assert [c["id"] for c in desk("list", "carmen", show="mine")["cases"]] == [first] and [c["id"] for c in desk("list", "carmen", show="free")["cases"]] == [urgent]
    assert desk("list", "carmen")["totals"] == {"all": 2, "mine": 1, "free": 1}


def test_without_identification_there_is_nobodys_data(page, desk):
    id = visitor(page)
    for who in ("hugo", "nerea"):
        got = desk("get", who, case=id)
        assert got["checked"] == [] and got["can"] == [] and not got["known"] and got["read"] == {} and "Identity" not in " ".join(got["labels"]) and "Without identification" in got["labels"]
    desk("take", "hugo", case=id)
    assert "cannot be done in this case" in desk("prepare", "hugo", 400, case=id, action="block-card", target="c-lucia", parameters={})
    assert desk("send", "hugo", case=id, text="Te llamamos ahora.", last=0) and news(page)["news"][0]["message"]["text"] == "Te llamamos ahora."


def test_a_fraud_alert_has_a_notice(page, desk):
    id = urgently(page, "bruno")
    got = desk("get", "hugo", case=id)
    assert got["secret"] and got["secret"][0].endswith("Do not say the cause.") and any(r["internal"] for b in got["checked"] for r in b["rows"])


# ---- How it ends

def test_what_was_agreed_is_known_when_the_customer_comes_back(page, desk, taken):
    assert "Write in a sentence" in desk("close", status=400, case=taken, how="solved", sentence=" ")
    assert "internal sentence" in desk("close", status=400, case=taken, how="solved", sentence=ONLY_STAFF)
    desk("close", case=taken, how="solved", sentence="The charge day stays as it is until June.")
    assert "closed" in desk("send", status=409, case=taken, text="Ola", last=0, written_in="gl") and not desk("list")["cases"]
    assert not news(page)["attended"]
    page.start("lucia")
    page.say("Hola", "Hola.")
    assert "stays as it is until June" in json.dumps(page.model.seen[0], ensure_ascii=False)
    page.start("greta")
    page.say("Hallo", "Hallo.")
    assert "until June" not in json.dumps(page.model.seen[0], ensure_ascii=False)


def test_the_same_thing_can_be_asked_for_again_once_it_is_closed(page, desk, taken):
    desk("close", case=taken, how="solved", sentence="Nothing to do.")
    r = page.say(WORDS, [DEFER], "Non podo.")
    assert r["requests"] and r["requests"][0]["id"] != taken


def test_waiting_for_the_customer_ends_when_they_write(page, desk, taken):
    desk("close", case=taken, how="for_customer", sentence="They will send the payslip.")
    assert desk("get", case=taken)["state"] == "for_customer" and news(page)["attended"]
    page.say("Aquí está", "Graciñas.")
    assert desk("get", case=taken)["state"] == "open"


def test_another_team_goes_on_with_what_there_was(page, desk, taken):
    desk("send", case=taken, text="Paso o caso a Seguridade.", last=0, written_in="gl")
    assert desk("close", status=400, case=taken, how="passed", sentence="Looked at the loan.") == "Choose the team."
    got = desk("close", case=taken, how="passed", sentence="Looked at the loan.", to="security")
    new = next(c for c in desk("list", "hugo")["cases"] if c["number"] == got["number"])
    there = desk("get", "hugo", case=new["id"])
    assert there["earlier"]["outcome"] == "Looked at the loan." and there["earlier"]["by"] == "Óscar Rey" and there["messages"][-1]["text"] == "Paso o caso a Seguridade."
    desk("get", "oscar", 200, case=taken)
    desk("get", "oscar", 403, case=new["id"])


# ---- The customer's side, what is kept and the trace

def test_the_chat_knows_what_the_person_wrote(page, desk, taken):
    desk("send", case=taken, text="Que día che vai mellor?", last=0, written_in="gl")
    r = page.say("O 12", "A persoa leraa aquí.")
    assert "Que día che vai mellor?" in json.dumps(page.model.seen[0], ensure_ascii=False) and r["attended"]


def test_what_was_written_is_deleted_with_the_rest(page, desk, taken, monkeypatch):
    model(monkeypatch, [("Messages", {"messages": [{"n": m["id"], "text": "secreto"} for m in desk("get", case=taken)["messages"]]})])
    desk("translate_talk", case=taken)
    desk("send", case=taken, text="Un secreto: 98765.", last=0, written_in="gl")
    desk("prepare", case=taken, action="change-charge-day", target="l-lucia", parameters={"day": 12})
    desk("close", case=taken, how="solved", sentence="Another secreto 98765.")
    db = page.app.db
    with db.tx() as c:
        tracing.forget(c, page.id)
    left = json.dumps([db.all(q, taken) for q in ("select text, translated, sources from case_message where case_id = %s", "select parameters from case_action where case_id = %s", "select result from case_help where case_id = %s", "select outcome from support_case where id = %s")])
    assert "98765" not in left and '"day"' not in left and "Another" not in left and not db.all("select 1 from event_text t join event e on e.id = t.event where e.conversation = %s", page.id)


def test_the_trace_says_that_a_person_wrote(page, desk, taken):
    desk("send", case=taken, text="Ola, son de Préstamos.", last=0, written_in="gl")
    desk("prepare", case=taken, action="change-charge-day", target="l-lucia", parameters={"day": 12})
    db = page.app.db
    row, events = db.one("select * from conversation where id = %s", page.id), db.all("select id, at, body from event where conversation = %s order by id", page.id)
    mask = lambda text, *_: text      # noqa: E731
    steps = conversations._inside(db, conversations.Says(db, BANK, row["release"], cases.Open), mask, events, {}, {})
    assert {"A person wrote to the customer", "A person prepared an action"} <= {s["title"] for s in steps}


def test_nobody_opens_a_case_from_outside_the_desk(page, case):
    assert not hasattr(page.app, "cases")


# ---- What somebody has stopped

@pytest.fixture
def halt(db, page, monkeypatch):
    """Stops something of the bank. The space of these tests is not the real one, so it has to be told that stops count in it."""
    own, last = page.app.systems, db.one("select coalesce(max(id), 0) as n from stop")["n"]

    def heeding(company):
        systems = own(company)
        systems.heeds = True
        return systems

    def heeding_in(space):
        assert space == page.space
        return heeding(BANK)
    monkeypatch.setattr(page.app, "systems", heeding)
    for name in ("systems_of", "systems_now"):
        monkeypatch.setattr(front, name, lambda app, row: heeding_in(row["space"]))

    def ask(who, kind, card):
        got, reply = api.answer(db, "stop_now", who, json.dumps({"company": BANK, "kind": kind, "card": card}))
        assert got == 200, reply
    yield ask
    db.run("delete from stop where id > %s", last)


def test_a_stopped_action_cannot_be_prepared_nor_confirmed(page, desk, taken, halt, db):
    given = {"case": taken, "action": "change-charge-day", "target": "l-lucia", "parameters": {"day": 12}}
    desk("prepare", **given)
    n = prepared(page)
    halt("nerea", "action", "change-charge-day")
    option = next(x for x in desk("get", case=taken)["can"] if x["action"] == "change-charge-day")
    assert option["rule"] == "stopped" and not option["chat"] and not option["phone"]
    assert "stopped" in desk("prepare", status=409, **given)
    for kind in ("verify", "confirm"):
        r = page.do("prepared", prepared=n["prepared"], kind=kind, yes=True)
        assert not r["question"] and r["results"][0]["state"] == "none"
    assert page.app.systems(BANK).customer_things("lucia")["loan"]["l-lucia"]["charge_day"] == 5
    assert not db.one("select 1 from action_done where key like %s", f"{page.id}%")


def test_a_draft_does_not_rest_on_what_is_stopped(page, desk, taken, halt, monkeypatch):
    db = page.app.db
    db.run("update conversation set session = jsonb_set(session, '{looked}', '[\"account-fees\"]') where id = %s", page.id)
    piece = next(b for b in desk("get", case=taken)["basis"] if b["kind"] == "article")
    assert not piece["stopped"]
    halt("nerea", "article", piece["card"])
    assert next(b for b in desk("get", case=taken)["basis"] if b["card"] == piece["card"])["stopped"]
    drafted(monkeypatch, sentence("Podemos axudarche.", piece["n"]))
    got = desk("draft", case=taken)
    assert piece["card"] not in [b["card"] for b in got["basis"]] and not got["sentences"][0]["sourced"]
