"""Who uses the console and what each one may do: the seeds, the permissions, the record, the API and its pages. No key."""
import http.client
import json
import threading
import uuid

import psycopg
import pytest

import server
from assistant import loading
from assistant.loading import check
from desk import api, people
from desk.errors import Mistake, NotAllowed

BANK, SHOP = "banco-de-pruebas", "tienda-marejada"
SEEDS = {name: loading.read(name, "people") for name in loading.companies()}


@pytest.fixture
def firm(db):
    """A company that only has people, those that each test adds: add(id, permission, ...), where a permission is its key or its columns."""
    company = f"test-{uuid.uuid4().hex}"

    def add(id, *permissions, active=True, name=None):
        db.run("insert into person (company, id, name, active) values (%s, %s, %s, %s)", company, id, name or id.title(), active)
        for p in permissions:
            p = {"given_by": "tests", **({"key": p} if isinstance(p, str) else p)}
            days = {k: p.pop(k) for k in ("from_date", "until_date") if k in p}      # as days from today
            db.run(f"""insert into permission (company, person, {', '.join([*p, *days])})
                       values (%s, %s{', %s' * len(p)}{', current_date + %s::int' * len(days)})""", company, id, *p.values(), *days.values())
        return people.person(db, company, id)

    add.company = company
    yield add
    db.run("delete from person where company = %s", company)
    forget(db, company)


def forget(db, company):
    """The record cannot be deleted, so the tests take its lock off for a moment."""
    with db.tx() as c:
        c.execute("alter table record disable trigger record_only_grows")
        c.execute("delete from record where company = %s", (company,))
        c.execute("alter table record enable trigger record_only_grows")


@pytest.fixture
def seeded(db, published):
    """The invented people of both companies, as load.py leaves them. What was there comes back at the end."""
    kept = {t: db.all(f"select * from {t} where company = any(%s) {'order by id' if t == 'permission' else ''}", list(SEEDS)) for t in ("person", "permission")}
    db.run("delete from person where company = any(%s)", list(SEEDS))
    for name in SEEDS:
        assert people.seed(db, name) == len(SEEDS[name])
    yield db
    db.run("delete from person where company = any(%s)", list(SEEDS))
    for table, rows in kept.items():
        for r in rows:
            r = {k: v for k, v in r.items() if table == "person" or k != "id"}
            db.run(f"insert into {table} ({', '.join(r)}) values ({', '.join(['%s'] * len(r))})", *r.values())


@pytest.fixture
def ask(seeded):
    """Calls to a real server, as the page makes them."""
    web = server.serve(server.App(seeded), 0)
    threading.Thread(target=web.serve_forever, daemon=True).start()

    def request(name, person=None, company=BANK, body=None, **given):
        c = http.client.HTTPConnection("127.0.0.1", web.server_port)
        try:
            c.request("POST", f"/api/desk/{name}", body if body is not None else json.dumps({"company": company, **given}),
                      {"Content-Type": "application/json", **({"X-Person": person} if person else {})})
            r = c.getresponse()
            return r.status, json.loads(r.read())
        finally:
            c.close()

    def get(path, host=None):
        c = http.client.HTTPConnection("127.0.0.1", web.server_port)
        try:
            c.request("GET", path, headers={"Host": host} if host else {})
            r = c.getresponse()
            return r.status, r.getheader("Content-Type"), r.read().decode()
        finally:
            c.close()

    request.get = get
    yield request
    web.shutdown()
    web.server_close()


# ---- The seeds

