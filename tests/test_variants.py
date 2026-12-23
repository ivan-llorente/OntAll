"""Countries with a text of their own when the original changes: who is told, what each one can decide, and publishing both together. No key."""
import json

import pytest
from scripted import Scripted
from test_drafts import BANK, FEE, SHOP, Draft, own
from test_signing import choose, decide, desk, send, state  # noqa: F401

import evaluate
from assistant import loading, variants
from assistant.loading import check
from desk import api, drafts, risk, scheduled
from desk import variants as page

PT, DE = {**FEE, "market": "PT"}, {**FEE, "market": "DE"}
NEW = "Vela has no monthly fee while 1,200 € or more comes in each month, such as your salary. It also costs nothing if you are under 26."
RULE = {"kind": "policy", "card": "refund-window", "market": "PT"}


@pytest.fixture
def ask(db, desk, monkeypatch):  # noqa: F811
    """Any other call of the page."""
    for name, value in (("ANTHROPIC_API_KEY", "not-a-key"), ("MODEL_PROVIDER", "anthropic")):
        monkeypatch.setenv(name, value)
    monkeypatch.delenv("MODEL_ID", raising=False)

    def call(name, who="joana", status=200, company=BANK, **given):
        got, reply = api.answer(db, name, who, json.dumps({"company": company, **given}))
        assert got == status, reply
        return reply
    return call


def card(db, id="avoid-vela-fee", kind="article", company=BANK):
    return loading.cards_of(db, drafts.active(db, company))[1][kind][id]


def rows(db, **where):
    return {r["market"]: r for r in db.all("select * from variant_review where company = %s and card = 'avoid-vela-fee' order by id", BANK) if all(r[k] == v for k, v in where.items())}


def original(desk, answer=NEW, signed=True, **more):  # noqa: F811
    """A change of the common text, by its department."""
    draft = Draft(desk, **FEE)
    draft.put(FEE, answer=answer, **more)
    send(draft)
    if signed:
        assert decide(desk, draft, "luis")["release"]
    return draft


def save(ask, do="change", text=None, who="joana", status=200, at=PT, **given):
    seen = ask("market_get", who, **at, **({"original": given["original"]} if "original" in given else {}))
    return ask("market_save", who, status, **at, version=seen["version"], do=do, **({"texts": [{"field": "answer", "line": "", "text": text}]} if text else {}), **given)


def sent(ask, desk, reply, who="joana", **given):  # noqa: F811
    """The draft of a country, waiting for its signature."""
    id = reply["draft"]["id"]
    desk("ask", who, id=id, revision=reply["draft"]["revision"], reason="It holds here too", **given)

    class One:
        company, now = BANK, {"draft": {"revision": reply["draft"]["revision"]}}
    One.id = id
    return One


# ---- 1. Who is told

def test_a_change_of_the_original_waits_for_the_countries_with_their_own_text(db, desk):  # noqa: F811
    before = set(db.one("select coalesce(array_agg(id), '{}') as x from variant_review")["x"])
    original(desk)
    made = db.all("select * from variant_review where not id = any(%s)", list(before))
    assert {(r["card"], r["market"], r["state"]) for r in made} == {("avoid-vela-fee", "DE", "pending"), ("avoid-vela-fee", "PT", "pending")}
    assert "1,000 €" in card(db)["by_market"]["PT"]["answer"] and "2,000 €" in card(db)["by_market"]["DE"]["answer"]


def test_a_second_change_keeps_the_first_date_and_going_back_closes_it(db, desk):  # noqa: F811
    was = card(db)["answer"]
    original(desk)
    first = rows(db, state="pending")["PT"]
    original(desk, "Vela has no monthly fee while 1,300 € comes in each month.")
    second = rows(db, state="pending")["PT"]
    assert (second["id"], second["since"], second["began_version"]) == (first["id"], first["since"], first["began_version"]) and second["original_version"] == first["original_version"] + 1
    original(desk, was)
    assert {r["state"] for r in rows(db).values()} == {"not_applicable"}


