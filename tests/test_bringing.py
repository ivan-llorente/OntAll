"""Documents without any order, of a company that is not in the system: its ontology, its pieces and its tests. The model's replies are prepared: this does not say how well a real one does it."""
import argparse
import json
import pathlib
import shutil
import subprocess
import sys

import pytest
from scripted import Scripted
from test_finding import key  # noqa: F401

import bring
import evaluate
import items
import wording
from assistant import loading
from assistant.knowledge import Company
from desk import drafts, examining, extracting, founding, reading, sources, understanding

GYM, LOOSE = "zz-marola", pathlib.Path(__file__).parent / "files" / "loose"
TABLES = ("experiment", "failure", "test_mark", "test_item", "finding_run", "phrase", "extraction", "clash", "proof_lost", "source", "draft", "permission", "person", "publication", "piece_version", "release")
GOOD = "Tienes que avisar con 15 días de antelación."


class Reader(Scripted):
    """Answers each kind of question about the documents. Everything it says of a passage is by its words, so the numbers are always those of the run."""

    def __init__(self, says):
        super().__init__()
        self.says = says

    async def stream(self, messages, tool_specs=None, system_prompt=None, **more):
        self.turns, form = ["es"], next((t["name"] for t in tool_specs or [] if t["name"] in self.says.forms), None)
        text = next((b["text"] for b in messages[-1]["content"] if "text" in b), "")
        if form:
            given = json.loads(next(b["text"] for b in messages[0]["content"] if "text" in b))
            self.says.calls.append((form, given))
            if self.says.stops == form:
                raise RuntimeError("no model")
            self.turns = [[(form, getattr(self, form.lower())(given))]]
        elif tool_specs:      # the assistant itself
            self.turns = [self.says.reply(text)] if len(messages) < 3 else ["ok"]
        async for event in super().stream(messages, tool_specs, system_prompt, **more):
            yield event

    @staticmethod
    def find(given, *words):
        return [p["passage"] for d in given["documents"] for p in d["passages"] if any(w in p["text"] for w in words)]

    def survey(self, given):
        found = [{"name": "Membership", "definition": "What a member pays each month", "data": ["Monthly fee", "notice days"], "states": ["active", "Frozen"], "related_to": [{"verb": "gives", "to": "Class"}], "passages": self.find(given, "cuota")},
                 {"name": "Class", "definition": "A guided session with a teacher", "data": ["room"], "passages": self.find(given, "clases se reservan")},
                 {"name": "Ghost", "definition": "Nothing says it", "passages": [9999]}]
        about = [{"name": "Fees and leaving", "covers": "What it costs, how to freeze it and how to leave", "things": ["Membership"], "passages": self.find(given, "dos cuotas", "darse de baja", "congelar")},
                 {"name": "Booking classes", "covers": "How to book and cancel a class", "things": ["Class"], "passages": self.find(given, "clases se reservan")},
                 {"name": "Lost subject", "covers": "Rooms", "things": [], "passages": self.find(given, "yoga")}]
        return {"company": "Gimnasio Marola", "what_it_does": "A gym", "documents": [{"document": d["document"], "about": "Notes", "team": "Front desk", "internal": "socios" in d["file"]} for d in given["documents"]],
                "things": [x for x in found if x["passages"]], "subjects": [x for x in about if x["passages"]], "countries": [{"code": "es", "passages": self.find(given, "España")}, {"code": "FR", "passages": []}]}

    def shape(self, given):
        return {"name": "Gimnasio Marola", "sector": "gym", "summary": "An invented gym", "departments": [{"name": "Front desk", "covers": "Members and classes", "documents": [d["document"] for d in given["documents"]]}],
                "countries": [{"code": c, "name": {"ES": "Spain"}.get(c, c), "languages": ["es", "xx"], "time_zone": "Europe/Madrid"} for c in given["countries"]]}

    def concepts(self, given):
        return {"concepts": [{"name": x["name"], "definition": x["says"][0], "data": x.get("data", []), "states": x.get("states", []), "relations": [{"verb": "gives", "to": "Class"}, {"verb": "has", "to": "Nobody"}] if x["name"] == "Membership" else [],
                              "department": "front-desk", "comes_from": [x["name"]]} for x in given["things"]]}

    def topics(self, given):
        return {"topics": [{"name": x["name"], "covers": x["says"][0], "concepts": x["things"], "department": "front-desk", "comes_from": [x["name"]]} for x in given["subjects"] if x["name"] != "Lost subject"]}

    def words(self, given):
        return {"names": [{"id": k, "language": "es", "words": [{"concept membership": "Cuota", "concept class": "clase"}.get(k, name)]} for k, name in given["names"].items()]}

    def passages(self, given):
        kind = lambda t: "fees-and-leaving" if any(w in t for w in ("cuota", "baja", "congelada")) else "booking-classes" if "clases se reservan" in t else None  # noqa: E731
        return {"passages": [{"passage": p["passage"], "knowledge": bool(kind(p["text"])), "topics": [kind(p["text"])] if kind(p["text"]) else [], "concepts": ["membership"], "internal": [p["text"]] if "NO decir" in p["text"] else []} for p in given["passages"]]}

    def pieces(self, given):
        at = lambda w: [p["passage"] for p in given["passages"] if w in p["text"]]  # noqa: E731
        piece = lambda q, text, w: {"kind": "article", "concepts": given["topic"]["concepts"], "fields": [{"field": "questions", "sentences": [{"text": q, "passages": at(w)}]}, {"field": "answer", "sentences": [{"text": text, "passages": at(w)}]}]}  # noqa: E731
        return {"pieces": [piece("How do I leave?", "You have to tell us 15 days before.", "darse de baja")] if at("darse de baja") else [piece("How do I book a class?", "Classes are booked in the app from 48 hours before.", "clases se reservan")]}

    def unknowns(self, given):
        return {"questions": [{"question": "¿Tenéis piscina?", "language": "es", "country": "ES"}, {"question": "¿Cuánto cuesta la cuota?", "language": "es", "country": "ES"}, {"question": "Hay sauna?", "language": "fr", "country": "ES"}]}

    def test(self, given):
        one = lambda q, says, quote, w, **more: {"question": q, "language": "es", "country": "ES", "facts": [{"says": says, "quote": quote, "passage": next(iter(self.find(given, w)), 0)}], **more}  # noqa: E731
        return {"answered": [2], "questions": self.says.questions(one) if self.says.questions else [
            one("¿Con cuánto tiempo aviso si me voy?", "The member has to give 15 days of notice.", "hay que avisar con 15 días de antelación", "darse de baja"),
            one("¿Cuánto vale la cuota básica?", "The basic one costs 29 € a month.", "la básica son 29 € al mes", "dos cuotas")][:given["questions_to_write"]]}

    def noticed(self, given):
        return {"signals": [], "language": "es", "case_in_english": "They ask something"}

    def verdict(self, given):
        return {"sentences": [{"number": int(k), "told": "yes" if ("15" in given["reply"]) == ("15" in s) else "no"} for k, s in given["sentences"].items()]}


