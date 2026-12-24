"""The trial of the gap finder. The model's replies are prepared: this does not say how well a real one finds gaps."""
import json

import pytest
from scripted import Scripted
from test_bringing import GYM, LOOSE, Reader, gym, says  # noqa: F401
from test_finding import key  # noqa: F401

import evaluate
import gaps


class Finder(Scripted):
    """`says`: {form: what it answers, given what it was asked}."""

    def __init__(self, says):
        super().__init__()
        self.says = says

    async def stream(self, messages, tool_specs=None, system_prompt=None, **more):
        form = next(t["name"] for t in tool_specs if t["name"] in ("Gaps", "Answers", "Groups", "Questions"))
        given = json.loads(next(b["text"] for b in messages[0]["content"] if "text" in b))
        self.says["calls"].append((form, given, system_prompt))
        self.turns = [[(form, self.says[form](given))]]
        async for event in super().stream(messages, tool_specs, system_prompt, **more):
            yield event


def passage(given, words):
    return next((p["passage"] for d in given["documents"] for p in d["passages"] if words in p["text"]), 0)


def gap(given, words, question, **more):
    return {"kind": "half_rule", "passage": passage(given, words), "quote": words, "question": question, "missing": "a fact", "harm": "money", **more}


@pytest.fixture
def model(monkeypatch, key, tmp_path):  # noqa: F811
    replies = {"calls": [], "Gaps": lambda given: {"gaps": []}, "Answers": lambda given: {"answers": []}, "Groups": lambda given: {"groups": []},
               "Questions": lambda given: {"questions": [{"number": int(n), "question": f"¿{f['missing']}?"} for n, f in given["facts"].items()]}}
    monkeypatch.setattr(evaluate, "make_model", lambda model=None: Finder(replies))
    monkeypatch.setattr(gaps, "RUN", tmp_path / "gaps")
    return replies


@pytest.fixture
def folder(tmp_path):
    place = tmp_path / "docs"
    place.mkdir()
    (place / "a.md").write_text("# Leaving\n\nMembers give 15 days of notice.\n\nThe fee can be frozen for three months.\n", encoding="utf-8")
    (place / "b.md").write_text("# Desk\n\nTo freeze the fee, write to the front desk.\n\nPools are not offered.\n", encoding="utf-8")
    return place


def trial(db, folder, answers, said=None, company="zz-trial"):
    left = iter(answers)
    return gaps.Trial(db, company, [str(folder)], (said if said is not None else []).append, lambda _: next(left)).all()


def three(given):
    return {"gaps": [gap(given, "15 days of notice", "15 days before what?"), gap(given, "frozen for three months", "How do I freeze the fee?"), gap(given, "words that nobody wrote", "Invented?")]}


def answered(given):
    """The freezing is explained in the other document. For the notice it says that it is, with words that are not there."""
    return {"answers": [{"question": int(n), "verdict": "answers", **({"passage": passage(given, "write to the front desk"), "quote": "write to the front desk"} if "freeze" in q else {"passage": passage(given, "15 days"), "quote": "before the end of the month"})} for n, q in given["questions"].items()]}


def test_only_what_no_document_answers_is_asked(db, model, folder):
    model["Gaps"], model["Answers"], said = three, answered, []
    judged = trial(db, folder, ["", "yes", "1"], said)
    assert [(j["question"], j["verdict"]) for j in judged] == [("15 days before what?", "useful")]
    found = json.loads((gaps.RUN / "zz-trial" / "found.json").read_text())
    assert [g["question"] for g in found["answers"]] == ["How do I freeze the fee?"] and found["answers"][0]["near"][0]["document"] == "b.md"
    assert found["no_quote"] == 1      # a gap that rests on words that are not in the document
    assert any("nothing to compare with" in x for x in said)


def test_whoever_looks_for_the_answer_does_not_know_that_it_seems_to_be_missing(db, model, folder):
    model["Gaps"] = three
    trial(db, folder, ["", "yes", "1", "1"])
    asked = [(given, prompt) for form, given, prompt in model["calls"] if form == "Answers"]
    assert asked and all(set(given) == {"questions", "documents"} and "missing" not in str(prompt).lower() for given, prompt in asked)
    assert all({d["document"] for d in given["documents"]} == {"a.md", "b.md"} for given, _ in asked)


