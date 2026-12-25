"""The lists of docs/reference, made from the code: pages, calls, tables, settings, permissions, kinds of piece, commands, variables, tests and modules.
docs.py writes them (--write) and says when one is not as the code any more. What the code does not say of something is in docs/reference/words.yaml."""
import functools
import inspect
import pathlib
import re

import yaml

HERE = pathlib.Path(__file__).parent
WORDS = HERE / "docs" / "reference" / "words.yaml"
LONGEST = 240      # letters of what is said of each thing: the rest is in its code and in its page


def words():
    return yaml.safe_load(WORDS.read_text(encoding="utf-8"))


# ---- Small pieces

def short(text):
    """The first sentences of a comment, as docs/ can show them: in one line, and without what a table or web/lib/markdown.ts would take for something else."""
    text = " ".join((text or "").split())
    if len(text) > LONGEST:
        cut = text[:LONGEST]
        ends = [m.end() for m in re.finditer(r"[.:;](?= )", cut)]
        text = text[:ends[-1] - 1] if ends else cut[:cut.rfind(" ")]
    text = text.replace("|", "/").replace("`", "").replace("*", "").strip(" .:;")
    text = re.sub(r"\S*<[^>]*>(?:[^\s,;:]*[^\s,.;:])?", lambda m: f"`{m[0]}`", text).replace("](", "] (")
    if "<" in re.sub(r"`[^`]*`", "", text):
        text = text.replace("`", "").replace("<", "less than")
    return text[:1].upper() + text[1:] + "." if text else ""


def table(heads, rows):
    return "\n".join([f"| {' | '.join(heads)} |", "|" + "---|" * len(heads), *(f"| {' | '.join(str(x) or '—' for x in r)} |" for r in rows)])


class Where:
    """In which pages something is explained, as links from docs/reference."""

    def __init__(self, pages):
        self.pages = {k: p for k, p in pages.items() if not k.startswith("reference/")}
        self.order = ["screens", "processes", "mechanisms", "guides"]

    def __call__(self, kind, name, most=2):
        found = sorted((k for k, p in self.pages.items() if name in (p["header"].get(kind) or [])), key=lambda k: (self.order.index(k.split("/")[0]) if "/" in k else 9, k))
        return ", ".join(f"[{self.pages[k]['header']['title']}](../{k}.md)" for k in found[:most])


WEB = {".js", ".ts", ".tsx"}


def of_the_web():
    """The files of code of the web, without what npm brings, what Next makes and what tests it."""
    return sorted(f for folder in ("app", "frame", "lib", "parts", "screens") for f in (HERE / "web" / folder).rglob("*.*") if f.suffix in WEB)


def _js(text):
    """The comment with which a module of the web begins, or the first one of what it exports."""
    text = re.sub(r'\A"use client";\n', "", text)
    lines = " ".join(x.removeprefix("//").strip() for x in re.match(r"(?://[^\n]*\n)*", text)[0].splitlines())
    return lines or " ".join(x.strip() for x in (re.findall(r"/\*\*\s*(.*?)\s*\*/", text, re.S) or [""])[:1])


def _doc(file):
    text = file.read_text(encoding="utf-8")
    if file.suffix in WEB:
        return _js(text)
    found = re.match(r'"""(.*?)"""', text, re.S)
    return found[1].partition("\nuv run")[0].partition("Usage:")[0] if found else ""


# ---- Each list

def pages(where, _):
    from desk import api, people
    from docs import OF_THE_WEB

    def who(verbs):
        return "Everybody" if verbs is None else ", ".join(people.NAMES[k] for k, v in people.KEYS.items() if set(verbs) & set(v)) if verbs != ["read"] else "Whoever has any permission"
    rows = [(f"[{name}](../screens/{key}.md)", "`/`" if key == "home" else "`/chat`" if key == "chat" else f"`/{key}`", "Everybody") for key, name in OF_THE_WEB.items()]
    for group, keys in api.MENU.items():
        rows += [(f"[{api.SECTIONS[k][0]}](../screens/{k}.md)", f"`/{k}`", who(api.SECTIONS[k][1])) for k in keys]
        rows += [(f"[{name}](../screens/{k}.md)", f"`/{k}`", who(verbs)) for k, (name, verbs, inside) in api.INSIDE.items() if inside in keys]
    return table(["Page", "Address", "Who may open it"], rows)


