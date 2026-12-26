"""Reads the artifacts of one version of a service: its glossary, its domain, its API, its events, its errors, its use cases, its PRD and its decisions.
It decides nothing, and knows nothing of databases. Whatever is wrong in them is said, and not guessed."""
import dataclasses
import functools
import re

import yaml

from assistant.loading import FOLDER, check

FILES = {"glossary": "glossary.yaml", "domain": "domain.yaml", "api": "api.yaml", "events": "events.yaml", "errors": "errors.yaml", "use_cases": "use-cases.yaml"}
TOLD = "What customers are told"      # the only part of a PRD that may become an answer for customers


@dataclasses.dataclass(frozen=True)
class Contract:
    id: str
    version: str
    name: str
    department: str
    team: str
    domain: dict
    terms: list
    operations: dict      # {command or query: {id, name, takes, answers, instead, how}}
    events: dict          # {command: event}
    errors: dict          # {error: message}
    asks: dict            # what whoever begins has to say
    use_case: str
    told: list            # [(question, answer)], for customers
    decisions: list       # [{file, title, about, text}]

    @property
    def concept(self):
        return slug(self.domain["aggregate"])

    @property
    def ends(self):
        """The states from which nothing goes on."""
        return [s for s in self.domain["states"] if all(t["from"] != s for t in self.domain["transitions"])]

    def way(self):
        """The commands that lead to the end that is farthest from the beginning: the reason for which the service exists. The other ends are ways out."""
        ways, queue = {}, [(self.domain["begins"], [])]
        while queue:
            state, done = queue.pop(0)
            if state in ways:
                continue
            ways[state] = done
            queue += [(t["to"], [*done, t]) for t in self.domain["transitions"] if t["from"] == state]
        return max((ways[e] for e in self.ends if e in ways), key=len, default=[])

    def outs(self, state):
        """The commands that end it from a state, apart from those of the way."""
        way = {t["command"] for t in self.way()}
        return [t for t in self.domain["transitions"] if t["from"] == state and t["to"] in self.ends and t["command"] not in way]

    def technical(self):
        """The words that only make sense inside the service. No customer has to read one."""
        fields = self.domain["fields"]
        return {*(t["term"] for t in self.terms if t.get("technical")), *fields, *(f.replace("_", " ") for f in fields), *(o["id"] for o in self.operations.values()),
                *(e[k] for e in self.events.values() for k in ("event", "topic")), *self.errors}


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def folder(company, backend):
    return FOLDER / company / "backends" / backend


def all_of(company):
    """{service: [its versions, in order]}, as they are in the folder of the company."""
    return {p.name: sorted((v.name for v in p.iterdir() if v.is_dir()), key=lambda v: [int(n) for n in v.split(".")]) for p in sorted((FOLDER / company / "backends").glob("*/"))}


def _operations(api):
    found = {}
    for path, methods in api["paths"].items():
        for method, o in methods.items():
            answer = next(iter(o["responses"].values()))
            found[o["x-does"]] = {"id": o["operationId"], "name": o["summary"], "how": f"{method.upper()} {path}", "answers": answer.get("example") or {}, "instead": answer.get("x-example-of") or {},
                                  "takes": [p["name"] for p in o.get("parameters") or []] + list((o.get("requestBody") or {}).get("properties") or {})}
    return found


def _told(prd):
    part = re.search(rf"^## {TOLD}\n(.*?)(?=^## |\Z)", prd, re.M | re.S)
    return re.findall(r"^- \*\*(.+?)\*\* (.+)$", part[1], re.M) if part else []


def _decision(path):
    head, text = re.fullmatch(r"---\n(.*?)\n---\n(.*)", path.read_text(encoding="utf-8"), re.S).groups()
    title, _, rest = text.strip().removeprefix("# ").partition("\n")
    return {"file": f"decisions/{path.name}", "title": title, "about": yaml.safe_load(head)["about"], "text": rest.replace("**", "").strip()}


@functools.lru_cache(maxsize=64)
def read(company, backend, version):
    """A version never changes once it is published, so it is read once."""
    at = folder(company, backend) / version
    x = {name: check.read(at / file) for name, file in FILES.items()}
    service, case = x["glossary"]["service"], x["use_cases"][0]
    return Contract(service["id"], version, service["name"], service["department"], service["team"], {"queries": [], "invariants": [], **x["domain"]}, x["glossary"]["terms"], _operations(x["api"]), {e["command"]: e for e in x["events"]},
                    {e["error"]: e["message"] for e in x["errors"]}, case["asks"], case["use_case"], _told((at / "prd.md").read_text(encoding="utf-8")), [_decision(p) for p in sorted((at / "decisions").glob("*.md"))])


def problems(c, cards):
    """Why its artifacts cannot be used: they contradict each other, or they do not speak the language of the company."""
    d, errors = c.domain, []
    commands, asked = {t["command"] for t in d["transitions"]}, {q["query"] for q in d["queries"]}
    errors += [f"domain.yaml: {t['command']} goes from or to a state that does not exist" for t in d["transitions"] if {t["from"], t["to"]} - set(d["states"])]
    errors += [f"api.yaml: no operation does {x}" for x in sorted((commands | asked) - c.operations.keys())]
    errors += [f"api.yaml: {o['id']} does {x}, which is not in domain.yaml" for x, o in c.operations.items() if x not in commands | asked]
    errors += [f"events.yaml: {e['event']} is of {x}, which is not a command" for x, e in c.events.items() if x not in commands]
    errors += [f"glossary.yaml: {d['aggregate']} is not there"] if not any(t["term"] == d["aggregate"] and t.get("said") for t in c.terms) else []
    errors += [f"domain.yaml: {q['query']} needs {q['needs']}, which is not one of its answers" for q in d["queries"] if q["needs"] not in q["answers"]]
    errors += [f"domain.yaml: nothing leads from {d['begins']} to an end"] if not c.way() else []
    errors += [f"glossary.yaml: the company has no department {c.department}"] if c.department not in cards["department"] else []
    errors += [f"domain.yaml: it is about {x}, which is not a concept of the company" for x in d["about"] if x not in cards["concept"]]
    for i in d["invariants"]:
        errors += [f"errors.yaml: {i['error']} is not there"] if i["error"] not in c.errors else []
        errors += [f"domain.yaml: {i['id']} is about {i['command']}, which is not a command"] if i["command"] not in commands else []
        if "when" in i:
            kind, _, field = i["when"][0].partition(".")
            concept = cards["concept"].get(kind) if kind in d["about"] else None
            if not concept or field not in {*concept["data"], *(["state"] if concept.get("states") else [])}:
                errors.append(f"domain.yaml: {i['id']} reads {i['when'][0]}, which the company does not have")
    return errors
