"""Who gives permissions, who decides, deputies, suspending somebody and the review of every six months. No key."""
import concurrent.futures
import datetime
import json

import pytest
from test_drafts import FEE, Draft
from test_people import forget
from test_signing import decide, desk, sent  # noqa: F401

from desk import access, api, days, people

BANK, SHOP = "banco-de-pruebas", "tienda-marejada"


@pytest.fixture
def today(db, monkeypatch):
    """The day for the permissions: today(3) puts the clock three days later than the database."""
    real = db.one("select current_date as d")["d"]

    def put(n=0):
        day = n if isinstance(n, datetime.date) else real + datetime.timedelta(n)
        monkeypatch.setattr(people, "clock", lambda: day)
        return day
    put()
    return put


@pytest.fixture
def ask(db, published, today):
    """What the page can ask: ask("give", "iker", person="luis", ...). At the end the people are as they were."""
    kept = {t: db.all(f"select * from {t} order by 1, 2") for t in ("person", "permission")}
    last = {t: db.one(f"select coalesce(max(id), 0) as n from {t}")["n"] for t in ("access_review", "access_request")}

    def call(name, who, status=200, company=BANK, **given):
        got, reply = api.answer(db, f"access_{name}", who, json.dumps({"company": company, **given}, default=str))
        assert got == status, reply
        return reply
    yield call
    for t, n in last.items():
        db.run(f"delete from {t} where id > %s", n)
    db.run("delete from permission where not id = any(%s)", [r["id"] for r in kept["permission"]])
    for r in kept["permission"]:
        db.run("update permission set (state, departments, from_date, until_date, accepted_by) = (%s, %s, %s, %s, %s) where id = %s", r["state"], r["departments"], r["from_date"], r["until_date"], r["accepted_by"], r["id"])
    for r in kept["person"]:
        db.run("update person set (active, responsible, human_agent, department) = (%s, %s, %s, %s) where company = %s and id = %s", r["active"], r["responsible"], r["human_agent"], r["department"], r["company"], r["id"])


def asked(ask, **given):
    """A request for a permission, as Iker makes it. Nuria for Accounts until in ten days, if nothing else is said."""
    day = people.clock()
    ask("give", "iker", **{"person": "nuria", "key": "owner", "departments": ["accounts"], "markets": [], "until": day + datetime.timedelta(10), "reason": "Marta needs help", **given})
    return ask("list", "iker")["requests"][-1]


def noted(ask, request, decision="accept", who="iker", status=200, **given):
    """The answer of a management, noted by Iker."""
    return ask("answer", who, status, request=request["id"], decision=decision, **{"on": people.clock(), "how": "An email", **given})


def cover(ask, away="nuria", deputy="alba", status=200, who="iker", days_=10, **given):
    mine = [p["id"] for p in ask("get", "iker", person=away)["permissions"]]
    return ask("cover", who, status, **{"person": away, "deputy": deputy, "permissions": mine, "until": people.clock() + datetime.timedelta(days_), "reason": "Holidays", **given})


def can(db, id, verb="sign_as_owner", company=BANK, **where):
    return people.may(people.person(db, company, id), verb, **where)


def one(db, person, key):
    return db.one("select * from permission where company = %s and person = %s and key = %s and state <> 'ended' order by id limit 1", BANK, person, key)


# ---- Giving