def calls(where, said):
    import server
    from assistant import front
    from desk import api
    groups = {}
    for key, f in api.CALLS.items():
        groups.setdefault(inspect.getsourcefile(inspect.unwrap(f)) if not isinstance(f, functools.partial) else f.func.__code__.co_filename, []).append((f"desk/{key}", f))
    parts = [("From the customer's chat", [(f"chat/{k}", f) for k, f in front.CALLS.items()]), ("From the test pages and the start", [*((k, getattr(server.App, k)) for k in server.CALLS), *((f"desk/{k}", None) for k in sorted(api.WITHOUT_COMPANY))]),
             *((f"`{pathlib.Path(file).relative_to(HERE).as_posix()}`", all_) for file, all_ in sorted(groups.items()))]
    return "\n\n".join(f"### {title}\n\n" + table(["Call", "What it does", "Explained in"], [
        (f"`{key}`", short(said.get(key) or inspect.getdoc(f)), where("calls", key)) for key, f in all_]) for title, all_ in parts)


def _tables():
    """{table: (the migration that makes it, its comment)}, without those that were taken away later."""
    found = {}
    for file in sorted((HERE / "migrations").glob("*.sql")):
        lines = file.read_text(encoding="utf-8").splitlines()
        for n, line in enumerate(lines):
            if gone := re.match(r"\s*drop table (?:if exists )?(\w+)", line, re.I):
                found.pop(gone[1], None)
            if made := re.match(r"\s*create table (?:if not exists )?(\w+)(.*)", line, re.I):
                note, up = made[2].partition("--")[2].strip(), n
                while not made[2].partition("--")[2].strip() and up and lines[up - 1].startswith("--") and not lines[up - 1].startswith("-- depends"):
                    up, note = up - 1, f"{lines[up - 1][2:].strip()} {note}"
                found[made[1]] = (file.name[:4], note)
    return found


def tables(where, said):
    return table(["Table", "What it has", "Since", "Explained in"], [(f"`{k}`", short(said.get(k) or note), number, where("tables", k)) for k, (number, note) in sorted(_tables().items())])


def settings(where, _):
    from assistant.settings import SETTINGS

    def named(s, value):
        return next(name for v, name in s.choices if v == value)
    return table(["Setting", "Its name in the code", "At the start", "What else it can be", "What it says"], [
        (s.name, f"`{k}`", named(s, s.starts), ", ".join(name for v, name in s.choices if v != s.starts), s.says and s.says + ".") for k, s in SETTINGS.items()])


def permissions(where, _):
    from desk import people
    from desk.access import LIMITS
    names = {"departments": "Departments", "markets": "countries", "kinds": "kinds of piece", "languages": "languages"}

    def limits(k):
        text = ", ".join(names[x] for x in LIMITS[k])
        return text[:1].upper() + text[1:]
    blanks = {"of": "their departments", "there": "", "markets": "their countries", "languages": "their languages"}
    all_ = {v for verbs in people.KEYS.values() for v in verbs}
    return "\n\n".join([
        table(["Permission", "Its name in the code", "What it lets somebody do", "It can be limited to"], [(people.NAMES[k], f"`{k}`", people.SAYS[k].format(**blanks), limits(k)) for k in people.KEYS]),
        "### What each one allows\n\nThese are the verbs that the server asks for in each call. A verb that is limited to some kinds of piece says so.",
        table(["Verb", "Who has it"], [(f"`{v}`", ", ".join(people.NAMES[k] + (f" (only {', '.join(kinds)})" if isinstance(kinds := verbs[v], (list, tuple)) and kinds != people.ANY else "") for k, verbs in people.KEYS.items() if v in verbs)) for v in sorted(all_)])])


