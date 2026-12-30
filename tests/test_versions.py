"""The versions of each piece, whether they helped, and going back to one of them. No key."""
import json
import os
import pathlib
import subprocess
import sys
import time

import pytest
from test_drafts import BANK, FEE, PRICE, SHOP, TOPIC, Draft, own
from test_signing import dated

from assistant import loading, texts
from assistant.db import as_jsonb
from assistant.knowledge import Company
from desk import api, drafts, evidence, finding, full_check, testing, versions

CODE, MODEL = "abc1234", "claude-sonnet-5-6"
SHOPKEEPER = "olga"      # who asks, in the shop


@pytest.fixture
def desk(db, published, monkeypatch):
    """What the page can ask, as anybody of the staff, with drafts that need no test nor proof, and where each piece of the bank has one version. At the end everything is as it was."""
    monkeypatch.setattr(testing, "ready", lambda db, draft: {"ok": True, "state": "tested", "reasons": []})
    monkeypatch.setattr(full_check, "ready", lambda *_: {"ok": True, "state": "ok", "reasons": []})
    monkeypatch.setattr(evidence, "question", lambda *_: None)
    last = {t: db.one(f"select coalesce(max(id), 0) as n from {t}")["n"] for t in ("draft", "phrase", "finding_run")}
    with db.tx() as c:      # the history that there was is put apart: these tests count from 1
        c.execute("create table piece_version_was as select * from piece_version")
        c.execute("delete from piece_version")
        for company, r in published.items():
            made = c.execute("insert into publication (company, release, how) select company, id, 'files' from release where id = %s returning id", (r,)).fetchone()["id"]
            c.execute("select save_versions(%s)", (made,))
            texts.published(c, company, made, r, None, "files", loading.about(company))

    def ask(name, /, who="marta", company=BANK, status=200, **given):
        who = who if company == BANK or who != "marta" else SHOPKEEPER
        got, reply = api.answer(db, name if name.startswith(("review", "version", "history", "content")) else f"draft_{name}", who, json.dumps({"company": company, **dated(db, name, given)}))
        assert got == status, reply
        return reply
    try:
        yield ask
    finally:
        with db.tx() as c:
            c.execute("delete from finding_run where id > %s", (last["finding_run"],))
            c.execute("delete from phrase where id > %s", (last["phrase"],))
            c.execute("update release set active = false where draft > %s", (last["draft"],))
            c.execute("delete from release where draft > %s", (last["draft"],))
            c.execute("delete from piece_version")
            c.execute("insert into piece_version select * from piece_version_was")
            c.execute("drop table piece_version_was")
            c.execute("delete from draft where id > %s", (last["draft"],))


def publish(desk, draft, who="luis"):
    draft.ask("ask", reason="It was not clear")
    return desk("review_decide", who, draft.company, draft=draft.id, decision="approve", revision=draft.now["draft"]["revision"])


def changed(desk, piece, signer="luis", **changes):
    draft = Draft(desk, **piece)
    draft.put(piece, **changes)
    return publish(desk, draft, signer)


def of(desk, piece, **given):
    """The versions of a piece, by number."""
    return {v["version"]: v for v in desk("version_list", **piece, **given)["versions"]}


def load(db, change, company=BANK):
    """As load.py after somebody has changed the files."""
    documents, cards = loading.from_files(company)
    change(cards)
    with db.tx() as c:
        release = loading.insert_release(c, company, documents, cards, "tests")
        loading.activate(c, company, release, "files")
    return release


# ---- 1, 2, 6 and 7: how versions are counted

def test_loading_the_same_files_three_times_leaves_one_version(db, desk):
    count = db.one("select count(*) as n from piece_version where company = %s", BANK)["n"]
    for _ in range(3):
        loading.load(db, BANK)
    assert db.one("select count(*) as n from piece_version where company = %s", BANK)["n"] == count
    only = of(desk, FEE)
    assert list(only) == [1] and only[1]["in_use"] and only[1]["who"] == "Loaded from the files" and only[1]["helped"]["state"] == "start" and only[1]["found"] is None and not only[1]["back"]
    assert desk("history_list")["publications"][0]["pieces"] == 0


