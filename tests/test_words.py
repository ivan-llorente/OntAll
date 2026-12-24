"""The words of customers and the fixed texts: who changes them, who signs, what is known of each language and what reaches customers. No real model is called."""
import json

import pytest
import yaml
from scripted import Scripted
from test_drafts import BANK, SHOP
from test_testing import FEES, Model, add, until
from test_signing import dated

import evaluate
from assistant import loading, texts
from assistant.chat import Conversation, start
from assistant.knowledge import Company
from assistant.loading import check
from assistant.systems import Systems
from desk import api, drafts, full_check, runs, testing

HANDOVER, EMERGENCY = "approved_texts.handover", "approved_texts.emergency"
SPOKEN = "Pásote con {department}. Xa teñen o que me contaches."


@pytest.fixture
def desk(db, published, monkeypatch):
    """What the page can ask, as anybody of the staff. At the end everything is as it was. The drafts need no test, except where it is tested."""
    ready, on = testing.ready, {"test": False}
    monkeypatch.setattr(testing, "ready", lambda db, draft: ready(db, draft) if on["test"] else {"ok": True, "state": "tested", "reasons": []})
    monkeypatch.setattr(full_check, "ready", lambda *_: {"ok": True, "state": "ok", "reasons": []})
    last = {t: db.one(f"select coalesce(max(id), 0) as n from {t}")["n"] for t in ("draft", "text_review", "text_question")}
    release = db.one("select max(id) as id from release")["id"]

    def ask(name, /, who="marta", company=BANK, status=200, **given):
        got, reply = api.answer(db, name, who, json.dumps({"company": company, **dated(db, name, given)}))
        assert got == status, reply
        return reply
    ask.needs_test = lambda: on.update(test=True)
    yield ask
    for t in ("text_review", "text_question"):
        db.run(f"delete from {t} where id > %s", last[t])
    db.run("delete from conversation where release > %s", release)
    db.run("update release set active = false where draft > %s", last["draft"])
    db.run("delete from release where draft > %s", last["draft"])
    db.run("delete from draft where id > %s", last["draft"])


def put(desk, who, path, value, status=200, company=BANK, **given):
    return desk("words_put", who, company, status, path=path, value=value, **given)


def send(desk, who, draft, company=BANK, status=200):
    return desk("draft_ask", who, company, status, id=draft, revision=desk("draft_get", who, company, id=draft)["draft"]["revision"], reason="It is how it is said")


def decide(desk, who, draft, company=BANK, status=200, decision="approve", **given):
    return desk("review_decide", who, company, status, draft=draft, decision=decision, revision=desk("draft_get", who, company, id=draft)["draft"]["revision"], **given)


def publish(desk, who, path, value, signer, company=BANK):
    draft = put(desk, who, path, value, company=company)["draft"]
    send(desk, who, draft, company)
    decide(desk, signer, draft, company)
    return draft


def of(desk, text, language, company=BANK):
    return next(x for x in desk("words_text", company=company, text=text)["languages"] if x["id"] == language)


def words(desk, concept, language):
    return next(c for c in desk("words_list")["concepts"] if c["id"] == concept)["words"][language]


# ---- 1. A new word changes only its concept, and says who else has it

def test_a_word_only_changes_the_line_of_its_concept(db, desk, published):
    draft = put(desk, "marta", "words.account.ca", ["compte", "conte corrent"])["draft"]
    release = drafts.release_for(db, draft)
    for market in ("ES", "PT"):
        a, b = (Company(db, BANK, x).map(market, "customer").splitlines() for x in (published[BANK], release))
        changed = [(x, y) for x, y in zip(a, b, strict=True) if x != y]
        assert len(changed) == 1 and changed[0][0].startswith("- account:") and "conte corrent" in changed[0][1] and "conte corrent" not in changed[0][0]
        shown = desk("draft_get", id=draft)["piece"]["maps"][0]      # the page says the same, without the products of each country
        assert changed[0][0].startswith(shown["before"]) and changed[0][1].startswith(shown["after"])
    assert words(desk, "account", "ca") == ["compte"] and drafts.active(db, BANK) == published[BANK]