def test_a_permission_waits_for_whoever_is_responsible(db, ask):
    until = people.clock() + datetime.timedelta(10)
    given = {"person": "nuria", "key": "owner", "departments": ["accounts"], "markets": [], "until": until}
    said = ask("preview", "iker", **given)
    assert said == {"says": [f"Nuria Vega will be able to sign changes in Accounts until {days.in_words(until, people.clock())}."], "problem": None, "decides": "Management, Savings", "here": False}
    request = asked(ask)
    assert request["says"] == said["says"] and not can(db, "nuria", department="accounts") and one(db, "nuria", "owner")["state"] == "active"
    assert ask("list", "iker")["pending"] == 1
    noted(ask, request, on=None, status=400)
    noted(ask, request, how=" ", status=400)
    noted(ask, request, on=people.clock() + datetime.timedelta(1), status=400)
    noted(ask, request)
    assert can(db, "nuria", department="accounts") and can(db, "nuria", department="savings")
    given = ask("get", "claire", person="nuria")["permissions"][-1]
    assert (given["given_by"], given["accepted_by"], given["reason"], given["used"]) == ("Iker Sola", "Management, Savings", "Marta needs help", 0)
    noted(ask, request, status=409)


def test_a_responsible_person_answers_in_the_console_and_nobody_for_them(db, ask):
    request = asked(ask, person="oscar", key="second_signer", departments=["lending"], markets=["ES"])
    assert (request["decides"], request["here"], request["can"]) == ("Alba Rey", True, False)
    noted(ask, request, status=403)      # Iker does not note the answer of somebody who uses the console
    ask("answer", "nerea", 403, request=request["id"], decision="accept")
    mine = ask("list", "alba")
    assert [r["id"] for r in mine["requests"]] == [request["id"]] and {p["id"] for p in mine["people"]} == {"carmen", "ines-p", "oscar", "uxia"} and mine["solve"] == []
    waiting = api.answer(db, "inbox_list", "alba", json.dumps({"company": BANK}))[1]["look"]
    assert [(r["person"], r["title"]) for r in waiting if r["what"] == "access"] == [("oscar", "Óscar Rey")]
    ask("answer", "alba", 400, request=request["id"], decision="refuse")
    ask("answer", "alba", request=request["id"], decision="accept")
    assert can(db, "oscar", "sign_second", department="lending", market="ES") and not can(db, "oscar", "sign_second", department="cards", market="ES")


def test_if_the_responsible_is_away_or_asks_it_goes_one_up(db, ask):
    db.run("update person set active = false where company = %s and id = 'alba'", BANK)
    assert asked(ask, person="oscar", key="second_signer", departments=["lending"], markets=["ES"])["decides"] == "Management, Customer Care"
    db.run("update person set active = true, responsible = 'iker' where company = %s and id = 'alba'", BANK)
    request = asked(ask, person="alba", departments=["accounts"])
    assert (request["decides"], request["here"]) == ("Management, Technology", False)
    db.run("update person set responsible = 'alba' where company = %s and id = 'iker'", BANK)      # each one answers for the other
    assert "Nobody is responsible" in ask("give", "iker", 400, person="alba", key="on_call", departments=[], markets=[], until=people.clock(), reason="x")["error"]


def test_a_refused_one_never_counts(db, ask):
    request = asked(ask)
    noted(ask, request, "refuse", status=400)
    noted(ask, request, "refuse", reason="Not now")
    assert not can(db, "nuria", department="accounts") and ask("list", "iker")["requests"] == []
    last = ask("record", "claire", words="not now")["rows"][0]
    assert (last["by"], last["about"], last["decided"], last["how"]) == ("Iker Sola", "Nuria Vega", "Management, Savings", "An email")
    ask("withdraw", "iker", request=asked(ask)["id"])
    assert ask("list", "iker")["pending"] == 0


@pytest.mark.parametrize("wrong, field", [({"until": None}, "until"), ({"until": "2020-01-01"}, "until"), ({"from": "2020-01-01"}, "from"), ({"until": "soon"}, "until"), ({"key": "director"}, "key"), ({"key": None}, "key"), ({"departments": None}, "departments"),
                                          ({"departments": ["nothing"]}, "departments"), ({"markets": "ES"}, "markets"), ({"languages": ["es"]}, "languages"), ({"reason": " "}, "reason"), ({"person": "nobody"}, "person"), ({"key": "care"}, "key"), ({"departments": ["savings"]}, "key")])