@pytest.mark.parametrize("ends", ["not_offered", "staff_only"])
def test_what_is_not_offered_or_not_told_is_not_asked(db, model, folder, ends):
    model["Gaps"] = lambda given: {"gaps": [gap(given, "The fee can be frozen", "Is there a pool?")]}
    model["Answers"] = lambda given: {"answers": [{"question": 1, "verdict": ends, "passage": passage(given, "Pools"), "quote": "Pools are not offered"}]}
    assert trial(db, folder, ["", "yes"]) == []


def test_a_document_with_customers_data_never_reaches_the_model(db, model, folder):
    (folder / "ticket.md").write_text("Ana López, ana.lopez@example.com, DNI 12345678Z, IBAN ES91 2100 0418 4502 0005 1332: how do I leave?\n", encoding="utf-8")
    said = []
    trial(db, folder, ["", "yes"], said)
    assert "ticket.md" in next(x for x in said if "customers' data" in x) and "12345678Z" not in str(model["calls"])


def test_it_goes_on_where_it_was_and_does_not_pay_twice(db, model, folder):
    model["Gaps"] = three
    with pytest.raises(StopIteration):      # it is stopped after judging one
        trial(db, folder, ["the price", "", "yes", "1"])
    calls = len(model["calls"])
    assert calls and [j["verdict"] for j in trial(db, folder, ["yes", "2"])].count("useful") == 1
    assert len(model["calls"]) == calls


def test_nothing_is_asked_without_a_yes(db, model, folder):
    assert trial(db, folder, ["", "no"]) is None and not model["calls"]


def test_it_is_compared_with_what_bring_had_found(gym, db, model, says, monkeypatch):  # noqa: F811
    monkeypatch.setattr(evaluate, "make_model", lambda model=None: Reader(says))
    gym(no_run=True)
    monkeypatch.setattr(evaluate, "make_model", lambda _=None: Finder(model))
    d = db.one("select id from draft where company = %s and origin = 'ai' limit 1", GYM)["id"]
    p = db.one("select p.id from passage p join source_version v on v.id = p.source_version join source s on s.id = v.source where s.company = %s and p.kind <> 'heading' limit 1", GYM)["id"]
    db.run("insert into evidence (draft, kind, card, field, sentence, text, passages, original) values (%s, 'article', 'how-to-leave', 'answer', 9, 'It is [Missing: before what].', %s, 'hay que avisar')", d, [p])
    model["Gaps"] = lambda given: {"gaps": [gap(given, "15 días", "¿15 días antes de qué?")] if passage(given, "15 días") else []}
    model["Groups"] = lambda given: {"groups": [[int(n) for n, q in given["questions"].items() if "antes de qué" in q or "before what" in q]]}
    said = []
    judged = trial(db, LOOSE, ["", "yes", *["1"] * 9], said, GYM)
    mine = [j for j in judged if j["of"] == "finder"]
    assert len(mine) == 1 and not mine[0]["new"]                 # bring.py had it already
    theirs = [j["question"] for j in judged if j["of"] == "bring"]
    assert "¿Tenéis piscina?" in theirs and "¿before what?" not in theirs      # the same question is not judged twice
    assert any("bring.py had already found all" in x for x in said)


def rows(useful=0, written=0, minor=0, new=True):
    return [{"of": "finder", "verdict": v, "new": new} for v, n in (("useful", useful), ("written", written), ("minor", minor)) for _ in range(n)]


@pytest.mark.parametrize("judged, compared, what", [
    (rows(14, 2, 4), True, "Build the finder"), (rows(14, 2, 4, new=False), True, "Do not build the finder"), (rows(14, 2, 4), False, "It finds useful gaps"),
    (rows(14, 3, 3), True, "Change the instructions"), (rows(13, 0, 7), True, "Change the instructions"), (rows(9, 0, 11), True, "Change the instructions"),
    (rows(8, 0, 12), True, "Do not build the finder"), ([], True, "Nothing to decide")])
def test_what_to_do_follows_from_the_figures_that_were_agreed(judged, compared, what):
    assert gaps.verdict(judged, compared)[0].startswith(what)


def test_not_all_of_one_document_nor_more_than_agreed():
    asked = [{"document": "a", "n": n} for n in range(30)] + [{"document": "b", "n": n} for n in range(2)]
    assert [g["document"] for g in gaps.chosen(asked)][:5] == ["a", "a", "a", "b", "b"] and len(gaps.chosen(asked)) == gaps.JUDGED