@pytest.mark.parametrize("company", SEEDS)
def test_the_seeds_fit_the_company(company):
    info, languages, agents = loading.read(company, "company"), loading.read(company, "languages")["languages"], loading.read(company, "state")["agent"]
    departments = loading.from_files(company)[1]["department"]
    for id, p in SEEDS[company].items():
        assert p["permissions"] and p["responsible"] in SEEDS[company] or p["responsible"].startswith("Management"), id
        assert p["responsible"] != id
        for x in p["permissions"]:
            assert x["key"] in people.KEYS and x.keys() <= {"key", "departments", "markets", "languages", "deputy_of"}, id
            assert set(x.get("departments", [])) <= departments.keys() and set(x.get("markets", [])) <= info["markets"].keys() and set(x.get("languages", [])) <= languages.keys(), id
            assert x.get("deputy_of", "") in {"", *SEEDS[company]} - {id}, id
            if x["key"] == "care":      # the gate reads the department and the market of the human agent, so they have to say the same
                agent = agents[p["human_agent"]]
                assert x["markets"] == [agent["market"]] and agent["department"] in x.get("departments", [agent["department"]]), id
    used = [p["human_agent"] for p in SEEDS[company].values() if "human_agent" in p]
    assert len(used) == len(set(used))


def test_nobody_is_the_only_one_who_can_sign(seeded):
    info = loading.read(BANK, "company")
    everybody = [people.person(seeded, BANK, id) for id in SEEDS[BANK]]
    count = lambda verb, **where: sum(people.may(p, verb, **where) for p in everybody)  # noqa: E731
    for department in (k for k, d in loading.from_files(BANK)[1]["department"].items() if check.attends(d)):      # Risk signs the pieces of the others
        assert count("sign_as_owner", department=department) >= 2, department
    for market in info["markets"]:
        assert count("sign_as_market", market=market) >= 2 and count("sign_as_risk", market=market) >= 2, market
    assert count("sign_as_risk") >= 2
    shop = [people.person(seeded, SHOP, id) for id in SEEDS[SHOP]]
    assert [sum(people.may(p, verb, department="orders", market="ES") for p in shop) for verb in ("sign_as_owner", "sign_as_market", "sign_as_risk")] == [2, 1, 1]


def test_loading_again_touches_nobody(seeded):
    seeded.run("update person set name = 'Changed' where company = %s and id = 'marta'", BANK)
    seeded.run("delete from permission where company = %s and person = 'nuria'", BANK)
    rows = lambda: [seeded.all(f"select * from {t} order by company, id") for t in ("person", "permission")]  # noqa: E731
    before = rows()
    loading.load(seeded, BANK, "tests", replace=True)
    assert people.seed(seeded, BANK) == 0 and rows() == before


def test_a_database_from_before_gets_the_human_agents_it_lacks(seeded):
    agents = lambda: {r["id"]: r["body"] for r in seeded.all("select id, body from human_agent where space = %s", BANK)}  # noqa: E731
    kept = agents()
    try:
        seeded.run("delete from human_agent where space = %s and id <> 'es-care'", BANK)
        seeded.run("""insert into human_agent values (%s, 'es-care', '{"goodwill_limit": 5}') on conflict (space, id) do update set body = excluded.body""", BANK)
        seeded.run("delete from person where company = %s", BANK)
        people.seed(seeded, BANK)
        now = agents()
        assert now["es-care-lead"] == {"department": "customer-care", "market": "ES", "goodwill_limit": 100}
        assert now["es-care"] == {"goodwill_limit": 5} and {"es-lending", "es-care-2", "es-security", "es-security-2", "es-security-3"} <= now.keys()
    finally:
        seeded.run("delete from human_agent where space = %s", BANK)
        for id, body in kept.items():
            seeded.run("insert into human_agent values (%s, %s, %s)", BANK, id, loading.as_jsonb(body))


# ---- What each one may do

# Each row of the table of permissions in the shared rules, and the four functions: exactly these verbs, and no other
ROWS = {
    "owner": {"read", "propose", "add_source", "sign_as_owner", "stop", "resume", "ask_restore"},
    "market": {"read", "propose", "sign_as_market", "stop", "resume"},
    "risk": {"read", "propose", "change_settings", "sign_as_risk", "stop", "resume", "ask_restore", "see_conversation", "reveal"},
    "quality": {"read", "propose", "sign_test", "see_conversation", "reveal"},
    "actions": {"read", "propose", "sign_as_actions", "move_phase", "stop", "resume"},
    "access": {"read", "give_access", "add_source"},
    "audit": {"read", "see_conversation", "reveal", "note_finding", "export"},
    "care": {"read", "handle_case", "see_conversation"},
    "on_call": {"read", "stop", "sign_restore"},
    "second_signer": {"read", "sign_second"},
    "language_reviewer": {"read", "sign_language"},
    "supervisor": {"read", "supervise"},
}
ALL = {"read", "propose", "add_source", "sign_as_owner", "sign_as_market", "sign_as_risk", "sign_as_actions", "change_settings", "sign_second", "sign_language", "sign_test",
       "stop", "resume", "ask_restore", "sign_restore", "give_access", "see_conversation", "move_phase", "handle_case", "export", "reveal", "note_finding", "supervise"}


