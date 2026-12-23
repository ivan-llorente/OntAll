"""The prepared questions, requests and conversations, in the database and with their versions. The files in knowledge/ are where they begin."""
from assistant.db import as_jsonb
from assistant.loading import check, read

KINDS = ("questions", "cases", "conversations")


def from_files(company):
    sets = {kind: read(company, kind, []) for kind in KINDS}
    if errors := check.check_tests(sets):
        raise ValueError(f"The tests of {company} have problems and were not loaded:\n" + "\n".join(errors))
    return {x["id"]: (kind, {k: v for k, v in x.items() if k != "id"}) for kind, group in sets.items() for x in group}


def _current(c, company):
    return {r["id"]: r for r in c.execute("select * from test_item where company = %s and current", (company,)).fetchall()}


def _lock(c, company):
    c.execute("select pg_advisory_xact_lock(7263, hashtext(%s))", (company,))     # two at once take turns


def _save(c, company, key, version, kind, position, body, origin, state, by):
    c.execute("update test_item set current = false where company = %s and id = %s and current", (company, key))
    c.execute("insert into test_item (company, id, version, kind, position, body, origin, state, by) values (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
              (company, key, version, kind, position, as_jsonb(body), origin, state, by))


def seed(db, company):
    """Brings in what the files have and the database does not. What somebody changed outside the files stays as they left it."""
    wanted = from_files(company)
    with db.tx() as c:
        _lock(c, company)
        have = _current(c, company)
        for position, (key, (kind, body)) in enumerate(wanted.items()):
            old = have.get(key)
            if old and (old["origin"] != "files" or (old["kind"], old["body"], old["state"]) == (kind, body, "active")):
                if old["position"] != position:
                    c.execute("update test_item set position = %s where company = %s and id = %s and current", (position, company, key))
                continue
            _save(c, company, key, old["version"] + 1 if old else 1, kind, position, body, "files", "active", "load.py")
        for key, old in have.items():       # no longer in the files: it does not run, and its results still say what it was
            if key not in wanted and old["origin"] == "files" and old["state"] == "active":
                _save(c, company, key, old["version"] + 1, old["kind"], old["position"], old["body"], "files", "retired", "load.py")
    recognise(db, company)


def change(db, company, key, body, by, origin="desk", state="active"):
    """A new version of one of them. The results that there are keep the one they used. Returns its number."""
    with db.tx() as c:
        _lock(c, company)
        old = _current(c, company).get(key)
        if not old:
            raise ValueError(f"{company} has no test {key}")
        _save(c, company, key, old["version"] + 1, old["kind"], old["position"], body, origin, state, by)
    return old["version"] + 1


def current(db, company):
    """Those that run now, in order. Each one with its id, its version and its set (`kind`)."""
    rows = db.all("select id, version, kind, body from test_item where company = %s and current and state = 'active' order by position, id", company)
    return [(r["kind"], {**r["body"], "id": r["id"], "version": r["version"]}) for r in rows]


# ---- What one of them is about

def asked(item):
    return item.get("asks") or item.get("says") or item["messages"][-1]["says"]


def about(item):
    return item.get("customer") or item["market"]


def card_of(kind, item):
    """The card that it needs: the one with the answer, the action or the rule. None if it is about something that no card has."""
    return item.get({"questions": "card", "cases": "action", "conversations": "rule"}[kind])


def markets(company):
    """The country of each invented customer."""
    return {key: c["market"] for key, c in read(company, "state")["customer"].items()}


def recognise(db, company):
    """Says which test the results from before they had an id belong to, when only one fits. Its version then is not known."""
    unknown = db.all("""select distinct x.kind, x.language, x.asked, x.about from experiment_result x join experiment e on e.id = x.experiment
                        where e.company = %s and x.item is null""", company)
    if not unknown:
        return
    countries, known = markets(company), {}
    for kind, item in current(db, company):
        for who in (about(item), None):       # the oldest ones do not say who asked
            known.setdefault((kind, item["language"], asked(item), who), []).append(item)
    with db.tx() as c:
        for r in unknown:
            fit = known.get((r["kind"], r["language"], r["asked"], r["about"]), [])
            if len(fit) == 1:
                c.execute("""update experiment_result x set item = %s, market = %s, card = %s from experiment e
                             where e.id = x.experiment and e.company = %s and x.item is null and x.kind = %s and x.language = %s and x.asked = %s and x.about is not distinct from %s""",
                          (fit[0]["id"], fit[0].get("market") or countries.get(fit[0].get("customer")), card_of(r["kind"], fit[0]), company, r["kind"], r["language"], r["asked"], r["about"]))


def coverage(db, company, release):
    """The topics of a release, and those that no question asks about. None if its cards have no topics, or are not there any more."""
    rows = db.all("""select t.id, t.body->>'name' as name, exists (
            select 1 from test_item i join source_card a on a.release = t.release and a.kind = 'article' and a.id = i.body->>'card'
            where i.company = %s and i.current and i.state = 'active' and i.kind = 'questions' and a.topic = t.id) as asked
        from source_card t where t.release = %s and t.kind = 'topic' order by t.position""", company, release)
    return {"names": {r["id"]: r["name"] for r in rows}, "without": [r["id"] for r in rows if not r["asked"]]} if rows else None