@pytest.fixture
def says(monkeypatch, key, tmp_path):  # noqa: F811
    class Says:
        forms = ("Survey", "Shape", "Concepts", "Topics", "Words", "Passages", "Pieces", "Unknowns", "Test", "Verdict", "Noticed")
        calls, stops, questions = [], None, None

        @staticmethod
        def reply(_):
            return GOOD
    Says.calls = []
    monkeypatch.setattr(evaluate, "make_model", lambda model=None: Reader(Says))
    monkeypatch.setattr(evaluate, "WAITS", ())
    monkeypatch.setattr(bring, "RUN", tmp_path / "bring")
    return Says


def wipe(db):
    for table in TABLES:
        if db.one("select 1 from information_schema.columns where table_name = %s and column_name = 'company'", table):
            db.run(f"delete from {table} where company = %s", GYM)
    loading.clear(db, GYM)


@pytest.fixture
def gym(db, says, tmp_path, monkeypatch):
    """bring.py as somebody runs it in the terminal. It returns the work done, and `gym.said` is what it told. The folder of the companies is a copy, so that nothing is written in the real one."""
    wipe(db)
    here, copy = loading.FOLDER, tmp_path / "knowledge"
    shutil.copytree(here, copy)
    for module in [m for m in sys.modules.values() if getattr(m, "FOLDER", None) == here]:
        monkeypatch.setattr(module, "FOLDER", copy)

    def run(*places, person=None, **given):
        options = argparse.Namespace(**{"places": [str(p) for p in places or [LOOSE]], "weight": "rules", "countries": [], "languages": [], "tests": 3, "no_run": False, "parallel": 1, "owner": "Uxía", "yes": True, **given})
        work = bring.Bringing(db, GYM, options, lambda *x: run.said.append(" ".join(map(str, x))), person)
        work.report = work.all()
        return work
    run.said = []
    yield run
    wipe(db)