def test_what_is_missing_or_wrong(ask, wrong, field):
    given = {"person": "nuria", "key": "owner", "departments": ["accounts"], "markets": [], "until": people.clock() + datetime.timedelta(10), "reason": "Why", **wrong}
    assert ask("give", "iker", 400, **given)["field"] == field
    if field != "reason":
        said = ask("preview", "iker", **given)
        assert said["problem"] and said["field"] == field and not said["says"]


def test_a_year_at_most(ask, today):
    today(datetime.date(2028, 2, 29))
    ask("give", "iker", 400, person="nuria", key="on_call", departments=[], markets=[], until="2029-03-01", reason="x")
    assert "until 28 February 2029" in asked(ask, key="on_call", departments=[], until="2029-02-28")["says"][0]


# ---- 1. What cannot go together

@pytest.mark.parametrize("person, key", [("iker", "owner"), ("claire", "care"), ("claire", "on_call"), ("marta", "audit"), ("marta", "access"), ("joana", "access"), ("andres", "access"), ("nuria", "audit")])
def test_combinations_that_the_system_does_not_allow(db, ask, person, key):
    db.run("insert into permission (company, person, key, given_by) values (%s, 'gorka', 'access', 'tests')", BANK)      # so that somebody can ask for something for Iker
    given = {"person": person, "key": key, "until": people.clock() + datetime.timedelta(10), "reason": "x", **{s: [] for s in access.LIMITS[key]}}
    assert "The system does not allow it" in ask("give", "gorka", 400, **given)["error"]
    said = ask("preview", "gorka", **given)
    assert "The system does not allow it" in said["problem"] and said["field"] == "key"


def test_two_that_wait_cannot_go_together_either(db, ask):
    first = asked(ask, key="on_call", departments=[], markets=[])
    db.run("update permission set state = 'ended' where company = %s and person = 'nuria' and key = 'owner'", BANK)
    given = {"person": "nuria", "key": "audit", "until": people.clock() + datetime.timedelta(10), "reason": "x"}
    ask("give", "iker", 400, **given)
    db.run("insert into permission (company, person, key, given_by) values (%s, 'nuria', 'audit', 'tests')", BANK)      # it came in some other way
    noted(ask, first, status=400)
    assert any("Nuria Vega has permissions that cannot go together" in x["says"] for x in ask("list", "iker")["solve"])


@pytest.mark.parametrize("permissions, says", [([{"key": "access"}, {"key": "owner"}], "cannot sign pieces"), ([{"key": "audit"}, {"key": "care"}], "cannot change anything"), ([{"key": "director"}], "no permission called"),
                                               ([{"key": "owner", "deputy_of": "bob"}], "does not pass on"), ([{"key": "risk", "deputy_of": "ann"}], "same permissions as theirs"), ([{"key": "owner", "deputy_of": "eve"}], "same permissions as theirs")])
def test_the_file_of_people_is_checked_too(db, monkeypatch, permissions, says):
    file = {"ann": {"name": "Ann", "responsible": "Management", "permissions": [{"key": "owner"}]}, "bob": {"name": "Bob", "responsible": "ann", "permissions": [{"key": "owner", "deputy_of": "ann"}]},
            "eve": {"name": "Eve", "responsible": "ann", "permissions": [{"key": "owner", "departments": ["savings"]}]}, "zoe": {"name": "Zoe", "responsible": "ann", "permissions": permissions}}
    monkeypatch.setattr(people, "read", lambda *_, **__: file)
    with pytest.raises(ValueError, match=says):
        people.seed(db, "test-access")
    assert not db.one("select 1 from person where company = 'test-access'")


def test_whoever_writes_a_change_does_not_sign_it_whatever_they_are_given(desk, ask):  # noqa: F811
    draft = sent(desk)
    asked_ = asked(ask, person="marta", key="risk", departments=[], markets=[])
    noted(ask, asked_)
    assert "You have edited this draft" in decide(desk, draft, "marta", status=403)["error"]