@pytest.mark.parametrize("key", ROWS)
def test_each_permission_gives_its_verbs_and_no_other(firm, key):
    who = firm("ann", key)
    assert people.VERBS == ALL and {v for v in ALL if people.somewhere(who, v)} == ROWS[key]
    kinds = {"risk": {"propose": "policy"}, "actions": {"propose": "autonomy", "stop": "action", "resume": "action"}}.get(key, {})
    for verb in ALL:
        assert people.may(who, verb, department="savings", market="ES", kind=kinds.get(verb, "article")) == (verb in ROWS[key])
        assert people.may(who, verb) == (verb in ROWS[key] and verb not in kinds)      # with nothing said, it is asked for everything
        assert not people.may(who, verb, kind="concept") or verb not in kinds


def test_the_head_of_savings(seeded):
    nuria = people.person(seeded, BANK, "nuria")
    assert people.may(nuria, "sign_as_owner", department="savings") and not people.may(nuria, "sign_as_owner", department="accounts")
    assert people.may(nuria, "propose", department="accounts") and people.may(nuria, "read", department="accounts")        # any piece
    assert people.may(nuria, "stop", department="savings") and not people.may(nuria, "stop", department="accounts") and not people.may(nuria, "add_source", department="accounts")
    assert not people.may(nuria, "sign_as_owner") and people.somewhere(nuria, "sign_as_owner")


def test_quality_signs_no_piece(seeded):
    lena = people.person(seeded, BANK, "lena")
    departments = [None, *loading.from_files(BANK)[1]["department"]]
    assert not any(people.may(lena, verb, department=d) for verb in ALL if verb.startswith("sign_as_") for d in departments)
    assert all(people.may(lena, "sign_test", department=d) for d in departments)


def test_a_country_reviewer_does_not_change_what_every_country_shares(seeded):
    joana = people.person(seeded, BANK, "joana")
    assert people.may(joana, "propose", department="savings", market="PT") and people.may(joana, "sign_as_market", market="PT")
    assert not people.may(joana, "propose", market="ES") and not people.may(joana, "propose", department="savings")
    paula = people.person(seeded, BANK, "paula")        # two permissions: each one counts with its own limits
    assert people.may(paula, "propose", market="PT", kind="article") and not people.may(paula, "propose", market="ES", kind="policy")


def test_every_limit_counts(firm):
    who = firm("ann", {"key": "owner", "departments": ["savings"], "markets": ["ES"], "kinds": ["article"]}, {"key": "language_reviewer", "languages": ["gl"]})
    assert people.may(who, "sign_as_owner", "savings", "ES", "article")
    for where in (("cards", "ES", "article"), ("savings", "PT", "article"), ("savings", "ES", "policy"), ("savings", "ES", None), ("savings", None, "article")):
        assert not people.may(who, "sign_as_owner", *where)
    assert people.may(who, "sign_language", language="gl") and not people.may(who, "sign_language", language="eu") and not people.may(who, "sign_language")


@pytest.mark.parametrize("days, counts", [({"until_date": -1}, False), ({"until_date": 0}, True), ({"from_date": 1}, False), ({"from_date": 0}, True),
                                          ({"from_date": -9, "until_date": 9}, True), ({"from_date": -9, "until_date": -1}, False)])
def test_only_the_permissions_of_today_count(firm, days, counts):
    who = firm("ann", {"key": "owner", **days})
    assert people.may(who, "sign_as_owner") == people.may(who, "read") == counts