def test_the_date_of_the_review_and_the_order_are_not_a_change(db, desk):
    def later(cards):
        cards["article"]["vela-price"]["reviewed"] = cards["article"]["vela-price"]["reviewed"].replace(year=2027)
        cards["article"] = dict(reversed(cards["article"].items()))
    load(db, later)
    assert list(of(desk, PRICE)) == [1]


def test_a_new_description_is_a_version_of_the_topic_and_of_none_of_its_articles(db, desk):
    done = changed(desk, TOPIC, covers="What an account costs")
    assert db.all("select kind, card, version from piece_version where version > 1") == [{"kind": "topic", "card": "account-fees", "version": 2}] and done["versions"] == [{"kind": "topic", "id": "account-fees", "version": 2}]
    now = of(desk, TOPIC)
    assert now[2]["in_use"] and not now[1]["in_use"] and now[2]["what"] == ["Description"] and now[2]["reason"] == "It was not clear" and now[2]["who"] == "Written by Marta Ríos. Signed by Luis Otero."
    assert now[1]["back"] and list(of(desk, FEE)) == [1]


def test_a_piece_removed_and_added_again_keeps_one_history(db, desk):
    load(db, lambda cards: cards["article"].pop("avoid-vela-fee"))
    gone = desk("version_list", **FEE)
    assert gone["removed"] and gone["versions"][0]["what"] == ["Removed"] and gone["versions"][0]["removed"] and not gone["versions"][0]["in_use"] and gone["name"] == gone["name"].strip() != "avoid-vela-fee"
    made = desk("version_restore", **FEE, version=1)
    draft = desk("get", id=made["id"])
    assert draft["piece"]["state"] == "new" and "do not get this piece" in draft["draft"]["goes_back"]["says"]
    desk("version_restore", **FEE, version=2, status=400)      # there is no text in that one
    desk("ask", id=made["id"], revision=draft["draft"]["revision"], reason="It was needed")
    desk("review_decide", "luis", draft=made["id"], decision="approve", revision=draft["draft"]["revision"])
    now = of(desk, FEE)
    assert list(now) == [3, 2, 1] and now[3]["what"] == ["It is added again"] and now[3]["in_use"] and now[1]["same"] and now[3]["helped"]["state"] == "unknown"


def test_a_new_article_does_not_take_the_history_of_one_that_was_removed(db, desk):
    load(db, lambda cards: cards["article"].pop("avoid-vela-fee"))
    assert desk("new", kind="article", topic="account-fees", name="Avoid Vela fee")["card"] == "avoid-vela-fee-2"


def test_going_back_to_a_release_in_the_terminal_makes_versions(db, desk, published):
    changed(desk, TOPIC, covers="What an account costs")
    shown = subprocess.run([sys.executable, "load.py", BANK, "--use", str(published[BANK])], cwd=pathlib.Path(__file__).parent.parent, env=os.environ, capture_output=True, text=True, timeout=60)
    assert shown.returncode == 0, shown.stderr
    now = of(desk, TOPIC)
    assert list(now) == [3, 2, 1] and now[3]["who"] == f"Release {published[BANK]} restored from the terminal" and now[3]["what"] == ["Description"] and now[1]["same"] and not now[1]["back"] and now[2]["back"]
    first = desk("history_list")["publications"][0]
    assert first["who"] == now[3]["who"] and first["pieces"] == 1 and first["in_use"]
    with db.tx() as c:
        loading.activate(c, BANK, published[BANK])      # it is already in use: nothing happens
    assert desk("history_list")["publications"][0]["id"] == first["id"]


def test_one_that_was_only_a_test_is_published_and_not_restored(db, desk):
    release = loading.build(db, BANK, *loading.from_files(BANK))
    with db.tx() as c:
        loading.activate(c, BANK, release)
    assert desk("history_list")["publications"][0]["who"] == f"Release {release} published from the terminal"