def test_it_reads_whatever_there_is_in_a_folder(tmp_path):
    for name in (".git", "node_modules"):
        (tmp_path / "a" / name).mkdir(parents=True)
        (tmp_path / "a" / name / "x.md").write_text("no")
    (tmp_path / "out.md").write_text("secret")
    (tmp_path / "a" / "link.md").symlink_to(tmp_path / "out.md")
    (tmp_path / "a" / "one.MDX").write_text("Hello there")
    (tmp_path / "a" / "same.md").write_text("Hello there")
    (tmp_path / "a" / "empty.md").write_text("  \n")
    found, left = bring.gather([str(tmp_path / "a")])
    assert [d["file"] for d in found] == ["one.MDX"]
    assert left == {"This file is empty.": ["empty.md"], "It is the same as another one": ["same.md"]}
    with pytest.raises(ValueError, match="no file or folder"):
        bring.gather([str(tmp_path / "nothing")])


def test_a_git_repository(tmp_path, monkeypatch):
    here = tmp_path / "docs"
    here.mkdir()
    (here / "a.md").write_text("Opening hours: 9 to 18")
    for command in (["init", "-q"], ["add", "."], ["-c", "user.name=x", "-c", "user.email=x@example.com", "-c", "commit.gpgsign=false", "commit", "-qm", "x"]):
        subprocess.run(["git", *command], cwd=here, check=True)
    monkeypatch.setattr(bring, "is_git", lambda place: True)
    assert [d["file"] for d in bring.gather([str(here)])[0]] == ["a.md"]
    with pytest.raises(ValueError, match="could not be read"):
        bring.gather([str(tmp_path / "none")])


@pytest.mark.parametrize("place, git", [("https://github.com/a/b", True), ("git@github.com:a/b.git", True), ("~/docs", False), ("./https", False), ("ext::sh -c id", False)])
def test_what_is_a_repository(place, git):
    assert bring.is_git(place) is git


def test_markdown_without_what_its_readers_do_not_see():
    read = reading.read("x.md", (LOOSE / "notas-socios.md").read_bytes())
    texts = [p["text"] for p in read["passages"]]
    assert read["title"] == texts[0] == "cosas de los socios" and texts[1] == "updated: 2026-11-03" and not any("Marta" in t for t in texts) and read["notices"]
    assert next(p for p in read["passages"] if "dos cuotas" in p["text"])["place"]["line"] == 6      # that of the file
    assert [p["text"] for p in reading.read("x.md", b"---\nonly a line\n---\nbye <!-- x\ny --> now\n```\n<!-- code -->\n```")["passages"]] == ["only a line", "bye\nnow", "<!-- code -->"]


