"""Review dates: when they are asked for, what the chat stops using when one passes, the notices, and "Still correct". No key."""
import datetime
import json

import pytest
from test_customer import LIMIT
from test_drafts import BANK, FEE, PRICE, SHOP, Draft
from test_requests import passes
from test_signing import choose, decide, desk, send, sent  # noqa: F401 a fixture
from test_stopping import READ, tail, talk  # noqa: F401 fixtures

from assistant import stops
from desk import api, drafts, expiry, scheduled

CALM = {"kind": "article", "card": "brisa-price"}      # it is given another text without figures
TODAY = datetime.date(2026, 12, 16)
SOON = "2027-01-10"
GOOD = "The price list of January"


@pytest.fixture
def review(db, desk):  # noqa: F811
    """The calls of this feature, as anybody of the staff. At the end, nothing has a date."""
    last = {t: db.one(f"select coalesce(max(id), 0) as n from {t}")["n"] for t in ("stop", "review_date")}

    def ask(name, /, who="marta", company=BANK, status=200, **given):
        got, reply = api.answer(db, name if name.startswith(("inbox", "stop", "version")) else f"expiry_{name}", who, json.dumps({"company": company, **given}))
        assert got == status, reply
        return reply
    yield ask
    db.run("delete from stop where id > %s", last["stop"])
    db.run("delete from review_date where id > %s", last["review_date"])


def give(db, piece, day, market="", by="luis", company=BANK, at="2026-06-01T10:00+00:00"):
    """A date as if somebody had given it some time ago."""
    return db.one("""insert into review_date (company, kind, card, version, market, review_by, checked_against, by, at)
                     values (%s, %s, %s, (select max(version) from piece_version where company = %s and kind = %s and card = %s), %s, %s, 'before', %s, %s) returning id""", company, *piece.values(), company, *piece.values(), market, day, by, at)["id"]


def active(db, piece, company=BANK):
    return db.all("select * from stop where company = %s and kind = %s and card = %s and ended_at is null order by id", company, *piece.values())


def there(db, piece, market=""):
    return next(x for x in expiry.current(db, BANK) if (x.kind, x.id, x.market) == (*piece.values(), market))


def keep(review, piece, who="marta", market="", day="2027-06-23", status=200, version=None, against=GOOD, **more):
    got = next(p for p in review("get", who, **piece)["places"] if p["market"] == market)
    return review("keep", who, status=status, pieces=[{**piece, "market": market, "version": got["version"] if version is None else version}], review_by=day, checked_against=against, **more)


# ---- 1: what states a price is not used once its date has passed

def test_an_expired_price_is_not_in_what_the_model_gets(db, review, talk, now):  # noqa: F811
    said = tail(there(db, PRICE).card["answer"])
    give(db, PRICE, "2026-12-16")
    now("2026-12-15T12:00+01:00")
    expiry.due(db)
    chat = talk()
    chat.say("¿Qué cuesta?", READ, "Nada.")
    assert said in chat.told() and not active(db, PRICE)
    now("2026-12-16T00:01+01:00")
    expiry.due(db)
    expiry.due(db)
    [s] = active(db, PRICE)
    assert (s["by"], s["text_key"], s["markets"]) == ("expired", "expired", ["ES", "FR", "IT"]) and "16 December 2026" in s["reason"]
    r = chat.say("¿Seguro?", passes("customer-care"), "Te paso.")
    assert said not in chat.told() and stops.GONE in chat.told()
    assert r["notices"] == ["Ahora no puedo confirmarlo. Te paso con alguien que sí puede."]
    assert db.one("select body from support_case where space = %s", chat.space)["body"]["department"] == "accounts"
    assert db.one("select person from record where what = 'stopped using something that has expired' order by id desc limit 1")["person"] == "The program"


