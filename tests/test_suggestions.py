"""What the system suggests, the map of topics and the linked articles: that code sees what is there and says why, that what people decide lasts, and that nobody waits. No model is called."""
import collections
import copy
import json
import threading
import time

import pytest
from test_drafts import BANK, FEE, PRICE, SHOP, Draft, own
from test_signing import dated, decide, send, sent

from assistant import agents, loading
from desk import api, drafts, evidence, full_check, suggesting, suggestions, testing

DOCUMENTS, CARDS = loading.from_files(BANK)
MARKETS = DOCUMENTS["company"]["markets"]
VELA, PERSON = "vela-accountant", "authorised-person"
SAVINGS = {"kind": "topic", "card": "savings-safety"}


@pytest.fixture
def desk(db, published, monkeypatch):
    """What the page can ask, as anybody of the staff, with drafts that need no test and the suggestions worked out. At the end everything is as it was."""
    monkeypatch.setattr(testing, "ready", lambda db, draft: {"ok": True, "state": "tested", "reasons": []})
    monkeypatch.setattr(full_check, "ready", lambda *_: {"ok": True, "state": "ok", "reasons": []})
    monkeypatch.setattr(evidence, "question", lambda *_: None)
    last = db.one("select coalesce(max(id), 0) as n from draft")["n"]
    for company, release in published.items():
        suggestions.compute(db, company, release)
    aside, twins = db.all("select id, state, reason, by, at from suggestion where state <> 'open'"), db.all("select company, article_a, article_b from twin")

    def ask(name, /, who="marta", company=BANK, status=200, **given):
        got, reply = api.answer(db, name if name.startswith(("review", "suggestion", "topic", "twin")) else f"draft_{name}", who, json.dumps({"company": company, **dated(db, name, given)}))
        assert got == status, reply
        return reply
    yield ask
    finish(db)
    db.run("update release set active = false where draft > %s", last)
    db.run("delete from release where draft > %s", last)
    db.run("delete from draft where id > %s", last)
    db.run("update suggestion set state = 'open', reason = '', by = null, at = null where state <> 'open'")
    for x in aside:
        db.run("update suggestion set state = %s, reason = %s, by = %s, at = %s where id = %s", x["state"], x["reason"], x["by"], x["at"], x["id"])
    for t in db.all("select company, article_a, article_b from twin"):
        if t not in twins:
            db.run("delete from twin where (company, article_a, article_b) = (%s, %s, %s)", *t.values())


def finish(db):
    """Waits for what is being worked out in the background."""
    until = time.monotonic() + 20
    while any(url == db.url for url, _ in suggestions._working):
        assert time.monotonic() < until
        time.sleep(.01)


def found(db, change=None, links=()):
    """What is seen in the content of the files, after changing it. By rule: {the first pieces: the suggestion}."""
    cards = copy.deepcopy(CARDS)
    if change:
        change(cards)
    result = {}
    for x in suggesting.find(db, DOCUMENTS, cards, links):
        result.setdefault(x["rule"], {})[tuple(p["id"] for p in x["pieces"][:2 if x["rule"] in ("overlap", "same", "contradict", "twins") else 1])] = x
    return result


def article(cards, id, **fields):
    """A new article like another one."""
    cards["article"][id] = {"id": id, "topic": "account-fees", "concepts": ["account"], "_dep": "accounts", "questions": ["?"], "answer": "", **fields}


def publish(db, desk, piece, by="luis", **changes):
    decide(desk, sent(desk, piece, **changes), by)
    finish(db)


def stored(db, rule, id):
    """The suggestion of the published content whose first piece is that one."""
    return db.one("select * from suggestion where release = %s and rule = %s and pieces->0->>'id' = %s", drafts.active(db, BANK), rule, id)


# ---- 1 and 2: what the cards of the example have

def test_a_description_that_falls_short_names_the_articles_that_it_does_not_mention(db):
    x = found(db)["covers"]["savings-safety",]
    mine = {k for k, a in CARDS["article"].items() if a["topic"] == "savings-safety"}
    lacks = {a["id"] for a in x["found"]["articles"]}
    assert lacks < mine and x["affects"] == len(lacks) == 7 and x["found"]["says"] == "Widen the description of “Safety and other savings”. It does not mention 7 of its 10 articles."
    assert "Do you have pension plans?" in [a["name"] for a in x["found"]["articles"]] and "Guarantee, investing, comparing" in x["found"]["why"]