def test_the_seeds_have_nothing_to_solve(ask):
    assert ask("list", "iker")["solve"] == ask("list", "iria", company=SHOP)["solve"] == []


# ---- 2 and 3. Deputies

def test_a_deputy_whose_cover_ended_yesterday_cannot_sign_today(db, desk, ask, today):  # noqa: F811
    for p in ("diego", "luis"):
        db.run("update person set active = false where company = %s and id = %s", BANK, p)
    cover(ask, "marta", "nuria")
    request = ask("list", "iker")["requests"][0]
    assert "in the place of Marta Ríos" in request["says"][0] and not can(db, "nuria", department="accounts")
    noted(ask, request)
    draft = sent(desk, who="teresa")
    today(10)
    assert can(db, "nuria", department="accounts") and can(db, "marta", department="accounts")      # Marta keeps hers
    today(11)
    assert not can(db, "nuria", department="accounts")
    decide(desk, draft, "nuria", status=403)
    today(10)
    assert decide(desk, draft, "nuria")["release"]


def test_a_deputy_does_not_name_another(db, ask):
    mine = one(db, "luis", "owner")
    assert mine["deputy_of"] == "marta"
    said = ask("cover", "iker", 400, person="luis", deputy="nuria", permissions=[mine["id"]], until=people.clock(), reason="x")
    assert "a deputy cannot name another one" in said["error"]
    cover(ask, "marta", "nuria", status=403, who="luis")
    savings = db.one("select id from permission where company = %s and person = 'luis' and deputy_of is null", BANK)["id"]
    ask("cover", "iker", person="luis", deputy="marta", permissions=[savings], until=people.clock(), reason="x")      # what is theirs, yes


def test_a_deputy_has_no_more_than_whoever_is_away(db, ask):
    ask("cover", "iker", 400, person="nuria", deputy="alba", permissions=[one(db, "marta", "owner")["id"]], until=people.clock(), reason="x")
    ask("cover", "iker", 400, person="nuria", deputy="alba", permissions=[], until=people.clock(), reason="x")
    cover(ask, deputy="nuria", status=400)
    assert "The system does not allow it" in cover(ask, deputy="claire", status=400)["error"]
    cover(ask)
    noted(ask, ask("list", "iker")["requests"][0])
    assert can(db, "alba", department="savings") and next(p for p in ask("list", "iker")["people"] if p["id"] == "nuria")["deputies"] == ["Alba Rey"]
    ask("remove", "iker", permission=one(db, "nuria", "owner")["id"], reason="She changes team")
    noted(ask, ask("list", "iker")["requests"][0])
    assert not can(db, "nuria", department="savings") and not can(db, "alba", department="savings")      # it ends with what it covered


# ---- 5. Nothing for oneself

def test_iker_gives_himself_nothing(db, ask):
    ask("give", "iker", 403, person="iker", key="on_call", departments=[], markets=[], until=people.clock(), reason="x")
    ask("cover", "iker", 403, person="gorka", deputy="iker", permissions=[one(db, "gorka", "on_call")["id"]], until=people.clock(), reason="x")
    assert "of your own" in ask("preview", "iker", person="iker", key="on_call", departments=[], markets=[], until=people.clock())["problem"]
    db.run("insert into permission (company, person, key, given_by) values (%s, 'gorka', 'access', 'tests')", BANK)
    ask("give", "gorka", person="iker", key="on_call", departments=[], markets=[], until=people.clock(), reason="x")
    request = ask("list", "iker")["requests"][0]
    assert not request["can"] and not request["withdraw"]
    noted(ask, request, status=403)
    ask("withdraw", "iker", 403, request=request["id"])
    db.run("update person set responsible = 'iker' where company = %s and id = 'iker'", BANK)
    noted(ask, request, status=403)
    for name in ("reduce", "remove"):
        ask(name, "iker", 403, permission=one(db, "iker", "access")["id"], reason="x")
    ask("suspend", "iker", 403, person="iker", reason="x")


