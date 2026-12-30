"""What to fix today: each signal with invented events, what counts as solved, what is read by chance and what follows from it. No key."""
import collections
import datetime
import json

import pytest

import measure
from assistant import loading, tracing
from assistant.db import as_jsonb
from conftest import NOON
from desk import api, drafts, people, quality, signals, wording
from desk.conversations import INVENTED

BANK = "banco-de-pruebas"
CARDS, ACCOUNT = "card-limits", "account-number"
WORDS = "¿Por qué no puedo pagar?"


class Bank:
    """Conversations with whatever the test needs, as the chat leaves them. Their moments are before NOON."""

    def __init__(self, db, release):
        self.db, self.release, self.n = db, release, 0
        _, self.cards = drafts._cards(db, release)
        self.topics = collections.defaultdict(list)
        for a in self.cards["article"].values():
            self.topics[a["topic"]].append(a["id"])
        self.many = [t for t in sorted(self.topics) if self.cards["topic"][t]["_dep"] == "cards"]

    def talk(self, *events, customer="lucia", market="ES", language="es", days=1.0, test=False, kind="customer", space=BANK):
        """events: (kind, {...}). Returns its number. days: how long ago it ended."""
        self.n += 1
        key, at = f"t-quality-{self.n}", NOON - datetime.timedelta(days)
        session = {"customer": customer, "market": market, "language": language, "agent": None, "kind": kind}
        number = self.db.one("insert into conversation (id, space, release, started, last_at, session, test) values (%s, %s, %s, %s, %s, %s, %s) returning number",
                             key, space, self.release, at - datetime.timedelta(minutes=9), at, as_jsonb(session), test)["number"]
        for k, (name, body) in enumerate(events):
            moment = at - datetime.timedelta(seconds=300 - k)
            if name == "case":
                self.db.run("insert into support_case (id, space, conversation, same, at, body) values (%s, %s, %s, 'x', %s, %s)", f"case-{key}", space, key, moment, as_jsonb({"customer": customer, "market": market, "department": "cards", "customer_language": language, **body}))
                name, body = "handover", {"case": f"case-{key}", "to": "cards", "reason": body["reason"]}
            if name == "by_person":
                self.db.run("insert into case_action (case_id, action, target, parameters, by, agent, state, at) values (%s, %s, 'x', '{}', 'ines-p', 'es-care', %s, %s)", f"case-{key}", body["action"], body["state"], moment)
                continue
            if name == "report":
                self.db.run("""insert into fault_report (company, conversation, message, from_kind, kind, cards, market, language, at) values (%s, %s, (select max(id) from event where conversation = %s), 'customer', 'not_true', %s, %s, %s, %s)""",
                            space, key, key, as_jsonb([{"kind": "article", "id": body["card"]}]), market, language, moment)
                continue
            self.db.run("insert into event (space, conversation, at, body) values (%s, %s, %s, %s)", space, key, moment, as_jsonb({"kind": name, **body}))
        return number

    # What a turn leaves
    def said(self, text=WORDS):
        return ("said", {"text": text})

    def opened(self, topic):
        return ("topic", {"topic": topic, "cards": self.topics[topic]})

    def reply(self, topic=None, question=None, looked=()):
        used = [{"kind": "article", "id": self.topics[topic][0]}] if topic else []
        return ("reply", {"reply": "Una respuesta", "results": [], "used": used, "looked": [topic] if topic else list(looked), "question": question})

    def shown(self, text="Una respuesta", **more):
        return ("shown", {"origin": "model", "text": text, **more})

    def answered(self, topic, text=WORDS):
        return self.said(text), self.opened(topic), self.reply(topic), self.shown()

    def compute(self, **more):
        return signals.compute(self.db, BANK, **more)

    def groups(self, kind=None):
        return self.db.all("select * from signal_group where company = %s and (%s::text is null or kind = %s) and affected > 0 order by affected desc, id", BANK, kind, kind)

    def solved(self, market="ES", language="es"):
        return next(r for r in self.db.one("select figures from signal_run where company = %s and not invented", BANK)["figures"]["solved"] if (r["market"], r["language"]) == (market, language))