def test_the_day_is_the_one_of_the_company(db, review, now):
    give(db, PRICE, "2026-12-16")
    now("2026-12-15T22:59+00:00")
    expiry.due(db)
    assert not active(db, PRICE)
    now("2026-12-15T23:01+00:00")      # in Madrid it is already the 16th
    expiry.due(db)
    assert active(db, PRICE)


def test_a_human_agent_still_reads_it_with_a_warning(db, review, talk):  # noqa: F811
    give(db, PRICE, "2026-12-01")
    expiry.due(db)
    chat = talk(agent="es-care")
    chat.say("The price?", READ, "Nothing.", language="en")
    assert stops.PASSED in chat.told() and tail(there(db, PRICE).card["answer"]) in chat.told()


def test_with_the_setting_on_warn_it_goes_on(db, review):
    give(db, PRICE, "2026-12-01")
    expiry.due(db)
    assert active(db, PRICE)
    choose(db, "review.when_expired", "warn")
    expiry.due(db)
    assert not active(db, PRICE)
    [row] = [r for r in review("inbox_list")["expiring"] if r["card"] == PRICE["card"]]
    assert row["passed"] and not row["stops"] and not row["stopped"]


def test_an_expired_service_is_held_too(db, review, companies):
    x = next(x for x in expiry.current(db, BANK) if x.kind == "service" and x.states and "ES" in x.where)
    give(db, {"kind": "service", "card": x.id}, "2026-12-01", x.market)
    expiry.due(db)
    company = stops.Stopped(companies[BANK], stops.active(db.all, BANK))
    found = [t["services"][x.id] for key in companies[BANK].group("ES", "customer", "topic") if (t := company.topic("ES", "customer", key)) and x.id in t.get("services", {})]
    assert found and all(s["notice"] == stops.GONE and "description" not in s for s in found)


# ---- The table: a policy

def test_an_expired_policy_is_still_checked_and_its_message_is_not_said(db, review, talk):  # noqa: F811
    much = (LIMIT[0], {**LIMIT[1], "new_limit": 9_000_000, "in_customer_words": "subir el límite a 9000000 €"})
    said = drafts._cards(db, drafts.active(db, BANK))[1]["policy"]["product-maximum"]["if_fails"]
    before = talk(verification="strong")
    before.say("Sube el límite", [much], "No.")
    assert said in before.told()
    give(db, {"kind": "policy", "card": "product-maximum"}, "2026-12-01", by="andres")
    expiry.due(db)
    chat = talk(verification="strong")
    was = chat.limit()
    r = chat.say("Sube el límite", [much], "Te paso.")
    decision = next(e for e in r["trace"] if e["kind"] == "decision")
    assert (decision["result"], decision["rule"]) == ("denied", "product-maximum") and chat.limit() == was
    assert said not in chat.told() and "Ahora no puedo confirmarlo. Te paso con alguien que sí puede." in r["notices"]
    assert db.one("select body from support_case where space = %s", chat.space)["body"]["department"] == "cards"
    fine = talk(verification="strong").say("Sube el límite", [LIMIT])
    assert fine["question"], "what meets the policy goes on"


# ---- 2 and 5: the rest goes on

def test_what_states_nothing_goes_on_and_is_overdue(db, review, talk):  # noqa: F811
    x = next(x for x in expiry.current(db, BANK) if x.kind == "article" and not x.states and x.card["topic"] == "account-fees" and "ES" in x.where)
    give(db, {"kind": "article", "card": x.id}, "2026-12-15", x.market)
    expiry.due(db)
    chat = talk()
    chat.say("¿Qué cuesta?", READ, "Nada.")
    assert not active(db, {"kind": "article", "card": x.id}) and tail(x.card["answer"]) in chat.told()
    [row] = [r for r in review("inbox_list")["expiring"] if r["card"] == x.id]
    assert row["passed"] and row["left"] == -1 and row["risk"] == "medium" and row["says"][0]["text"] == x.card["answer"]


def test_without_a_date_nothing_expires(db, review, now):
    now("2040-01-01T12:00+00:00")
    expiry.due(db)
    assert not db.all("select 1 from stop where by = 'expired' and ended_at is null") and not review("inbox_list")["expiring"]