@pytest.mark.parametrize("who", ["marta", "claire", "alba", "lena"])
def test_only_whoever_gives_access_asks(db, ask, who):
    p = one(db, "nuria", "owner")["id"]
    for name, given in {"give": {}, "preview": {}, "cover": {}, "reduce": {"permission": p}, "remove": {"permission": p}, "suspend": {"person": "nuria"}, "resume": {"person": "nuria"}, "withdraw": {}, "begin_review": {}}.items():
        ask(name, who, 403, reason="x", **given)
    if who in ("marta", "lena"):
        ask("list", who, 403)
        ask("get", who, 403, person="nuria")
        ask("record", who, 403)
    elif who == "alba":      # hers, and nobody else
        assert ask("get", who, person="carmen")["name"] == "Carmen Gil"
        ask("get", who, 403, person="nuria")


# ---- Reducing and removing

def test_reducing_leaves_less_and_never_more(db, ask):
    p = one(db, "teresa", "owner")
    keep = {"permission": p["id"], "markets": [], "reason": "She only looks after cards"}
    for given in ({"departments": ["cards", "savings"]}, {"departments": []}, {"departments": ["cards", "payments"]}):
        ask("reduce", "iker", 400, **{**keep, **given})
    ask("reduce", "iker", **{**keep, "departments": ["cards"]})
    ask("reduce", "iker", 409, **{**keep, "departments": ["cards"]})
    assert can(db, "teresa", department="payments")
    noted(ask, ask("list", "iker")["requests"][0])
    assert can(db, "teresa", department="cards") and not can(db, "teresa", department="payments")
    page = ask("get", "iker", person="teresa")
    assert [x["departments"] for x in page["permissions"]] == [["cards"]] and [x["departments"] for x in page["ended"]] == [["cards", "payments"]]


def test_a_department_without_anybody_who_signs_is_said_before_saving(db, ask):
    db.run("update person set active = false where company = %s and id = 'luis'", BANK)
    p = one(db, "nuria", "owner")["id"]
    assert ask("remove", "iker", permission=p, reason="x")["sure"] == ["Nobody signs for Savings."]
    assert ask("list", "iker")["requests"] == []
    ask("remove", "iker", permission=p, reason="x", sure=True)
    request = ask("list", "iker")["requests"][0]
    assert noted(ask, request)["sure"] and can(db, "nuria", department="savings")
    noted(ask, request, sure=True)
    assert not can(db, "nuria", department="savings") and {"person": None, "says": "Nobody signs for Savings."} in ask("list", "iker")["solve"]


# ---- 6. Suspending

def test_suspending_the_only_one_who_could_sign_asks_somebody_else_or_says_that_nobody_is_left(db, desk, ask):  # noqa: F811
    db.run("update person set active = false where company = %s and id = 'diego'", BANK)
    first, second = sent(desk, who="nuria"), sent(desk, _other(db), who="nuria")
    inbox = lambda who: {r["id"] for r in desk("inbox_list", who)["sign"]}  # noqa: E731
    assert inbox("marta") >= {first.id, second.id} and not inbox("luis") & {first.id, second.id}
    done = ask("suspend", "iker", person="marta", reason="Her telephone was stolen")
    assert len(done["moved"]) == 2 and all("is now for Luis Otero." in x for x in done["moved"])
    assert inbox("luis") >= {first.id, second.id}
    ask("suspend", "iker", 409, person="marta", reason="x")
    warned = ask("suspend", "iker", person="luis", reason="His too")["sure"]
    assert sum("Nobody is left who can sign" in x for x in warned) == 2 and "Nobody signs for Accounts." in warned and people.person(db, BANK, "luis").active
    ask("suspend", "iker", person="luis", reason="His too", sure=True)
    assert not people.person(db, BANK, "luis").active and api.answer(db, "home", "luis", json.dumps({"company": BANK}))[0] == 403


