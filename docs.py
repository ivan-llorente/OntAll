"""The documentation of docs/: what each page covers, what still lacks one, and its contents for How it works. Usage: uv run python docs.py [--write] [--affected BRANCH]
Without options it checks everything and says what still has to be written. It needs neither the database nor a key.
--write makes the contents of docs/README.md and the lists of docs/reference again, from the pages and from the code (reference.py).
--affected main says which pages are about code that has changed since that branch and have not been touched. Whether they are still true is for whoever changes the code to say."""
import argparse
import datetime
import functools
import importlib
import os
import pathlib
import re
import subprocess
import sys

import yaml

import reference

HERE = pathlib.Path(__file__).parent
FOLDER = HERE / "docs"
PENDING = "pending.yaml"
LIST = "\n## The list\n"      # in a page of the reference, what comes after this is made from the code
COVERS = ("pages", "calls", "settings", "permissions", "tables", "kinds", "commands", "variables", "jobs")      # what code has, and a page has to say that it explains
HEADER = {"title", "summary", "also", "code", "tests", *COVERS}
TEMPLATE = {      # the headings of each kind of page, in their order
    "screens": ["In short", "Who can open it", "What you see", "What you can do", "States and messages", "What happens next", "Common questions", "For whoever maintains it"],
    "processes": ["In short", "When it begins", "The way", "Step by step", "Where it can turn off", "How it ends", "Time limits", "For whoever maintains it"],
    "mechanisms": ["In short", "The problem it solves", "How it works", "An example", "What it does not do", "Where you see it", "For whoever maintains it"],
    "guides": ["In short", "When to use it", "Steps", "How to know that it worked", "How to go back"]}
OF_THE_WEB = {"home": "Home", "profile": "Profile", "chat": "Customer's chat"}      # pages that are not in the menu
EVERYWHERE = {"Cancel", "Try again", "Undo", "See how it is now", "Remove the filters", "Got it"}      # buttons that say by themselves what they do
NOTE = re.compile(r"<!--\s*(.*?)\s*-->")
BUTTON = re.compile(r"""\b(?:button|opener|sender)\("([^"]+)"|>([^<>{}]+)</button>""")      # in web/screens, and in React
LINK = re.compile(r"(!?)\[([^\]]*)\]\(([^)\s]+)\)")


# ---- What there is in the code

def known():
    """Everything that has to be explained somewhere, asked of the code itself: {kind: names}."""
    import server
    from assistant import front, settings
    from desk import api, people
    model = yaml.safe_load((HERE / "knowledge" / "model.yaml").read_text(encoding="utf-8"))
    programs = {f: f.read_text(encoding="utf-8") for f in [*HERE.glob("*.py"), *HERE.glob("assistant/*.py"), *HERE.glob("desk/*.py")]}
    own = {f.name: text for f, text in programs.items() if f.parent == HERE and '__name__ == "__main__"' in text}
    tables = set()
    for f in sorted((HERE / "migrations").glob("*.sql")):
        for how, name in re.findall(r"^\s*(create|drop) table (?:if (?:not )?exists )?(\w+)", f.read_text(encoding="utf-8"), re.M | re.I):
            (tables.add if how.lower() == "create" else tables.discard)(name)
    return {"pages": {*api.SECTIONS, *api.INSIDE, *OF_THE_WEB},
            "calls": {*(f"desk/{x}" for x in {*api.CALLS, *api.WITHOUT_PERSON}), *(f"chat/{x}" for x in front.CALLS), *server.CALLS},
            "settings": set(settings.SETTINGS), "permissions": set(people.KEYS), "tables": tables, "kinds": set(model["types"]),
            "commands": {*own, *(f"{name} {option}" for name, text in own.items() for option in re.findall(r"""add_argument\("(--[\w-]+)\"""", text))},
            "variables": {x for text in programs.values() for x in [*re.findall(r"\"(\w+_API_KEY)\"", text), *re.findall(r"""os\.environ(?:\.get\(|\[)"(\w+)\"""", text)]},
            "jobs": {x for text in programs.values() for x in re.findall(r"""threading\.Thread\([^\n]*name="([\w-]+)\"""", text)}}


