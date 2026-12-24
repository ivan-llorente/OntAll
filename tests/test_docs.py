"""The documentation: that nothing of what there is lacks its page, and that what the pages say of the code is still so. It needs neither the database nor a model."""
import datetime
import json
import pathlib
import re
import subprocess
import sys

import pytest

import docs
import reference


@pytest.fixture
def folder(tmp_path, monkeypatch):
    """A copy of docs/ to write in."""
    for f in docs.FOLDER.rglob("*"):
        if f.is_file():
            to = tmp_path / f.relative_to(docs.FOLDER)
            to.parent.mkdir(parents=True, exist_ok=True)
            to.write_bytes(f.read_bytes())
    monkeypatch.setattr(docs, "FOLDER", tmp_path)
    return tmp_path


def change(file, before, after):
    text = file.read_text(encoding="utf-8")
    assert before in text
    file.write_text(text.replace(before, after, 1), encoding="utf-8")


def test_the_documentation_is_up_to_date():
    """If this fails, it says which page to write or to correct. docs/guides/document-a-change.md explains how."""
    assert docs.problems() == []


@pytest.mark.parametrize("kind", [k for k in docs.COVERS])
def test_what_is_new_in_the_code_needs_its_page(monkeypatch, kind):
    now = docs.known()
    monkeypatch.setattr(docs, "known", lambda: {**now, kind: now[kind] | {"something-new"}})
    assert [x for x in docs.problems() if x.startswith(f"Nothing documents something-new ({kind})")]


def test_what_is_gone_from_the_code_leaves_its_page(monkeypatch):
    now = docs.known()
    monkeypatch.setattr(docs, "known", lambda: {**now, "calls": now["calls"] - {"desk/inbox_list"}})
    assert docs.problems() == ["docs/screens/inbox.md: there is no desk/inbox_list (calls) any more"]


@pytest.mark.parametrize("before, after, says", [
    ("stay for 30<!--", "stay for 60<!--", "desk.inbox.KEPT is 30"),
    ("desk.inbox.KEPT", "desk.inbox.LOST", "there is no desk.inbox.LOST"),
    ("| **Nothing to change** <!-- inbox.nothing -->", "| Close it <!-- inbox.nothing -->", None),
    ("| **Create a draft**", "| **Make a draft**", "nothing in the web is called “Make a draft”"),
    ("(cases.md)", "(case.md)", "the link to case.md leads nowhere"),
    ("(../processes/change-an-answer.md)", "(../processes/change-an-answer.md#nowhere)", "has no heading for #nowhere"),
    ("## States and messages", "## States", "its headings have to be"),
    ("Customers notice none of this.", "Customers <b>notice</b> none of this.", "does not show this"),
    ("Customers notice none of this.", "  - Customers notice none of this.", "does not show this"),
    ("Customers notice none of this.", "It is in /home/somebody/docs.", "a path of somebody's computer"),
    ("<!-- inbox.next -->", "<!-- inbox.nothing -->", "inbox.nothing is marked twice"),
    ('code: ["web/app/(staff)/inbox/page.tsx"', "code: [web/app/tray.tsx", "names web/app/tray.tsx, which does not exist")])
def test_what_is_wrong_in_a_page_is_found(folder, before, after, says):
    change(folder / "screens" / "inbox.md", before, after)
    found = docs.problems()
    assert any(says in x for x in found) if says else found == []


def test_a_button_without_its_explanation_is_found(folder):
    page = folder / "screens" / "inbox.md"
    page.write_text(page.read_text(encoding="utf-8").replace("**Create a draft**", "It"), encoding="utf-8")
    assert [x for x in docs.problems() if "it does not explain the button “Create a draft”, of web/app/(staff)/inbox/look.tsx" in x]


def test_a_page_that_is_written_leaves_the_list(folder):
    change(folder / "pending.yaml", "\npages: {}", "\npages:\n  screens/inbox: {title: Inbox}")
    assert "docs/screens/inbox.md is written: take it out of docs/pending.yaml" in docs.problems()


def test_a_page_that_nobody_can_find(folder):
    change(folder / "contents.yaml", "  - shift\n", "")
    assert "screens/shift is not in docs/contents.yaml, so nobody can find it" in docs.problems()


@pytest.mark.parametrize("text, real, right", [("for 30", 30, True), ("in 2024, 30", 30, True), ("4,000", 4000, True), ("for 1", datetime.timedelta(hours=1), True), ("60", datetime.timedelta(hours=1), True), ("two", 2, False), ("29", 30, False)])
def test_figures(text, real, right):
    assert docs.says(text, real) is right