def _other(db):
    row = db.one("select s.id from source_card s join release r on r.id = s.release where r.company = %s and r.active and s.kind = 'article' and s.body->>'_dep' = 'accounts' and s.id <> %s and s.body->'by_market' is null order by s.id limit 1", BANK, FEE["card"])
    return {"kind": "article", "card": row["id"]}


def test_what_a_suspended_person_signed_and_is_not_published_does_not_count(db, desk, ask):  # noqa: F811
    db.run("insert into permission (company, person, key, departments, given_by) values (%s, 'alba', 'owner', '{accounts}', 'tests')", BANK)
    draft = sent(desk)
    db.run("update draft set publish_on = '2999-01-07' where id = %s", draft.id)
    decide(desk, draft, "luis")
    state = lambda: db.one("select state from draft where id = %s", draft.id)["state"]  # noqa: E731
    assert state() == "scheduled"
    moved = ask("suspend", "iker", person="luis", reason="x")["moved"]
    assert len(moved) == 1 and moved[0].endswith("That signature does not count any more: Alba Rey can give it.")
    assert state() == "in_review"
    ask("resume", "iker", person="luis", reason="It was a mistake")
    assert not people.person(db, BANK, "luis").active
    noted(ask, ask("list", "iker")["requests"][0])
    assert people.person(db, BANK, "luis").active and state() == "scheduled"      # it counts again


# ---- 7. The last one who gives access

def test_the_last_administrator_stays(db, ask):
    db.run("insert into permission (company, person, key, given_by) values (%s, 'gorka', 'access', 'tests')", BANK)
    ask("suspend", "gorka", person="iker", reason="x")
    db.run("update person set active = true where company = %s and id = 'iker'", BANK)
    ask("suspend", "iker", person="gorka", reason="x")      # he does not count any more
    db.run("update person set active = true where company = %s and id = 'gorka'", BANK)
    ask("remove", "gorka", permission=one(db, "iker", "access")["id"], reason="x")
    db.run("update permission set state = 'ended' where company = %s and person = 'gorka' and key = 'access'", BANK)
    db.run("update person set responsible = 'alba' where company = %s and id = 'iker'", BANK)
    request = ask("list", "alba")["requests"][0]
    assert "at least one active person who gives access" in ask("answer", "alba", 400, request=request["id"], decision="accept", sure=True)["error"]
    assert can(db, "iker", "give_access")


def test_two_who_suspend_each_other_at_once(db, ask):
    db.run("insert into permission (company, person, key, given_by) values (%s, 'gorka', 'access', 'tests')", BANK)
    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        said = list(pool.map(lambda x: api.answer(db, "access_suspend", x[0], json.dumps({"company": BANK, "person": x[1], "reason": "x"}))[0], [("iker", "gorka"), ("gorka", "iker")]))
    assert sorted(said) == [200, 400]


# ---- 4 and 9. The review