def called(page):
    """How the web calls one of its pages."""
    from desk import api
    return OF_THE_WEB.get(page) or {**api.SECTIONS, **api.INSIDE}[page][0]


# ---- The files

def read(file):
    """A page: {"path", "header", "body"}. The path has no .md: screens/inbox."""
    text, path = file.read_text(encoding="utf-8"), file.relative_to(FOLDER).with_suffix("").as_posix()
    found = re.fullmatch(r"---\n(.*?)\n---\n(.*)", text, re.S)
    if not found:
        raise ValueError(f"docs/{path}.md has to begin with its header, between two lines of ---")
    return {"path": path, "header": yaml.safe_load(found[1]), "body": found[2]}


def written():
    return {p["path"]: p for p in map(read, sorted(f for f in FOLDER.rglob("*.md") if f != FOLDER / "README.md"))}


def pending():
    return yaml.safe_load((FOLDER / PENDING).read_text(encoding="utf-8"))


def contents():
    return yaml.safe_load((FOLDER / "contents.yaml").read_text(encoding="utf-8"))


def slug(text):
    """The anchor of a heading, as GitHub and web/lib/markdown.ts make it."""
    return re.sub(r"\s", "-", re.sub(r"[^\w\s-]", "", re.sub(r"[`*]", "", NOTE.sub("", text)).strip().lower()))


def prose(body):
    """The text without its blocks of code."""
    return re.sub(r"^```.*?^```$", "", body, flags=re.S | re.M)


def headings(body, level="{2,3}"):
    return [NOTE.sub("", x).strip() for x in re.findall(rf"^#{level} (.+)$", prose(body), re.M)]


def features(body):
    """The features that a page explains: the marks <!-- inbox.next -->."""
    return [x for x in NOTE.findall(re.sub(r"`[^`]*`", "", prose(body))) if re.fullmatch(r"[a-z][\w-]*\.[\w-]+", x)]


@functools.lru_cache(maxsize=1)
def _index(_):
    pages, lacks = written(), pending()["pages"]
    def one(path):
        if page := pages.get(path):
            h = page["header"]
            return {"path": path, "title": h["title"], "summary": h["summary"], "also": h.get("also", []), "headings": [{"id": slug(x), "text": x} for x in headings(page["body"])],
                    "labels": list(dict.fromkeys(re.findall(r"\*\*(.+?)\*\*", prose(page["body"])))), "covers": {k: h[k] for k in ("code", "tests", *COVERS) if h.get(k)}}
        x = lacks[path]
        return {"path": path, "title": x["title"], "pending": True, "features": list((x.get("features") or {}).values())}
    return {"alone": [one(p) for p in contents()["alone"] if p in pages],
            "sections": [{**s, "groups": [{"name": g["name"], "pages": [one(f"{s['id']}/{p}") for p in g["pages"]]} for g in s["groups"]]} for s in contents()["sections"]]}


def index():
    """What How it works needs to show the contents and to search. It is made again when a file changes."""
    return _index(max((f.stat().st_mtime_ns for f in FOLDER.rglob("*") if f.is_file()), default=0))


# ---- What is wrong

def value(name):
    """A figure of the code: assistant.signatures.MINUTES, or settings.due.high for the starting value of a setting."""
    if name.startswith("settings."):
        from assistant.settings import SETTINGS
        key, field = name.removeprefix("settings."), None
        if key not in SETTINGS:
            key, _, field = key.rpartition(".")
        return SETTINGS[key].starts[field] if field else SETTINGS[key].starts
    module, _, found = name.rpartition(".")
    return getattr(importlib.import_module(module), found)