def test_the_word_of_another_concept_is_said(desk):
    said = desk("words_check", path="words.account.ca", value=["compte", "Targeta"])
    assert said["also"] == ["«Targeta» is already in «Card»."] and said["wrong"] is None and "Targeta" in said["after"] and "Targeta" not in said["before"]


def test_a_misspelled_word_stays_as_customers_write_it(desk):
    assert put(desk, "marta", "words.account.es", ["cuenta", "  quenta  ", "Quenta"])["value"] == ["cuenta", "quenta"]


@pytest.mark.parametrize("value, says", [([], "at least one word"), (["x" * 61], "60 letters"), (["a, b"], "by itself"), ([f"w{n}" for n in range(31)], "30 words"), ("compte", "did not understand")])
def test_words_that_cannot_be_saved(desk, value, says):
    assert says in put(desk, "marta", "words.account.ca", value, 400)["error"]


# ---- 2. The blanks

@pytest.mark.parametrize("value, says", [("Pásote cunha persoa.", "It lacks {department}"), ("Pásote con {department} por {action}.", "{action} is not one of its blanks"),
                                         ("Pásote con {department} {.", "loose { or }"), ("", "It cannot be empty"), ("{department}" + "x" * 1000, "too long")])
def test_a_text_without_its_blanks_is_not_saved(db, desk, value, says):
    assert says in put(desk, "uxia", f"{HANDOVER}.gl", value, 400)["error"]
    assert not db.one("select 1 from draft_edit where kind = 'document' and by = 'uxia'") and says in desk("words_check", "uxia", path=f"{HANDOVER}.gl", value=value)["wrong"]


def test_a_new_original_cannot_have_other_blanks(desk):
    assert "It lacks {department}" in put(desk, "alba", f"{HANDOVER}.en", "I'm passing you to somebody.", 400)["error"]
    assert "not in what customers" not in put(desk, "alba", "approved_texts.nothing.en", "x", 400)["error"]


# ---- 3 and 6. The original changes: the others say so, and customers go on with what was signed

def test_a_new_original_leaves_the_others_out_of_date(db, desk, published):
    before = {x["id"]: x["text"] for x in desk("words_text", text=HANDOVER)["languages"]}
    draft = put(desk, "alba", f"{HANDOVER}.en", "Now {department} goes on with you.")["draft"]
    send(desk, "alba", draft)
    assert desk("review_get", "diego", draft=draft)["risk"] == "high" and {x["state"] for x in desk("words_text", text=HANDOVER)["languages"]} == {"original", "ai"}
    talking = start(Systems(db, Company(db, BANK)), "lucia")
    result = decide(desk, "diego", draft)
    assert {"Andrés Vidal", "Birgit Sommer"} & set(result["told"]) and [v["id"] for v in result["versions"]] == [f"{HANDOVER}.en"]
    now = {x["id"]: x for x in desk("words_text", text=HANDOVER)["languages"]}
    assert now["en"]["text"].startswith("Now ") and {x["state"] for k, x in now.items() if k != "en"} == {"changed"} and len(now) == 9
    assert {k: x["text"] for k, x in now.items() if k != "en"} == {k: x for k, x in before.items() if k != "en"}
    # a conversation that was open keeps its texts, and a new one has the new ones
    for key, said in ((talking, before["en"]), (start(Systems(db, Company(db, BANK)), "lucia"), now["en"]["text"])):
        with Conversation(db, key, Scripted()) as c:
            assert c.systems.company.languages["approved_texts"]["handover"]["en"] == said
    # going back leaves them as they were
    with db.tx() as c:
        loading.activate(c, BANK, published[BANK], "restored")
    assert {x["state"] for x in desk("words_text", text=HANDOVER)["languages"]} == {"original", "ai"}


