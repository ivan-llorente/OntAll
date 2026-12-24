"""Takes documents that nobody has put in order, from wherever they are, and turns them into what the assistant works with: its ontology, its pieces and its tests. It calls the model and costs money. Nothing is published.
uv run python bring.py my-shop ~/docs                    a folder with everything inside it. If there is no company my-shop, it is made
uv run python bring.py my-shop https://github.com/me/x   a Git repository. Several places can go together
uv run python bring.py my-shop ~/docs --countries ES,PT  where customers are attended, if the documents do not say it
uv run python bring.py my-shop --accept-tests            accepts the tests that were written from the documents, so that they count from now on
What it does: reads the documents; proposes departments, concepts, topics and countries, and waits for a yes; writes the pieces as drafts, each sentence with the passage that proves it;
writes tests from the documents, without looking at the pieces, and asks them to the assistant with those drafts. Then it says what failed and what was left out.
The proposal is in run/bring/<company>/proposal.yaml and can be changed by hand before the yes. If it is stopped, the same command goes on where it was and does not pay twice."""
import argparse
import collections
import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile

import yaml

import evaluate
import experiments
import ingest
import items
import load
from assistant.agents import provider
from assistant.db import Database
from assistant.loading import FOLDER, check, companies
from desk import drafts, examining, extracting, founding, hiding, reading, settling, sources, understanding
from desk.errors import Mistake
from desk.wording import GAP

RUN = pathlib.Path(__file__).resolve().parent / "run" / "bring"      # Git does not see it
SKIPPED = {"node_modules", "__pycache__", "venv", "dist", "build", "target", "vendor"}
ENDS = {**{k: k for k in reading.READERS}, **reading.SAME, "mdx": "md"}
FILES, TESTS = 5_000, 40
BY = examining.BY
WEIGHTS = {"rules": "they rule: prices, deadlines and requirements can come from them", "helps": "they explain, but no price, deadline or requirement can rest only on them", "signal": "they prove nothing: conversations, tickets, notes"}


# ---- The documents, wherever they are

def is_git(place):
    return bool(re.match(r"(?:https?|ssh)://|git@[\w.-]+:", place))


def fetch(address, folder):
    """The last version of a repository. Nothing in it is run, and it does not ask for a password."""
    done = subprocess.run(["git", "-c", "core.hooksPath=/dev/null", "clone", "--quiet", "--depth", "1", "--no-recurse-submodules", "--", address, str(folder)], capture_output=True, text=True, timeout=600, env={**os.environ, "GIT_TERMINAL_PROMPT": "0", "GIT_LFS_SKIP_SMUDGE": "1"})
    if done.returncode:
        raise ValueError(f"{address} could not be read: {done.stderr.strip()[-300:]}")


def files_in(place):
    """The files of a folder in order: [(name inside it, path)]. Without what is hidden, what a program made, or links that lead outside."""
    root = pathlib.Path(place).expanduser().resolve()
    if root.is_file():
        return [(root.name, root)]
    if not root.is_dir():
        raise ValueError(f"There is no file or folder {place}")
    found = []
    for folder, inside, names in os.walk(root):
        inside[:] = sorted(x for x in inside if not x.startswith(".") and x not in SKIPPED)
        found += [(path.relative_to(root).as_posix(), path) for x in sorted(names) if not x.startswith(".") and (path := pathlib.Path(folder, x)).is_file() and path.resolve().is_relative_to(root)]
        if len(found) > FILES:
            raise ValueError(f"There are more than {FILES:,} files in {place}. Bring them in parts.")
    return found