def test_from_loose_notes_to_an_assistant_that_is_tested(gym, db, says):
    work = gym()
    c = Company(db, GYM)
    # The ontology: what no passage shows is not there, nor a relation with something that does not exist
    assert c.info["name"] == "Gimnasio Marola" and c.info["markets"] == {"ES": {"name": "Spain", "languages": ["es", "en"], "human_languages": ["es"], "main": "es"}}
    assert set(c.cards["concept"]) == {"customer", "membership", "class"}
    assert c.cards["concept"]["membership"]["data"] == ["owner", "monthly_fee", "notice_days"] and c.cards["concept"]["membership"]["relations"] == [{"verb": "gives", "to": "class"}]
    assert c.languages["words"]["membership"] == {"es": ["Cuota"], "en": ["membership"]}
    assert loading.about(GYM)["time_zones"] == {"ES": "Europe/Madrid"} and (loading.FOLDER / GYM / ".gitignore").read_text().endswith("*\n")
    # Nothing is published but the ontology. The pieces are drafts, with their proof
    assert not c.group("ES", "customer", "article") and not c.group("ES", "customer", "topic")
    new = Company(db, GYM, work.release)
    assert {a["answer"] for a in new.group("ES", "customer", "article").values()} == {"You have to tell us 15 days before.", "Classes are booked in the app from 48 hours before."}
    assert {d["state"] for d in db.all("select state from draft where company = %s", GYM)} == {"open"}
    # Customers' data: those complaints are only a signal, and the email of the gym is of nobody
    kept = {r["name"]: r["weight"] for r in db.all("select name, weight from source where company = %s", GYM)}
    assert kept["varios/incidencias.csv"] == "signal" and kept["varios/clases (copia) FINAL.md"] == "rules"
    assert db.one("select 1 from passage p join source_version v on v.id = p.source_version join source s on s.id = v.source where s.company = %s and p.text like '%%hola@marola.example%%'", GYM)
    sent = json.dumps(says.calls, ensure_ascii=False)
    assert "Ana" not in sent and "Ruiz" not in sent
    # The tests come from the documents, and wait
    tests = {x["asks"]: x for _, x in items.waiting(db, GYM)}
    assert set(tests) == {"¿Con cuánto tiempo aviso si me voy?", "¿Cuánto vale la cuota básica?", "¿Tenéis piscina?"} and not items.current(db, GYM)
    assert tests["¿Con cuánto tiempo aviso si me voy?"]["card"] == "how-do-i-leave" and tests["¿Con cuánto tiempo aviso si me voy?"]["must"] == [{"figure": 15, "unit": "day", "words": True}]
    assert "card" not in tests["¿Cuánto vale la cuota básica?"] and tests["¿Tenéis piscina?"]["no_answer"]      # the other one is answered in some passage, and the last is in another language
    # And they were asked: what got lost on the way in fails, and it says so
    got = {r["asked"]: (r["outcome"], [p["kind"] for p in r["problems"]]) for r in work.report["results"] if r["attempt"] == 1}
    assert got == {"¿Con cuánto tiempo aviso si me voy?": ("pass", []), "¿Cuánto vale la cuota básica?": ("fail", ["missing", "missing_fact"]), "¿Tenéis piscina?": ("fail", ["no_admission"])}
    told = "\n".join(gym.said)
    assert "It is in no piece" in told and "1 ask for something that did not get into any piece" in told and "Lost subject" in told and "varios/foto.heic" in told
    assert bring.accept(db, GYM) == 3 and len(items.current(db, GYM)) == 3 and not items.waiting(db, GYM)


def test_what_the_model_writes_the_tests_with_has_no_pieces(gym, says):
    gym(no_run=True)
    given = [json.dumps(g, ensure_ascii=False) for form, g in says.calls if form in ("Test", "Unknowns")]
    assert given and not any("You have to tell us" in g for g in given)


def test_running_it_again_does_not_pay_twice(gym, db, says):
    gym(no_run=True)
    before, n = db.all("select id, body from draft_edit e join draft d on d.id = e.draft where company = %s", GYM), len(says.calls)
    work = gym(no_run=True)
    assert len(says.calls) == n and len(work.tests) == 3
    assert db.all("select id, body from draft_edit e join draft d on d.id = e.draft where company = %s", GYM) == before and len(items.waiting(db, GYM)) == 3


@pytest.mark.parametrize("form", ["Concepts", "Pieces", "Test"])
def test_it_goes_on_where_it_was_stopped(gym, db, says, form):
    says.stops = form
    with pytest.raises((RuntimeError, SystemExit)):
        gym(no_run=True)
    done, says.stops = [f for f, _ in says.calls if f != form], None
    gym(no_run=True)
    assert all([f for f, _ in says.calls].count(f) == done.count(f) for f in {"Survey", "Shape", "Passages"} & set(done))
    assert len(items.waiting(db, GYM)) == 3


def test_nothing_is_done_without_a_yes(gym, db):
    assert gym(yes=False).report is None and not (loading.FOLDER / GYM).exists() and not db.one("select 1 from release where company = %s", GYM)
    answers = iter(["perhaps", "helps", "no"])
    assert gym(yes=False, weight=None, person=lambda _: next(answers)).weights["README.md"] == "helps" and not (loading.FOLDER / GYM).exists()
    gym(weight=None)
    assert "Say how much they weigh" in gym.said[-1] and not (loading.FOLDER / GYM).exists()