def test_two_topics_overlap_because_of_two_articles_and_it_says_the_words(db):
    x = found(db)["overlap"]["choosing-account", "joint-accounts"]
    pair = x["found"]["pairs"][0]
    assert (pair["a"]["id"], pair["b"]["id"]) == (VELA, PERSON) and {"access", "read", "give"} <= set(pair["words"])
    assert "“Can my accountant see my Vela account?” and “Can I authorise somebody to use my account?” both talk about: " in x["found"]["why"]


def test_a_description_that_mentions_them_is_no_longer_pointed_out(db):
    asked = " ".join(q for a in CARDS["article"].values() if a["topic"] == "savings-safety" for q in a["questions"])
    assert ("savings-safety",) not in found(db, lambda cards: cards["topic"]["savings-safety"].update(covers=asked))["covers"]


# ---- The other rules, each with something invented

def test_two_figures_for_the_same_question_contradict_each_other(db):
    """Only where both are read, and an amount does not contradict a number of days."""
    assert "contradict" not in found(db)
    ask = {"questions": ["How much is the wooden box?"]}

    def two(b, **more):
        return lambda cards: (article(cards, "x-a", **ask, answer="It costs 10 €."), article(cards, "x-b", topic="choosing-account", **ask, answer=b, **more))
    x = found(db, two("You pay 15 € for it."))["contradict"]["x-a", "x-b"]
    assert "One says 10 € and the other 15 €." in x["found"]["why"] and x["affects"] == 2
    for same in (two("You pay 10 € for it."), two("It takes 15 days."), two("You pay 10 € in the app and 15 € in a branch.")):
        assert "contradict" not in found(db, same)
    assert "One says 10 € and the other 15 €, in Portugal." in found(db, two("You pay 10 € for it.", by_market={"PT": {"answer": "You pay 15 € for it."}}))["contradict"]["x-a", "x-b"]["found"]["why"]
    apart = lambda cards: (two("You pay 15 € for it.", markets=["PT"])(cards), cards["article"]["x-a"].update(markets=["ES"]))      # noqa: E731
    assert "contradict" not in found(db, apart)


def test_the_same_answer_in_two_topics_is_a_repeated_fact(db):
    text = "The wooden box travels by lorry from the harbour to your village."
    seen = found(db, lambda cards: (article(cards, "x-a", questions=["Where does it come from?"], answer=text), article(cards, "x-b", topic="choosing-account", questions=["Who brings it?"], answer=text)))
    assert ("x-a", "x-b") in seen["same"]
    seen = found(db, lambda cards: (article(cards, "x-a", questions=["Where does it come from?"], answer=text), article(cards, "x-b", questions=["Who brings it?"], answer=text)))
    assert ("x-a", "x-b") not in seen["same"]      # in one topic the assistant reads both together


def test_articles_that_answer_two_things_say_little_or_have_no_source(db):
    seen = found(db, lambda cards: (
        article(cards, "x-two", questions=["How long does the lorry take?", "Who paints the boxes?"], answer="The lorry takes a while and the painter comes later."),
        article(cards, "x-long", answer="Yes, if you ask. It is free unless you are late. We tell you when it is ready. Then you come."),
        article(cards, "x-dry", questions=["Is it blue?"], answer="Yes, very."), article(cards, "x-own", questions=["Is it red?"], answer="Yes, it is red and shiny.", by_market={"IE": {"answer": "No."}}),
        article(cards, "x-price", questions=["What is it worth?"], answer="It is worth 12 € in the shops of the harbour."),
        article(cards, "x-known", questions=["What is it worth?"], answer="It is worth 12 € in the shops of the harbour.", source="Price list")))
    assert "“How long does the lorry take?” and “Who paints the boxes?” share almost no words." == seen["split"]["x-two",]["found"]["why"]
    assert "4 sentences and 3 conditions: “if”, “unless” and “when”" in seen["split"]["x-long",]["found"]["why"]
    assert "“Yes, very.”" in seen["dry"]["x-dry",]["found"]["why"] and "in Ireland" in seen["dry"]["x-own",]["found"]["why"]
    assert "It states 12 €" in seen["source"]["x-price",]["found"]["why"] and ("x-known",) not in seen["source"]


def test_what_affects_more_goes_first_and_every_one_says_why(db):
    all_ = suggesting.find(db, DOCUMENTS, CARDS)
    assert [x["affects"] for x in all_] == sorted((x["affects"] for x in all_), reverse=True)
    assert all(x["found"]["says"] and x["found"]["why"] and x["pieces"] for x in all_) and len({x["mark"] for x in all_}) == len(all_)