def test_the_migration_fills_in_what_there_was(db):
    """In a schema of its own, with the tables that it reads as they were before."""
    text = (pathlib.Path(__file__).parent.parent / "migrations" / "0018.versions.sql").read_text(encoding="utf-8")
    with db.tx() as c:
        c.execute("create schema old_times")
        c.execute("set local search_path to old_times")
        for t in ("release", "source_card", "draft", "signature_request"):
            c.execute(f"create table {t} (like public.{t} including defaults including identity including indexes)")
        c.execute("alter table draft drop column from_version")
        def release(id, loaded, activated, said, active=False, origin="files", draft=None):
            c.execute("insert into release (id, company, loaded, activated, active, origin, draft) overriding system value values (%s, 'x', %s, %s, %s, %s, %s)", (id, loaded, activated, active, origin, draft))
            c.execute("insert into source_card (release, kind, id, department, body) values (%s, 'article', 'a', 'd', %s)", (id, as_jsonb({"id": "a", "answer": said, "reviewed": loaded})))
        c.execute("insert into draft (id, company, title, kind, card, release) overriding system value values (7, 'x', 't', 'article', 'a', 3)")
        c.execute("insert into signature_request (draft, revision, reason, setting, edits, asked_by, ended, ended_at) values (7, 1, 'r', 's', '[]', 'marta', 'published', '2026-01-03')")
        release(1, "2026-01-01", "2026-01-01", "one")
        release(2, "2026-01-02", "2026-01-02", "one")
        release(3, "2026-01-03", "2026-01-06", "three", active=True, origin="draft", draft=7)      # signed on the third day, and restored on the sixth
        release(4, "2026-01-04", None, "never published")
        release(5, "2026-01-05", "2026-01-05", "five")
        c.execute(text)
        made = c.execute("select release, how, draft from publication order by id").fetchall()
        found = c.execute("select version, release, draft, body->>'answer' as says from piece_version order by version").fetchall()
        c.execute("drop schema old_times cascade")
    assert [tuple(r.values()) for r in made] == [(1, "files", None), (2, "files", None), (3, "draft", 7), (5, "files", None), (3, "restored", None)]
    assert [tuple(r.values()) for r in found] == [(1, 1, None, "one"), (2, 3, 7, "three"), (3, 5, None, "five"), (4, 3, None, "three")]


# ---- 3 and 4: going back

def test_going_back_makes_a_draft_with_that_text_and_customers_do_not_notice(db, desk, published):
    first = db.one("select body from source_card where release = %s and id = 'vela-price' and kind = 'article'", published[BANK])["body"]
    changed(desk, PRICE, answer="Ask us.", by_market=own(first, DE={"answer": "Ask us in Germany."}))
    changed(desk, PRICE, answer="Ask us in the app.")
    active = drafts.active(db, BANK)
    made = desk("version_restore", **PRICE, version=2)
    got = desk("get", id=made["id"])
    second = db.one("select body from piece_version where kind = 'article' and card = 'vela-price' and version = 2")["body"]
    assert {k: v for k, v in got["piece"]["body"].items() if k != "reviewed"} == {k: v for k, v in second.items() if k != "reviewed"} and got["piece"]["body"]["answer"] == "Ask us."
    assert drafts.active(db, BANK) == active and Company(db, BANK).release == active
    assert got["draft"]["goes_back"] == {"says": "A draft has been created with the text of version 2. Test it and ask for a signature. Meanwhile, customers still see version 3.", "wrong": None}
    assert db.one("select origin, state, author from draft where id = %s", made["id"]) == {"origin": "version", "state": "open", "author": "marta"}
    one = desk("get", id=desk("version_restore", **PRICE, version=1)["id"])["piece"]["body"]
    assert {**one, "reviewed": first["reviewed"]} == first
    desk("version_restore", **PRICE, version=3, status=400)      # the one in use
    desk("version_restore", **PRICE, version=9, status=400)