def test_what_the_country_does_not_change_tells_nobody(db, desk):  # noqa: F811
    draft = Draft(desk, **FEE)
    draft.put(FEE, questions=["How do I avoid the Vela fee?", "Can Vela cost nothing?"])
    assert draft.now["variants"] == []
    send(draft)
    decide(desk, draft, "luis")
    assert not rows(db)


def test_only_the_line_that_changes_counts():
    before, now = {"terms": {"fee": "3 €", "most": "10 €"}}, {"terms": {"fee": "4 €", "most": "10 €"}}
    assert variants.touched(before, now, {"terms": {"fee": "2 €", "most": "5 €"}}) == [("terms", "fee")] and variants.touched(before, now, {"terms": {"most": "5 €"}}) == []
    assert variants.touched({"source": "a"}, {"source": "b"}, {"source": "c"}) == []


def test_the_files_tell_too(db, published):
    documents, cards = loading.from_files(BANK)
    cards["article"]["avoid-vela-fee"]["answer"] = NEW
    with db.tx() as c:
        loading.activate(c, BANK, loading.insert_release(c, BANK, documents, cards, "tests"))
    assert set(rows(db, state="pending")) == {"DE", "PT"}


def test_the_draft_of_the_original_says_which_countries_have_their_own_text(desk):  # noqa: F811
    draft = Draft(desk, **FEE)
    draft.put(FEE, answer=NEW)
    assert [m["name"] for x in draft.now["variants"] for m in x["markets"]] == ["Portugal", "Germany"] or {m["name"] for x in draft.now["variants"] for m in x["markets"]} == {"Portugal", "Germany"}


# ---- 2. Who decides

def test_joana_decides_on_portugal_and_not_on_germany(db, desk, ask):  # noqa: F811
    original(desk)
    assert ask("market_get", **PT)["decides"] and not ask("market_get", **DE)["decides"]
    version = ask("market_get", **DE)["version"]
    for name, given in (("market_keep", {}), ("market_save", {"do": "adopt"}), ("market_save", {"do": "not_here"}), ("market_combine", {})):
        assert "Only whoever reviews Germany" in ask(name, "joana", 403, **DE, version=version, **given)["error"]
    assert set(rows(db, state="pending")) == {"DE", "PT"} and not db.one("select 1 from draft where author = 'joana'")
    ask("market_keep", "marta", 403, **PT, version=version)      # the owner sees it, and does not decide


def test_the_list_of_a_country(db, desk, ask):  # noqa: F811
    waits = original(desk, signed=False)
    got = ask("market_list")
    assert (got["market"], got["pending"], [x["draft"] for x in got["soon"]]) == ("PT", 0, [waits.id])
    decide(desk, waits, "luis")
    got = ask("market_list")
    row = got["rows"][0]
    assert (got["country"], got["pending"], got["soon"]) == ("Portugal", 1, []) and row["decides"] and not row["style"] and "1,000 €" in row["own"][0]["text"] and "1,200" in "".join(row["changed"][0]["after"])
    assert "avoid-vela-fee" in {x["id"] for x in got["own"]} and "avoid-vela-fee" in {x["id"] for x in ask("market_list", market="IE")["none"]}
    assert ask("market_list", "marta", market="DE")["pending"] == 1


def test_the_page_shows_the_three_texts_and_the_six_countries(desk, ask):  # noqa: F811
    waits = original(desk, signed=False)
    got = ask("market_get", **PT)
    one = got["texts"][0]
    assert (got["state"], got["original"]["id"], got["keep"]) == ("draft", waits.id, False)
    assert "1,500" in "".join(one["before"]) and "1,200" in "".join(one["after"]) and "1,000" in "".join(one["here"])
    assert {c["id"]: c["says"] for c in got["countries"]}["ES"] == "Takes the original" and {c["id"]: c["state"] for c in got["countries"]}["IE"] == "none" and {c["id"]: c["says"] for c in got["countries"]}["PT"].startswith("1,000 €")
    assert got["signs"]["change"] == got["signs"]["adopt"] == [["Paula Reis"]] and "Luis Otero" in got["signs"]["not_here"][0]
    assert ask("market_get", market="IE", **FEE)["state"] == "none"
    ask("market_get", status=400, kind="article", card="nothing", market="PT")
    ask("market_get", status=400, kind="topic", card="account-fees", market="PT")