def test_well_said_counts_until_the_text_or_the_original_changes(desk):
    x = of(desk, HANDOVER, "gl")
    given = {"path": f"{HANDOVER}.gl", "said": x["text"], "original": of(desk, HANDOVER, "en")["text"]}
    desk("words_say", "uxia", **given)
    assert (of(desk, HANDOVER, "gl")["state"], of(desk, HANDOVER, "gl")["by"], of(desk, HANDOVER, "es")["state"]) == ("reviewed", "Uxía Castro", "ai")
    assert HANDOVER not in [t["id"] for t in desk("words_review", "uxia", language="gl")["left"]]
    assert "has changed" in desk("words_say", "uxia", status=409, **{**given, "said": "Outra cousa"})["error"]
    publish(desk, "alba", f"{HANDOVER}.en", "Now {department} goes on with you.", "diego")
    assert of(desk, HANDOVER, "gl")["state"] == "changed"


# ---- 4. Each reviewer, their language

def test_a_reviewer_only_has_their_language(db, desk):
    eu, en = of(desk, HANDOVER, "eu")["text"], of(desk, HANDOVER, "en")["text"]
    desk("words_say", "uxia", status=403, path=f"{HANDOVER}.eu", said=eu, original=en)
    put(desk, "uxia", f"{HANDOVER}.eu", "{department} taldeak.", 403)
    put(desk, "uxia", f"{HANDOVER}.en", "To {department}.", 403)
    put(desk, "uxia", "words.account.gl", ["conta", "conta corrente"], 403)
    draft = put(desk, "alba", f"{HANDOVER}.eu", "{department} taldeak jarraituko du.")["draft"]
    send(desk, "alba", draft)
    decide(desk, "uxia", draft, status=403)
    seen = desk("review_get", "diego", draft=draft)
    assert seen["unreviewed"] and seen["risk"] == "medium"
    decide(desk, "diego", draft)
    now = of(desk, HANDOVER, "eu")
    assert (now["state"], now["by"]) == ("signed", "Diego Lara")


def test_a_reviewer_signs_what_another_person_wrote(desk):
    draft = put(desk, "alba", f"{HANDOVER}.gl", SPOKEN)["draft"]
    assert [(s["keys"], s["who"]) for s in desk("draft_risk", "alba", id=draft)["signers"]] == [(["language_reviewer"], ["Uxía Castro"])]
    send(desk, "alba", draft)
    assert [r["id"] for r in desk("inbox_list", "uxia")["sign"]] == [draft] and [r["id"] for r in desk("inbox_list", "uxia", market="ES", kind="document")["sign"]] == [draft]
    decide(desk, "diego", draft, status=403)
    assert "Diego Lara" in desk("review_get", "uxia", draft=draft)["if_edited"]      # with Uxía as an author, an owner signs
    decide(desk, "uxia", draft)
    assert (of(desk, HANDOVER, "gl")["state"], of(desk, HANDOVER, "gl")["by"], of(desk, HANDOVER, "gl")["text"]) == ("reviewed", "Uxía Castro", SPOKEN)


def test_what_a_reviewer_writes_is_reviewed_when_an_owner_signs_it(desk):
    draft = put(desk, "uxia", f"{HANDOVER}.gl", SPOKEN)["draft"]
    risk = desk("draft_risk", "uxia", id=draft)
    assert risk["ask"] and not risk["unreviewed"] and [s["keys"] for s in risk["signers"]] == [["owner"]]
    send(desk, "uxia", draft)
    decide(desk, "uxia", draft, status=403)
    decide(desk, "diego", draft)
    assert (of(desk, HANDOVER, "gl")["state"], of(desk, HANDOVER, "gl")["by"]) == ("reviewed", "Uxía Castro")


def test_whoever_cannot_propose_cannot_write(desk):
    for who in ("andres", "rui-a", "elena"):
        shown = desk("words_text", who, text=HANDOVER)
        may = next(x["write"] for x in shown["languages"] if x["id"] == "es")
        put(desk, who, f"{HANDOVER}.es", "Te paso con {department}.", 200 if may else 403)
        assert may == (who == "elena")


# ---- The risk, and what goes in each draft

