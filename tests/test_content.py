"""Reading the content from the console: lists, topics, articles, other pieces and search. No key."""
import json

import pytest

from assistant import knowledge, loading
from assistant.knowledge import Company
from desk import api, content, people
from desk.errors import Mistake, NotAllowed

BANK, SHOP = "banco-de-pruebas", "tienda-marejada"
PERMISSION = {"departments": [], "markets": [], "kinds": [], "languages": []}


def person(*permissions, active=True):
    return people.Person(BANK, "ann", "Ann", active, None, None, tuple({**PERMISSION, "key": "owner", **p} for p in permissions))


NURIA = person({"departments": ["savings"]})


@pytest.fixture
def ask(companies):
    """The functions behind the API, on releases of the tests' own."""
    calls = {name: getattr(content, name) for name in ("tree", "topic", "article", "card", "search")}
    return lambda name, company=BANK, who=NURIA, **given: calls[name](companies[company], who, given)


@pytest.fixture
def variant(db):
    """A release of the bank with some cards changed, that is deleted at the end."""
    made = []

    def build(change):
        documents, cards = loading.from_files(BANK)
        change(cards)
        made.append(loading.build(db, BANK, documents, cards, "tests"))
        return Company(db, BANK, made[-1])
    yield build
    db.run("delete from release where id = any(%s)", made)


def names(group):
    return [i["id"] for i in group["items"]]


def plain(parts):
    return "".join(parts)


# ---- The lists

def test_the_figures_match_the_cards(ask):
    cards, found = loading.from_files(BANK)[1], ask("tree")
    assert (found["articles"], found["topics"]) == (len(cards["article"]), len(cards["topic"])) == (510, 55)
    assert {k["id"]: k["total"] for k in found["kinds"]} == {k: len(cards[k]) for k in content.KINDS}
    counted = {}
    for d in found["departments"]:
        assert d["articles"] == sum(a["_dep"] == d["id"] for a in cards["article"].values())
        counted |= {i["id"]: i["articles"] for i in ask("tree", department=d["id"])["items"]}
    assert counted == {t: sum(a["topic"] == t for a in cards["article"].values()) for t in cards["topic"]}
    for id, n in counted.items():
        assert ask("topic", topic=id)["total"] == n


def test_which_departments_come_open(ask):
    opened = lambda **given: [d["id"] for d in ask("tree", **given)["departments"] if "open" in d]  # noqa: E731
    assert opened() == ["savings"] and opened(who=person({"departments": ["accounts", "savings"]})) == ["accounts", "savings"]
    assert opened(who=person({})) == ["accounts"] and opened(who=person({"departments": ["gone"]})) == ["accounts"]
    assert ask("tree", at={"kind": "article", "id": "avoid-vela-fee"})["at"] == "account-fees" and opened(at={"kind": "article", "id": "avoid-vela-fee"}) == ["accounts"]
    assert ask("tree", at={"kind": "article", "id": "nothing"})["at"] is None and opened(kind="product", at={"kind": "product", "id": "faro"}) == ["cards"]


def test_long_lists_come_a_page_at_a_time(ask, monkeypatch):
    monkeypatch.setattr(content, "IN_TREE", 4)
    monkeypatch.setattr(content, "IN_TOPIC", 5)
    pages = [[t["id"] for t in ask("tree", department="accounts", page=n)["items"]] for n in range(4)]
    topics = [k for k, t in loading.from_files(BANK)[1]["topic"].items() if t["_dep"] == "accounts"]
    assert sum(pages, []) == topics and pages[3] == []
    here = next(d["open"] for d in ask("tree", at={"kind": "topic", "id": topics[9]})["departments"] if "open" in d)
    assert here["page"] == 2 and topics[9] in names(here)
    pages = [ask("topic", topic="gota-basics", page=n)["articles"] for n in range(5)]
    assert [len(p) for p in pages] == [5, 5, 5, 3, 0] and len({a["id"] for p in pages for a in p}) == 18


# ---- A topic and an article