def gather(places):
    """What there is to read: ([{file, name, content, read}], {why something was not read: [files]})."""
    found, left, seen = [], collections.defaultdict(list), set()
    with tempfile.TemporaryDirectory() as apart:
        for n, place in enumerate(places):
            if is_git(place):
                fetch(place, place_ := pathlib.Path(apart, str(n)))
            else:
                place_ = place
            for file, path in files_in(place_):
                shown = file if len(places) == 1 else f"{re.sub(r'[.]git$', '', place.rstrip('/')).rpartition('/')[2]}/{file}"
                kind = ENDS.get(path.suffix.lower().lstrip("."))
                if not kind:
                    left["This type of file is not read"].append(shown)
                    continue
                if path.stat().st_size > reading.BYTES:
                    left["It is too big"].append(shown)
                    continue
                content = path.read_bytes()
                if (sha := hashlib.sha256(content).hexdigest()) in seen:
                    left["It is the same as another one"].append(shown)
                    continue
                name = f"{re.sub(r'[/\\:\x00-\x1f]|^[.]', '-', path.stem)[:150]}.{kind}"
                try:
                    read = reading.read(name, content)
                except Mistake as error:
                    left[str(error)].append(shown)
                    continue
                seen.add(sha)
                found.append({"file": shown, "name": name, "content": content, "sha": sha, "read": read})
    return found, left


def without_customers(document, own):
    """What the model may see of a document: its passages without customers' data. An email or a telephone is taken as one of the company if nothing else in the document looks like a customer's. The person sees which ones."""
    seen = hiding.find(document["read"]["passages"], own)
    contacts = [f["value"] for f in seen if f["kind"] in ("email", "phone")]
    kept = contacts if len(contacts) == len(seen) else []
    out = [f for f in seen if f["value"] not in kept]
    return kept, collections.Counter(f["says"] for f in out), hiding.hide(document["read"]["passages"], out) if out else document["read"]["passages"], out


# ---- The proposal, that a person reads and can change

def numbered(documents):
    """The documents and their passages, with the numbers by which the model calls them."""
    result, n = [], 0
    for k, d in enumerate(documents, 1):
        own = [{**p, "number": n + at} for at, p in enumerate(d["passages"], 1)]
        n += len(own)
        result.append({"number": k, "name": d["file"], "passages": own})
    return result


def write_down(path, proposal, documents, of):
    """As a file that somebody can read. What was found in each document goes beside it, only to be read."""
    where = lambda kind, id: {"seen_in": [documents[n - 1]["file"] for n in proposal["places"][kind].get(id, [])][:5]}  # noqa: E731
    whole = {"of": of, "company": proposal["company"], "departments": proposal["departments"], **{f"{k}s": {id: {**x, **where(k, id)} for id, x in proposal[f"{k}s"].items()} for k in ("concept", "topic")}, "words": proposal["words"],
             "documents": {d["file"]: {**proposal["documents"][n], "language": d["language"], "weight": None, **({"kept": d["kept"]} if d["kept"] else {}), **({"customers_data": dict(d["hidden"])} if d["hidden"] else {})} for n, d in enumerate(documents, 1)},
             "left_out": proposal["left_out"]}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("# What was understood of the documents. Change here whatever is not right, and run the same command again.\n# seen_in, about, customers_data and left_out are only to read. weight of a document: rules, helps or signal, if it is not the one of the rest.\n"
                    "# kept: emails and telephones that are of the company and not of a customer. Take out the ones that are not.\n" + yaml.safe_dump(whole, allow_unicode=True, sort_keys=False, width=160), encoding="utf-8")


def read_back(path):
    """The proposal as somebody left it. What was taken out is taken out of everything that names it."""
    try:
        p = yaml.safe_load(path.read_text(encoding="utf-8"))
        for kind in ("concepts", "topics", "departments", "documents"):
            p[kind] = {id: {**x, **({"id": id} if kind != "documents" else {})} for id, x in (p[kind] or {}).items()}
            for x in p[kind].values():
                x.pop("seen_in", None)
        p["words"] = {kind: p["words"].get(kind) or {} for kind in ("concept", "department", "market")}
        gone = {x for x in p["words"]["concept"] if x not in p["concepts"]}
        for x in p["concepts"].values():
            x["relations"] = [r for r in x.get("relations") or [] if r["to"] not in gone]
        for x in p["topics"].values():
            x["concepts"] = [c for c in x["concepts"] if c not in gone]
        p["topics"] = {id: x for id, x in p["topics"].items() if x["concepts"]}
        known = p["company"]["languages"]
        for kind, all_ in (("concept", p["concepts"]), ("department", p["departments"]), ("market", p["company"]["markets"])):
            p["words"][kind] = {id: {x: (p["words"][kind].get(id) or {}).get(x) or ([own["name"].lower()] if kind == "concept" else own["name"]) for x in known} for id, own in all_.items() if kind != "market" or p["words"]["market"]}
        return p
    except (yaml.YAMLError, KeyError, TypeError, AttributeError) as error:
        raise ValueError(f"{path} cannot be read ({type(error).__name__}: {error}). Correct it, or delete it to begin again.") from None


