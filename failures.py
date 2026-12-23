"""The tests that failed in an experiment and that nobody has closed yet: one row for each test, whatever the number of runs where it fails.
Here, what code does by itself when a run ends. What people do is in desk/failing.py."""


def follow(db, experiment):
    """When a run ends: each test that failed opens a failure, or goes with the one that is already open."""
    rows = db.all("""select e.company, x.item, e.repeat > 0 and count(*) filter (where x.attempt > 1 and x.outcome = 'pass') = e.repeat as once
                     from experiment_result x join experiment e on e.id = x.experiment where e.id = %s and x.item is not null
                     group by e.id, x.item having bool_or(x.attempt = 1 and x.outcome = 'fail') order by x.item""", experiment)
    with db.tx() as c:
        for r in rows:
            c.execute("""insert into failure (company, item, first_experiment, state) values (%s, %s, %s, %s)
                         on conflict (company, item) where closed is null do update set state = 'new', updated = now() where failure.state = 'watching' and failure.first_experiment <> excluded.first_experiment""",
                      (r["company"], r["item"], experiment, "watching" if r["once"] else "new"))


def during(db, experiment, items):
    """The failure that each of those tests had when that experiment ran, or later: the first one that was not closed yet. {test: row}"""
    return {r["item"]: r for r in db.all("""select distinct on (f.item) f.*, p.name from failure f join experiment e on e.id = %s and e.company = f.company
            left join person p on p.company = f.company and p.id = f.assigned
            where f.item = any(%s) and (f.closed is null or f.closed >= e.started) order by f.item, f.closed nulls last, f.id""", experiment, list(items))}


def shown(db, report):
    """What the table of an experiment says of each failure: its cause and who has it."""
    failed = {r["item"] for r in report["results"] if r["item"] and r["attempt"] == 1 and r["outcome"] == "fail"}
    return {k: {"state": f["state"], "correct": f["correct_for_customer"], "cause": f["cause"], "who": f["name"]} for k, f in during(db, report["id"], failed).items()}