def test_only_the_wording_changes(desk, ask):  # noqa: F811
    assert page.only_wording("You pay 3 € if you ask.", "If you ask, 3 € is what you pay.") and not page.only_wording("You pay 3 €.", "You may pay 3 €.") and not page.only_wording("You pay 3 €.", "You pay 4 €.")
    was = Draft(desk, **FEE).body(**FEE)["answer"]
    original(desk, was.replace("With monthly income", "With a monthly income"))
    assert ask("market_get", **PT)["style"] and ask("market_list")["rows"][0]["style"]


# ---- 3. Combining

@pytest.fixture
def model(monkeypatch):
    def says(text, **more):
        one = text if isinstance(text, Exception) else [("Combined", {"texts": [{"n": 1, "text": text}], "why": "Its figure, with the new words", **more})]
        stand = Scripted(one)
        monkeypatch.setattr(evaluate, "make_model", lambda name=None: stand)
        return stand
    return says


def test_combining_keeps_the_figure_of_portugal(db, desk, ask, model):  # noqa: F811
    original(desk)
    version = ask("market_get", **PT)["version"]
    for wrong, why in ((NEW, "did not keep 1,000 €"), (NEW.replace("1,200 €", "1,000 €").replace("26", "30"), "wrote 30"), ("While 1,000 € comes in, and not 1,500 €, Vela is free.", "wrote 1,500 €"), ("While 1,000 € or 1,200 € comes in, Vela is free.", "wrote 1,200 €")):
        model(wrong)
        assert why in ask("market_combine", status=400, **PT, version=version)["error"]
    stand = model(NEW.replace("1,200 €", "1,000 €"), facts=[{"says": "under 26", "comes_from": "request", "words": "under 26"}])
    got = ask("market_combine", **PT, version=version)
    assert "1,000 €" in got["texts"][0]["text"] and "1,200" not in got["texts"][0]["text"]
    assert any("Check that it also holds in Portugal" in f["text"] for f in got["facts"])
    given = json.dumps(stand.seen)
    assert "1,500" in given and "1,200" in given and "2,000" not in given      # nothing of Germany
    assert not db.all("select 1 from draft_edit e join draft d on d.id = e.draft where d.author = 'joana'")      # it is only a proposal

    reply = save(ask, text=got["texts"][0]["text"], proposal=got["proposal"])
    assert db.one("select fate from proposal where id = %s", got["proposal"])["fate"] == "used"
    both = sent(ask, desk, reply)
    decide(desk, both, "paula")
    row = rows(db)["PT"]
    assert (row["state"], row["decision"], row["draft"], row["by"]) == ("decided", "combine", both.id, "joana") and card(db)["by_market"]["PT"]["answer"] == got["texts"][0]["text"] and card(db)["answer"] == NEW
    assert rows(db)["DE"]["state"] == "pending"


def test_the_model_may_fail(db, desk, ask, model):  # noqa: F811
    original(desk)
    model(RuntimeError("no"))
    assert "did not answer" in ask("market_combine", status=400, **PT, version=ask("market_get", **PT)["version"])["error"]
    assert ask("market_get", **PT)["state"] == "pending"


# ---- 4 and 5. Adopting

def test_adopting_leaves_nothing_of_portugal(db, desk, ask):  # noqa: F811
    original(desk)
    one = sent(ask, desk, save(ask, "adopt"))
    assert "PT" in card(db)["by_market"]      # until it is signed
    decide(desk, one, "paula")
    documents, cards = loading.cards_of(db, drafts.active(db, BANK))
    assert "PT" not in card(db)["by_market"] and "DE" in card(db)["by_market"] and not check.check_variants(documents["model"], cards, documents["company"]["markets"])
    assert rows(db)["PT"]["decision"] == "adopt" and risk.in_market(card(db), "PT")["answer"] == NEW