def test_the_map_text_and_the_json_are_the_real_ones(ask, companies):
    c = companies[BANK]
    for market in c.info["markets"]:
        lines, exist = c.map(market, "customer").splitlines(), c.group(market, "customer", "topic")
        for topic in {"savings-safety", "account-fees", *exist}:
            sees = ask("topic", topic=topic, market=market)["sees"]
            assert sees["market"] == market and sees["exists"] == (topic in exist)
            if sees["exists"]:
                assert sees["line"] in lines and json.loads(sees["opens"]) == json.loads(json.dumps(c.topic(market, "customer", topic), default=str))


def test_a_company_with_too_many_topics_to_list_says_so(db, companies, monkeypatch):
    monkeypatch.setattr(knowledge, "INDEX_LIMIT", 10)
    sees, _ = content.what_it_sees(Company(db, BANK, companies[BANK].release), "savings-safety", "ES")
    assert sees["exists"] and not sees["listed"] and sees["line"] is None


def test_an_article_that_changes_with_the_country(ask):
    found = ask("article", article="avoid-vela-fee")
    assert {c["id"]: c["state"] for c in found["by_country"]} == {"ES": "same", "FR": "same", "IT": "same", "DE": "own", "PT": "own", "IE": "none"}
    answers = {c["id"]: c.get("answer") for c in found["by_country"]}
    assert "2,000 €" in answers["DE"] and "1,000 €" in answers["PT"] and answers["ES"] is answers["IE"] is None
    a = found["article"]
    assert sorted(a["common_in"]) == ["France", "Italy", "Spain"] and (a["reviewed"], a["sources"], a["topic"]["id"]) == ("2026-11-20", [], "account-fees")
    assert ask("article", article="avoid-vela-fee", who=person({"markets": ["PT"]}))["sees"]["market"] == "PT"       # begins with the person's country
    assert ask("article", article="avoid-vela-fee", who=person({"markets": ["IE"]}))["sees"]["market"] != "IE"       # unless the article does not exist there


def test_a_common_answer_that_no_country_uses_is_not_shown_as_the_answer(ask):
    found = ask("article", article="tax-on-interest")
    assert found["article"]["common_in"] == [] and {c["state"] for c in found["by_country"]} == {"own"} and all(c["sources"] for c in found["by_country"])
    row = next(a for a in ask("topic", topic="savings-tax")["articles"] if a["id"] == "tax-on-interest")
    assert row["answer"] is None and len(row["own"]) == 6
    assert ask("search", words="tax-on-interest")["articles"]["items"][0]["text"] is None


def test_what_opens_with_a_topic(ask, companies):
    found, ties = companies[BANK].topic("IT", "customer", "account-fees"), ask("topic", topic="account-fees", market="IT")["opens_with"]
    assert ties
    for kind, plural in (("product", "products"), ("reason", "reasons"), ("policy", "policies"), ("action", "actions")):
        assert [x["id"] for x in ties.get(kind, [])] == list(found.get(plural, {}))
        assert all(ask("card", kind=kind, id=x["id"])["card"]["title"] == x["name"] for x in ties.get(kind, []))


# ---- The other kinds

def test_every_piece_opens_with_its_fields_and_its_links_lead_somewhere(ask, companies):
    for company in (BANK, SHOP):
        model, cards = companies[company].model, loading.from_files(company)[1]
        for kind in content.KINDS:
            for id, card in cards[kind].items():
                found = ask("card", company, kind=kind, id=id)
                shown = {f["name"].lower().replace(" ", "_") for f in found["card"]["fields"]}
                assert shown == (card.keys() & model["types"][kind]["fields"].keys()) - {"name"}, id
                for link in (x for f in found["card"]["fields"] + [f for c in found["by_country"] for f in c.get("fields", [])] for x in f.get("links", [])):
                    assert link["id"] in cards[link["kind"]] and ask("card", company, kind=link["kind"], id=link["id"])