# ---- 3 and who may: "Still correct"

def test_still_correct_ends_the_stop_and_makes_no_version(db, review):
    def made():
        return db.one("select (select count(*) from release) as r, (select count(*) from publication) as p, (select count(*) from piece_version) as v")
    give(db, PRICE, "2026-12-01")
    expiry.due(db)
    [s], was = active(db, PRICE), made()
    assert review("stop_list", **PRICE)["stops"][0]["expired"]
    keep(review, PRICE)
    assert not active(db, PRICE) and made() == was and db.one("select ended_by from stop where id = %s", s["id"])["ended_by"] == ["marta"]
    place = next(p for p in review("get", **PRICE)["places"] if not p["market"])
    assert (place["review_by"], place["checked_against"], place["by"], place["passed"]) == ("2027-06-23", GOOD, "Marta Ríos", False)
    assert db.one("select what from record order by id desc limit 1")["what"] == "ended the stop of something that had expired"


def test_whoever_signed_it_last_time_does_not_do_it_again(db, review):
    keep(review, PRICE)
    assert "somebody else" in keep(review, PRICE, status=403)["error"]
    keep(review, PRICE, "luis")
    keep(review, PRICE)
    assert "Luis" in keep(review, PRICE, "elena", status=403)["error"], "there is an owner, so a reviewer cannot"
    db.run("update person set active = false where id = 'luis'")
    keep(review, PRICE, "elena")      # she reviews the three countries that it reaches, and nobody else is an owner


def test_whoever_signed_the_version_does_not_say_it_is_correct(desk, db, review):  # noqa: F811
    draft = sent(desk, CALM, answer="Nothing at all.")
    decide(desk, draft, "luis")
    assert "somebody else" in keep(review, CALM, "luis", status=403)["error"]
    keep(review, CALM)


def test_who_may_not(review, db):
    for who in ("claire", "teresa", "karl"):
        keep(review, PRICE, who, status=403)
    keep(review, PRICE, "karl", market="DE")      # his country has its own text
    policy = {"kind": "policy", "card": "product-maximum"}
    keep(review, policy, status=403)
    keep(review, policy, "andres")
    keep(review, policy, "andres", status=403)
    keep(review, policy, "birgit")


def test_what_still_correct_asks_for(review):
    assert "checked it against" in keep(review, PRICE, against="  ", status=400)["error"]
    for day in ("2026-12-16", "2020-01-01", "2040-01-01", "soon", None, 5):
        assert keep(review, PRICE, day=day, status=400)["field"] == "review_by"
    assert "changed meanwhile" in keep(review, PRICE, version=99, status=409)["error"]
    assert keep(review, PRICE, market="", version=True, status=400)
    review("keep", status=400, pieces=[], review_by="2027-06-23", checked_against=GOOD)
    review("keep", status=409, pieces=[{**PRICE, "market": "ES", "version": 1}], review_by="2027-06-23", checked_against=GOOD)


def test_a_stop_of_a_person_is_another_thing(db, review):
    id = review("stop_now", **PRICE)["stop"]
    give(db, PRICE, "2026-12-01")
    expiry.due(db)
    assert len(active(db, PRICE)) == 2
    keep(review, PRICE)
    assert [s["id"] for s in active(db, PRICE)] == [id]
    db.run("delete from stop where id = %s", id)
    give(db, PRICE, "2026-12-01")
    expiry.due(db)
    [s] = active(db, PRICE)
    assert "review date has passed" in review("stop_resume", "luis", status=400, stop=s["id"], reason="Fine")["error"]
    assert review("stop_now", **PRICE)["stop"], "and somebody can still stop what has expired"


# ---- 4: signing