def test_the_risk_of_each_thing(desk):
    def risk(who, path, value):
        r = desk("draft_risk", who, id=put(desk, who, path, value)["draft"])
        return r["risk"], [s["keys"] for s in r["signers"]]
    assert risk("marta", "words.account.ca", ["compte", "llibreta"]) == ("low", [["owner"]])
    assert risk("alba", f"{HANDOVER}.eu", "{department} taldeak.") == ("medium", [["owner"]])
    assert risk("alba", f"{HANDOVER}.en", "To {department}.") == ("high", [["owner"]])
    assert risk("alba", f"{EMERGENCY}.gl", "Chama ao 112 agora.") == ("high", [["owner"]])


def test_what_the_same_people_sign_goes_together(db, desk):
    a = put(desk, "alba", f"{HANDOVER}.gl", SPOKEN)["draft"]
    b = put(desk, "alba", "approved_texts.verify.gl", "Antes teño que saber quen es.")["draft"]
    others = {put(desk, "alba", f"{HANDOVER}.eu", "{department} taldeak.")["draft"], put(desk, "alba", f"{HANDOVER}.en", "To {department}.")["draft"],
              put(desk, "alba", f"{EMERGENCY}.gl", "Chama ao 112.")["draft"], put(desk, "alba", "words.account.gl", ["conta", "libreta"])["draft"]}
    assert a == b and len(others | {a}) == 5 and put(desk, "diego", f"{HANDOVER}.gl", "Agora {department}.")["draft"] not in others | {a}
    assert len(desk("draft_get", "alba", id=a)["piece"]["changes"]) == 2
    # one goes back, and then the other: nothing is left
    now = desk("draft_get", "alba", id=a)["draft"]["revision"]
    assert [c["field"] for c in desk("draft_undo", "alba", id=a, revision=now, kind="document", card="languages", field=f"{HANDOVER}.gl")["piece"]["changes"]] == ["approved_texts.verify.gl"]
    assert put(desk, "alba", "approved_texts.verify.gl", of(desk, "approved_texts.verify", "gl")["text"])["draft"] is None
    assert not db.one("select 1 from draft_edit where draft = %s", a)


def test_a_piece_does_not_go_in_a_draft_of_texts(desk):
    draft = put(desk, "marta", "words.account.ca", ["compte", "llibreta"])["draft"]
    page = desk("draft_get", id=draft, page={"kind": "article", "card": "avoid-vela-fee"})
    wrong = desk("draft_put", status=400, id=draft, revision=page["draft"]["revision"], kind="article", card="avoid-vela-fee", body={**page["piece"]["body"], "answer": "Ask us."})
    assert "another" in wrong["error"]


def test_two_people_and_two_windows(desk):
    was = words(desk, "account", "ca")
    put(desk, "marta", "words.account.ca", [*was, "llibreta"], was=was)
    clash = put(desk, "marta", "words.account.ca", [*was, "cc"], 409, was=was)
    assert clash["now"]["value"] == [*was, "llibreta"] and put(desk, "luis", "words.account.ca", [*was, "cc"], was=was)["draft"]
    assert {d["by"] for d in next(c for c in desk("words_list")["concepts"] if c["id"] == "account")["drafts"]["ca"]} == {"Marta Ríos", "Luis Otero"}


def test_the_published_text_changes_while_a_draft_is_open(desk):
    mine = put(desk, "alba", f"{HANDOVER}.eu", "{department} taldeak.")["draft"]
    publish(desk, "diego", f"{HANDOVER}.eu", "Orain {department}.", "alba")
    page = desk("draft_get", "alba", id=mine)
    assert page["piece"]["moved"]["differences"][0]["published"] == "Orain {department}." and any("has changed since you began" in x for x in page["left"])
    page = desk("draft_settle", "alba", id=mine, revision=page["draft"]["revision"], kind="document", card="languages", keep="mine")
    assert not page["piece"]["moved"] and page["left"] == [] and page["piece"]["changes"][0]["field"] == f"{HANDOVER}.eu"


# ---- What is left to review, and what is not understood