def test_what_is_internal_says_so(ask):
    cards = loading.from_files(BANK)[1]
    label = lambda kind, id: ask("card", kind=kind, id=id)["card"]["internal"]  # noqa: E731
    assert all(label(kind, id) for kind in ("procedure", "escalation") for id in cards[kind])
    assert label("action", next(k for k, a in cards["action"].items() if a.get("only") == "agent")) and not label("action", "change-limit") and not label("product", "faro")
    for kind in ("concept", "reason"):
        for id, card in cards[kind].items():
            fields = {f["name"]: f for f in ask("card", kind=kind, id=id)["card"]["fields"]}
            assert {n for n, f in fields.items() if f["internal"]} == {n.replace("_", " ").capitalize() for n in ("internal", "internal_data") if n in card}
            if "internal_data" in card:      # not also in a field without the label
                assert not set(card["internal_data"]) & set(fields["Data"]["lines"])


def test_a_piece_that_changes_with_the_country(ask):
    found = {c["id"]: c for c in ask("card", kind="product", id="faro")["by_country"]}
    assert (found["IE"]["state"], found["ES"]["state"], found["DE"]["state"]) == ("none", "same", "own")
    assert {"name": "Terms", "internal": False, "lines": ["fee: 50 € a year"]} in found["DE"]["fields"]


# ---- Search

@pytest.mark.parametrize("words", ["fails", "FAILS", "guarantee", "What happens to my money if the bank fails?", "deposits guaranteed", "  guarant  "])
def test_the_same_article_by_a_word_its_id_or_its_question(ask, words):
    found = ask("search", words=words)["articles"]
    assert "guarantee" in names(found) and (words != "guarantee" or names(found)[0] == "guarantee")


def test_the_words_found_are_marked(ask):
    hit = next(i for i in ask("search", words="fails")["articles"]["items"] if i["id"] == "guarantee")
    assert hit["name"][1] == "fails" and plain(hit["name"]) == "What happens to my money if the bank fails?" and plain(hit["text"]).startswith("Under EU rules")


def test_a_loose_letter_does_not_find_every_word_that_begins_with_it(ask):
    assert ask("search", words="<b>%")["articles"]["total"] == 0


def test_topics_and_the_other_kinds_are_found(ask):
    others = lambda words, kind: names(next(o for o in ask("search", words=words)["others"] if o["kind"] == kind))  # noqa: E731
    assert names(ask("search", words="investing")["topics"]) == ["savings-safety"]
    assert "faro" in others("faro", "product") and others("repeated-decline", "procedure")[0] == "repeated-decline"


def test_search_in_a_country_only_looks_at_what_applies_there(ask):
    there = lambda words, market=None: ask("search", words=words, market=market)["articles"]  # noqa: E731
    income = "income 2,000 Brisa"
    assert names(there(income, "DE")) == names(there(income)) == ["avoid-vela-fee"] and names(there(income, "ES")) == names(there(income, "IE")) == []
    german, everywhere = there(income, "DE")["items"][0], there(income)["items"][0]
    assert "2,000 €" in plain(german["text"]) and german["own"] == {}
    assert "1,500 €" in plain(everywhere["text"]) and "2,000 €" in plain(everywhere["own"]["DE"])
    assert "avoid-vela-fee" in names(there("avoid-vela-fee", "ES")) and "avoid-vela-fee" not in names(there("avoid-vela-fee", "IE"))


def test_search_in_a_department(ask):
    everywhere, savings = ask("search", words="money")["articles"], ask("search", words="money", department="savings")["articles"]
    assert 0 < savings["total"] < everywhere["total"] and len(everywhere["items"]) == content.IN_SEARCH
    assert ask("search", words="guarantee", department="cards")["topics"]["total"] == 0


@pytest.mark.parametrize("words", ["'", '"', "%", "_", "\\", "a' or 1=1 --", "fails'; drop table card; --", "<b>fails</b>", "<script>alert(1)</script>", ":*", "a & | ! <-> b", "()", "\0", "fails\0",
                                   "\x02fails\x03", "the", "what is it", "ñ", "中文", "😀", "x" * 5000, "fails " * 2000, "1,000", "2.6", "-1", "//", "http://x.y/z?a=b", "a@b.c"])
def test_odd_words_find_or_do_not_find_but_never_fail(ask, words):
    for company in (BANK, SHOP):
        found = ask("search", company, words=words)
        assert found["topics"]["total"] >= 0 and len(found["words"]) <= 200