def test_high_risk_is_not_signed_without_a_date(desk, db, review):  # noqa: F811
    draft = sent(desk, PRICE, answer="7 € a month.")
    asked = desk("review_get", "luis", draft=draft.id)["review"]
    assert [(p["market"], p["needed"], p["proposed"]) for p in asked["pieces"][0]["places"]] == [("", True, "2027-06-16")]
    assert decide(desk, draft, "luis", status=400, review_by={})["field"] == "review_by"
    for wrong in ({"article/vela-price": {"": "2026-12-16"}}, {"article/vela-price": {"PT": SOON}}, {"article/other": {"": SOON}}, {"article/vela-price": SOON}, [SOON]):
        decide(desk, draft, "luis", status=400, review_by=wrong)
    assert not db.all("select 1 from signature s join signature_request q on q.id = s.request where q.draft = %s", draft.id)
    r = decide(desk, draft, "luis", review_by={"article/vela-price": {"": SOON}})
    row = there(db, PRICE).row
    assert r["release"] and (row["review_by"].isoformat(), row["by"], row["draft"]) == (SOON, "luis", draft.id)
    assert row["version"] == db.one("select max(version) as n from piece_version where company = %s and card = 'vela-price'", BANK)["n"]
    versions = review("version_list", **PRICE)["versions"]
    assert versions[0]["review"] == [{"market": "", "review_by": SOON, "by": "Luis Otero", "checked_against": "", "country": None}] and not versions[-1]["review"]


def test_to_send_it_back_no_date_is_asked_for(desk, review):  # noqa: F811
    decide(desk, sent(desk, PRICE, answer="7 € a month."), "luis", "send_back", reason="No")


def test_medium_risk_may_have_one_or_not(desk, db, review):  # noqa: F811
    draft = sent(desk, CALM, answer="Nothing at all.")
    [piece] = desk("review_get", "luis", draft=draft.id)["review"]["pieces"]
    assert piece["level"] != "high" or piece["places"][0]["needed"]
    decide(desk, draft, "luis", review_by={f"article/{CALM['card']}": {"": SOON}})
    assert there(db, CALM).by.isoformat() == SOON
    draft = sent(desk, CALM, answer="Nothing now.")
    [piece] = desk("review_get", "luis", draft=draft.id)["review"]["pieces"]
    assert not piece["places"][0]["needed"] and piece["places"][0]["now"] == SOON and piece["places"][0]["proposed"] == "2027-12-16"
    decide(desk, draft, "luis", review_by={})
    assert there(db, CALM).by.isoformat() == SOON, "without another one, it keeps the date that it had"


def test_a_new_version_ends_the_stop_and_needs_a_date(desk, db, review):  # noqa: F811
    give(db, PRICE, "2026-12-01")
    expiry.due(db)
    draft = sent(desk, PRICE, questions=["What is the price of Vela?"])      # low risk
    assert "review date has passed" in decide(desk, draft, "luis", status=400, review_by={})["error"]
    r = decide(desk, draft, "luis", review_by={"article/vela-price": {"": SOON}})
    [s] = db.all("select * from stop where card = 'vela-price' and by = 'expired' order by id desc limit 1")
    assert not active(db, PRICE) and s["solved_by_release"] == r["release"] and s["ended_by"] == ["luis"]


def test_with_two_signatures_the_earliest_date_counts(desk, db, review):  # noqa: F811
    choose(db, "signatures.content.high", 2)
    draft = sent(desk, PRICE, answer="7 € a month.")
    decide(desk, draft, "luis", review_by={"article/vela-price": {"": "2027-05-01"}})
    decide(desk, draft, "elena", review_by={"article/vela-price": {"": "2027-04-01"}})
    assert (there(db, PRICE).by.isoformat(), there(db, PRICE).row["by"]) == ("2027-04-01", "elena")


def test_what_is_signed_for_a_day_is_reviewed_after_it(desk, db, review, now):  # noqa: F811
    draft = sent(desk, PRICE, answer="7 € a month.")
    db.run("update draft set publish_on = '2027-01-01' where id = %s", draft.id)
    decide(desk, draft, "luis", status=400, review_by={"article/vela-price": {"": "2027-01-01"}})
    decide(desk, draft, "luis", review_by={"article/vela-price": {"": SOON}})
    assert not there(db, PRICE).by
    now("2027-01-01T08:00+01:00")
    scheduled.due(db)
    assert there(db, PRICE).by.isoformat() == SOON