def wipe(db):
    for table in ("signal_group", "signal_run"):
        db.run(f"delete from {table} where company = %s", BANK)
    db.run("delete from fault_report where conversation like 't-quality-%%'")
    for table in ("event", "support_case"):
        db.run(f"delete from {table} where conversation like 't-quality-%%'")
    db.run("delete from conversation where id like 't-quality-%%'")
    loading.clear(db, BANK + INVENTED)
    db.run("delete from fault_report where company = %s", BANK + INVENTED)


@pytest.fixture
def bank(db, published):
    wipe(db)
    last = {t: db.one(f"select coalesce(max(id), 0) as n from {t}")["n"] for t in ("draft", "phrase")}
    yield Bank(db, published[BANK])
    wipe(db)
    db.run("delete from phrase where id > %s", last["phrase"])
    db.run("delete from draft where id > %s", last["draft"])


@pytest.fixture
def ask(db, bank):
    def call(name, who="lena", status=200, **given):
        got, r = api.answer(db, name, who, json.dumps({"company": BANK, **given}))
        assert got == status, r
        return r
    return call


def kept_card(bank, n=1, **more):
    """Customers who got no answer."""
    return [bank.talk(bank.said("El cajero se ha quedado mi tarjeta"), ("case", {"reason": "no_answer", "summary_en": "The cash machine kept the card. The customer wants to know what to do."}), customer=f"c{k}", **more) for k in range(n)]


# ---- 1. Each signal, with what must appear and what must not

def test_opened_a_lot_and_used_little(bank):
    good, bad, few = bank.many[:3]
    for k in range(10):
        bank.talk(bank.said(), bank.opened(bad), bank.reply(), customer=f"c{k}")
        bank.talk(*bank.answered(good), customer=f"d{k}")
    for k in range(9):
        bank.talk(bank.said(), bank.opened(few), bank.reply(), customer=f"e{k}")
    bank.compute()
    (g,) = bank.groups()
    assert (g["kind"], g["mark"], g["market"], g["department"], g["affected"]) == ("unused", f"topic:{bad}", "ES", "cards", 10) and g["facts"]["opened"] == 10


def test_what_nobody_could_answer_goes_together_by_its_words(bank):
    kept_card(bank, 3)
    bank.talk(bank.said("Der Automat hat meine Karte"), ("case", {"reason": "no_answer", "summary_en": "A cash machine has kept their card"}), customer="hans", language="de")
    bank.talk(bank.said("Mi móvil"), ("case", {"reason": "no_answer", "summary_en": "The application does not open on a new phone"}), customer="otro")
    bank.talk(bank.said("Una persona"), ("case", {"reason": "asked", "summary_en": "The cash machine kept the card"}), customer="tres")
    bank.compute()
    a, b = bank.groups("no_answer")
    assert (a["affected"], a["languages"], b["affected"]) == (4, ["de", "es"], 1)


def test_a_refusal_that_a_person_could_do(bank):
    no = lambda rule, **more: ("decision", {"action": "unblock-card", "target": "x", "result": "denied", "rule": rule, "to": "cards", **more})  # noqa: E731
    case, yes = ("case", {"reason": "refused", "summary_en": "x"}), ("by_person", {"action": "unblock-card", "state": "done"})
    seen = bank.talk(bank.said(), no("no-fraud-alert"), case, yes, customer="a")
    bank.talk(bank.said(), no("no-fraud-alert"), case, ("by_person", {"action": "unblock-card", "state": "refused"}), customer="b")      # the gate said no to the person too
    bank.talk(bank.said(), no("escalated"), case, yes, customer="c")                                    # it was not a rule that refused it
    bank.talk(bank.said(), no("no-fraud-alert", by="person"), case, yes, customer="d")                  # it was the person who tried
    bank.talk(bank.said(), no("no-fraud-alert"), case, ("by_person", {"action": "change-limit", "state": "done"}), customer="e")
    bank.compute()
    (g,) = bank.groups()
    assert (g["kind"], g["conversations"], g["facts"]["rule"]) == ("unfair", [seen], "no-fraud-alert") and {"kind": "policy", "id": "no-fraud-alert"} in g["pieces"]


