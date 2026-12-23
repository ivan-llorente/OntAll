"""The history of the tests with a real model, in the database: what each one ran with and what came out."""
import datetime
import hashlib
import json
import pathlib
import re

from assistant.db import as_jsonb

HERE = pathlib.Path(__file__).parent
OLD = HERE / "run"      # where evaluate.py used to leave a file for each run


def code_version():
    """Changes with any change in the program or in how the tests are checked. The cards have their own release."""
    files = [*sorted((HERE / "assistant").glob("*.py")), HERE / "knowledge" / "check.py", HERE / "evaluate.py"]
    return hashlib.sha256(b"".join(f.read_bytes().replace(b"\r\n", b"\n") for f in files)).hexdigest()[:7]


def begin(db, company, provider, model, release, planned, chosen, note=""):
    return db.one("""insert into experiment (company, provider, model, release, code, planned, chosen, note) values (%s, %s, %s, %s, %s, %s, %s, %s) returning id""",
                  company, provider, model, release, code_version(), planned, as_jsonb(chosen), note)["id"]


def insert(c, key, position, r):
    c.execute("""insert into experiment_result (experiment, position, kind, language, about, asked, reply, problems, trace, seconds)
                 values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
              (key, position, r["kind"], r["language"], r.get("about"), r["asked"], r["reply"], as_jsonb(r["problems"]), as_jsonb(r["trace"]), r.get("seconds")))


def add(db, key, position, result, used, cost):
    """Saved after each conversation, so a run cut short keeps what it had."""
    with db.tx() as c:
        insert(c, key, position, result)
        c.execute("update experiment set used = %s, cost = %s where id = %s", (as_jsonb(used), cost, key))


def finish(db, key):
    db.run("update experiment set finished = now() where id = %s", key)


SELECT = """select e.*, r.note as release_note, r.id is not null and r.activated is null as unpublished,
    (select count(*) from experiment_result x where x.experiment = e.id) as done,
    (select count(*) from experiment_result x where x.experiment = e.id and x.problems = '[]') as good,
    (select percentile_cont(0.5) within group (order by x.seconds) from experiment_result x where x.experiment = e.id) as seconds
    from experiment e left join release r on r.id = e.release"""


def history(db, company):
    """Newest first. A run that stopped before its first result says nothing, so it is left out."""
    return db.all(f"select * from ({SELECT} where e.company = %s) h where done > 0 order by started desc, id desc", company)


def report(db, key):
    found = db.one(f"{SELECT} where e.id = %s", key)
    if not found:
        raise ValueError("there is no such experiment")
    return {**found, "results": db.all("select kind, language, about, asked, reply, problems, trace, seconds from experiment_result where experiment = %s order by position", key)}


def bring_in(db, price, folder=None):
    """Copies the files of earlier runs into the history. Each one enters once, and the files stay where they are.
    Returns how many entered and which could not be read."""
    entered, unreadable, known = 0, [], {r["source"] for r in db.all("select source from experiment where source is not null")}
    for path in sorted(p for p in (folder or OLD).glob("evaluation-*.json") if p.name not in known):
        try:
            r = json.loads(path.read_text(encoding="utf-8"))
            started = datetime.datetime.strptime(re.search(r"\d{8}-\d{6}", path.name)[0], "%Y%m%d-%H%M%S").astimezone()    # the name has the local time
            company, used = r.get("company", "banco-alisio"), r.get("used", {})
            with db.tx() as c:
                # the number of a release only means something in the database where it was loaded
                release = c.execute("select id from release where id = %s and company = %s and loaded <= %s", (r.get("release"), company, started)).fetchone()
                new = c.execute("""insert into experiment (company, started, finished, provider, model, release, planned, used, cost, source)
                                   values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s) on conflict (source) do nothing returning id""",
                                (company, started, started, r["provider"], r["model"], release and release["id"], r.get("planned", len(r["results"])),
                                 as_jsonb(used), r["cost"] if "cost" in r else price(r["model"], used) if used else None, path.name)).fetchone()
                if new:
                    for n, result in enumerate(r["results"]):
                        insert(c, new["id"], n, result)
                    entered += 1
        except (ValueError, KeyError, TypeError, AttributeError) as error:
            unreadable.append(f"{path.name}: {type(error).__name__} {error}")
    return entered, unreadable