def test_the_emergency_comes_first_and_is_used_all_the_same(db, desk):
    page = desk("words_review", "uxia", language="gl")
    assert page["left"][0]["id"] == EMERGENCY and page["left"][0]["state"] == "ai" and page["may"] and not desk("words_review", "alba", language="gl")["may"]
    assert Company(db, BANK).languages["approved_texts"]["emergency"]["gl"] == page["left"][0]["text"]
    publish(desk, "alba", "approved_texts.verify.en", "I need to know who you are.", "diego")
    assert [(x["id"], x["state"]) for x in desk("words_review", "uxia", language="gl")["left"][:2]] == [(EMERGENCY, "ai"), ("approved_texts.verify", "changed")]


def test_a_question_goes_to_whoever_looks_after_the_original(desk):
    path = f"{HANDOVER}.gl"
    assert desk("words_ask", "uxia", path=path, note="Who has it?")["department"] == "Customer Care"
    desk("words_ask", "uxia", status=400, path=path, note="Again")
    desk("words_ask", "alba", status=403, path=path, note="I do not know Galician")
    row, = (r for r in desk("inbox_list", "alba")["look"] if r["what"] == "question")
    assert row["note"] == "Who has it?" and not [r for r in desk("inbox_list", "marta")["look"] if r["what"] == "question"]
    desk("inbox_nothing", "marta", status=409, what="question", question=row["question"], reason="It is not mine")
    desk("inbox_nothing", "alba", what="question", question=row["question"], reason="The team of the department")
    assert not [r for r in desk("inbox_list", "alba")["look"] if r["what"] == "question"]
    asked = next(x for x in desk("words_review", "uxia", language="gl")["left"] if x["id"] == HANDOVER)["asked"]
    assert asked == {"note": "Who has it?", "answer": "The team of the department", "answered_by": "Alba Rey"}


def test_a_question_ends_when_the_original_changes(desk):
    desk("words_ask", "uxia", path=f"{HANDOVER}.gl", note="Who has it?")
    publish(desk, "alba", f"{HANDOVER}.en", "Now {department} goes on with you.", "diego")
    assert not [r for r in desk("inbox_list", "alba")["look"] if r["what"] == "question"]


# ---- 5. The files, and the versions

def test_what_is_exported_has_the_texts_and_gives_the_same(db, desk, tmp_path):
    publish(desk, "marta", "words.account.ca", ["compte", "llibreta"], "luis")
    publish(desk, "alba", f"{HANDOVER}.gl", SPOKEN, "uxia")
    loading.export(db, BANK, tmp_path / BANK)
    said = yaml.safe_load((tmp_path / BANK / "languages.yaml").read_text(encoding="utf-8"))
    was = check.read(loading.FOLDER / BANK / "languages.yaml")
    assert said["words"]["account"]["ca"] == ["compte", "llibreta"] and said["approved_texts"]["handover"]["gl"] == SPOKEN
    assert texts.applied(was, {"words.account.ca": ["compte", "llibreta"], f"{HANDOVER}.gl": SPOKEN}) == said and list(said) == list(was)


def test_the_files_do_not_undo_a_text_without_saying_it(db, desk):
    publish(desk, "marta", "words.account.ca", ["compte", "llibreta"], "luis")
    with pytest.raises(loading.Edited, match=r"words\.account\.ca"):
        loading.load(db, BANK)


def test_a_text_has_versions_and_goes_back(desk):
    path = f"{HANDOVER}.gl"
    first = of(desk, HANDOVER, "gl")["text"]
    draft = publish(desk, "alba", path, SPOKEN, "uxia")
    all_ = desk("version_list", "alba", kind="document", card=path)["versions"]
    assert [(v["version"], v["in_use"], v["draft"]) for v in all_] == [(2, True, draft), (1, False, None)] and all_[1]["back"] and all_[0]["what"] == ["The text"]
    assert desk("version_compare", kind="document", card=path, **{"from": 1, "to": 2})["countries"] == []
    back = desk("version_restore", "alba", kind="document", card=path, version=1)
    assert desk("draft_get", "alba", id=back["id"])["piece"]["body"] == {path: first}
    last = desk("history_list")["publications"][0]
    assert last["pieces"] == 1 and desk("history_pieces", publication=last["id"])["pieces"][0]["name"] == "Handover, in Galician"


