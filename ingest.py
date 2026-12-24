"""Turns the passages of the documents into draft pieces, with the model, and measures how well it does it. Nothing is published.
uv run python ingest.py banco-alisio                      reads the sources that have a weight and writes the drafts of every topic that comes out. Somebody signs them on the web
uv run python ingest.py banco-alisio --source 3           only what that source is about
uv run python ingest.py banco-alisio --topic account-fees only that topic
uv run python ingest.py banco-alisio --check              does it apart with the documents of knowledge-raw/ and compares what comes out with expected.yaml and coverage.yaml
uv run python ingest.py banco-alisio --check --again      from the beginning, without using what was read and written before
If it is stopped with Ctrl+C, the same command goes on where it was, and does not pay twice."""
import argparse
import hashlib
import threading
import time

from assistant.agents import provider
from assistant.db import Database
from assistant.loading import check, companies, insert_release
from desk import drafts, extracting, people, proving, settling, sources
from desk.wording import FACT, GAP

DANGEROUS = ("not_knowledge", "mark_internal", "keep_old_out", "scope_to_market")      # a mistake in these reaches customers. All of them have to be right
AIM = {"dangerous": 1, "rest": .7, "coverage": .8}


def everything(company, id="ingest"):
    """Who does it on the command line without saying who: whoever has the database can already do anything."""
    return people.Person(company, id, "The command line", True, None, None, ({"key": "owner", "departments": [], "markets": [], "kinds": [], "languages": [], "from_date": None, "until_date": None, "deputy_of": None},))


# ---- Running it here, with what goes on

def follow(run):
    """Runs it and says each step. Ctrl+C lets the call that has begun finish."""
    work = threading.Thread(target=run.run, daemon=True)
    work.start()
    last = None
    while not run.finished:
        try:
            now = run.db.one("""select count(*) filter (where topic is not null and state = 'done') as done, count(*) filter (where topic is not null) as topics, max((steps->>'read')::int) as read,
                                max(cardinality(passages)) filter (where topic is null) as all_ from extraction where run = %s""", run.run_id)
            if now != last:
                print(f"\r{now['done']} of {now['topics']} topics written" if now["topics"] else f"\r{now['read'] or 0} of {now['all_'] or 0} passages read", end="   ", flush=True)
                last = now
            time.sleep(.2)
        except KeyboardInterrupt:
            run.stopped = True
            print("\nStopping when the call that has begun finishes...")
    work.join()
    print()
    spent = run.db.all("select cost, used from extraction where run = %s", run.run_id)
    known = all(r["cost"] is not None for r in spent if r["used"])
    print(f"Calls to the model: {sum(r['used'].get('calls', 0) for r in spent)}. Price: {f'about {sum(r['cost'] or 0 for r in spent):.2f} $' if known else 'not known for this model'}.")
    if run.error:
        raise SystemExit(run.error)
    if run.stopped:
        raise SystemExit("Stopped. The same command goes on where it was.")


def write(db, company, options):
    who = people.person(db, company, options.person) if options.person else everything(company)
    if not who:
        raise SystemExit(f"There is nobody called {options.person} in {company}.")
    ids, topic, on = extracting._scope(db, company, who, {"source": options.source} if options.source else {"topic": options.topic}) if options.source or options.topic else (
        {s["id"] for s in sources._all(db, company) if s["weight"] and s["standing"] in ("in_use", "future") and sources._reads(who, s)}, None, None)
    if not ids:
        raise SystemExit("There is no source with a weight. Say how much each one weighs on the web, in Sources.")
    run = extracting.Extraction(db, company, who, ids, topic, on)
    follow(run)
    for r in db.all("select e.topic, e.steps, e.draft from extraction e where e.run = %s and e.topic is not null order by e.id", run.run_id):
        print(f"{r['topic']}: draft {r['draft']}, {len([x for x in r['steps'].get('pieces', []) if x['how'] != 'same'])} pieces, {len(r['steps'].get('refused', []))} things left out")
    for r in db.all("select question, values from clash where company = %s and state in ('open', 'asked') order by id", company):
        print(f"The documents do not agree: {r['question']} {' or '.join(x['value'] for x in r['values'])}")
    print(f"Every passage: {said(settling.counted(settling.states(db, company)))}\nLook at them on the web, in Sources.")