def test_every_pair_that_is_alike_is_found(db):
    """Not comparing every article with every other one loses none."""
    c = suggesting.Content(db, DOCUMENTS, CARDS)
    said = [suggesting.Said(id, where, a, c.words(a)) for id, all_ in c.said.items() for _, a, where in all_][:300]
    count = {}
    for x in said:
        for w in x.words:
            count[w] = count.get(w, 0) + 1
    weight = {w: 1 / n ** .5 for w, n in count.items()}
    slow = set()
    for n, x in enumerate(said):
        for y in said[n + 1:]:
            both = x.words.keys() & y.words.keys()
            if x.article != y.article and x.markets & y.markets and len(both) >= 2 and 2 * sum(weight[w] for w in both) >= .4 * (sum(weight[w] for w in x.words) + sum(weight[w] for w in y.words)):
                slow.add(tuple(sorted((x.article, y.article))))
    assert slow and suggesting.alike(said, .4, 2, weight).keys() == slow


# ---- The list

def test_the_list_is_short_and_varied(desk):
    shown = desk("suggestion_list")
    rules = [x["rule"] for x in shown["items"]]
    assert shown["state"] == "ready" and len(rules) == 5 and max(rules.count(r) for r in rules) <= 2
    pairs = [frozenset((x["pairs"][0]["a"]["id"], x["pairs"][0]["b"]["id"])) for x in shown["items"] if "pairs" in x]
    assert len(pairs) == len(set(pairs))


def test_each_article_of_a_topic_says_what_can_be_improved(desk):
    shown = desk("suggestion_topic", topic="choosing-account")["articles"]
    assert shown.keys() == {VELA} and {x["rule"] for x in shown[VELA]} == {"overlap", "same"}
    assert len(desk("suggestion_topic", topic="savings-safety")["articles"]) >= 7 and desk("suggestion_topic", topic="nothing")["articles"] == {}


# ---- 3: the map

def test_the_map_counts_the_topics_without_a_question(db, desk):
    shown = desk("topic_map")
    without = db.one("""select count(*) as n from source_card t where release = %s and kind = 'topic' and not exists (select 1 from test_item i join source_card a on a.release = t.release and a.kind = 'article'
                        and a.id = i.body->>'card' where a.topic = t.id and i.company = %s and i.current and i.state = 'active' and i.kind = 'questions')""", drafts.active(db, BANK), BANK)["n"]
    assert sum(d["without"] for d in shown["departments"]) == without == 26 and sum(d["topics"] for d in shown["departments"]) == 55
    assert shown["department"] == "accounts" and shown["write"]      # the one of whoever looks


def test_the_map_says_what_to_look_at(desk):
    rows = {r["id"]: r for r in desk("topic_map", department="accounts")["rows"]}
    assert {(x["rule"], x["with"]["id"]) for x in rows["choosing-account"]["look"]} == {("overlap", "joint-accounts"), ("same", "joint-accounts")}
    assert rows["choosing-account"]["articles"] == 9 and rows["choosing-account"]["covers"] == "Differences between accounts and moving between them"
    savings = {r["id"]: r for r in desk("topic_map", department="savings")["rows"]}["savings-safety"]["look"]
    assert savings[0]["rule"] == "covers" and len(savings[0]["suggestion"]["articles"]) == 7


def test_a_company_without_topics_of_its_own_has_a_map_too(desk):
    shown = desk("topic_map", "olga", SHOP)
    assert shown["made"] and not shown["write"] and shown["rows"] and not any(x["rule"] == "covers" for r in shown["rows"] for x in r["look"])
    assert desk("suggestion_list", "olga", SHOP)["state"] == "ready"
    a, b = list(loading.from_files(SHOP)[1]["article"])[:2]
    assert len(desk("topic_pair", "olga", SHOP, a=a, b=b)["countries"]) > 1


# ---- 4: what somebody sets aside

@pytest.mark.parametrize("state", ["fine", "later"])
def test_what_is_set_aside_comes_back_only_when_the_piece_changes(db, desk, state):
    x = stored(db, "covers", "savings-safety")
    desk("suggestion_set", "luis", id=x["id"], state=state, was="open", reason="They are found all the same.")
    publish(db, desk, FEE, answer="Ask us in the app.")
    again = stored(db, "covers", "savings-safety")
    assert again["id"] != x["id"] and (again["state"], again["reason"], again["by"]) == (state, "They are found all the same.", "luis")
    assert [a["says"] for a in desk("topic_map")["aside"]] == [x["found"]["says"]]
    draft = Draft(desk, "luis", **SAVINGS)
    draft.put(SAVINGS, covers="Guarantee, investing and comparing")
    send(draft)
    decide(desk, draft, "nuria")
    finish(db)
    assert stored(db, "covers", "savings-safety")["state"] == "open" and desk("topic_map")["aside"] == []