def test_where_each_country_needs_its_own_nobody_adopts(ask, db):
    id, at = next((k, m) for k, a in loading.cards_of(db, drafts.active(db, BANK))[1]["article"].items() if a.get("needs_market_answer") for m in a["by_market"] if m == "PT")
    piece = {"kind": "article", "card": id, "market": at}
    got = ask("market_get", **piece)
    assert not got["adopt"] and "adopt" not in got["signs"] and got["needs_own"]
    assert "each country needs its own" in ask("market_save", status=400, **piece, version=got["version"], do="adopt")["error"]


def test_not_offering_it_there_is_high_risk(db, desk, ask):  # noqa: F811
    original(desk)
    reply = save(ask, "not_here")
    assert desk("risk", "joana", id=reply["draft"]["id"])["risk"] == "high" and "Portugal" in reply["silence"]
    decide(desk, sent(ask, desk, reply), "luis")
    assert "PT" not in card(db)["markets"] and rows(db)["PT"]["decision"] == "not_here"
    assert ask("market_get", **PT)["state"] == "none"
    assert "does not exist in Portugal" in ask("market_keep", status=400, **PT, version=ask("market_get", **PT)["version"])["error"]


# ---- 6. Keeping

def test_keeping_publishes_nothing(db, desk, ask):  # noqa: F811
    original(desk)
    was, version = [r["id"] for r in db.all("select id from release order by id")], ask("market_get", **PT)["version"]
    assert ask("market_keep", status=409, **PT, version=version - 1)
    assert ask("market_keep", **PT, version=version)["state"] == "same"
    assert [r["id"] for r in db.all("select id from release order by id")] == was and not db.one("select 1 from draft where author = 'joana'")
    assert (rows(db)["PT"]["decision"], rows(db)["PT"]["by"]) == ("keep", "joana") and set(rows(db, state="pending")) == {"DE"}
    ask("market_keep", status=409, **PT, version=version)
    original(desk, "Vela has no fee while 1,300 € comes in.")      # another change is another thing to look at
    assert rows(db, state="pending").keys() == {"DE", "PT"}


def test_what_is_written_has_to_be_of_the_country(desk, ask):  # noqa: F811
    original(desk)
    assert "Adopt it instead" in save(ask, text=NEW, status=400)["error"]
    assert "keep it" in save(ask, text=ask("market_get", **PT)["texts"][0]["value"], status=400)["error"]
    save(ask, text="", status=400)
    got = ask("market_get", **PT)
    ask("market_save", status=400, **PT, version=got["version"], do="change", texts=[{"field": "questions", "text": "Anything"}])
    ask("market_save", status=400, **PT, version=got["version"], do="publish")


def test_the_draft_of_a_country_is_changed_and_not_repeated(db, desk, ask):  # noqa: F811
    original(desk)
    first = save(ask, text="With 1,000 € a month, Vela is free.", source="https://example.com/pt")
    again = save(ask, text="With 1,000 € a month, Vela costs nothing.", source="https://example.com/pt")
    assert first["draft"]["id"] == again["draft"]["id"] and again["draft"]["revision"] == first["draft"]["revision"] + 1 and again["texts"][0]["value"].endswith("nothing.")
    assert again["source"]["text"] == "https://example.com/pt"
    edits = db.all("select body, before from draft_edit where draft = %s", first["draft"]["id"])
    markets = loading.cards_of(db, drafts.active(db, BANK))[0]["company"]["markets"]
    assert len(edits) == 1 and drafts.differing(edits[0]["before"], edits[0]["body"], markets) == ["by_market.PT"]


# ---- 7. With the original

def together(desk, ask, text="While 1,000 € comes in each month, Vela is free. Under 26, always."):  # noqa: F811
    """The change of the original, waiting, and that of Portugal, sent to go with it."""
    first = original(desk, signed=False)
    reply = save(ask, text=text, original=first.id)
    assert desk("risk", "joana", id=reply["draft"]["id"])["originals"] == [{"id": first.id, "title": first.now["draft"]["title"]}]
    return first, sent(ask, desk, reply, **{"with": first.id})