def told(p, left, path):
    """The proposal in the terminal."""
    lines = [f"\n{p['company']['name']}: {', '.join(m['name'] for m in p['company']['markets'].values())}. Languages: {', '.join(p['company']['languages'])}"]
    for id, d in p["departments"].items():
        lines.append(f"\n  New department: {d['name']}")
    for name, all_ in (("concepts", p["concepts"]), ("topics", p["topics"])):
        lines.append(f"\n  {len(all_)} new {name}")
        for x in all_.values():
            more = [f"data: {', '.join(x['data'])}" if x.get("data") else "", f"states: {', '.join(x['states'])}" if x.get("states") else ""] if name == "concepts" else [f"about: {', '.join(x['concepts'])}"]
            lines.append(f"    {x['name']}: {x.get('definition') or x.get('covers')}" + "".join(f"\n        {m}" for m in more if m))
    known = [(f, d) for f, d in p["documents"].items()]
    lines.append(f"\n  {len(known)} documents, {sum(d['internal'] for _, d in known)} of them only for the staff")
    if hidden := [f for f, d in known if d.get("customers_data")]:
        lines.append(f"  With customers' data, which was hidden. They only count as a signal, so nothing will come out of them: {', '.join(hidden)}")
    if kept := sorted({k for _, d in known for k in d.get("kept") or []}):
        lines.append(f"  Taken as contacts of the company: {', '.join(kept)}")
    if p.get("left_out"):
        lines.append(f"  Found and left without a place: {', '.join(x['name'] for x in p['left_out'])}")
    lines += [f"  Not read, {len(all_)}: {why} ({', '.join(all_[:5])}{'...' if len(all_) > 5 else ''})" for why, all_ in left.items()]
    return "\n".join([*lines, f"\nAll of it is in {path}, where it can be changed."])


# ---- The steps