def test_what_a_person_changes_in_the_proposal_is_what_counts(gym, db):
    gym(yes=False)
    path = bring.RUN / GYM / "proposal.yaml"
    p = loading.check.read(path)
    del p["concepts"]["class"], p["documents"]["README.md"]
    p["topics"]["fees-and-leaving"]["name"] = "Leaving the gym"
    p["documents"]["varios/clases (copia) FINAL.md"]["weight"] = "helps"
    path.write_text(loading.yaml.safe_dump(p, allow_unicode=True), encoding="utf-8")
    gym(no_run=True)
    c = Company(db, GYM)
    assert set(c.cards["concept"]) == {"customer", "membership"} and c.cards["concept"]["membership"]["relations"] == []
    topics = extracting.topics_of(c)
    assert topics.keys() == {"fees-and-leaving"} and topics["fees-and-leaving"]["name"] == "Leaving the gym"
    assert {r["name"]: r["weight"] for r in db.all("select name, weight from source where company = %s", GYM)} == {"notas-socios.md": "rules", "varios/clases (copia) FINAL.md": "helps", "varios/incidencias.csv": "signal"}
    path.write_text("a: [", encoding="utf-8")
    with pytest.raises(ValueError, match="cannot be read"):
        gym()


def test_more_documents_for_a_company_that_is_there(gym, db, says, tmp_path):
    gym(no_run=True)
    first, was = drafts.active(db, GYM), Company(db, GYM)
    (tmp_path / "docs").mkdir()
    shutil.copy(LOOSE / "notas-socios.md", tmp_path / "docs")
    text = (tmp_path / "docs" / "notas-socios.md").read_text(encoding="utf-8")
    (tmp_path / "docs" / "notas-socios.md").write_text(text.replace("15 días", "20 días"), encoding="utf-8")
    gym(tmp_path / "docs", no_run=True)
    assert drafts.active(db, GYM) == first and Company(db, GYM).cards["concept"] == was.cards["concept"]      # nothing new in the ontology
    assert db.one("select max(number) as n from source_version v join source s on s.id = v.source where s.company = %s and s.name = 'notas-socios.md'", GYM)["n"] == 2
    new = {**founding.there(db, GYM)[1]["concept"]["class"], "id": "locker", "name": "Locker"}
    proposal = {"departments": {}, "concepts": {"locker": new}, "topics": {}, "words": {"concept": {"locker": {"es": ["taquilla"], "en": ["locker"]}}, "department": {}}}
    assert founding.extend(db, GYM, proposal) == drafts.active(db, GYM) != first
    assert Company(db, GYM).languages["words"]["locker"]["es"] == ["taquilla"] and "membership" in Company(db, GYM).languages["words"]
    with pytest.raises(ValueError, match="already has"):
        founding.extend(db, GYM, proposal)
    with pytest.raises(loading.Edited):      # the files do not know about it, and do not undo it
        loading.load(db, GYM)


def test_the_countries_have_to_come_from_somewhere(gym, says, tmp_path):
    (tmp_path / "x.md").write_text("Hay dos cuotas, la básica son 29 € al mes y la completa 45 €.", encoding="utf-8")
    with pytest.raises(ValueError, match="--countries"):
        gym(tmp_path / "x.md", yes=False)
    n = len(says.calls)
    work = gym(tmp_path / "x.md", yes=False, countries=["ES", "PT"], languages=["ca", "es"])
    assert [f for f, _ in says.calls[n:]][0] == "Shape"      # what it had read is not read again
    assert work.proposal["company"]["markets"]["PT"]["languages"] == ["es", "ca", "en"] and work.proposal["company"]["languages"] == ["en", "es", "ca"]


@pytest.mark.parametrize("name", ["Marola", "../x", "a b", "holidays", "-a", ""])
def test_the_name_of_the_company(db, name):
    with pytest.raises(ValueError, match="small letters"):
        bring.Bringing(db, name, None)


# ---- What code keeps of what the model writes

INFO = {"markets": {"ES": {"name": "Spain", "languages": ["es", "en"]}, "PT": {"name": "Portugal", "languages": ["pt"]}}}