def test_a_handover_that_does_not_arrive(bank):
    told = bank.shown("He pasado tu caso", origin="approved_text", to="cards")
    lost = bank.talk(bank.said(), told, customer="a")
    bank.talk(bank.said(), told, ("case", {"reason": "asked", "summary_en": "x"}), customer="b")
    bank.compute()
    (g,) = bank.groups()
    assert (g["kind"], g["conversations"], g["department"]) == ("promise", [lost], "cards")


def test_the_customer_asks_again(bank):
    a, b = bank.many[:2]
    for k in range(3):
        bank.talk(*bank.answered(a), *bank.answered(a, "¿Y si no?"), customer=f"c{k}")
        bank.talk(*bank.answered(b), *bank.answered(a), customer=f"d{k}")                                         # another topic
        bank.talk(bank.said(), bank.opened(b), bank.reply(b, question="confirm"), *bank.answered(b), customer=f"e{k}")      # the chat had asked something: it was not an answer
    for k in range(2):
        bank.talk(*bank.answered(b), *bank.answered(b), customer=f"f{k}")                                         # two are not enough
    bank.compute()
    (g,) = bank.groups()
    assert (g["kind"], g["mark"], g["affected"], g["facts"]["answered"]) == ("again", f"topic:{a}", 3, 6)
    assert bank.db.one("select body->>'text' as t from event where id = %s", g["events"][0])["t"] == "¿Y si no?"


def test_marked_as_not_right(bank):
    card = bank.topics[bank.many[0]][0]
    for who in ("a", "b"):
        bank.talk(*bank.answered(bank.many[0]), ("report", {"card": card}), customer=who)
    bank.talk(*bank.answered(bank.many[0]), ("report", {"card": card}), customer="c", market="PT", language="pt")
    decided = bank.talk(*bank.answered(bank.many[1]), ("report", {"card": bank.topics[bank.many[1]][0]}), customer="d")
    bank.db.run("insert into fault_decision (report, kind, card, decision, reason, by) select id, 'article', cards->0->>'id', 'nothing', 'x', 'teresa' from fault_report where conversation = (select id from conversation where number = %s)", decided)
    bank.compute()
    assert [(g["kind"], g["mark"], g["market"], g["affected"]) for g in bank.groups()] == [("fault", f"article:{card}", "ES", 2), ("fault", f"article:{card}", "PT", 1)]


def test_it_opened_a_topic_and_then_another(bank):
    a, b = bank.many[:2]
    for k in range(3):
        bank.talk(bank.said(), bank.opened(a), bank.opened(b), bank.reply(b), customer=f"c{k}")
        bank.talk(bank.said(), bank.opened(b), bank.opened(a), bank.reply(b), customer=f"d{k}")      # it looked at one more, but the first was right
    bank.compute()
    (g,) = bank.groups()
    assert (g["kind"], g["mark"], g["affected"], g["facts"]["instead"]) == ("confused", f"topic:{a}", 3, b)


# ---- 2. Customers, not messages. Tests and other companies do not count

def test_a_customer_counts_once(bank):
    for _ in range(3):
        kept_card(bank)
    kept_card(bank, test=True)
    kept_card(bank, days=8)
    bank.talk(bank.said("El cajero tiene mi tarjeta"), ("case", {"reason": "no_answer", "summary_en": "The cash machine kept the card"}), customer=None, kind="visitor")
    bank.talk(bank.said("El cajero tiene mi tarjeta"), ("case", {"reason": "no_answer", "summary_en": "The cash machine kept the card"}), customer=None, kind="visitor")
    bank.compute()
    (g,) = bank.groups()
    assert g["affected"] == 3 and len(g["conversations"]) == 5      # and each visitor is somebody


