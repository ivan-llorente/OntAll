"""What the other web of the portal may ask for: a demand, for one person, with a key of its own. It needs the database, and no key of a model."""
import datetime
import json
import threading
import urllib.error
import urllib.request

import jwt
import pytest

import server
from desk import demands, people, portal

BANK, KEY = "banco-alisio", "a key that only the two webs of the tests have"
NOW, MINUTE = datetime.datetime.now(datetime.UTC), datetime.timedelta(minutes=1)


def said(key=KEY, **more):
    all_ = {"iss": "hive-ui", "aud": "ontall", "sub": "jon", "name": "Jon Arana", "exp": NOW + MINUTE * 30, **more}
    return "Bearer " + jwt.encode({k: v for k, v in all_.items() if v is not None}, key, "HS256")


@pytest.fixture(scope="module")
def web(db, named):
    demands.seed(db, BANK)
    app = server.App(db, entry=named, other=portal.Portal(KEY))
    web = server.serve(app, 0)
    threading.Thread(target=web.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{web.server_port}"
    web.shutdown()
    web.server_close()


def ask(web, id, header):
    return send(web, "portal/demand", {"id": id}, header)


def called(web, name, header=None):
    status, reply = send(web, "portal/demands", {"called": name}, header or said())
    return [d["id"] for d in reply["demands"]] if status == 200 else status


def send(web, path, body, header):
    request = urllib.request.Request(f"{web}/api/{path}", json.dumps(body).encode(), {"Content-Type": "application/json", "Authorization": header})
    try:
        with urllib.request.urlopen(request) as answer:
            return answer.status, json.load(answer)
    except urllib.error.HTTPError as error:
        return error.code, json.load(error)


def test_the_other_web_reads_a_demand_for_somebody_with_its_company(web):
    status, d = ask(web, "no-offers-after-a-no", said())
    assert (status, d["company"], d["title"], d["area"]) == (200, BANK, "A customer who has said no to personal offers gets none", {"name": "Legal", "ask": "Irene Campos"})
    assert {"asks", "standing", "version", "since", "approved", "replaced_by"} <= set(d)
    assert ask(web, "last-four-figures-in-notices", said())[1]["replaced_by"] == {"id": "no-card-number-in-notices", "title": "A notice sent outside the app never shows a card number"}


def test_a_draft_or_one_that_does_not_exist_is_not_there(web):
    for id in ("offers-say-why", "none", None, 7):
        assert ask(web, id, said())[0] == 404, id


def test_the_demands_with_a_name_are_found_and_the_retired_one_says_which_replaced_it(web):
    status, reply = send(web, "portal/demands", {"called": "a NOTICE card"}, said())
    assert status == 200 and reply["matched"] == 2
    now, old = reply["demands"]
    assert (now["id"], now["company"], now["standing"], now["area"], now["exactly"]) == ("no-card-number-in-notices", BANK, "in_force", "Security", False)
    assert (old["id"], old["standing"], old["replaced_by"]) == ("last-four-figures-in-notices", "retired", now["title"])


def test_only_the_whole_name_or_the_id_is_exactly_it(web):
    for name in ("A customer who has said no to personal offers gets none", "a customer who has said no to personal offers, gets none.", "no-offers-after-a-no"):
        assert send(web, "portal/demands", {"called": name}, said())[1]["demands"][0]["exactly"], name
    assert not send(web, "portal/demands", {"called": "personal offers"}, said())[1]["demands"][0]["exactly"]


def test_neither_a_draft_nor_what_a_demand_says_inside_is_found_by_its_name(web):
    for name in ("each personal offer says why", "offers-say-why", "ocked phone", "", "?", "nothinglikethis"):
        assert called(web, name) == [], name
    for wrong in (None, 7):
        assert called(web, wrong) == 400, wrong


def test_the_demands_that_say_some_words_come_whole_and_first_those_that_have_more(web):
    status, reply = send(web, "portal/saying", {"words": ["zebra", "offers", "refuses", "personal", "declined"]}, said())
    first = reply["demands"][0]
    assert status == 200 and (first["id"], first["company"], first["standing"]) == ("no-offers-after-a-no", BANK, "in_force")
    assert {"title", "asks", "why", "applies_when", "area", "since", "approved", "replaced_by"} <= set(first)
    assert reply["matched"] >= len(reply["demands"])


def test_one_of_the_words_is_enough_and_a_draft_is_never_among_them(web):
    assert send(web, "portal/demands", {"called": "zebra notice"}, said())[1]["demands"] == []
    ids = [d["id"] for d in send(web, "portal/saying", {"words": ["zebra", "notice"]}, said())[1]["demands"]]
    assert "no-card-number-in-notices" in ids
    assert "offers-say-why" not in [d["id"] for d in send(web, "portal/saying", {"words": ["offer", "says", "why"]}, said())[1]["demands"]]
    assert send(web, "portal/saying", {"words": ["zebra", "?", "the"]}, said())[1] == {"demands": [], "matched": 0}


def test_what_is_not_a_list_of_words_is_refused(web):
    for wrong in (None, "offers", [], [7], ["offers"] * 21):
        assert send(web, "portal/saying", {"words": wrong}, said())[0] == 400, wrong


def test_nobody_else_gets_in_and_the_key_opens_nothing_else(web):
    for wrong in ("", "Bearer jon", said("another key, as long as the one it should be"), said(aud="hive"), said(iss="another"), said(exp=NOW - MINUTE), said(exp=None), said(sub=None)):
        assert ask(web, "no-offers-after-a-no", wrong)[0] == 401, wrong
        assert called(web, "offers", wrong or "none") == 401, wrong
        assert send(web, "portal/saying", {"words": ["offers"]}, wrong)[0] == 401, wrong
    assert portal.Portal().who(said()) is None      # without a key, the door is closed


def test_a_short_key_is_refused_at_once():
    with pytest.raises(ValueError, match="32 bytes"):
        portal.Portal("short")


def test_whoever_is_suspended_does_not_read_it_from_the_other_web_either(web, monkeypatch):
    monkeypatch.setattr(people, "person", lambda db, company, id: people.Person(company, id, "Jon", False, None, None, ()))
    status, reply = ask(web, "no-offers-after-a-no", said())
    assert status == 403 and "Your access is not active." in reply["error"] and "title" not in reply
    assert called(web, "offers") == 403
    status, reply = send(web, "portal/saying", {"words": ["offers"]}, said())
    assert status == 403 and "demands" not in reply