def test_who_is_not_active_can_do_nothing(firm):
    who = firm("ann", *people.KEYS, active=False)
    assert not any(people.may(who, verb) or people.somewhere(who, verb) for verb in ALL)


def test_who_audits_changes_nothing_whatever_else_they_have(firm):
    who = firm("ann", "owner", "audit", "risk", "access")
    assert {v for v in ALL if people.somewhere(who, v)} == ROWS["audit"]


def test_need_refuses_and_a_verb_that_does_not_exist_is_our_mistake(firm):
    who = firm("ann", {"key": "market", "markets": ["PT"]})
    people.need(who, "stop", market="PT")
    with pytest.raises(NotAllowed, match="Ask the access administrator"):
        people.need(who, "stop", market="ES")
    for ask in (people.may, people.somewhere, people.need):
        with pytest.raises(ValueError, match="no permission to sign"):
            ask(who, "sign")


def test_a_permission_that_does_not_exist_is_not_saved(firm):
    with pytest.raises(psycopg.errors.CheckViolation):
        firm("ann", "director")


# ---- The record

def test_the_record_only_grows(db, firm):
    who = firm("ann", "owner")
    with db.tx() as c:
        people.note(c, firm.company, who, "changed", "person", "bob", {"why": "tests"})
    for sql in ("update record set what = 'nothing' where company = %s", "delete from record where company = %s", "truncate record"):
        with pytest.raises(psycopg.errors.RaiseException, match="only grows"):
            db.run(sql, *([firm.company] if "%s" in sql else []))
    row = db.one("select * from record where company = %s", firm.company)
    assert (row["person"], row["what"], row["about_kind"], row["about_id"], row["body"]) == ("ann", "changed", "person", "bob", {"why": "tests"}) and row["at"].tzinfo


def test_the_note_goes_with_the_change(db, firm):
    who = firm("ann", "owner")
    with pytest.raises(Mistake), db.tx() as c:
        people.note(c, firm.company, who, "changed", "person", "bob")
        raise Mistake("no")
    assert not db.one("select 1 from record where company = %s", firm.company)


# ---- The API and its pages

def test_without_a_valid_person_nothing_is_answered(ask, seeded):
    for person in (None, "nobody", "olga", "' or 1=1 --"):       # olga is from the shop
        for name in api.CALLS.keys() - (api.OPTIONAL if person is None else set()):
            assert ask(name, person) == (403, {"error": "Pick who you are first."})
    seeded.run("update person set active = false where company = %s and id = 'marta'", BANK)
    status, said = ask("home", "marta")
    assert status == 403 and "not active" in said["error"]
    assert "marta" not in [p["id"] for p in ask("sign_in")[1]["people"]]


def test_who_there_is_to_pick(ask):
    found = {p["id"]: f"{p['name']} · {p['role']}" for p in ask("sign_in")[1]["people"]}
    assert found.keys() == SEEDS[BANK].keys() and found["nuria"] == "Nuria Vega · Head of Savings"
    assert (found["luis"], found["joana"], found["carmen"], found["uxia"]) == ("Luis Otero · Head of Accounts and Savings", "Joana Pires · Market reviewer, Portugal",
                                                                            "Carmen Gil · Supervisor, Spain", "Uxía Castro · Human agent, Spain")
    assert ask("companies")[1] == {"companies": {"banco-alisio": "Banco Alisio", BANK: "Banco de Pruebas", SHOP: "Tienda Marejada"}}