def test_what_somebody_may_not_propose_they_cannot_bring_back(desk, db):
    changed(desk, PRICE, answer="Ask us.")
    body = db.one("select body from source_card where release = %s and kind = 'article' and id = 'vela-price'", drafts.active(db, BANK))["body"]
    changed(desk, PRICE, "joana", by_market=own(body, PT={"answer": "Ask us in Portugal."}))
    joana = {n: v["back"] for n, v in of(desk, PRICE, who="joana").items()}
    assert joana == {3: False, 2: True, 1: False}      # only what changed in Portugal is hers
    desk("version_restore", "joana", **PRICE, version=1, status=403)
    desk("version_restore", "claire", **PRICE, version=2, status=403)
    desk("version_restore", "joana", **PRICE, version=2)
    assert not any(v["back"] for v in of(desk, PRICE, who="claire").values())      # who audits reads, and changes nothing


def test_a_policy_that_is_no_longer_there_is_pointed_out(db, desk):
    action, body = next((k, a) for k, a in loading.from_files(BANK)[1]["action"].items() if len(a["policies"]) > 1)
    policy = body["policies"][0]

    def without(cards):
        cards["policy"].pop(policy)
        for a in cards["action"].values():
            a["policies"] = [p for p in a["policies"] if p != policy]
    load(db, without)
    piece = {"kind": "action", "card": action}
    assert of(desk, piece)[2]["what"] == ["Policies"]
    got = desk("get", id=desk("version_restore", **piece, version=1)["id"])
    assert got["draft"]["goes_back"]["wrong"] == "It mentions a policy that no longer exists. Correct it before testing."
    assert not got["piece"]["written_here"] and any(p["card"] == action and "needs a policy that no longer exists." in p["text"] for p in got["problems"]) and got["left"]
    with pytest.raises(drafts.Mistake):
        drafts.release_for(db, got["draft"]["id"])
    undone = desk("undo", id=got["draft"]["id"], revision=got["draft"]["revision"], **piece)      # it cannot be written here, but it can be left as it was
    assert undone["pieces"] == []


def test_an_article_whose_topic_is_gone_stays_where_it_is(db, desk):
    def moved(cards):
        for a in cards["article"].values():
            if a["topic"] == "account-fees":
                a["topic"] = "statements" if "statements" in cards["topic"] else next(k for k in cards["topic"] if k != "account-fees")
        cards["topic"].pop("account-fees")
        cards["article"]["avoid-vela-fee"]["answer"] = "Ask us."
    load(db, moved)
    got = desk("get", id=desk("version_restore", **FEE, version=1)["id"])
    assert "no longer exists, so it stays in the one that it has now" in got["draft"]["goes_back"]["says"] and got["piece"]["body"]["topic"] != "account-fees" and got["piece"]["body"]["answer"] != "Ask us." and not got["problems"]


# ---- 5: whether it helped

@pytest.mark.parametrize("n, before, after, state", [(20, 10, 13, "better"), (20, 13, 10, "worse"), (21, 10, 13, "same"), (10, 5, 7, "same"), (4, 0, 3, "better"), (4, 2, 2, "same"), (40, 20, 25, "same"), (40, 20, 26, "better")])
def test_better_takes_three_phrases_and_fifteen_per_cent(n, before, after, state):
    assert versions.compared({k: k < before for k in range(n)}, {k: k < after for k in range(n)}) == {"state": state, "before": before, "after": after, "n": n}


def test_only_the_phrases_asked_with_both_count():
    assert versions.compared({1: True, 2: False}, {2: True, 3: True}) == {"state": "same", "before": 0, "after": 1, "n": 1} and versions.compared({1: True}, {2: True}) is None


def asked(db, release, right, n=10, model=MODEL, code=CODE, topic="account-fees", market="ES"):
    """A run with stand-in results: `right` of `n` phrases open the topic."""
    c = Company(db, BANK, release)
    phrases = [db.one("""insert into phrase (company, topic, market, language, text, origin) values (%s, %s, %s, 'es', %s, 'person') on conflict (company, market, language, lower(text)) where state <> 'removed'
                         do update set text = excluded.text returning id, text""", BANK, topic, market, f"frase de prueba {k}") for k in range(n)]
    run = db.one("insert into finding_run (company, release, release_label, provider, model, code, planned, finished) values (%s, %s, 'x', 'anthropic', %s, %s, %s, now()) returning id", BANK, release, model, code, n)["id"]
    line = finding.fingerprint(c.map_line(topic, c.group(market, "customer", "topic")[topic]))
    db.run("insert into finding_seen values (%s, %s, %s, %s, 'm')", run, topic, market, line)
    for k, p in enumerate(phrases):
        db.run("insert into finding_result (run, phrase, text, expected, opened) values (%s, %s, %s, %s, %s)", run, p["id"], p["text"], topic, [topic] if k < right else ["cards"])
    return run