# ---- 6: the notices

def expires(review, who):
    return [(r["days"], [p["card"] for p in r["pieces"]]) for r in review("inbox_list", who)["look"] if r["what"] == "expires"]


def test_three_notices_each_on_its_day_and_once(db, review, now):
    give(db, PRICE, "2027-02-01")
    seen = {}
    for n in range(48):
        day = TODAY + datetime.timedelta(n)
        now(f"{day}T09:00+01:00")
        for _ in range(2):
            expiry.due(db)
        for r in db.all("select * from review_notice where seen is null"):
            seen.setdefault((r["person"], r["days"]), []).append(day.isoformat())
        db.run("update review_notice set seen = now()")
    days = {30: ["2027-01-02"], 7: ["2027-01-25"], 1: ["2027-01-31"]}
    assert {n: seen["marta", n] for n in days} == days
    assert {k for k in seen if k[0] == "andres"} == {("andres", 7), ("andres", 1)}, "Risk, from a week before"
    assert ("luis", 30) not in seen and ("elena", 30) not in seen, "he covers her, and she is not an owner"


def test_a_notice_is_looked_at_once_and_goes_when_there_is_another_date(db, review, now):
    give(db, PRICE, "2027-01-10")
    give(db, FEE, "2027-01-10")
    expiry.due(db)
    [r] = [r for r in review("inbox_list")["look"] if r["what"] == "expires"]
    assert (r["days"], r["left"], len(r["pieces"])) == (30, 25, 2)
    review("seen", notices=r["notices"])
    review("seen", notices=r["notices"], status=409)
    assert not expires(review, "marta")
    now("2027-01-03T09:00+01:00")
    expiry.due(db)
    assert [d for d, _ in expires(review, "marta")] == [7] and expires(review, "andres")
    keep(review, PRICE)
    assert expires(review, "marta") == [(7, [FEE["card"]])]


def test_a_date_that_was_given_later_has_no_notice_for_that_day(db, review):
    give(db, PRICE, "2027-01-10", at="2026-12-15T10:00+01:00")      # 26 days before
    expiry.due(db)
    assert not expires(review, "marta") and review("inbox_list")["expiring"]


# ---- 7: countries

def test_each_country_with_its_own_answer_has_its_date(desk, db, review):  # noqa: F811
    draft = Draft(desk, **PRICE)
    was = draft.now["piece"]["body"]
    draft.put(PRICE, answer="7 € a month.", by_market={**was["by_market"], "PT": {**was["by_market"]["PT"], "answer": "8 € a month."}})
    send(draft)
    assert [p["market"] for p in desk("review_get", "luis", draft=draft.id)["review"]["pieces"][0]["places"]] == ["", "PT"]
    assert "Portugal" in decide(desk, draft, "luis", status=400, review_by={"article/vela-price": {"": SOON}})["error"]
    decide(desk, draft, "luis", review_by={"article/vela-price": {"": "2027-06-01", "PT": SOON}})
    assert (there(db, PRICE).by.isoformat(), there(db, PRICE, "PT").by.isoformat(), there(db, PRICE, "DE").by) == ("2027-06-01", SOON, None)


def test_only_the_country_that_expired_is_stopped(db, review, talk):  # noqa: F811
    give(db, PRICE, "2026-12-01", "PT")
    expiry.due(db)
    [s] = active(db, PRICE)
    assert s["markets"] == ["PT"]
    keep(review, PRICE)      # the common text is another one
    assert active(db, PRICE)
    keep(review, PRICE, "joana", market="PT")
    assert not active(db, PRICE)


# ---- The inbox, the content without a date and the warning