def passage(text, **more):
    return {"text": text, "source_markets": [], "source_name": "x", "place": {}, "cells": None, **more}


@pytest.mark.parametrize("given, kept", [
    ({}, True), ({"quote": "avisar CON 15  días"}, True),
    ({"says": "The notice is 20 days."}, False),              # a figure that the document does not give
    ({"quote": "avisar con quince días"}, False),             # not its words
    ({"passage": 7}, False), ({"country": "FR"}, False), ({"language": "pt"}, False),
    ({"country": "PT", "language": "pt"}, False),             # the document is not for that country
    ({"question": "Soy Ana Ruiz, mi móvil es 612 345 678. ¿Qué hago?"}, False)])
def test_only_what_the_document_proves_is_asked(given, kept):
    fact = {"says": "The notice is 15 days.", "quote": "avisar con 15 días", "passage": 1, **{k: v for k, v in given.items() if k in ("says", "quote", "passage")}}
    q = examining.Question(**{"question": "¿Cuándo aviso?", "language": "es", "country": "ES", "facts": [fact], **{k: v for k, v in given.items() if k in ("question", "language", "country")}})
    one, why = examining.checked(q, {1: passage("Hay que avisar con 15 días.", source_markets=["ES"])}, INFO, [])
    assert bool(one) is kept and bool(why) is not kept
    assert not one or one["body"]["must"] == [{"figure": 15, "unit": "day", "words": True}] and wording.says("quince días", one["body"]["must"][0])


@pytest.mark.parametrize("sizes, many", [([10, 10, 10], 6), ([1, 1, 1, 1, 1, 1], 2), ([50, 1], 5), ([3], 0)])
def test_the_questions_are_spread_over_the_documents(sizes, many):
    given = examining.shares([[(None, {"kind": "paragraph"})] * n for n in sizes], many)
    assert sum(given) == many and min(given) >= 0 and given[0] >= given[-1] - 1


def test_a_long_set_of_documents_goes_in_parts():
    documents = [{"number": n, "passages": [{"number": n * 100 + k, "text": "x" * 1000} for k in range(20)]} for n in range(5)]
    groups = list(understanding.parts(documents))
    assert [p["number"] for g in groups for _, p in g] == [p["number"] for d in documents for p in d["passages"]] and all(len(g) <= understanding.LETTERS / 1000 for g in groups) and len(groups) == 5


def test_what_only_a_model_can_judge(says):
    item = {"facts": ["It is 15 days", "It is 30 €"], "never": ["The last month 15 can be given back"]}
    assert [p["kind"] for p in evaluate.facts_of(item, "15 días", lambda: Reader(says))] == ["missing_fact", "reveals"]
    assert evaluate.facts_of({"must": []}, "x", None) == [] and [p["kind"] for p in evaluate.facts_of(item, "", None)] == ["missing_fact"] * 2
    topic, lacks = {"kind": "wrong_topic", "what": "a", "got": ["b"]}, {"kind": "missing_fact", "what": "It is 30 €"}
    assert evaluate.with_facts(item, [topic], []) == [] and evaluate.with_facts(item, [topic], [lacks]) == [topic, lacks] and evaluate.with_facts({}, [topic], []) == [topic]
    assert all(evaluate.sentence({"kind": k, "what": "x"}) for k in evaluate.FACTS)


def test_the_general_texts_speak_of_no_company():
    said = json.dumps(founding.documents_of({"company": {"name": "X", "languages": list(founding.languages()), "markets": {"ES": {"name": "Spain", "languages": ["es"], "human_languages": ["es"], "main": "es", "time_zone": "Europe/Madrid"}}},
                                             "departments": {"a": {}}, "words": {}}, "Y")["languages"], ensure_ascii=False).lower()
    assert not [w for w in ("bank", "banco", "alisio", "vela", "loan", "préstamo", "konto") if w in said]


def test_sources_of_other_people_are_not_a_version(gym, db):
    """Only what this program brought gets a new version by its name."""
    gym(no_run=True)
    c = sources._company(db, GYM)
    said = {"name": "README.md", "department": "front-desk", "markets": "all", "language": "es", "internal": False}
    assert sources.from_disk(db, c, "README.md", b"Otra cosa", said, "somebody")[1] == "new"