def test_it_helped_if_the_same_phrases_open_it_more(db, desk, published):
    asked(db, published[BANK], 4)
    draft = Draft(desk, **TOPIC)
    draft.put(TOPIC, covers="What an account costs")
    test = drafts.release_for(db, draft.id)
    asked(db, test, 9)      # in the test release, that is deleted when it is published: it is found by what the assistant read
    publish(desk, draft)
    assert not db.one("select 1 from release where id = %s", test)
    now = of(desk, TOPIC)
    assert (now[2]["found"]["right"], now[2]["found"]["n"]) == (9, 10) and now[1]["found"]["right"] == 4
    assert now[2]["helped"] == {"state": "better", "before": 4, "after": 9, "n": 10, "model": MODEL, "why": None}


@pytest.mark.parametrize("other", [{"model": "claude-haiku-5-5"}, {"code": "other"}])
def test_a_result_with_another_model_or_program_is_not_compared(db, desk, published, other):
    asked(db, published[BANK], 4)
    changed(desk, TOPIC, covers="What an account costs")
    asked(db, drafts.active(db, BANK), 10, **other)
    now = of(desk, TOPIC)
    assert now[2]["found"]["right"] == 10 and now[2]["helped"]["state"] == "unknown" and "the same model" in now[2]["helped"]["why"]
    asked(db, drafts.active(db, BANK), 1)
    assert of(desk, TOPIC)[2]["helped"]["state"] == "worse"


def test_an_article_alone_does_not_change_what_is_read_to_choose(db, desk, published):
    asked(db, published[BANK], 6)
    changed(desk, FEE, answer="Ask us.")
    now = of(desk, FEE)
    assert now[2]["found"]["right"] == now[1]["found"]["right"] == 6 and now[2]["helped"] == {"state": "unknown", "why": "It does not change what the assistant reads to choose a topic."}


def test_a_phrase_asked_several_times_counts_once(db, desk, published):
    run = asked(db, published[BANK], 3, 3)
    p = db.one("select phrase, text from finding_result where run = %s limit 1", run)
    for n in (2, 3):
        db.run("insert into finding_result (run, phrase, attempt, text, expected, opened) values (%s, %s, %s, %s, 'account-fees', '{cards}')", run, p["phrase"], n, p["text"])
    db.run("insert into finding_result (run, phrase, attempt, text, expected, error) values (%s, %s, 4, %s, 'account-fees', 'down')", run, p["phrase"], p["text"])
    found = of(desk, TOPIC)[1]["found"]
    assert (found["right"], found["n"]) == (2, 3)


# ---- Comparing, the history, and who may see it

def test_two_versions_side_by_side_also_by_country(db, desk):
    body = db.one("select body from source_card where release = %s and kind = 'article' and id = 'vela-price'", drafts.active(db, BANK))["body"]
    changed(desk, PRICE, "joana", by_market=own(body, PT={"answer": "Ask us in Portugal."}))
    got = desk("version_compare", **PRICE, **{"from": 1, "to": 2})
    assert [c["name"] for c in got["changes"]] == ["Portugal"] and "Ask us in Portugal." in "".join(got["changes"][0]["after"]) and {c["id"] for c in got["countries"] if c["state"] == "changes"} == {"PT"}
    back = desk("version_compare", **PRICE, **{"from": 2, "to": 1})
    assert back["changes"][0]["before"] == got["changes"][0]["after"]
    desk("version_compare", **PRICE, **{"from": 1, "to": 5}, status=400)