def says(text, real):
    """Whether the last figure of a text is that of the code. A time can be in seconds, minutes, hours or days."""
    said = re.findall(r"\d[\d,]*(?:\.\d+)?", text)
    if not said:
        return False
    if isinstance(real, datetime.timedelta):
        real = real.total_seconds()
        return float(said[-1].replace(",", "")) in {real, real / 60, real / 3600, real / 86400}
    return float(said[-1].replace(",", "")) == real


def _of_the_text(page, pages):
    """What is wrong in the text of a page."""
    where, body = f"docs/{page['path']}.md", page["body"]
    text, section = prose(body), page["path"].split("/")[0]
    bare = re.sub(r"`[^`]*`", "`", text)      # what is between ` is shown as it is
    for m in NOTE.finditer(bare):
        if m[1].startswith("= "):
            try:
                real = value(m[1][2:])
            except (AttributeError, ImportError, KeyError, ValueError):
                yield f"{where}: there is no {m[1][2:]} in the code any more"
                continue
            line = bare[bare.rfind("\n", 0, m.start()) + 1:m.start()]
            if not says(line, real):
                yield f"{where}: it says “{line[-40:]}”, and {m[1][2:]} is {real}"
        elif not re.fullmatch(r"[a-z][\w-]*\.[\w-]+", m[1]):
            yield f"{where}: the mark <!-- {m[1]} --> is neither a feature nor a figure"
    for line in text.splitlines():
        shown = re.sub(r"`[^`]*`", "`", NOTE.sub("", line))
        if "<" in shown or re.match(r"(#{4,}|[*+] |\s+\S|---|\d+\) )", shown):
            yield f"{where}: web/lib/markdown.ts does not show this: “{line[:60]}”"
    if section == "reference" and headings(body, "{2}")[:1] != ["How to read it"]:
        yield f"{where}: it has to begin with How to read it"
    if section in TEMPLATE and headings(body, "{2}") != TEMPLATE[section]:
        yield f"{where}: its headings have to be, in this order: {', '.join(TEMPLATE[section])}"
    for image, name, to in LINK.findall(bare):
        if image and not name:
            yield f"{where}: the picture {to} says nothing to whoever cannot see it"
        if to.startswith("https://"):
            continue
        to, _, at = to.partition("#")
        file = (FOLDER / f"{page['path']}.md").parent / to if to else FOLDER / f"{page['path']}.md"
        if not file.resolve().is_relative_to(FOLDER.resolve()) or not file.is_file():
            yield f"{where}: the link to {to} leads nowhere"
        elif at and at not in [slug(x) for x in headings(pages[file.resolve().relative_to(FOLDER.resolve()).with_suffix("").as_posix()]["body"])] + features(file.read_text(encoding="utf-8")):
            yield f"{where}: {to or 'the page'} has no heading for #{at}"
    short = re.search(r"^## In short\n(.*?)^## ", body, re.S | re.M)
    if short and section in TEMPLATE and len(NOTE.sub("", short[1]).split()) > 60:
        yield f"{where}: In short has {len(NOTE.sub('', short[1]).split())} words, and 60 is the most"
    if re.search(r"/(Users|home|mnt)/", body):
        yield f"{where}: it has a path of somebody's computer, and the repository is public"