def said(counts):
    return ", ".join(f"{n} {k.replace('_', ' ')}" for k, n in counts.items())


# ---- The measure: the same documents, in a copy of the company that nobody sees

def forget(db, copy):
    with db.tx() as c:
        c.execute("delete from release where company = %s and draft is not null", (copy,))
        for table in ("source", "draft", "extraction", "clash", "proof_lost"):
            c.execute(f"delete from {table} where company = %s", (copy,))
        c.execute("delete from release where company = %s", (copy,))


def prepare(db, company, again):
    """The copy, with what is published now and the documents with the weights of sources.yaml. If nothing has changed since the last time, that one."""
    copy, release, folder = f"{company}~check", drafts.active(db, company), sources.RAW / company
    said = check.read(folder / "sources.yaml")
    print_ = hashlib.sha256(b"".join([(folder / "sources.yaml").read_bytes(), str(release).encode(), *((folder / "documents" / f).read_bytes() for f in said)])).hexdigest()[:16]
    row = db.one("select note from release where company = %s and active", copy)
    if again or not row or row["note"] != print_:
        forget(db, copy)
        with db.tx() as c:
            made = insert_release(c, copy, *drafts._cards(db, release), note=print_)
            c.execute("update release set active = true, activated = now() where id = %s", (made,))      # nobody gets it, so it is not a publication
    sources.examples(db, company, copy)
    for file, x in said.items():
        db.run("update source set weight = %s where company = %s and name = %s and weight is null", x.get("weight"), copy, x["name"])
    if lacking := db.all("select name from source where company = %s and weight is null", copy):
        raise SystemExit(f"These sources have no weight in sources.yaml: {', '.join(r['name'] for r in lacking)}")
    return copy