# ---- 3, 4 and 5. Solved without a person

def test_29_are_cases_and_30_a_percentage(bank, ask):
    for k in range(29):
        bank.talk(*bank.answered(ACCOUNT), customer=f"c{k}", days=8)
    bank.compute()
    es = next(r for r in ask("quality_solved")["rows"] if (r["market"], r["language"]) == ("ES", "Spanish"))
    assert (es["state"], es["text"]) == ("known", "29 of 29 cases") and len(es["sample"]) == 5
    bank.talk(bank.said(), customer="last", days=8)      # nobody answered this one
    bank.compute()
    es = next(r for r in ask("quality_solved")["rows"] if (r["market"], r["language"]) == ("ES", "Spanish"))
    assert es["text"] == "97 % solved"


def test_without_data_it_is_not_a_zero(bank, ask):
    bank.talk(*bank.answered(ACCOUNT), customer="old", market="DE", language="de", days=20)
    bank.talk(*bank.answered(ACCOUNT), days=3)
    bank.compute()
    rows = {(r["market"], r["language"]): r for r in ask("quality_solved")["rows"]}
    assert rows["PT", "Portuguese"]["state"] == "none" and rows["PT", "Portuguese"]["last"] is None and rows["PT", "Portuguese"]["text"] == "No data"
    assert rows["DE", "German"]["state"] == "none" and rows["DE", "German"]["last"].startswith("2026-11-26")
    assert rows["ES", "Spanish"]["state"] == "soon" and rows["ES", "Spanish"]["text"] == "Too soon to know"      # three days ago
    assert not any("0 %" in r["text"] for r in rows.values())
    assert [x for m, x in rows if m == "ES"] == ["Spanish", "Catalan", "Galician", "Basque", "English"]


def test_what_is_not_solved(bank):
    a, b = bank.many[:2]
    bank.talk(*bank.answered(a), customer="fine", days=9)
    bank.talk(*bank.answered(b), customer="fine", days=6)                 # about something else
    bank.talk(*bank.answered(a), customer="back", days=9)
    bank.talk(*bank.answered(a), customer="back", days=4)                 # about the same thing
    bank.talk(*bank.answered(a), ("case", {"reason": "asked", "summary_en": "x"}), customer="passed", days=9)
    bank.talk(*bank.answered(a), ("report", {"card": bank.topics[a][0]}), customer="wrong", days=9)
    bank.talk(*bank.answered(a), customer=None, kind="visitor", days=9)
    bank.compute()
    r = bank.solved()
    assert (r["n"], r["solved"], r["soon"]) == (4, 1, 2)
    assert bank.db.one("select figures->'visitors' as n from signal_run where company = %s", BANK)["n"] == 1


# ---- 6. What somebody decides

def only(ask, **more):
    return ask("quality_list", **more)["groups"][0]


def test_not_a_problem_comes_back_only_if_it_grows_by_half(bank, ask):
    kept_card(bank, 4)
    bank.compute()
    g = only(ask)
    assert "why" in ask("quality_set", status=400, id=g["id"], revision=g["revision"], state="not_problem", reason=" ")["error"].lower()
    ask("quality_set", id=g["id"], revision=g["revision"], state="not_problem", reason="It is known")
    assert ask("quality_set", status=409, id=g["id"], revision=g["revision"], state="open")
    bank.talk(bank.said("El cajero"), ("case", {"reason": "no_answer", "summary_en": "The cash machine kept the card"}), customer="five")
    bank.compute()
    assert ask("quality_list")["groups"] == [] and only(ask, state="not_problem")["affected"] == 5
    bank.talk(bank.said("El cajero"), ("case", {"reason": "no_answer", "summary_en": "The cash machine kept the card"}), customer="six")
    bank.compute()
    assert only(ask)["affected"] == 6 and only(ask)["back"]


