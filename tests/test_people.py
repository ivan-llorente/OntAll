"""Who uses the console and what each one may do: the seeds, the permissions, the record, the API and its pages. No key."""
import http.client
import json
import threading
import uuid

import psycopg
import pytest

import server
from assistant import loading
from desk import api, people
from desk.errors import Mistake, NotAllowed

BANK, SHOP = "banco-alisio", "tienda-marejada"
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
def ask(seeded, named):
    """Calls to a real server, as the page makes them."""
    web = server.serve(server.App(seeded, entry=named), 0)
    threading.Thread(target=web.serve_forever, daemon=True).start()

    def request(name, person=None, company=BANK, body=None, **given):
        c = http.client.HTTPConnection("127.0.0.1", web.server_port)
        try:
            c.request("POST", f"/api/desk/{name}", body if body is not None else json.dumps({"company": company, **given}),
                      {"Content-Type": "application/json", **({"Authorization": f"Bearer {person}"} if person else {})})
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
    for department in loading.from_files(BANK)[1]["department"]:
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


def test_a_refusal_names_whoever_gives_access_today(db, firm):
    text = "This is not yours. Ask the access administrator."
    refused = lambda reader, text=text: people.refused(db, firm.company, reader, text)  # noqa: E731
    firm("bob", "owner")
    alone = "This is not yours. Nobody else can give access yet."
    assert refused("bob") == alone and people.whom(db, firm.company, "bob") is None      # nobody gives access
    firm("ann", "access", name="Ann One")
    firm("gone", "access", active=False)
    firm("late", {"key": "access", "from_date": -9, "until_date": -1})
    assert refused("bob") == "This is not yours. Ask Ann One."
    assert refused("ann") == alone, "nobody is told to ask themselves"
    firm("cat", "access", name="Cat Two")
    assert refused("bob") == "This is not yours. Ask Ann One or Cat Two."
    assert refused("bob", "Another person has to sign.") == "Another person has to sign."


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

def test_without_signing_in_nothing_is_answered(ask, seeded):
    for name in api.CALLS.keys() | api.WITHOUT_COMPANY:
        assert ask(name) == (401, {"error": "Sign in to go on."}), name
    assert ask("sign_in", "marta")[0] == 404      # there is no list of people to pick from
    seeded.run("update person set active = false where company = %s and id = 'marta'", BANK)
    status, said = ask("home", "marta")
    assert status == 403 and "not active" in said["error"]


def test_whoever_works_here_reads_what_is_published_without_asking(ask):
    for person in ("jon", "olga", "' or 1=1 --"):       # nobody has given them anything here. olga works in the shop
        status, me = ask("me", person)
        assert status == 200 and me["role"] == "Reads what is published" and me["only_reads"] and me["name"] == person.capitalize()
        assert [p["id"] for g in me["menu"] for p in g["pages"]] == ["demands", "content", "how-it-works"]
    assert ask("companies", "jon")[1] == {"companies": {BANK: "Banco Alisio", SHOP: "Tienda Marejada"}, "id": "jon", "name": "Jon"}
    article = ask("content_search", "jon", words="card limit")[1]["articles"]["items"][0]["id"]
    status, found = ask("content_article", "jon", article=article)
    assert status == 200 and found["article"]["answer"] and not found["article"]["change"]
    assert ask("home", "jon")[1] == {"can": [], "record": []}
    seen = ask("overview", "jon")[1]
    assert seen["examples"] and seen["counts"] is seen["last"] is None


def test_whoever_only_reads_gets_nothing_else(ask):
    assert api.EVERYBODY == {"me", "screen", "home", "overview", "stop_list", "content_tree", "content_topic", "content_article", "content_card", "content_search", "demand_list", "demand_get", "demand_called", "demand_saying"}
    for name in api.CALLS.keys() - api.EVERYBODY:
        assert ask(name, "jon") == (403, {"error": "You do not have permission to do this. Ask Iker Sola."}), name
    for screen in {**api.SECTIONS, **api.INSIDE}:
        assert (ask("screen", "jon", screen=screen)[0] == 200) == (screen in ("demands", "content", "how-it-works")), screen


def test_a_wrong_address_says_what_it_names_and_not_that_a_permission_is_missing(ask):
    for person, call, given, called in (
            ("jon", "demand_get", {"id": "no-such-one"}, "no-such-one"), ("jon", "content_topic", {"topic": "nothing"}, "nothing"),
            ("jon", "content_article", {"article": "nothing"}, "nothing"), ("nuria", "draft_get", {"id": 999999}, "999999")):
        status, said = ask(call, person, **given)
        assert (status, said["missing"]) == (400, called) and "permission" not in said["error"], call
    status, said = ask("draft_get", "jon", id=999999)      # whoever may not see them is not told whether it exists
    assert status == 403 and "missing" not in said