def test_people_are_found_by_department_or_by_what_they_do(ask):
    said = ask("sign_in")[1]
    groups = {g["name"]: {p["id"]: p["does"] for p in g["people"]} for g in said["groups"]}
    assert list(groups) == ["Accounts", "Cards", "Customer Care", "Legal", "Lending", "Payments and transfers", "Savings", "Security and fraud",
                            "Every department", "Countries", "Risk and compliance", "Quality, control and support"]
    assert [g["across"] for g in said["groups"]] == [False] * 8 + [True] * 4
    assert groups["Accounts"] == {"luis": "Head, covering for Marta Ríos", "marta": "Head"} and groups["Savings"]["luis"] == "Head"
    assert list(groups["Security and fraud"]) == ["diego", "nerea", "hugo", "pablo"]      # heads first
    assert groups["Security and fraud"]["nerea"] == "Head · Human agent, Spain · On call"
    assert groups["Every department"] == {"carmen": "Supervisor, Spain"}
    assert "paula" in groups["Countries"] and "paula" in groups["Risk and compliance"]
    assert {p["id"] for p in said["people"]} == {id for g in groups.values() for id in g}
    assert next(p["does"] for p in said["people"] if p["id"] == "hugo") == "Human agent of Security and fraud, Spain · Second signer of Security and fraud, Spain"


def test_whoever_has_no_permissions_is_only_among_everyone(ask, seeded):
    seeded.run("update permission set until_date = current_date - 1, from_date = current_date - 2 where company = %s and person = 'marta'", BANK)
    said = ask("sign_in")[1]
    assert next(p["does"] for p in said["people"] if p["id"] == "marta") == "No permissions now"
    assert "marta" not in {p["id"] for g in said["groups"] for p in g["people"]}


def test_the_groups_of_a_company_without_departments_of_their_own(ask):
    assert [(g["name"], [p["id"] for p in g["people"]]) for g in ask("sign_in", company=SHOP)[1]["groups"]] == [
        ("Every department", ["olga", "tomas"]), ("Countries", ["sofia"]), ("Risk and compliance", ["bea"]), ("Quality, control and support", ["iria", "bea", "tomas"])]


def test_the_menu_changes_with_the_person(ask, monkeypatch):
    seen = lambda person: [p["id"] for g in ask("me", person)[1]["menu"] for p in g["pages"]]  # noqa: E731
    assert seen("iker") == ["bench", "content", "topics", "words", "markets", "sources", "inbox", "history", "experiments", "policies", "autonomy", "access", "settings", "backends", "how-it-works"] and set(seen("nuria")) - set(seen("claire")) == {"inbox", "quality"} and "conversations" in seen("claire") and "conversations" not in seen("nuria")        # what is built. Iker maintains the assistant, so failures reach their inbox
    monkeypatch.setattr(api, "READY", set())
    assert seen("nuria") == ask("sign_in")[1]["menu"] == []
    monkeypatch.setattr(api, "READY", {"content", "inbox", "access"})
    assert (seen("nuria"), seen("iker"), seen("carmen"), seen("claire")) == (["content", "inbox"], ["content", "inbox", "access"], ["content", "inbox"], ["content", "access"])      # the cases that cannot go on reach Carmen, who attends them
    assert ask("screen", "nuria", screen="access") == (403, {"error": "You do not have permission to see this. Ask the access administrator."})
    assert ask("screen", "iker", screen="access") == (200, {"name": "Access", "ready": True, "person": True})
    assert ask("screen", "iker", screen="autonomy") == (200, {"name": "Autonomy", "ready": False, "person": True})
    for screen in ("nothing", None, ["access"], "__class__"):
        assert ask("screen", "iker", screen=screen)[0] == ask("screen", None, screen=screen)[0] == 400


def test_the_groups_of_the_menu(ask, monkeypatch):
    names = lambda person: [(g["name"], len(g["pages"])) for g in ask("me", person)[1]["menu"]]  # noqa: E731
    assert sorted(k for pages in api.MENU.values() for k in pages) == sorted(api.SECTIONS)
    monkeypatch.setattr(api, "READY", api.READY - {"quality"})
    assert ("Quality", 1) in names("nuria") and ("Quality", 2) in names("claire") and ("Knowledge", 4) in names("nuria")      # one that is alone in its group gives it its name
    monkeypatch.setattr(api, "READY", {*api.READY, "quality"})
    assert ("Quality", 2) in names("nuria") and ("Quality", 2) in names("claire") and ("Quality", 1) in names("iker")      # the name does not depend on who looks