def test_a_group_is_split_by_hand_and_stays_so(bank, ask):
    numbers = kept_card(bank, 4)
    bank.compute()
    g = only(ask)
    assert ask("quality_split", status=400, id=g["id"], revision=g["revision"], conversations=numbers)
    new = ask("quality_split", id=g["id"], revision=g["revision"], conversations=numbers[:1])["id"]
    for _ in range(2):
        bank.compute(again=True)
        assert {x["id"]: sorted(x["conversations"]) for x in bank.groups()} == {g["id"]: sorted(numbers[1:]), new: numbers[:1]}
    a = bank.many[0]
    asked = [bank.talk(*bank.answered(a), *bank.answered(a), customer=f"c{k}") for k in range(4)]
    bank.compute()
    (x,) = bank.groups("again")
    ask("quality_split", id=x["id"], revision=x["revision"], conversations=asked[:2])
    bank.compute(again=True)
    assert sorted(sorted(y["conversations"]) for y in bank.groups("again")) == [asked[:2], asked[2:]]


def test_whoever_gets_it_finds_it_in_their_inbox(bank, ask):
    kept_card(bank, 2)
    bank.compute()
    g = only(ask)
    assert {p["id"] for p in ask("quality_get", id=g["id"])["people"]} >= {"lena", "teresa", "diego"} and ask("quality_assign", status=400, id=g["id"], revision=g["revision"], person="marta")
    ask("quality_assign", id=g["id"], revision=g["revision"], person="teresa")
    (r,) = [r for r in ask("inbox_list", "teresa")["look"] if r["what"] == "signal"]
    assert r["signal"] == g["id"] and r["by"] == "Lena Weber" and not r["source"]


# ---- 7. The article that nobody has written

def test_a_proposed_article_has_the_phrases_and_no_answer(bank, ask, db):
    kept_card(bank, 2)
    bank.talk(bank.said("Soy Pedro Gómez y el cajero tiene mi tarjeta 4111 1111 1111 1111"), ("case", {"reason": "no_answer", "summary_en": "The cash machine kept the card"}), customer="pedro")
    bank.compute()
    g = only(ask)
    d = ask("quality_propose", id=g["id"], revision=g["revision"], topic=bank.many[0], question="What do I do if the cash machine keeps my card?")
    page = ask("draft_get", "teresa", id=d["id"])
    assert page["draft"]["signal"] == {"id": g["id"], "invented": False, "phrases": [{"text": "El cajero se ha quedado mi tarjeta", "language": "es", "market": "ES"}]}      # nothing that had to be hidden
    assert page["piece"]["body"]["answer"] == quality.GAP and wording.GAP.search(quality.GAP) and page["left"] and not drafts.signable(db, d["id"])["ok"]
    assert ask("draft_ask", status=400, id=d["id"], revision=page["draft"]["revision"], reason="x")
    after = ask("quality_get", id=g["id"])
    assert (after["state"], after["draft"], after["assigned"]) == ("fixing", d["id"], "Teresa Mota")
    assert next(r for r in ask("inbox_list", "teresa")["look"] if r["what"] == "signal")["source"]
    ask("draft_discard", id=d["id"])
    bank.compute()      # it is to be looked at again, and nobody will ask those phrases
    assert only(ask)["draft"] is None and not db.one("select 1 from phrase where article = %s and state = 'kept'", d["card"])


def test_after_publishing_only_what_comes_later_counts(bank, ask, db):
    card = bank.topics[bank.many[0]][0]
    bank.talk(*bank.answered(bank.many[0]), ("report", {"card": card}), customer="a", days=2)
    bank.compute()
    g = only(ask, who="teresa")
    d = ask("quality_draft", "teresa", id=g["id"], revision=g["revision"])
    assert d["card"] == card and db.one("select origin from draft where id = %s", d["id"])["origin"] == "signal"
    at = NOON - datetime.timedelta(1)
    last = db.one("insert into publication (company, at, release, how, draft) values (%s, %s, %s, 'draft', %s) returning id", BANK, at, bank.release, d["id"])["id"]
    db.run("update draft set state = 'published' where id = %s", d["id"])
    bank.compute()
    assert not bank.groups()
    bank.talk(*bank.answered(bank.many[0]), ("report", {"card": card}), customer="b", days=.5)
    bank.compute()
    assert only(ask)["affected"] == 1 and only(ask)["fixed"].startswith("2026-12-15")
    db.run("delete from publication where id = %s", last)