def test_setting_aside_is_undone_and_two_people_do_not_step_on_each_other(db, desk):
    x = stored(db, "covers", "savings-safety")
    desk("suggestion_set", "nuria", id=x["id"], state="fine", was="open", reason="")
    assert "Nuria Vega" in desk("suggestion_set", "luis", status=409, id=x["id"], state="later", was="open")["error"]
    assert x["id"] not in [s["id"] for s in desk("suggestion_list")["items"]]
    desk("suggestion_set", "luis", id=x["id"], state="open", was="fine")
    assert stored(db, "covers", "savings-safety")["state"] == "open"


def test_only_whoever_may_change_the_piece_decides(db, desk):
    x = stored(db, "covers", "savings-safety")
    for who in ("claire", "joana"):      # an auditor, and somebody of one country: a topic is of all of them
        desk("suggestion_set", who, status=403, id=x["id"], state="fine", was="open")
    desk("suggestion_set", "olga", SHOP, 400, id=x["id"], state="fine", was="open")      # of another company
    desk("twin_add", "claire", status=403, a=VELA, b=PERSON)
    shown = desk("suggestion_topic", "claire", topic="savings-safety")["articles"]
    assert shown and not any(s["can"] or any(s["change"]) for all_ in shown.values() for s in all_)


@pytest.mark.parametrize("given", [{"id": "1"}, {"id": True}, {"id": -1}, {"state": "gone"}, {"was": None}, {"reason": "x" * 501}, {"reason": 3}, {"state": ["fine"]}])
def test_odd_answers_are_the_persons_mistake(db, desk, given):
    desk("suggestion_set", "nuria", status=400, **{"id": stored(db, "covers", "savings-safety")["id"], "state": "fine", "was": "open", "reason": "", **given})


# ---- 5: linked articles

def test_two_articles_face_to_face(desk):
    shown = desk("topic_pair", a=VELA, b=PERSON)
    ireland = next(c for c in shown["countries"] if c["id"] == "IE")
    assert ireland["a"] is None and ireland["b"]["own"] and shown["loses"] == ["Ireland"] and shown["apart"] and shown["twin"] is None
    for a, b in ((VELA, VELA), (VELA, "nothing"), (VELA, None)):
        desk("topic_pair", status=400, a=a, b=b)


def linked(desk, a="vela-price", b="avoid-vela-fee"):
    return desk("twin_add", a=a, b=b)["twin"]


def test_changing_a_figure_of_one_warns_whoever_signs_and_is_suggested_after(db, desk):
    """The price is only in one of them, and that was so when they were linked: only the income, that both give, matters."""
    assert "Spain" in linked(desk)["differ"]
    draft = sent(desk, FEE, answer="With monthly income of 1,800 € or more there is no fee. You can also move to Brisa, which is free.")
    shown = desk("review_get", "luis", draft=draft.id)["broken"]
    assert [(x["a"]["id"], x["b"]["id"], x["by"]) for x in shown] == [("avoid-vela-fee", "vela-price", "Marta Ríos")] and "the first one says 1,800 € and the second one says 6 € and 1,500 €" in shown[0]["says"]
    decide(desk, draft, "luis")
    finish(db)
    x = stored(db, "twins", "avoid-vela-fee")
    assert "no longer give the same figures" in x["found"]["says"] and "1,800 €" in x["found"]["why"] and "Germany" not in x["found"]["why"]
    assert desk("review_get", "luis", draft=draft.id)["broken"] == []      # it is signed: now it is a suggestion
    publish(db, desk, PRICE, answer="6 € a month, or nothing in a month with income of 1,800 € or more.")
    assert stored(db, "twins", "avoid-vela-fee") is None


def test_only_a_country_or_the_words_or_the_price(db, desk):
    linked(desk)

    def warned(piece, **changes):
        draft = Draft(desk, **piece)
        draft.put(piece, **changes(draft.body(**piece)) if callable(changes) else changes)
        send(draft)
        return [x["says"] for x in desk("review_get", "luis", draft=draft.id)["broken"]]
    said = CARDS["article"]["avoid-vela-fee"]
    assert warned(FEE, answer="There is no fee with income of 1,500 € or more a month.") == [] and warned(PRICE, answer="7 € a month, or nothing in a month with income of 1,500 € or more.") == []
    only = warned(FEE, by_market=own(said, PT={"answer": "With monthly income of 1,100 € or more there is no fee."}))
    assert len(only) == 1 and only[0].startswith("In Portugal, ") and "either" not in only[0]