def test_what_is_open_to_whoever_has_not_said_who_they_are(ask):
    assert ask("screen", None, screen="bench") == (200, {"name": "Test bench", "ready": True, "person": False})
    assert ask("screen", None, screen="content") == (200, {"name": "Content", "ready": True, "person": True})      # the page asks who they are, and the content does not come
    assert ask("screen", "nobody", screen="bench")[0] == 403
    assert [g["name"] for g in ask("sign_in")[1]["menu"]] == ["Test bench", "Cases", "Content", "Review", "Quality", "Flow cases", "Processes", "Knowledge", "How it works"]
    assert {g["product"] for g in ask("sign_in")[1]["menu"]} == {"assistant", "flows", None} and ask("screen", None, screen="assistant") == (200, {"name": "OntAll Assistant", "ready": True, "person": False})


def test_the_home_page_says_what_they_can_do(ask, seeded):
    can = lambda person, company=BANK: ask("home", person, company)[1]["can"]  # noqa: E731
    assert can("nuria") == ["You can propose changes to any piece and sign those of Savings. You can stop a piece of Savings and add its sources."]
    assert can("luis") == ["You can propose changes to any piece and sign those of Accounts and Savings. You can stop a piece of Accounts and Savings and add its sources. "
                           "You cover Marta Ríos in Accounts."]
    assert can("joana") == ["You can propose and sign what affects Portugal, and stop a piece there."]
    assert "You can review the texts in Galician." in can("uxia") and "You can handle the cases in Customer Care, Spain and report a fault." in can("uxia")
    assert "those of every department" in can("olga", SHOP)[0]
    for company, group in SEEDS.items():
        for id in group:
            assert can(id, company) and not any("{" in text for text in can(id, company))
    seeded.run("update permission set until_date = '2999-01-07' where company = %s and person = 'nuria'", BANK)
    assert can("nuria")[0].endswith("Until 7 January 2999, that day included.")
    seeded.run("delete from permission where company = %s and person = 'nuria'", BANK)
    assert can("nuria") == [] and ask("me", "nuria")[1]["role"] == "No permissions now"


def test_the_last_things_in_the_record_about_them(db, firm, monkeypatch):
    ann, bob = firm("ann", "access"), firm("bob", "owner")
    with db.tx() as c:
        people.note(c, firm.company, bob, "stopped", "article", "a1")
        for n in range(11):
            people.note(c, firm.company, ann, f"gave permission {n} to", "person", "bob")
        people.note(c, firm.company, ann, "gave a permission to", "person", "carl")
    monkeypatch.setattr(api, "names_in", lambda *_: {"departments": {}, "markets": {}, "languages": {}})      # this company has no release
    mine = api.home(db, firm.company, bob, {})["record"]
    assert [r["what"] for r in mine] == [f"gave permission {n} to" for n in range(10, 0, -1)]
    assert (mine[0]["by"], mine[0]["about"]) == ("Ann", "Bob")


def test_calls_that_make_no_sense(ask, monkeypatch, capsys):
    assert ask("answer", "iker")[0] == ask("seed", "iker")[0] == ask("../info", "iker")[0] == 404
    for body in ("{", "[]", "3", '"text"'):
        assert ask("me", "iker", body=body)[0] == 400
    for company in ("nothing", None, ["x"], 3):
        status, said = ask("me", "iker", company)
        assert status == 400 and said["field"] == "company"

    def broken(*_):
        raise RuntimeError("a secret of the server")
    monkeypatch.setitem(api.CALLS, "home", broken)
    status, said = ask("home", "iker")
    assert status == 500 and "secret" not in said["error"] and "a secret" in capsys.readouterr().err


def test_the_shop_opens_too(ask):
    assert [p["name"] for p in ask("sign_in", company=SHOP)[1]["people"]] == ["Bea Soler", "Iria Soto", "Olga Prats", "Sofia Nunes", "Tomás Leal"]
    for id in SEEDS[SHOP]:
        assert ask("me", id, SHOP)[0] == ask("home", id, SHOP)[0] == 200