# ---- 9. Who sees what, always with the data hidden

def test_each_one_sees_what_is_theirs(bank, ask, db):
    bank.talk(bank.said("Soy Lucía Ferrer, el cajero tiene mi tarjeta, llama al 612 345 678"), ("case", {"reason": "no_answer", "summary_en": "The cash machine kept the card"}))
    bank.compute()
    for who in ("lena", "teresa"):
        g = only(ask, who=who)
        assert "Lucía" not in g["phrase"] and "612" not in g["phrase"] and "el cajero tiene mi tarjeta" in g["phrase"]
        assert "612" not in json.dumps(ask("quality_get", who, id=g["id"]))
        assert ask("quality_get", who, id=g["id"])["examples"][0]["reads"] == (who == "lena")      # the whole of it opens only for whoever may read it
    assert ask("quality_list", "marta")["groups"] == [] and ask("quality_get", "marta", 403, id=g["id"])
    assert ask("quality_list", "uxia")["groups"] == []
    for who in ("iker", "oscar", "claire"):
        ask("quality_list", who, 403)
    for who in ("teresa", "uxia"):
        ask("quality_solved", who, 403)
    ask("quality_said", "teresa", 403)


# ---- The samples

def test_a_sample_is_read_once_and_goes_beside_the_figure(bank, ask):
    for k in range(8):
        bank.talk(*bank.answered(ACCOUNT), customer=f"c{k}", days=8)
    bank.compute()
    row = lambda: next(r for r in ask("quality_solved")["rows"] if (r["market"], r["language"]) == ("ES", "Spanish"))  # noqa: E731
    first = [x["number"] for x in row()["sample"]]
    assert first == [x["number"] for x in row()["sample"]] and len(first) == 5
    for n, v in zip(first, ["yes", "yes", "no", "unknown", "yes"], strict=True):
        ask("quality_read", what="solved", of=n, verdict=v)
    ask("quality_read", status=409, what="solved", of=first[0], verdict="no")
    bank.compute()
    assert (row()["read"], row()["yes"], row()["unknown"], row()["sample"]) == (5, 3, 1, [])      # five a week
    ask("quality_read", "uxia", 403, what="solved", of=first[0], verdict="yes")


def test_each_language_is_read_by_whoever_reviews_it(bank, ask):
    a = bank.talk(*bank.answered(ACCOUNT), language="gl")
    b = bank.talk(*bank.answered(ACCOUNT), language="eu")
    bank.compute()
    (gl,) = ask("quality_said", "uxia")["languages"]
    assert gl["language"] == "Galician" and gl["replies"] == [{"number": a, "texts": ["Una respuesta"]}]
    ask("quality_read", "uxia", what="said", of=a, verdict="understood", note="Demasiado formal")
    ask("quality_read", "uxia", 403, what="said", of=b, verdict="well")
    ask("quality_read", "uxia", 400, what="said", of=a, verdict="yes")
    all_ = {x["id"]: x for x in ask("quality_said")["languages"]}
    assert all_["gl"]["understood"] == 1 and all_["eu"]["well"] + all_["eu"]["wrong"] == 0 and not any(x["replies"] for x in all_.values())