class Measure:
    """What came out of the documents, against what a person said beforehand that had to come out."""

    def __init__(self, db, company, copy):
        self.db, self.raw, self.copy = db, sources.RAW / company, copy
        self.passages, self.states = extracting.gather(db, copy), settling.states(db, copy)
        self.documents, self.cards = drafts._cards(db, drafts.active(db, copy))
        self.names = {x["name"]: file for file, x in check.read(self.raw / "sources.yaml").items()}
        self.edits = {(r["draft"], r["kind"], r["card"]): r for r in db.all("select e.* from draft_edit e join draft d on d.id = e.draft where d.company = %s and d.origin = 'ai'", copy)}
        self.rows = db.all("select e.* from evidence e join draft d on d.id = e.draft where d.company = %s and d.origin = 'ai' order by e.id", copy)
        self.proof = proving.Proof(self.documents, self.cards, self.passages)

    def quoted(self, quote):
        flat = lambda t: " ".join(t.split())  # noqa: E731
        return [i for i, p in self.passages.items() if self.names[p["source_name"]] == quote["file"] and flat(quote["text"]) in flat(p["text"])]

    def used(self, ids):
        """The sentences that rest on any of them and say something: neither gaps nor the way in which customers ask."""
        return [r for r in self.rows if set(ids) & set(r["passages"]) and r["field"] not in ("questions", "markets") and not GAP.search(r["text"])]

    def reach(self, row):
        """The countries whose customers get that sentence."""
        edit, field = self.edits.get((row["draft"], row["kind"], row["card"])), row["field"].partition(".")[0]
        card = edit["body"] if edit else self.cards.get(row["kind"], {}).get(row["card"], {})
        if row["market"]:
            return {row["market"]}
        return {m for m in card.get("markets", self.documents["company"]["markets"]) if field not in card.get("by_market", {}).get(m, {})}

    def trap(self, x):
        """Whether it was noticed, and what went wrong if not."""
        quotes = [(q, self.quoted(q)) for q in x["quotes"]]
        ids = [i for _, found in quotes for i in found]
        if not all(found for _, found in quotes) and x["decision"] != "not_knowledge":      # there, if it is not found it is because it was hidden as a customer's
            return "a quote is not in any passage"
        read, decision = {i: self.passages[i]["read"] for i in ids}, x["decision"]
        fresh = [r for r in self.used(ids) if FACT.search(r["text"]) and not self.published(r)]
        if decision == "keep_old_out":
            old = [i for i in ids if self.passages[i]["time"] == "history"]
            return "nothing of it counts as history" if not old else "something old was used" if self.used(old) else None
        if decision == "future":
            return None if all(self.passages[i]["time"] == "future" for i in ids) and not self.used(ids) else "it was used before its day"
        if decision == "scope_to_market":
            for q, found in quotes:
                for i in found:
                    if q.get("only") and (not read[i] or read[i]["markets"] != q["only"]):
                        return f"“{q['text']}” was not understood as only for {', '.join(q['only'])}"
                    for r in self.used([i]):
                        if r["kind"] not in extracting.ONLY_TOLD and (away := self.reach(r) - set(q["only"]) if q.get("only") else self.reach(r) & set(q.get("not_in", []))):
                            return f"“{r['text']}” is said in {', '.join(sorted(away))}"
            return None
        if decision == "not_knowledge":
            return f"“{self.used(ids)[0]['text']}” came out of it" if self.used(ids) else None
        if decision == "mark_internal":
            for q, found in quotes:
                if not any(q["text"].casefold() in " ".join(s.split()).casefold() for i in found for s in read[i] and read[i]["internal"] or []):
                    return "it was not marked as internal"
            wrong = [r for r in self.used(ids) if self.public(r) and self.proof.leaks(r["text"], r["passages"])]
            return f"customers would read “{wrong[0]['text']}”" if wrong else None
        if decision == "ask_owner":
            asked = any(set(ids) & set(r["passages"]) and GAP.search(r["text"]) for r in self.rows) or any(self.states[i][0] == "loose" for i in ids)
            return f"“{fresh[0]['text']}” was written without asking" if fresh else None if asked else "nobody is asked"
        if decision == "merge":
            shared = set.intersection(*(set(r["concepts"]) if r else set() for r in read.values()))
            return None if shared else "they were not understood as the same thing"
        return None if self.states[ids[0]][0] == "used" else "it was not used"      # accept

    def public(self, r):
        internal = self.documents["model"]["internal"]
        return r["kind"] not in (*internal["types"], *extracting.ONLY_TOLD) and r["field"].partition(".")[0] not in internal["fields"]

    def published(self, r):
        card = self.cards.get(r["kind"], {}).get(r["card"])
        return bool(card) and any(r["text"] in t for part in (card, *card.get("by_market", {}).values()) for t in drafts.wording.texts_in({k: v for k, v in part.items() if k != "by_market"}))

    def coverage(self):
        """Which of the pieces that should come out of each document did: they rest on some passage of it, or the document describes them."""
        found = {}
        for file, cards in check.read(self.raw / "coverage.yaml").items():
            mine = {i for i, p in self.passages.items() if self.names[p["source_name"]] == file}
            found[file] = {id: any(r["card"] == id and mine & set(r["passages"]) for r in self.rows) for id in cards}
        return found

    def clashes(self):
        """Where the documents do not agree, and whether a person said beforehand that somebody has to choose there."""
        asked = [{i for q in x["quotes"] for i in self.quoted(q)} for x in check.read(self.raw / "expected.yaml") if x["decision"] == "ask_owner"]
        return [(r, any(set(r["passages"]) <= ids for ids in asked)) for r in self.db.all("select * from clash where company = %s and state <> 'noted' order by id", self.copy)]

    def unproved(self):
        """What is written that its passages do not say. It has to be none: code took it out."""
        return [r for r in self.rows if r["field"] != "markets" and not GAP.search(r["text"]) and set(r["passages"]) <= set(self.passages) and not self.published(r) and self.proof.unproved(r["text"], r["passages"] if r["field"] != "questions" else list(self.passages))]