def test_a_draft_is_not_found_by_whoever_only_reads(ask, seeded):
    word = "zarzaparrilla"
    seeded.run("insert into draft (company, title, kind, card, author) values (%s, %s, 'topic', 'card-limits', 'marta')", BANK, word)
    try:
        found = ask("content_search", "jon", words=word)[1]
        assert found["topics"]["total"] == found["articles"]["total"] == 0 and not any(g["total"] for g in found["others"])
        assert ask("draft_list", "jon")[0] == 403 and ask("draft_list", "marta")[0] == 200
    finally:
        seeded.run("delete from draft where title = %s", word)


def test_what_is_stopped_is_said_to_whoever_only_reads_but_not_why(ask, seeded):
    id = seeded.one("insert into stop (company, kind, card, department, markets, reason, by, text_key) values (%s, 'topic', 'card-limits', 'cards', '{ES}', 'a secret', 'diego', 'handover') returning id", BANK)["id"]
    try:
        (mine,), (theirs,) = ask("stop_list", "jon")[1]["stops"], ask("stop_list", "diego")[1]["stops"]
        assert theirs["reason"] == "a secret" and mine == {**theirs, "reason": None, "can": mine["can"]} and not any(mine["can"].values())
    finally:
        seeded.run("delete from stop where id = %s", id)


def test_the_bench_and_the_experiments_need_a_permission(seeded, named):
    web = server.serve(server.App(seeded, entry=named), 0)
    threading.Thread(target=web.serve_forever, daemon=True).start()

    def call(name, person=None, **given):
        c = http.client.HTTPConnection("127.0.0.1", web.server_port)
        try:
            c.request("POST", f"/api/{name}", json.dumps(given), {"Content-Type": "application/json", **({"Authorization": f"Bearer {person}"} if person else {})})
            r = c.getresponse()
            return r.status, json.loads(r.read())
        finally:
            c.close()
    try:
        for name in server.CALLS:
            assert call(name)[0] == 401, name
        for person in ("jon", "olga"):
            assert call("start", person, company=BANK, customer="laura")[0] == call("tests", person, company=BANK)[0] == call("reset", person, company=BANK)[0] == 403
        about = call("info", "olga")[1]
        assert about["model"] and not about["companies"][BANK]["customers"] and about["companies"][SHOP]["customers"]
        customer = next(iter(call("info", "marta")[1]["companies"][BANK]["customers"]))
        status, begun = call("start", "marta", company=BANK, customer=customer)
        assert status == 200
        assert call("news", "marta", id=begun["id"])[0] == 200 and call("news", "olga", id=begun["id"])[0] == call("message", "jon", id=begun["id"], text="hello")[0] == 403
        assert call("chat/begin", company=BANK)[0] != 401      # customers do not sign in with the company
    finally:
        web.shutdown()
        web.server_close()


def test_the_menu_changes_with_the_person(ask, monkeypatch):
    seen = lambda person: [p["id"] for g in ask("me", person)[1]["menu"] for p in g["pages"]]  # noqa: E731
    assert seen("iker") == ["demands", "bench", "content", "topics", "words", "markets", "sources", "inbox", "history", "experiments", "policies", "autonomy", "access", "settings", "how-it-works"] and set(seen("nuria")) - set(seen("claire")) == {"inbox", "quality"} and "conversations" in seen("claire") and "conversations" not in seen("nuria")        # what is built. Iker maintains the assistant, so failures reach their inbox
    monkeypatch.setattr(api, "READY", set())
    assert seen("nuria") == []
    monkeypatch.setattr(api, "READY", {"content", "inbox", "access"})
    assert (seen("nuria"), seen("iker"), seen("carmen"), seen("claire")) == (["content", "inbox"], ["content", "inbox", "access"], ["content"], ["content", "access"])
    assert ask("screen", "nuria", screen="access") == (403, {"error": "You do not have permission to see this. Ask Iker Sola."})
    assert ask("screen", "iker", screen="access") == (200, {"name": "Access", "ready": True})
    assert ask("screen", "iker", screen="autonomy") == (200, {"name": "Autonomy", "ready": False})
    for screen in ("nothing", None, ["access"], "__class__"):
        assert ask("screen", "iker", screen=screen)[0] == 400


def test_the_groups_of_the_menu(ask, monkeypatch):
    names = lambda person: [(g["name"], len(g["pages"])) for g in ask("me", person)[1]["menu"]]  # noqa: E731
    assert sorted(k for pages in api.MENU.values() for k in pages) == sorted(api.SECTIONS)
    monkeypatch.setattr(api, "READY", api.READY - {"quality"})
    assert ("Quality", 1) in names("nuria") and ("Quality", 2) in names("claire") and ("Rules", 3) in names("nuria")      # one that is alone in its group gives it its name
    monkeypatch.setattr(api, "READY", {*api.READY, "quality"})
    assert ("Quality", 2) in names("nuria") and ("Quality", 2) in names("claire") and ("Quality", 1) in names("iker")      # the name does not depend on who looks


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
    assert can("nuria") == [] and ask("me", "nuria")[1]["role"] == "Reads what is published"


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
    for id in SEEDS[SHOP]:
        assert ask("me", id, SHOP)[0] == ask("home", id, SHOP)[0] == 200