def signed(db, person, n, minutes):
    draft = db.one("insert into draft (company, title, kind, card, state) values (%s, 'A change', 'article', 'x', 'published') returning id", BANK)["id"]
    for _ in range(n):
        q = db.one("insert into signature_request (draft, revision, reason, setting, edits, asked_by, ended, ended_by, ended_at) values (%s, 1, 'x', '', '[]', 'lena', 'published', 'x', now()) returning id", draft)["id"]
        db.run("insert into signature_needed (request, position, keys) values (%s, 1, '{owner}')", q)
        db.run("insert into signature (request, position, person, as_key, decision, at, opened) values (%s, 1, %s, 'owner', 'approve', %s, %s)", q, person, NOON, NOON - datetime.timedelta(minutes=minutes))


def test_quick_signatures_only_of_whoever_has_signed_more_than_20(bank, ask, db):
    signed(db, "teresa", 21, 1)
    signed(db, "marta", 20, 1)
    s = ask("quality_solved")["signatures"]
    assert s["people"] == [{"name": "Teresa Mota", "n": 21, "seconds": 60, "approved": 100}] and len(s["sample"]) == 5
    ask("quality_read", what="signature", of=s["sample"][0]["id"], verdict="should_not", note="No source")
    s = ask("quality_solved")["signatures"]
    assert s["read"]["should_not"] == 1 and len(s["sample"]) == 4


# ---- When it is counted, and the invented ones

def test_it_is_counted_only_if_something_has_happened(bank):
    kept_card(bank)
    assert bank.compute() and not bank.compute()
    kept_card(bank, 2)
    assert bank.compute() and bank.groups()[0]["affected"] == 2


def test_the_invented_ones_are_never_with_the_real_ones(bank, ask, db):
    import random
    kept_card(bank)
    bank.compute()
    before = (ask("quality_list"), ask("quality_solved")["rows"])
    measure.invent(db, BANK, 300, random.Random(1))
    signals.compute(db, BANK, invented=True)
    bank.compute(again=True)
    now = (ask("quality_list"), ask("quality_solved")["rows"])
    assert [g["id"] for g in now[0]["groups"]] == [g["id"] for g in before[0]["groups"]] and now[1] == before[1] and now[0]["invented"] and not before[0]["invented"]
    there = ask("quality_list", invented=True)
    assert there["groups"] and all(g["invented"] for g in there["groups"]) and not any(g["id"] == before[0]["groups"][0]["id"] for g in there["groups"])
    assert not ask("trace_list")["conversations"] or all(c["number"] != ask("quality_get", id=there["groups"][0]["id"])["examples"][0]["number"] for c in ask("trace_list")["conversations"])
    trace = ask("trace_get", number=ask("quality_get", id=there["groups"][0]["id"])["examples"][0]["number"])
    assert trace["invented"] and trace["turns"]
    measure.invent(db, BANK, 0, random.Random(1))
    assert not signals.any_invented(db, BANK) and not ask("quality_list")["invented"]


# ---- Before and after

def test_a_version_with_its_14_days_before_and_after(bank, ask, db):
    a, at = bank.many[0], NOON - datetime.timedelta(5)
    for k in range(3):
        bank.talk(*bank.answered(a), *bank.answered(a), customer=f"c{k}", days=6 + k)
    bank.talk(*bank.answered(a), ("case", {"reason": "asked", "summary_en": "x"}), customer="d", days=2)
    bank.talk(*bank.answered(a), customer="e", days=30)
    bank.talk(*bank.answered(bank.many[1]), customer="f", days=2)
    before, after = signals.around(db, BANK, "topic", a, at)
    assert before == {"days": 14, "opened": 3, "again": 3, "handed": 0} and after == {"days": 5, "opened": 1, "again": 0, "handed": 1}
    assert signals.around(db, BANK, "article", bank.topics[a][0], at)[0]["again"] == 3
    assert "sides" in ask("quality_effect", kind="topic", card=a)


def test_the_people_and_what_they_open(db, bank):
    assert api.opens(people.person(db, BANK, "uxia"), "quality") and not api.opens(people.person(db, BANK, "claire"), "quality")
    assert tracing.ended(NOON - datetime.timedelta(1))