class Bringing:
    """One company and its documents. `say`: where it tells what goes on. `ask`: how a person answers, or None if there is nobody."""

    def __init__(self, db, company, options, say=print, ask=None):
        if not re.fullmatch(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*", company) or len(company) > 40 or company == "holidays":
            raise ValueError("Call the company with small letters, numbers and hyphens, such as my-shop.")
        self.db, self.company, self.options, self.say, self.person = db, company, options, say, ask
        self.path, self.engine = RUN / company, provider()
        self.model = evaluate.Counted(self.engine)
        file = self.path / "replies.json"
        kept = json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}
        self.ask = understanding.Asker(self.model, self.engine, kept, self._keep)
        self.exists = bool(db.one("select 1 from release where company = %s and active", company))
        if not self.exists and company in companies() and not founding.made_here(company):
            raise ValueError(f"{company} is not loaded. Run: uv run python load.py")

    def _keep(self, kept):
        self.path.mkdir(parents=True, exist_ok=True)
        file = self.path / "replies.json"
        file.with_suffix(".new").write_text(json.dumps(kept, ensure_ascii=False), encoding="utf-8")      # if it is stopped here, the earlier one is whole
        file.with_suffix(".new").replace(file)

    def answer(self, question, wanted):
        if not self.person:
            return None
        while (said := self.person(question).strip().lower()) not in wanted:
            self.say(f"Answer one of these: {', '.join(wanted)}")
        return said

    def understand(self):
        documents, left = gather(self.options.places)
        if not documents:
            raise ValueError("There is nothing to read there." + "".join(f"\n{why}: {', '.join(x[:5])}" for why, x in left.items()))
        languages, (info, there) = founding.languages(), founding.there(self.db, self.company) if self.exists else (None, None)
        own = [info["name"], *(d["name"] for d in there["department"].values())] if info else []
        for d in documents:
            d["kept"], d["hidden"], d["passages"], out = without_customers(d, own)
            if hiding.named(d["file"], out):      # the name of the file says whose it is
                d["file"] = f"Document {d['sha'][:6]}"
            known = info["languages"] if info else languages
            d["language"] = reading.language_of("\n".join(p["text"] for p in d["passages"]), known) or "en"
        self.say(f"{len(documents)} documents, {sum(len(d['passages']) for d in documents):,} passages.")
        path = self.path / "proposal.yaml"
        of = hashlib.sha256(json.dumps([sorted((d["file"], d["sha"]) for d in documents), self.options.countries, self.options.languages]).encode()).hexdigest()[:16]
        if path.exists() and read_back(path)["of"] == of:
            self.say("They are the same as the last time, so the proposal is the one that there was.")
        else:
            proposal = understanding.understand(self.ask, numbered(documents), languages[check.read(FOLDER / "model.yaml")["knowledge_language"]], {k: languages[k] for k in info["languages"]} if info else languages,
                                                self.options.countries, self.options.languages, info, there, list(dict.fromkeys(d["language"] for d in documents)), self.say)
            proposal["company"]["name"] = proposal["company"]["name"] or self.company.replace("-", " ").capitalize()
            write_down(path, proposal, documents, of)
        self.documents, self.proposal = documents, read_back(path)
        self.say(told(self.proposal, left, path))

    def agreed(self):
        """Whether somebody accepts the proposal and says how much the documents weigh. The model says neither."""
        weights = {f: d.get("weight") for f, d in self.proposal["documents"].items()}
        if wrong := [f for f, w in weights.items() if w not in (None, *WEIGHTS)]:
            raise ValueError(f"The weight of these documents is not one of {', '.join(WEIGHTS)}: {', '.join(wrong)}")
        weight = self.options.weight
        if not weight and None in weights.values():
            self.say("\nHow much do these documents weigh?\n" + "\n".join(f"  {k}: {v}" for k, v in WEIGHTS.items()))
            weight = self.answer("rules, helps or signal? ", list(WEIGHTS))
        if None in weights.values() and not weight:
            self.say("Say how much they weigh, with --weight rules, helps or signal, and --yes if the proposal is right.")
            return False
        self.weights = {f: w or weight for f, w in weights.items()}
        if self.options.yes or self.answer("Go on with this proposal? yes or no: ", ["yes", "no"]) == "yes":
            return True
        self.say("Nothing was changed. Correct the proposal and run the same command again, with --yes if there is nobody to answer.")
        return False

    def settle(self):
        """The ontology, in the system."""
        p = self.proposal
        if not self.exists and self.company not in companies():
            self.say(f"Made {founding.found(self.company, p, self.options.owner)}")
        if not self.exists:
            load.bring(self.db, self.company, "Ontology from documents")
        else:      # what a run that was stopped had already added is there
            _, there = founding.there(self.db, self.company)
            for kind in ("department", "concept", "topic"):
                p[f"{kind}s"] = {k: x for k, x in p[f"{kind}s"].items() if k not in there[kind]}
            p["words"] = {kind: {k: x for k, x in p["words"][kind].items() if k in p[f"{kind}s"]} for kind in ("department", "concept")}
            if release := founding.extend(self.db, self.company, p):
                self.say(f"The ontology has grown, in release {release}. Customers notice nothing until there is content.")

    def save_documents(self):
        c, ids, done = sources._company(self.db, self.company), set(), collections.Counter()
        for d in self.documents:
            said = self.proposal["documents"].get(d["file"])
            if not said:      # somebody has taken it out of the proposal
                done["left out"] += 1
                continue
            id, how = sources.from_disk(self.db, c, d["name"], d["content"], {"name": d["file"][:sources.LONGEST], "department": said["department"], "markets": said["markets"], "language": said["language"], "internal": said["internal"],
                                                                              "kept": said.get("kept") or [], "weight": self.weights[d["file"]]}, BY)
            ids.add(id)
            done[{"new": "new", "there": "already there", "version": "with another version"}[how]] += 1
        self.say(f"Documents: {', '.join(f'{n} {k}' for k, n in done.items())}")
        self.ids = {s["id"] for s in sources._all(self.db, self.company) if s["id"] in ids and s["weight"] and s["standing"] in ("in_use", "future")}
        self.waiting = [s["name"] for s in sources._all(self.db, self.company) if s["id"] in ids and not s["weight"]]

    def write_pieces(self):
        if not self.ids:
            raise ValueError("None of these documents can be used: they have no weight, or somebody has stopped them.")
        run = extracting.Extraction(self.db, self.company, ingest.everything(self.company, BY), self.ids)
        ingest.follow(run)
        self.release = ingest.to_ask(self.db, self.company, self.company, "What came out of the documents (bring.py)")
        self.passages = {i: p for i, p in extracting.gather(self.db, self.company).items() if p["source"] in self.ids}
        self.states = {i: s for i, s in settling.states(self.db, self.company).items() if i in self.passages}
        edits = self.db.all(f"select e.kind, e.body from draft_edit e join draft d on d.id = e.draft where d.company = %s and d.origin = 'ai' and d.state in {drafts.ALIVE}", self.company)
        kinds = collections.Counter(r["kind"] for r in edits)
        self.say(f"Drafts: {', '.join(f'{n} {check.PLURAL[k] if n != 1 else k}' for k, n in kinds.items()) or 'none'}. Pieces where the documents do not say something: {sum(bool(GAP.search(json.dumps(r['body'], ensure_ascii=False))) for r in edits)}")
        self.say(f"Every passage: {ingest.said(settling.counted(self.states))}")
        for r in self.db.all("select question, values from clash where company = %s and state in ('open', 'asked') order by id", self.company):
            self.say(f"The documents do not agree: {r['question']} {' or '.join(x['value'] for x in r['values'])}")
        described = [x for r in self.db.all("select steps from extraction where run = %s and topic is not null", run.run_id) for x in r["steps"].get("described", [])]
        if described:
            self.say(f"The documents describe {len(described)} rules or actions. The assistant does not carry them out until somebody writes their conditions:\n" + "\n".join(f"  {x['kind']}: {' '.join(s['text'] for s in x['says'])[:200]}" for x in described))

    def write_tests(self):
        """From the documents. The model that writes them does not see the pieces."""
        c, topics = sources._company(self.db, self.company), extracting.topics_of(sources._company(self.db, self.company))
        about = {"name": c.info["name"], "info": c.info, "own": [c.info["name"], *(d["name"] for d in c.cards["department"].values())]}
        found, dropped = examining.write(self.ask, examining.material(self.db, self.company, self.ids), about, {t["name"]: t["covers"] for t in topics.values()}, self.options.tests, c.languages["languages"][c.model["knowledge_language"]], self.say)
        self.tests = examining.save(self.db, self.company, self.release, found)
        of = {self.passages[i]["source"] for q in found for i in q["passages"] if i in self.passages}
        self.say(f"Tests: {len(self.tests)} written from the documents, about {len(of)} of the {len(self.ids)}." + (f" Not kept: {', '.join(f'{n}, {why[:1].lower() + why[1:]}' for why, n in dropped.items())}." if dropped else ""))

    def ways(self):
        return {id: examining.way(q, self.passages, self.states) for id, q in self.tests.items()}

    def run_tests(self):
        if not self.tests:
            return None
        run = evaluate.Evaluation(self.db, self.company, parallel=self.options.parallel, note="Tests written from the documents (bring.py)", release=self.release, waiting=set(self.tests))
        ways = self.ways()

        def show(r):
            evaluate.show(r)
            if r["outcome"] == "fail" and r["attempt"] == 1:
                self.say(f"        {ways[r['item']].says}")
        run.run(show)
        report = experiments.report(self.db, run.id)
        failed = [r["item"] for r in report["results"] if r["attempt"] == 1 and r["outcome"] == "fail"]
        lost = sum(ways[x].lost for x in failed)
        self.say(f"{evaluate.summary(report)}. Saved as experiment {run.id}." + (f"\nOf the {len(failed)} that failed, {lost} ask for something that did not get into any piece, and {len(failed) - lost} for something that did or that nobody knows." if failed else ""))
        return report

    def all(self):
        self.understand()
        if not self.agreed():
            return None
        self.settle()
        self.save_documents()
        self.write_pieces()
        self.write_tests()
        report = None if self.options.no_run else self.run_tests()
        spent = evaluate.cost(self.engine["model"], self.model.total())
        self.say(f"Understanding the documents and writing the tests: {self.model.total()['calls']} calls" + (f", about {spent:.2f} $" if spent is not None else ""))
        self.say(f"""
Nothing is published. What to do now, on the web (uv run python server.py), with {self.company}:
  Sources       the drafts of each topic beside the passages that prove them, to correct and sign them, and the passages without a place
  Experiments   the replies to the tests, and why each one failed
Or here:
  uv run python evaluate.py {self.company} --release {self.release}    all the accepted tests with these drafts
  uv run python bring.py {self.company} --accept-tests       if the tests are right, they count from now on""")
        return report