def test_the_history_and_its_filters(db, desk):
    changed(desk, TOPIC, covers="What an account costs")
    loading.load(db, BANK, "again", replace=True)
    every = desk("history_list")
    top, signed = every["publications"][:2]
    assert top["who"] == "Loaded from the files" and top["title"] == "again" and top["pieces"] == 1 and signed["reason"] == "It was not clear" and signed["who"].startswith("Written by Marta")
    for who in ("marta", "luis"):
        assert [p["id"] for p in desk("history_list", person=who)["publications"]][:1] == [signed["id"]]
    assert signed["id"] not in [p["id"] for p in desk("history_list", person="teresa")["publications"]]
    assert [p["id"] for p in desk("history_list", department="accounts")["publications"]][:2] == [top["id"], signed["id"]] and signed["id"] not in [p["id"] for p in desk("history_list", department="savings")["publications"]]
    today = str(db.one("select current_date as d")["d"])
    assert desk("history_list", **{"from": today, "to": today})["total"] >= 2 and desk("history_list", to="2001-01-01") | {"departments": 0, "people": 0} == {"publications": [], "total": 0, "size": versions.ROWS, "filtered": True, "departments": 0, "people": 0}
    desk("history_list", **{"from": "yesterday"}, status=400)
    desk("history_list", **{"from": "2026-02-01", "to": "2026-01-01"}, status=400)
    assert desk("history_pieces", publication=signed["id"]) == {"total": 1, "size": versions.PIECES, "pieces": [{"kind": "topic", "id": "account-fees", "name": every and desk("version_list", **TOPIC)["name"], "version": 2, "what": ["Description"]}]}
    desk("history_pieces", company=SHOP, publication=signed["id"], status=400)      # another company's


def test_the_shop_without_topics_and_what_does_not_exist(db, desk):
    shop = desk("history_list", company=SHOP)
    pieces = desk("history_pieces", company=SHOP, publication=shop["publications"][0]["id"])["pieces"]
    assert pieces and all(desk("version_list", company=SHOP, kind=p["kind"], card=p["id"])["versions"][0]["version"] == 1 for p in pieces)
    concept = next(p for p in pieces if p["kind"] == "concept")
    load(db, lambda cards: cards["concept"][concept["id"]].update(definition="Something else"), SHOP)
    assert desk("version_list", company=SHOP, kind="concept", card=concept["id"])["versions"][0]["what"] == ["Definition"]
    desk("version_list", kind="article", card="nothing", status=400)
    desk("version_list", kind="thing", card="vela-price", status=400)


def test_two_hundred_releases_open_in_less_than_a_second(db, desk, published):
    """The publications and their maps, without building 200 whole releases."""
    first = published[BANK]
    with db.tx() as c:
        for n in range(200):
            r = c.execute("insert into release (company, activated) values (%s, now()) returning id", (BANK,)).fetchone()["id"]
            c.execute("insert into card select %s, market, assistant, kind, id, department, topic, concepts, jsonb_set(body, '{covers}', to_jsonb(%s::text)), words from card where release = %s and kind = 'topic'", (r, f"Text {n}", first))
            p = c.execute("insert into publication (company, release, how) values (%s, %s, 'files') returning id", (BANK, r)).fetchone()["id"]
            c.execute("""insert into piece_version select company, kind, card, %s, %s, %s, null, now(), department, jsonb_set(body, '{covers}', to_jsonb(%s::text)) from piece_version
                         where company = %s and version = 1 and kind = 'topic' and card = 'account-fees'""", (n + 2, p, r, f"Text {n}", BANK))
            c.execute("insert into piece_version select company, kind, card, %s, %s, %s, null, now(), department, jsonb_set(body, '{answer}', to_jsonb(%s::text)) from piece_version where company = %s and version = 1 and kind = 'article' and card = 'vela-price'",
                      (n + 2, p, r, f"Text {n}", BANK))
        c.execute("analyze card")
    for piece in (TOPIC, PRICE):
        begins = time.perf_counter()
        assert len(desk("version_list", **piece)["versions"]) == 201
        assert time.perf_counter() - begins < 1