def test_a_review_that_nobody_answers_suspends_on_day_10(db, ask, today):
    start = today(datetime.date(2027, 3, 1))      # a Monday
    ask("begin_review", "iker")
    ask("begin_review", "iker", 409)
    review = ask("list", "iker")["review"]
    assert review["due"] == "2027-03-15" == str(days.later(start, 10)) and review["notice"] is None
    assert all(x["decision"] is None for x in db.all("select decision from review_item")) and not any("decision" in x for x in review["items"])      # none is chosen
    mine = ask("list", "alba")["review"]["items"]
    assert {x["person"] for x in mine} == {"carmen", "ines-p", "oscar", "uxia"} and all(x["can"] for x in mine)
    ask("review", "alba", 400, permission=mine[0]["id"])
    ask("review", "alba", 400, permission=mine[0]["id"], decision=None)
    ask("review", "alba", permission=mine[0]["id"], decision="keep")
    ask("review", "alba", 409, permission=mine[0]["id"], decision="keep")
    ask("review", "iker", 403, permission=mine[1]["id"], decision="keep", on=start, how="x")
    today(datetime.date(2027, 3, 9))
    assert ask("list", "alba")["review"]["notice"] is None
    today(datetime.date(2027, 3, 10))
    assert "is suspended" in ask("list", "alba")["review"]["notice"] and any(r["what"] == "access_review" and r["notice"] for r in api.answer(db, "inbox_list", "alba", json.dumps({"company": BANK}))[1]["look"])
    today(datetime.date(2027, 3, 14))
    access.due(db, BANK)
    assert can(db, "nuria", department="savings") and not db.one("select 1 from permission where company = %s and state = 'suspended'", BANK)
    today(datetime.date(2027, 3, 15))
    access.due(db, BANK)
    states = {(r["person"], r["id"]): r["state"] for r in db.all("select * from permission where company = %s", BANK)}
    assert states[mine[0]["person"], mine[0]["id"]] == "active" and states[mine[1]["person"], mine[1]["id"]] == "suspended" and not can(db, "nuria", department="savings")
    page = ask("list", "iker")      # the last one who gives access is not suspended
    assert any("only one who gives access" in x["says"] for x in page["solve"]) and next(p for p in page["people"] if p["id"] == "nuria")["state"] == "suspended"
    ask("resume", "iker", permission=one(db, "nuria", "owner")["id"], reason="They were on holiday")
    noted(ask, ask("list", "iker")["requests"][0])
    assert can(db, "nuria", department="savings")


def test_reducing_and_removing_in_the_review(db, ask):
    ask("begin_review", "iker")
    noted_ = {"on": people.clock(), "how": "A meeting"}
    p = one(db, "teresa", "owner")["id"]
    ask("review", "iker", 400, permission=p, decision="reduce", departments=["cards"], markets=[], reason="x")      # without saying how it was received
    ask("review", "iker", 400, permission=p, decision="reduce", departments=["cards"], markets=[], **noted_)
    ask("review", "iker", permission=p, decision="reduce", departments=["cards"], markets=[], reason="x", **noted_)
    assert can(db, "teresa", department="cards") and not can(db, "teresa", department="payments")
    second = db.one("select id from permission where company = %s and person = 'pablo' and key = 'second_signer'", BANK)["id"]
    ask("review", "nerea", permission=second, decision="remove", reason="Not since he changed teams")
    assert not can(db, "pablo", "sign_second", department="security", market="ES")
    assert ask("record", "claire", words="changed teams")["rows"][0]["about"] == "Pablo Sanz"
    ask("review", "iker", 403, permission=one(db, "iker", "access")["id"], decision="keep", **noted_)


def test_every_six_months_it_begins_by_itself(db, ask, today):
    reviews = lambda: db.one("select count(*) as n from access_review where company = %s", BANK)["n"]  # noqa: E731
    db.run("update permission set from_date = '2027-01-31' where company = %s", BANK)
    today(datetime.date(2027, 7, 30))
    access.due(db, BANK)
    assert reviews() == 0
    today(datetime.date(2027, 7, 31))
    access.due(db, BANK)
    access.due(db, BANK)
    assert reviews() == 1 and db.one("select by from access_review where company = %s", BANK)["by"] == access.PROGRAM


# ---- 8. The use