def kinds(where, said):
    model = yaml.safe_load((HERE / "knowledge" / "model.yaml").read_text(encoding="utf-8"))
    layers = {"ontology": "The things and their names", "knowledge": "What is said", "policies": "The rules", "actions": "What can be done"}
    parts = [table(["Kind", "What it is", "Layer", "Explained in"], [(f"`{k}`", said[k], layers[t["layer"]], where("kinds", k)) for k, t in model["types"].items()]),
             "### Their fields\n\nThe fields in brackets can be left out.",
             table(["Kind", "Fields"], [(f"`{k}`", ", ".join(f"(`{f}`: {form})" if f in t.get("optional", []) else f"`{f}`: {form}" for f, form in t["fields"].items())) for k, t in model["types"].items()]),
             "### In any kind", table(["Field", "What it does"], [(f"`{k}`", short(v)) for k, v in model["market_fields"].items()])]
    return "\n\n".join(parts)


def commands(where, said):
    from docs import known
    names, parts = sorted(known()["commands"]), []
    for program in [x for x in names if (HERE / x).is_file()]:
        text = (HERE / program).read_text(encoding="utf-8")
        helps = dict(re.findall(r"""add_argument\("(--[\w-]+)"[^\n]*?help=f?"([^"]*)\"""", text))
        options = [x.partition(" ")[2] for x in names if x.startswith(program + " ")]
        rows = [(f"`{o}`", short(said.get(f"{program} {o}") or re.sub(r"\{(\w+)\}", lambda m: str(re.search(rf"\b{m[1]}\b", text) and _constant(program, m[1])), helps.get(o, "")))) for o in options]
        parts.append(f"### {program}\n\n{short(said.get(program) or _doc(HERE / program))}\n\n```\nuv run python {program}\n```" + (f"\n\n{table(['Option', 'What it does'], rows)}" if rows else ""))
    return "\n\n".join(parts)


def _constant(program, name):
    return getattr(__import__(program.removesuffix(".py")), name)


def variables(where, said):
    from docs import known
    texts = {f.relative_to(HERE).as_posix(): f.read_text(encoding="utf-8") for f in [*HERE.glob("*.py"), *HERE.glob("assistant/*.py"), *HERE.glob("desk/*.py")] if f.name != "reference.py"}
    return table(["Variable", "What it is for", "Where it is read"], [(f"`{v}`", said.get(v), ", ".join(f"`{f}`" for f, t in sorted(texts.items()) if re.search(rf"""["']{v}["']""", t))) for v in sorted(known()["variables"])])


def tests(where, _):
    return table(["File", "What it checks", "Explained in"], [(f"`tests/{f.name}`", short(_doc(f)), where("tests", f"tests/{f.name}")) for f in sorted((HERE / "tests").glob("test_*.py"))])


def modules(where, _):
    parts = [("Programs", "*.py"), ("The assistant", "assistant/*.py"), ("What the company asks of the work", "demands/*.py"), ("The pages of the staff, on the server", "desk/*.py"), ("The rules of the content", "knowledge/*.py"), ("The web", None)]
    return "\n\n".join(f"### {title}\n\n" + table(["File", "What it does", "Explained in"], [
        (f"`{f.relative_to(HERE).as_posix()}`", short(_doc(f)), where("code", f.relative_to(HERE).as_posix())) for f in (sorted(HERE.glob(which)) if which else of_the_web()) if f.name != "__init__.py"]) for title, which in parts)


LISTS = {f.__name__: f for f in (pages, calls, tables, settings, permissions, kinds, commands, variables, tests, modules)}


def made(written):
    """{page: its list as it has to be now}. `written`: the pages of docs/, to say where each thing is explained."""
    where, said = Where(written), words()
    return {f"reference/{k}": f(where, said.get(k) or {}) for k, f in LISTS.items() if f"reference/{k}" in written}


def lacking(lists):
    """What a list says nothing of, in sentences."""
    for page, text in lists.items():
        for name in re.findall(r"^\| `([^`]+)` \| — \|", text, re.M):
            yield f"Nothing says what {name} is: write a comment where it is made, or a sentence in docs/reference/words.yaml, in {page.partition('/')[2]}"