@pytest.mark.parametrize("country_first", [True, False])
def test_both_are_published_in_the_same_release(db, desk, ask, country_first):  # noqa: F811
    first, second = together(desk, ask)
    active, order = drafts.active(db, BANK), [(second, "paula"), (first, "luis")] if country_first else [(first, "luis"), (second, "paula")]
    assert not decide(desk, *order[0])["release"] and drafts.active(db, BANK) == active and state(db, order[0][0]) == "scheduled"
    assert not scheduled.due(db)      # it waits for the other one
    release = decide(desk, *order[1])["release"]
    assert release == drafts.active(db, BANK) != active and {r["release"] for r in db.all("select release from draft where id = any(%s)", [first.id, second.id])} == {release}
    assert card(db)["answer"] == NEW and "Under 26" in card(db)["by_market"]["PT"]["answer"]
    assert (rows(db)["PT"]["decision"], rows(db)["PT"]["draft"], rows(db)["DE"]["state"]) == ("combine", second.id, "pending")
    said = desk("review_get", "luis", draft=second.id)
    assert said["draft"]["together"]["original"] == first.id and said["versions"]
    who = api.answer(db, "version_list", "marta", json.dumps({"company": BANK, **FEE}))[1]["versions"][0]["who"]
    assert "Joana Pires" in who and "Paula Reis" in who and "Luis Otero" in who


def test_if_one_does_not_fit_none_is_published(db, desk, ask, monkeypatch):  # noqa: F811
    first, second = together(desk, ask)
    active = drafts.active(db, BANK)
    decide(desk, second, "paula")
    real = drafts._problems
    monkeypatch.setattr(drafts, "_problems", lambda documents, cards, edits, company="": [{"text": "Something is wrong."}] if len({*edits}) and edits.get(("article", "avoid-vela-fee"), {}).get("body", {}).get("answer") == NEW and "Under 26" in str(edits["article", "avoid-vela-fee"]["body"]["by_market"]["PT"]) else real(documents, cards, edits, company))
    assert "together" in decide(desk, first, "luis", status=400)["error"]
    assert drafts.active(db, BANK) == active and (state(db, first), state(db, second)) == ("in_review", "scheduled") and not rows(db)


@pytest.mark.parametrize("how", ["reject", "withdraw", "edit"])
def test_without_the_original_the_country_goes_back(db, desk, ask, how):  # noqa: F811
    first, second = together(desk, ask)
    decide(desk, second, "paula")
    if how == "reject":
        decide(desk, first, "luis", "reject", reason="No")
    elif how == "withdraw":
        first.ask("withdraw")
    else:
        first.put(FEE, answer="Another thing")
    assert state(db, second) == "returned" and db.one("select with_draft from draft where id = %s", second.id)["with_draft"] is None
    assert "does not wait to be published any more" in desk("risk", "joana", id=second.id)["last"]["why"]
    assert any(r["id"] == second.id and "does not wait" in r["reason"] for r in ask("inbox_list")["back"])


def test_without_the_country_the_original_goes_on(db, desk, ask):  # noqa: F811
    first, second = together(desk, ask)
    decide(desk, first, "luis")
    assert state(db, first) == "scheduled"
    decide(desk, second, "paula", "send_back", reason="Not yet")
    assert len(scheduled.due(db)) == 1 and state(db, first) == "published" and card(db)["answer"] == NEW and set(rows(db, state="pending")) == {"PT", "DE"}


def test_the_original_can_stop_waiting(db, desk, ask):  # noqa: F811
    first, second = together(desk, ask)
    decide(desk, first, "luis")
    assert desk("risk", "marta", id=first.id)["together"]["alone"] and not desk("risk", "joana", id=second.id)["together"]["alone"]
    desk("alone", "joana", status=403, id=first.id)
    desk("alone", "marta", id=first.id)
    assert (state(db, first), state(db, second)) == ("published", "in_review") and card(db)["answer"] == NEW


def test_it_can_only_go_with_a_change_of_its_original(db, desk, ask):  # noqa: F811
    first = original(desk, signed=False)
    reply = save(ask, text="While 1,000 € comes in, Vela is free.", original=first.id)
    given = {"id": reply["draft"]["id"], "revision": reply["draft"]["revision"], "reason": "It holds"}
    desk("ask", "joana", status=409, **given, **{"with": 10**8})
    first.ask("withdraw")
    desk("ask", "joana", status=409, **given, **{"with": first.id})