def _of_a_screen(page):
    """The buttons that are in the code and not in the page, and those that the page explains and no longer exist."""
    where, code = f"docs/{page['path']}.md", {f: (HERE / f).read_text(encoding="utf-8") for f in page["header"].get("code", []) if f.startswith("web/") and (HERE / f).is_file()}
    said = set(re.findall(r"\*\*(.+?)\*\*", page["body"]))
    for file, text in code.items():
        for label in dict.fromkeys(made or painted for made, painted in BUTTON.findall(text)):
            if label not in said and label not in EVERYWHERE:
                yield f"{where}: it does not explain the button “{label}”, of {file}. Write it in bold where it says what it does"
    everything = "\n".join(f.read_text(encoding="utf-8") for f in [*reference.of_the_web(), *(f for folder in ("desk", "assistant") for f in (HERE / folder).glob("*.*")),
                                                                  *HERE.glob("knowledge/*/languages.yaml")])      # the buttons of the customer's chat are texts of the company
    table = page["body"].partition("\n## What you can do\n")[2].partition("\n## ")[0]
    for row in re.findall(r"^\| (.+?) \|", table, re.M):
        for label in re.findall(r"\*\*(.+?)\*\*", row):
            if label not in everything:
                yield f"{where}: nothing in the web is called “{label}” any more"


def problems():
    """Everything that has to be put right, in sentences. None, if the documentation is up to date with what can be checked."""
    pages, lacks, real, found = written(), pending(), known(), []
    places = {f"{s['id']}/{p}" for s in contents()["sections"] for g in s["groups"] for p in g["pages"]} | set(contents()["alone"])
    for path in sorted(places - set(pages) - set(lacks["pages"])):
        found.append(f"docs/contents.yaml has {path}, and there is no docs/{path}.md")
    for path in sorted((set(pages) | set(lacks["pages"])) - places):
        found.append(f"{path} is not in docs/contents.yaml, so nobody can find it")
    for path in sorted(set(pages) & set(lacks["pages"])):
        found.append(f"docs/{path}.md is written: take it out of docs/{PENDING}")
    for path, text in made(pages, lacks).items():
        if (FOLDER / path).read_text(encoding="utf-8") != text:
            found.append(f"docs/{path} is not as the pages and the code say. Run: uv run python docs.py --write")
    found += reference.lacking(reference.made(pages))
    claims = {kind: {} for kind in COVERS}
    for page in pages.values():
        where, header = f"docs/{page['path']}.md", page["header"]
        for lack in ("title", "summary"):
            if not header.get(lack):
                found.append(f"{where}: its header has no {lack}")
        for odd in set(header) - HEADER:
            found.append(f"{where}: nobody knows what “{odd}” is in its header")
        for file in [*header.get("code", []), *header.get("tests", [])]:
            if not (HERE / file).is_file():
                found.append(f"{where}: its header names {file}, which does not exist")
        for kind in COVERS:
            for name in header.get(kind, []):
                claims[kind].setdefault(name, []).append(where)
        found += _of_the_text(page, pages)
        if page["path"].startswith("screens/"):
            found += _of_a_screen(page)
            if page["path"].removeprefix("screens/") not in header.get("pages", []):
                found.append(f"{where}: its header has to say which page of the web it explains")
    for kind in COVERS:
        waits = {x.removeprefix("screens/") for x in lacks["pages"] if x.startswith("screens/")} if kind == "pages" else set(lacks.get(kind) or [])
        for name in sorted(real[kind] - set(claims[kind]) - waits):
            to = f"docs/screens/{name}.md" if kind == "pages" else f"“{kind}” in the header of the page that explains it"
            found.append(f"Nothing documents {name} ({kind}). Write it, and put it in {to}")
        for name in sorted(set(claims[kind]) - real[kind]):
            found.append(f"{claims[kind][name][0]}: there is no {name} ({kind}) any more")
        for name in sorted(waits - real[kind]):
            found.append(f"docs/{PENDING}: there is no {name} ({kind}) any more")
        for name in sorted(waits & set(claims[kind])):
            found.append(f"docs/{PENDING}: {name} ({kind}) is already in {claims[kind][name][0]}. Take it out")
    marks = [x for p in pages.values() for x in features(p["body"])]
    found += [f"The feature {x} is marked twice" for x in sorted({x for x in marks if marks.count(x) > 1})]
    return found


# ---- What is made and not written