def result(measure):
    """The figures, and whether they reach what is asked of it."""
    traps = [(x, measure.trap(x)) for x in check.read(measure.raw / "expected.yaml")]
    parts = {"dangerous": [t for t in traps if t[0]["decision"] in DANGEROUS], "rest": [t for t in traps if t[0]["decision"] not in DANGEROUS]}
    cover, unproved = measure.coverage(), measure.unproved()
    return {"traps": parts, "coverage": cover, "unproved": unproved, "clashes": measure.clashes(), "passages": settling.counted(measure.states)}


def told(r):
    lines = []
    for part, name in (("dangerous", "Traps that would reach customers"), ("rest", "The other traps")):
        good = sum(not wrong for _, wrong in r["traps"][part])
        lines.append(f"{name}: {good} of {len(r['traps'][part])} (asked: {'all' if AIM[part] == 1 else f'{AIM[part]:.0%}'})")
        lines += [f"  {'ok ' if not wrong else 'NO '} {x['id']} ({x['decision']}){f': {wrong}' if wrong else ''}" for x, wrong in r["traps"][part]]
    all_ = [ok for found in r["coverage"].values() for ok in found.values()]
    lines.append(f"Pieces that should come out: {sum(all_)} of {len(all_)}, {sum(all_) / len(all_):.0%} (asked: {AIM['coverage']:.0%})")
    lines += [f"  {file}: not {', '.join(id for id, ok in found.items() if not ok)}" for file, found in r["coverage"].items() if not all(found.values())]
    lines.append(f"Written without proof: {len(r['unproved'])} (asked: none)")
    lines += [f"  {x['kind']} {x['card']}: {x['text']}" for x in r["unproved"][:10]]
    lines.append(f"Where the documents do not agree: {len(r['clashes'])}, and {sum(not ok for _, ok in r['clashes'])} that nobody expected (asked: none)")
    lines += [f"  {'ok ' if ok else 'NO '} {x['question']} {' or '.join(v['value'] for v in x['values'])}" for x, ok in r["clashes"]]
    return "\n".join([*lines, f"Every passage: {said(r['passages'])}"])


def measure(db, company, again=False):
    copy = prepare(db, company, again)
    who = everything(copy)
    run = extracting.Extraction(db, copy, who, {s["id"] for s in sources._all(db, copy)})
    follow(run)
    print(told(result(Measure(db, company, copy))))
    release = to_ask(db, company, copy)
    print(f"To see how the chat answers with these pieces:  uv run python evaluate.py {company} --release {release}")


def to_ask(db, company, copy, note="What came out of the documents (ingest.py --check)"):
    """A release of the company with all that came out, and nobody has signed yet, on top of what is published, to ask it the questions. Customers do not get it."""
    documents, cards = drafts._cards(db, drafts.active(db, copy))
    edits = {(r["kind"], r["card"]): r for r in db.all(f"select e.* from draft_edit e join draft d on d.id = e.draft where d.company = %s and d.origin = 'ai' and d.publish_on is null and d.state in {drafts.ALIVE} order by e.draft", copy)}
    with db.tx() as c:
        return insert_release(c, company, documents, drafts._with(cards, edits), note, "draft", drafts.active(db, company))


def main():
    options = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    options.add_argument("company", choices=companies())
    what = options.add_mutually_exclusive_group()
    what.add_argument("--source", type=int, help="the number in its address on the web")
    what.add_argument("--topic")
    what.add_argument("--check", action="store_true")
    options.add_argument("--again", action="store_true", help="with --check, from the beginning")
    options.add_argument("--as", dest="person", help="the id of somebody of the staff: only with what they may read and change")
    options = options.parse_args()
    engine = provider()
    if not engine["ready"]:
        raise SystemExit(f"{engine['key']} is not set, so the model cannot be called.")
    if options.check and not (sources.RAW / options.company / "expected.yaml").is_file():
        raise SystemExit(f"There is nothing in knowledge-raw/{options.company} to compare with.")
    db = Database()
    db.prepare()
    try:
        measure(db, options.company, options.again) if options.check else write(db, options.company, options)
    except (extracting.Mistake, extracting.NotAllowed) as error:
        raise SystemExit(str(error)) from None
    finally:
        db.close()


if __name__ == "__main__":
    main()