def ask_about(db, topic_cards, customers, company=BANK):
    release, made = drafts.active(db, company), []
    for n in range(customers):
        id = f"expiry-{topic_cards[0]}-{n}"
        db.run("insert into conversation (id, space, release, session) values (%s, %s, %s, %s)", id, company, release, json.dumps({"customer": f"x{n}", "market": "ES"}))
        db.run("insert into event (space, conversation, at, body) values (%s, %s, '2026-12-10', %s)", company, id, json.dumps({"kind": "topic", "topic": "account-fees", "cards": topic_cards}))
        made.append(id)
    return made


def test_what_customers_ask_about_most_goes_first(db, review):
    give(db, PRICE, "2026-12-20")
    give(db, FEE, "2027-01-05")
    give(db, CALM, "2027-01-15")      # 30 days left: not yet
    assert [r["card"] for r in review("inbox_list")["expiring"]] == [PRICE["card"], FEE["card"]]
    made = ask_about(db, [FEE["card"]], 2)
    try:
        assert [(r["card"], r["asked"]) for r in review("inbox_list")["expiring"]] == [(FEE["card"], 2), (PRICE["card"], 0)]
    finally:
        db.run("delete from event where conversation = any(%s)", made)
        db.run("delete from conversation where id = any(%s)", made)
    assert not review("inbox_list", "teresa")["expiring"], "it is of another department"
    assert review("inbox_list", kind="product")["expiring"] == [] and review("inbox_list")["totals"]["expiring"] == 2


def test_the_pieces_without_a_date_are_given_one_by_topics(db, review):
    r = review("undated")
    assert r["departments"][0]["id"] == "accounts", "hers first"
    group = next(g for g in r["departments"][0]["groups"] if g["id"] == "account-fees")
    pieces = review("undated", department="accounts", group="account-fees")["pieces"]
    assert len(pieces) == group["undated"] == group["all"]
    mine = [p for p in pieces if p["can"]]
    review("keep", pieces=[{k: p[k] for k in ("kind", "card", "market", "version")} for p in mine], review_by="2027-06-23", checked_against=GOOD)
    after = review("undated", department="accounts", group="account-fees")
    assert len(after["pieces"]) == len(pieces) - len(mine) and after["topics"]["account-fees"]["days"]["2027-06-23"] == len({p["card"] for p in mine}) > after["most"]
    assert review("undated")["undated"] == r["undated"] - len(mine)


def test_whoever_signs_knows_how_many_expire_that_day(desk, db, review):  # noqa: F811
    for card in [r["id"] for r in db.all("select id from source_card where release = %s and topic = 'account-fees' and id <> 'vela-price' order by id limit 5", drafts.active(db, BANK))]:
        give(db, {"kind": "article", "card": card}, SOON)
    got = desk("review_get", "luis", draft=sent(desk, PRICE, answer="7 € a month.").id)["review"]
    assert got["most"] == 5 and got["pieces"][0]["topic"] == "account-fees" and got["topics"]["account-fees"]["days"][SOON] == 5


def test_the_small_shop_works_the_same(db, review):
    x = next(x for x in expiry.current(db, SHOP) if x.kind == "article" and x.states)
    piece = {"kind": "article", "card": x.id}
    give(db, piece, "2026-12-01", x.market, "tomas", SHOP)
    expiry.due(db)
    assert active(db, piece, SHOP)
    [row] = review("inbox_list", "olga", SHOP)["expiring"]
    assert row["can"] and row["stopped"] and review("undated", "olga", SHOP)["departments"]
    review("keep", "olga", SHOP, pieces=[{k: row[k] for k in ("kind", "card", "market", "version")}], review_by=SOON, checked_against=GOOD)
    assert not active(db, piece, SHOP)


def test_the_first_date_after_months():
    assert expiry.after(datetime.date(2026, 8, 31), 6) == datetime.date(2027, 2, 28) and expiry.after(datetime.date(2026, 12, 16), 12) == datetime.date(2027, 12, 16)