def accept(db, company):
    """The tests that this program wrote and that wait. Returns how many."""
    waiting = items.waiting(db, company, BY)
    for _, x in waiting:
        items.decide(db, company, x["id"], x["version"], "accepted", "command line")
    return len(waiting)


def codes(text):
    return [x.strip() for x in text.split(",") if x.strip()]


def main():
    options = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    options.add_argument("company", help="its name in the system, such as my-shop. A new one is made")
    options.add_argument("places", nargs="*", help="folders, files or Git repositories")
    options.add_argument("--weight", choices=list(WEIGHTS), help="how much the documents weigh. Without it, it asks")
    options.add_argument("--countries", type=lambda x: [c.upper() for c in codes(x)], default=[], help="codes, such as ES,PT")
    options.add_argument("--languages", type=lambda x: [c.lower() for c in codes(x)], default=[], help="those in which customers write, such as es,ca,en")
    options.add_argument("--tests", type=int, default=TESTS, help=f"about how many to write. {TESTS} without it")
    options.add_argument("--no-run", action="store_true", help="write the tests and do not ask them")
    options.add_argument("--parallel", type=int, default=4, help="conversations at once; lower it if the provider complains")
    options.add_argument("--owner", default="Owner", help="the name of whoever signs the content of a new company")
    options.add_argument("--yes", action="store_true", help="accept the proposal without asking")
    options.add_argument("--accept-tests", action="store_true")
    options = options.parse_args()
    if not options.accept_tests and not options.places:
        raise SystemExit("Say where the documents are: a folder, a file or a Git repository.")
    if not options.accept_tests and not (engine := provider())["ready"]:
        raise SystemExit(f"{engine['key']} is not set, so the model cannot be called.")
    if unknown := [x for x in options.languages if x not in founding.languages()]:
        raise SystemExit(f"The texts of the page are not written in {', '.join(unknown)}. These are the languages that there are: {', '.join(founding.languages())}")
    if unknown := [x for x in options.countries if not re.fullmatch("[A-Z]{2}", x)]:
        raise SystemExit(f"Not the code of a country: {', '.join(unknown)}")
    db = Database()
    db.prepare()
    try:
        if options.accept_tests:
            return print(f"{accept(db, options.company)} tests accepted.")
        Bringing(db, options.company, options, ask=input if sys.stdin.isatty() else None).all()
    except (ValueError, Mistake, extracting.NotAllowed) as error:
        raise SystemExit(str(error)) from None
    except KeyboardInterrupt:
        raise SystemExit("\nStopped. The same command goes on where it was.") from None
    finally:
        db.close()


if __name__ == "__main__":
    main()