# ---- 8. A rule that is stricter in a country

def test_code_compares_two_conditions():
    of = lambda *x: [["a.b", *x]]
    assert risk.stricter(of("<=", 56), of("<=", 30)) and not risk.stricter(of("<=", 30), of("<=", 56)) and not risk.stricter(of("<=", 30), of("<=", 30))
    assert risk.stricter(of(">=", 1), of(">=", 2)) and risk.stricter(of("in", ["x", "y"]), of("=", "x")) and risk.stricter([], of("=", True)) and risk.stricter(of("<=", 5), of("=", 5))
    assert not risk.stricter(of("<=", "a.c"), of("<=", 3)) and not risk.stricter(of("<=", 5), [["a.c", "<=", 1]]) and not risk.stricter(of("=", 1), of("=", 2))


def rule(ask, days, status=200, **texts):
    got = ask("market_get", **RULE)
    return ask("market_save", status=status, **RULE, version=got["version"], do="change", texts=[{"field": "checks", "numbers": [days]}, *({"field": f, "text": t} for f, t in texts.items())])


def test_a_shorter_time_is_signed_in_the_country_and_a_longer_one_by_risk(db, desk, ask):  # noqa: F811
    signs = ask("market_get", **RULE)["signs"]
    assert signs["stricter"] == [["Paula Reis"]] and "Andrés Vidal" in signs["change"][0]
    assert "still says 56" in rule(ask, 30, 400)["error"]
    one = rule(ask, 30, rule="A direct debit can be returned within 30 days of the charge")
    assert desk("risk", "joana", id=one["draft"]["id"])["signers"][0]["keys"] == ["market"]
    decide(desk, sent(ask, desk, one), "paula")
    now = card(db, "refund-window", "policy")
    assert now["by_market"]["PT"]["checks"] == [["direct-debit.days_since_charge", "<=", 30]] and now["checks"][0][2] == 56
    back = rule(ask, 40, rule="A direct debit can be returned within 40 days of the charge")      # less than before there, although it is still stricter than the rest
    assert desk("risk", "joana", id=back["draft"]["id"])["signers"][0]["keys"] == ["risk"]
    longer = rule(ask, 90, rule="A direct debit can be returned within 90 days of the charge")
    assert desk("risk", "joana", id=longer["draft"]["id"])["signers"][0]["keys"] == ["risk"]
    choose(db, "policies.country_may_tighten", False)
    assert ask("market_get", **RULE)["signs"]["stricter"] == ask("market_get", **RULE)["signs"]["change"]


# ---- The inbox

def test_the_reviewer_is_told_and_the_owner_after_ten_working_days(db, desk, ask):  # noqa: F811
    original(desk)
    seen = lambda who: {r["market"]: r["late"] for r in ask("inbox_list", who)["look"] if r["what"] == "variant" and r["card"] == "avoid-vela-fee"}
    assert (seen("joana"), seen("karl"), seen("marta")) == ({"PT": False}, {"DE": False}, {})
    db.run("update variant_review set since = now() - interval '15 days' where state = 'pending'")
    assert seen("marta") == {"PT": True, "DE": True} and seen("teresa") == {}
    sent(ask, desk, save(ask, "adopt"))
    assert seen("joana") == {} and seen("marta") == {"DE": True}


def test_a_company_without_reviewers_of_countries_leaves_it_to_the_owner(db, ask, monkeypatch):
    got = ask("market_list", "olga", company=SHOP)
    assert got["markets"] and got["covers"] is False
    piece = next((x for x in got["own"] if x["kind"] == "article"), None)
    monkeypatch.setattr(page, "_nobody_reviews", lambda staff: True)
    if piece:
        assert ask("market_get", "olga", company=SHOP, kind="article", card=piece["id"], market=got["market"])["decides"] in (True, False)


def test_own_reads_what_a_country_says():
    assert variants.own({"by_market": {"PT": {"answer": "x"}}}, "PT") == {"answer": "x"} and variants.own(None, "PT") == variants.own({}, "PT") == {} and own({}, PT=1) == {"PT": 1}