def test_text_that_looks_like_html_arrives_whole_and_as_text(variant):
    text = "Write <b>zanfona</b> & <script>alert(1)</script> if x < 3."
    c = variant(lambda cards: cards["article"]["guarantee"].update(answer=text))
    found = content.search(c, NURIA, {"words": "zanfona"})["articles"]["items"][0]
    assert plain(found["text"]) == text and found["text"][1] == "zanfona"


def test_the_words_of_the_second_question_show_that_question(variant):
    c = variant(lambda cards: cards["article"]["guarantee"]["questions"].append("Is there a zanfona?"))
    assert plain(content.search(c, NURIA, {"words": "zanfona"})["articles"]["items"][0]["name"]) == "Is there a zanfona?"
    assert content.topic(c, NURIA, {"topic": "savings-safety"})["articles"][0]["questions"] == ["What happens to my money if the bank fails?", "Is there a zanfona?"]


# ---- The shop, which has no topics

def test_the_shop_shows_the_topics_made_from_its_concepts(ask, companies):
    found = ask("tree", SHOP)
    assert (found["made"], found["topics"], found["articles"]) == (True, 3, 2) and not ask("tree")["made"]
    items = [i for d in found["departments"] for i in ask("tree", SHOP, department=d["id"])["items"]]
    assert {i["id"]: i["articles"] for i in items} == {"customer": 0, "order": 1, "return": 1}
    page = ask("topic", SHOP, topic="return", market="ES")
    assert page["topic"]["made"] and [a["id"] for a in page["articles"]] == ["when-refunded"] and page["sees"]["line"] in companies[SHOP].map("ES", "customer").splitlines()
    assert ask("article", SHOP, article="when-refunded")["article"]["topic"] == {"id": "return", "name": "Return", "made": True}
    assert ask("tree", SHOP, at={"kind": "article", "id": "when-refunded"})["at"] == "return"
    assert all("return" in names(ask("search", SHOP, words="money back", market=m)["topics"]) for m in (None, "PT"))


# ---- Who, and what the page sends

@pytest.mark.parametrize("name, given", [
    ("topic", {}), ("topic", {"topic": 3}), ("topic", {"topic": "nothing"}), ("topic", {"topic": "a\0"}), ("topic", {"topic": "savings-safety", "market": "XX"}),
    ("topic", {"topic": "savings-safety", "page": -1}), ("topic", {"topic": "savings-safety", "page": "1"}), ("topic", {"topic": "savings-safety", "page": True}),
    ("article", {"article": "savings-safety"}), ("article", {"article": ["guarantee"]}), ("card", {"kind": "product"}), ("card", {"kind": "article", "id": "guarantee"}),
    ("card", {"id": "faro"}), ("card", {"kind": "person", "id": "marta"}), ("tree", {"kind": "article"}), ("tree", {"department": "nothing"}), ("tree", {"at": "x"}), ("tree", {"at": {}}),
    ("search", {}), ("search", {"words": "  "}), ("search", {"words": 3}), ("search", {"words": "x", "department": "x"})])
def test_calls_that_make_no_sense_are_the_persons_mistake(ask, name, given):
    with pytest.raises(Mistake):
        ask(name, **given)


def test_a_piece_of_another_company_is_not_found(ask):
    for name, given in (("article", {"article": "guarantee"}), ("card", {"kind": "product", "id": "faro"}), ("topic", {"topic": "savings-safety"})):
        with pytest.raises(Mistake):
            ask(name, SHOP, **given)


def test_the_calls_need_a_person_and_say_which_release(db, published):
    for name in content.CALLS:
        assert api.answer(db, name, None, json.dumps({"company": BANK})) == (403, {"error": "Pick who you are first."})
        for who in (person(), person({}, active=False)):
            with pytest.raises(NotAllowed):
                content.CALLS[name](db, BANK, who, {})
    release = lambda: content.CALLS["content_tree"](db, SHOP, person({}), {})["release"]  # noqa: E731
    assert release() == published[SHOP]
    assert loading.load(db, SHOP, "tests", replace=True) == release() != published[SHOP]       # so the page notices that there is a newer one