def test_the_use_is_what_was_signed(db, desk, ask):  # noqa: F811
    before = {p["id"]: p["used"] for p in ask("list", "claire")["people"]}
    decide(desk, sent(desk), "luis")
    decide(desk, sent(desk, _other(db)), "luis", "send_back", reason="Look again")
    after = {p["id"]: p["used"] for p in ask("list", "claire")["people"]}
    count = {r["person"]: r["n"] for r in db.all("select s.person, count(*) as n from signature s join signature_request q on q.id = s.request join draft d on d.id = q.draft where d.company = %s and s.at > now() - interval '6 months' group by 1", BANK)}
    assert after == {id: count.get(id, 0) for id in after} and after["luis"] == before["luis"] + 2
    mine = {tuple(p["departments"]): p["used"] for p in ask("get", "claire", person="luis")["permissions"]}
    assert mine[("accounts",)] == 2 + before["luis"] and mine[("savings",)] == 0      # each signature goes to the permission that has its department
    db.run("update signature set at = now() - interval '7 months' where person = 'luis'")
    assert next(p for p in ask("list", "claire")["people"] if p["id"] == "luis")["used"] == 0


def test_a_second_signature_is_a_use_and_is_asked_of_somebody_else(db, ask):
    """With rows of its own: how one is asked for and signed is in test_second.py."""
    conversation = "test-access"
    db.run("insert into conversation (id, space, release, session) select %s, %s, id, '{}' from release where company = %s and active", conversation, BANK, BANK)
    try:
        db.run("""insert into support_case (id, space, conversation, same, body) values ('test-access', %s, %s, 'x', '{"department": "security", "market": "ES"}')""", BANK, conversation)
        action = db.one("insert into case_action (case_id, action, target, parameters, by, agent) values ('test-access', 'close-alert', 'bruno', '{}', 'nerea', 'es-security') returning id")["id"]
        row = "insert into second_signature (case_id, prepared, action, target, parameters, reason, proof, fingerprint, asked_by, minutes, state, expires, signed_by, decided_at) values ('test-access', %s, 'close-alert', 'bruno', '{}', 'x', '{}', '{}', 'nerea', 30, %s, now(), %s, %s)"
        now = db.one("select now() as n")["n"]
        db.run(row, action, "refused", "hugo", now)
        db.run(row, action, "asked", None, None)
        page = ask("get", "claire", person="hugo")
        assert page["used"] == 1 and {p["key"]: p["used"] for p in page["permissions"]} == {"care": None, "second_signer": 1}
        assert any(x.startswith("The second signature of case") and "is now for Pablo Sanz" in x for x in ask("suspend", "iker", person="hugo", reason="x")["moved"])
        assert any("Nobody is left who can sign the second signature" in x for x in ask("suspend", "iker", person="pablo", reason="x")["sure"])
    finally:
        db.run("delete from conversation where id = %s", conversation)


# ---- The page

def test_who_opens_the_page(ask, db):
    menu = lambda who, company=BANK: [p["id"] for g in api.answer(db, "me", who, json.dumps({"company": company}))[1]["menu"] for p in g["pages"]]  # noqa: E731
    assert all("access" in menu(who) for who in ("iker", "claire", "alba", "nerea")) and not any("access" in menu(who) for who in ("marta", "lena", "carmen")) and "access" in menu("iria", SHOP)


def test_the_list_says_who_is_alone(db, ask):
    page = ask("list", "iker")
    state = {p["id"]: p["state"] for p in page["people"]}
    assert (state["marta"], state["nuria"], state["carmen"], state["iker"]) == ("fine", "fine", "alone", "alone") and page["give"] and page["all"]
    assert next(p for p in page["people"] if p["id"] == "marta")["deputies"] == ["Luis Otero"] and next(p for p in page["people"] if p["id"] == "uxia")["used"] == 0
    assert ask("list", "iria", company=SHOP)["review"] is None


def test_a_company_from_before_gets_who_gives_access(db, published):
    kept = db.all("select * from person where company = %s and id = 'iria'", SHOP)
    db.run("delete from person where company = %s and id = 'iria'", SHOP)
    assert people.seed(db, SHOP) == 1 and people.may(people.person(db, SHOP, "iria"), "give_access") and people.seed(db, SHOP) == 0 and kept is not None


def test_a_database_with_earlier_permissions_keeps_them_active(db):
    assert not db.one("select 1 from permission where given_by = 'load.py' and state <> 'active'")