def test_linking_answers_the_suggestion_and_can_be_undone(db, desk):
    linked(desk, VELA, PERSON)
    linked(desk, PERSON, VELA)      # it is the same link
    assert desk("suggestion_topic", topic="choosing-account")["articles"] == {}
    assert not any("choosing-account" in [p["id"] for p in x["pieces"]] for x in desk("suggestion_list")["items"])
    desk("twin_remove", a=PERSON, b=VELA)
    assert desk("topic_pair", a=VELA, b=PERSON)["twin"] is None and desk("suggestion_topic", topic="choosing-account")["articles"]


def test_nobody_is_warned_any_more_after_unlinking(db, desk):
    linked(desk)
    publish(db, desk, FEE, answer="With monthly income of 1,800 € or more there is no fee.")
    assert stored(db, "twins", "avoid-vela-fee")
    desk("twin_remove", a="avoid-vela-fee", b="vela-price")
    assert stored(db, "twins", "avoid-vela-fee") is None


# ---- 6 and 7: how long it takes, and who waits

def test_the_whole_bank_takes_little_and_calls_no_model(db, published, monkeypatch):
    monkeypatch.setattr(agents, "provider", lambda *_: pytest.fail("a model was made"))
    db.run("delete from suggestion_run where release = %s", published[BANK])
    before = db.all("select mark, state, reason, by, at from suggestion where release = %s and state <> 'open'", published[BANK])
    db.run("delete from suggestion where release = %s", published[BANK])
    began = time.perf_counter()
    suggestions.compute(db, BANK, published[BANK])
    assert time.perf_counter() - began < 5
    for x in before:
        db.run("update suggestion set state = %s, reason = %s, by = %s, at = %s where release = %s and mark = %s", x["state"], x["reason"], x["by"], x["at"], published[BANK], x["mark"])


def test_publishing_does_not_wait_for_them(db, desk, monkeypatch):
    go, real = threading.Event(), suggesting.find
    monkeypatch.setattr(suggesting, "find", lambda *given: go.wait(20) and real(*given))
    try:
        release = decide(desk, sent(desk), "luis")["release"]
        assert drafts.active(db, BANK) == release and not suggestions.done(db, release)
        assert desk("suggestion_list") == {"state": "working", "release": release, "items": []} and desk("topic_map")["state"] == "working" and desk("topic_map")["rows"]
    finally:
        go.set()
    finish(db)
    assert desk("suggestion_list")["state"] == "ready"


def test_if_it_fails_it_says_so_and_can_be_tried_again(db, desk, monkeypatch, capsys):
    def fail(*_):
        raise RuntimeError("broken on purpose")
    with monkeypatch.context() as m:
        m.setattr(suggesting, "find", fail)
        release = decide(desk, sent(desk), "luis")["release"]
        finish(db)
        assert drafts.active(db, BANK) == release and desk("suggestion_list")["state"] == desk("topic_map")["state"] == "failed" and "broken on purpose" in capsys.readouterr().err
    assert desk("suggestion_list", again=True)["state"] == "working"
    finish(db)
    assert desk("suggestion_list")["state"] == "ready"


def test_two_at_once_write_them_once(db, desk, published):
    db.run("delete from suggestion_run where release = %s", published[SHOP])
    db.run("delete from suggestion where release = %s", published[SHOP])
    both = [threading.Thread(target=suggestions.compute, args=(db, SHOP, published[SHOP])) for _ in range(2)]
    for t in both:
        t.start()
    for t in both:
        t.join()
    n = db.one("select count(*) as n, count(distinct mark) as marks from suggestion where release = %s", published[SHOP])
    assert n["n"] == n["marks"] > 0


def test_the_last_test_of_the_topics_is_said(monkeypatch, desk):
    monkeypatch.setattr(suggestions, "confused", lambda *_: (collections.Counter({"choosing-account": 8}), collections.Counter({("choosing-account", "joint-accounts"): 3})))
    says = "In the last test, 3 of 8 phrases of “Brisa or Vela” opened “Joint accounts and authorised people”."
    x = next(x for x in desk("suggestion_list")["items"] if x["rule"] == "overlap")
    assert x["tested"] == [says] and x["affects"] == 5 and desk("topic_pair", a=VELA, b=PERSON)["tested"] == [says]