def test_the_record_says_who_did_it(db, desk):
    last = db.one("select coalesce(max(id), 0) as n from record")["n"]
    desk("words_say", "uxia", path=f"{HANDOVER}.gl", said=of(desk, HANDOVER, "gl")["text"], original=of(desk, HANDOVER, "en")["text"])
    desk("words_ask", "uxia", path="approved_texts.verify.gl", note="What?")
    put(desk, "marta", "words.account.ca", ["compte", "cc"])
    assert [(r["person"], r["what"]) for r in db.all("select person, what from record where id > %s order by id", last)] == [
        ("uxia", "reviewed a text"), ("uxia", "did not understand an original"), ("marta", "opened a draft"), ("marta", "changed a draft")]


# ---- 7. The test of the draft

def test_the_phrases_of_the_concept_are_asked_again(db, desk, monkeypatch):
    desk.needs_test()
    model, last = Model(), {t: db.one(f"select coalesce(max(id), 0) as n from {t}")["n"] for t in ("phrase", "finding_run")}
    for name, value in (("ANTHROPIC_API_KEY", "not-a-key"), ("MODEL_PROVIDER", "anthropic")):
        monkeypatch.setenv(name, value)
    monkeypatch.setattr(evaluate, "make_model", model.make)
    monkeypatch.setattr(evaluate, "WAITS", (0,))
    before = [r["id"] for r in db.all("select id from phrase where state <> 'removed'")]
    states = db.all("select id, state from phrase")
    db.run("update phrase set state = 'removed'")
    try:
        add(desk, "quant costa la llibreta", language="ca")
        draft = put(desk, "marta", "words.account.ca", ["compte", "llibreta"])["draft"]
        assert "The draft has not been tested." in desk("draft_risk", id=draft)["left"]
        plan = desk("draft_test_get", id=draft)["plan"]
        assert plan["phrases"] == 1 and FEES in json.dumps(plan)
        model.is_new, model.opens = (lambda system, said: "llibreta" in system), (lambda phrase, new: [FEES] if new else [])
        desk("draft_test", id=draft, revision=1)
        until(lambda: not runs.busy())
        found = desk("draft_test_get", id=draft)["versions"][-1]["result"]["found"]
        assert found["better"] == 1 and model.count("quant costa la llibreta", True) and model.count("quant costa la llibreta", False)
        assert "The draft has not been tested." not in desk("draft_risk", id=draft)["left"]
        # a fixed text opens no topic: there is nothing to ask
        text = put(desk, "alba", f"{HANDOVER}.gl", SPOKEN)["draft"]
        assert desk("draft_risk", "alba", id=text)["left"] == []
    finally:
        runs.stop()
        until(lambda: not runs.busy())
        db.run("delete from draft where id = %s", draft)      # with its tests
        db.run("delete from finding_run where id > %s", last["finding_run"])
        db.run("delete from phrase where id > %s", last["phrase"])
        for r in states:
            if r["id"] in before:
                db.run("update phrase set state = %s where id = %s", r["state"], r["id"])


# ---- Any company

def test_the_shop_has_its_own(desk):
    page = desk("words_texts", "olga", SHOP)
    assert page["texts"] and page["reviews"] == [] and not desk("words_review", "olga", SHOP, language=next(x for x in page["languages"] if x != page["original"]))["may"]
    text = next(t for t in page["texts"] if t["id"] == HANDOVER)
    language = next(x for x in text["states"] if x != page["original"])
    draft = put(desk, "olga", f"{HANDOVER}.{language}", "→ {department}", company=SHOP)["draft"]
    assert desk("draft_risk", "olga", SHOP, id=draft)["unreviewed"]


def test_the_addresses_lead_to_the_texts():
    for company in loading.companies():
        languages = check.read(loading.FOLDER / company / "languages.yaml")
        flat = texts.flat(languages)
        assert texts.applied(languages, flat) == languages and texts.applied(languages, {"approved_texts.gone.en": "x"}) == languages
        assert all(texts.split(a)[1] in languages["languages"] for a in flat)