def made(pages, lacks):
    """{file: its whole text}, for what nobody writes by hand: the contents of docs/README.md, for whoever reads it on GitHub, and the lists of the reference."""
    def title(path):
        return f"[{pages[path]['header']['title']}]({path}.md)"

    def summary(path):
        text = pages[path]["header"]["summary"]
        return text if text[1:2].isupper() else text[0].lower() + text[1:]
    parts = ["# Documentation\n\nWhat the assistant is, what each screen does, how each process goes and how the system decides. "
             "It reads better in the web, at `/how-it-works`, with its contents and a search.",
             "\n".join(f"- {title(p)}" for p in contents()["alone"] if p in pages)]
    for s in contents()["sections"]:
        there = [path for g in s["groups"] for p in g["pages"] if (path := f"{s['id']}/{p}") in pages]
        if there:
            parts.append(f"## {s['name']}\n\n" + "\n".join(f"- {title(p)}: {summary(p)}" for p in there))
    if lacks["pages"]:
        parts.append(f"What is still to write is in [{PENDING}]({PENDING}).")
    result = {"README.md": "\n\n".join(parts) + "\n"}
    for path, text in reference.made(pages).items():
        whole = (FOLDER / f"{path}.md").read_text(encoding="utf-8")
        result[f"{path}.md"] = f"{whole.partition(LIST)[0]}{LIST}\n{text}\n"
    return result


def write():
    """Writes them, and returns those that were not as they had to be."""
    changed = {path: text for path, text in made(written(), pending()).items() if (FOLDER / path).read_text(encoding="utf-8") != text}
    for path, text in changed.items():
        (FOLDER / path).write_text(text, encoding="utf-8")
    return sorted(changed)


# ---- What a change touches

def _git(*what):
    return subprocess.run(["git", *what], cwd=HERE, capture_output=True, text=True, encoding="utf-8", check=True).stdout


def _names(lacks):
    return {f"{kind} {name}" for kind in lacks for name in lacks[kind] or []}


def affected(branch):
    """([pages about code that has changed, with that code, and that have not been touched], [what has been added to what lacks documentation])."""
    base = _git("merge-base", branch, "HEAD").strip()
    changed = {*_git("diff", "--name-only", base).split(), *_git("ls-files", "--others", "--exclude-standard").split()}
    pages = [(f"docs/{p['path']}.md", sorted(changed & set(p["header"].get("code", [])))) for p in written().values()]
    try:
        before = _names(yaml.safe_load(_git("show", f"{base}:docs/{PENDING}")))
    except subprocess.CalledProcessError:      # there was no documentation yet
        before = _names(pending())
    return [(page, files) for page, files in pages if files and page not in changed], sorted(_names(pending()) - before)


def main():
    options = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    options.add_argument("--write", action="store_true")
    options.add_argument("--affected", metavar="BRANCH")
    asked = options.parse_args()
    if asked.write:
        print("\n".join(f"Written: docs/{x}" for x in write()) or "There was nothing to write.")
    if asked.affected:
        pages, more = affected(asked.affected)
        for page, files in pages:
            print(f"{page} is about {', '.join(files)}. Read it again")
        for name in more:
            print(f"docs/{PENDING} cannot grow, and it has {name}. Document it")
        why = re.search(r"^Docs: no change, because \S.*", os.environ.get("PULL_REQUEST", ""), re.M)      # its description, on GitHub
        if why:
            print(why[0].strip())
        elif not pages:
            print("No other page is about what has changed.")
        sys.exit(bool(more or pages and not why))
    found, lacks = problems(), pending()
    print("\n".join(found) or "The documentation is up to date with what can be checked.")
    n = sum(len(x.get("features") or {}) for x in lacks["pages"].values())
    if lacks["pages"]:
        print(f"Written: {len(written())} pages. Still to write: {len(lacks['pages'])}, with {n} features of the web. The list is in docs/{PENDING}")
    sys.exit(bool(found))


if __name__ == "__main__":
    main()
