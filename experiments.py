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
    files = [*sorted((HERE / "assistant").glob("*.py")), HERE / "knowledge" / "check.py", HERE / "evaluate.py", HERE / "wording.py", HERE / "knowledge" / "units.yaml"]
    return hashlib.sha256(b"".join(f.read_bytes().replace(b"\r\n", b"\n") for f in files)).hexdigest()[:7]


def begin(db, company, provider, model, release, planned, chosen, note="", repeat=0, purpose="run"):
    return db.one("""insert into experiment (company, provider, model, release, code, planned, chosen, note, repeat, purpose) values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s) returning id""",
                  company, provider, model, release, code_version(), planned, as_jsonb(chosen), note, repeat, purpose)["id"]


def outcome_of(problems):
    """Of a result that does not say it. In the earlier ones the problems are sentences, and only the name of an exception begins with a capital."""
    return "pass" if not problems else "error" if re.match(r"[A-Z]\w*: ", str(problems[0])) else "fail"


def opened(trace):
    return list(dict.fromkeys(e["topic"] for e in trace if e["kind"] == "topic" and e.get("topic")))


COLUMNS = ("kind", "language", "about", "asked", "reply", "problems", "trace", "seconds", "item", "item_version", "market", "card", "expected_topic", "opened", "attempt", "outcome")


def insert(c, key, position, r):
    row = {"attempt": 1, "outcome": outcome_of(r["problems"]), "opened": opened(r["trace"]), **r, "problems": as_jsonb(r["problems"]), "trace": as_jsonb(r["trace"])}
    c.execute(f"insert into experiment_result (experiment, position, {', '.join(COLUMNS)}) values (%s, %s{', %s' * len(COLUMNS)})", (key, position, *(row.get(x) for x in COLUMNS)))


def copy(c, key, position, attempt, r):
    """A result that is known already, `r`: its experiment, position and attempt. It says where it comes from."""
    same = ", ".join(x for x in COLUMNS if x != "attempt")
    c.execute(f"""insert into experiment_result (experiment, position, attempt, from_experiment, {same}) select %s, %s, %s, coalesce(from_experiment, experiment), {same}
                  from experiment_result where experiment = %s and position = %s and attempt = %s""", (key, position, attempt, r["experiment"], r["position"], r["attempt"]))


def add(db, key, position, result, used, cost):
    """Saved after each conversation, so a run cut short keeps what it had."""
    with db.tx() as c:
        insert(c, key, position, result)
        c.execute("update experiment set used = %s, cost = %s where id = %s", (as_jsonb(used), cost, key))


def finish(db, key):
    db.run("update experiment set finished = now() where id = %s", key)


# What counts is the first attempt. `done` are the tests that gave a result; those without an answer (`errors`) and those whose card
# is not in the release (`not_checked`) are apart. `talks` are the conversations that took place, repetitions included and those copied from another run left out, to know what each one costs.
SELECT = """select e.*, r.note as release_note, r.id is not null and r.activated is null as unpublished, x.*
    from experiment e left join release r on r.id = e.release cross join lateral (
        select count(*) filter (where attempt = 1) as tried,
            count(*) filter (where attempt = 1 and outcome in ('pass', 'fail')) as done, count(*) filter (where attempt = 1 and outcome = 'pass') as good,
            count(*) filter (where attempt = 1 and outcome = 'error') as errors, count(*) filter (where attempt = 1 and outcome = 'not_checked') as not_checked,
            count(*) filter (where outcome in ('pass', 'fail') and from_experiment is null) as talks,
            percentile_cont(0.5) within group (order by seconds) filter (where attempt = 1 and outcome in ('pass', 'fail')) as seconds
        from experiment_result where experiment = e.id) x"""


def history(db, company):
    """Newest first. A run that stopped before its first result says nothing, so it is left out."""
    return db.all(f"select * from ({SELECT} where e.company = %s) h where tried > 0 order by started desc, id desc", company)


def report(db, key):
    """The experiment and all its attempts. `only_topic`: the test only looks at which topic opened, not at what was said."""
    found = db.one(f"{SELECT} where e.id = %s", key)
    if not found:
        raise ValueError("there is no such experiment")
    return {**found, "results": db.all(f"""select x.position, {', '.join(f'x.{c}' for c in COLUMNS)},
            i.kind = 'questions' and not i.body ?| array['no_answer', 'not_offered'] and coalesce(i.body->'must', '[]') = '[]' and coalesce(i.body->'must_not', '[]') = '[]' as only_topic
        from experiment_result x left join test_item i on i.company = %s and i.id = x.item and i.version = x.item_version
        where x.experiment = %s order by x.position, x.attempt""", found["company"], key)}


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