def test_the_index_has_all_that_the_contents_need():
    index = json.loads(json.dumps(docs.index()))
    pages = {p["path"]: p for s in index["sections"] for g in s["groups"] for p in g["pages"]}
    assert {p["path"] for p in index["alone"]} == {"start", "glossary"}
    assert "Review the next one" in pages["screens/inbox"]["labels"] and pages["screens/inbox"]["headings"][0] == {"id": "in-short", "text": "In short"}
    lacks = [p for p in pages.values() if p.get("pending")]
    assert len(lacks) == len(docs.pending()["pages"]) and all(p["title"] for p in lacks)


def test_what_is_made_is_as_the_code_and_the_pages_say(folder):
    """The lists of the reference and the contents of README.md. What is written by hand above a list stays."""
    page, contents = folder / "reference" / "settings.md", folder / "README.md"
    before = page.read_text(encoding="utf-8")
    assert docs.write() == []
    change(page, "| Low risk change |", "| Small change |")
    change(page, "## How to read it", "## How to read it\n\nBy hand.")
    change(folder / "screens" / "inbox.md", "title: Inbox", "title: The tray")
    assert "reference/settings.md" in docs.write()
    assert page.read_text(encoding="utf-8") == before.replace("## How to read it", "## How to read it\n\nBy hand.")
    assert "[The tray](screens/inbox.md)" in contents.read_text(encoding="utf-8")
    assert docs.write() == []


def test_a_list_that_is_not_as_the_code_says_is_found(folder):
    change(folder / "reference" / "settings.md", "| Low risk change |", "| Small change |")
    assert "docs/reference/settings.md is not as the pages and the code say. Run: uv run python docs.py --write" in docs.problems()


def test_what_is_in_a_list_has_to_say_what_it_is(monkeypatch):
    words = reference.words()
    monkeypatch.setattr(reference, "words", lambda: {**words, "tables": {k: v for k, v in words["tables"].items() if k != "event"}})
    assert [x for x in docs.problems() if x.startswith("Nothing says what event is")]


def test_every_list_has_what_there_is():
    made, real = reference.made(docs.written()), docs.known()
    for kind in ("calls", "tables", "settings", "kinds", "variables"):
        missing = [x for x in real[kind] if f"`{x}`" not in made[f"reference/{kind}"]]
        assert missing == [], kind
    assert all(verb in made["reference/permissions"] for verb in real["permissions"])


def test_what_a_change_touches(tmp_path, monkeypatch):
    """In a repository of its own: a page about code that has changed, and a list that has grown."""
    def git(*what):
        subprocess.run(["git", "-c", "user.name=a", "-c", "user.email=a@example.com", *what], cwd=tmp_path, check=True, capture_output=True)
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "one.md").write_text("---\ntitle: One\ncode: [a.py]\n---\nText\n", encoding="utf-8")
    (tmp_path / "docs" / "pending.yaml").write_text("pages: {}\ntables: [old]\n", encoding="utf-8")
    (tmp_path / "a.py").write_text("1\n", encoding="utf-8")
    git("init", "-b", "main"), git("add", "."), git("commit", "-m", "x"), git("switch", "-c", "other")
    monkeypatch.setattr(docs, "HERE", tmp_path), monkeypatch.setattr(docs, "FOLDER", tmp_path / "docs")
    assert docs.affected("main") == ([], [])
    (tmp_path / "a.py").write_text("2\n", encoding="utf-8")
    (tmp_path / "docs" / "pending.yaml").write_text("pages: {}\ntables: [old, new]\n", encoding="utf-8")
    assert docs.affected("main") == ([("docs/one.md", ["a.py"])], ["tables new"])
    monkeypatch.setattr(sys, "argv", ["docs.py", "--affected", "main"]), monkeypatch.setenv("PULL_REQUEST", "Docs: no change, because it is the same")
    with pytest.raises(SystemExit) as end:
        docs.main()
    assert end.value.code      # a reason does not let the list grow
    (tmp_path / "docs" / "pending.yaml").write_text("pages: {}\ntables: [old]\n", encoding="utf-8")
    with pytest.raises(SystemExit) as end:
        docs.main()
    assert not end.value.code


def test_no_page_has_anything_private():
    for f in [*docs.FOLDER.rglob("*.md"), *docs.FOLDER.rglob("*.yaml"), pathlib.Path(docs.HERE / "CLAUDE.md")]:
        text = f.read_text(encoding="utf-8")
        assert not re.findall(r"/mnt/|/Users/|claude\.ai/|\bsk-\w{8}", text), f
