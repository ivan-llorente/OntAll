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


def _save(c, company, key, kind, position, body, origin, state, by, examples=(), why="", source="", changes=None):
    """A new version, and its number. If it only waits to be accepted, the one that runs stays. Any other ends the one that was waiting, which was written for the earlier one."""
    c.execute("update test_item set state = 'dropped' where company = %s and id = %s and state = 'proposed'", (company, key))
    if state != "proposed":
        c.execute("update test_item set current = false where company = %s and id = %s and current", (company, key))
    return c.execute("""insert into test_item (company, id, version, kind, position, body, origin, state, by, current, examples, why, source, changes)
                        select %s, %s, coalesce(max(version), 0) + 1, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s from test_item where company = %s and id = %s returning version""",
                     (company, key, kind, position, as_jsonb(body), origin, state, by, state != "proposed", as_jsonb(list(examples)), why, source, changes, company, key)).fetchone()["version"]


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
            _save(c, company, key, kind, position, body, "files", "active", "load.py")
        for key, old in have.items():       # no longer in the files: it does not run, and its results still say what it was
            if key not in wanted and old["origin"] == "files" and old["state"] == "active":
                _save(c, company, key, old["kind"], old["position"], old["body"], "files", "retired", "load.py")
    recognise(db, company)


def change(db, company, key, body, by, origin="desk", state="active", was=None, then=lambda c, version: None, **more):
    """A new version of one of them, and its number. The results that there are keep the one they used. `was`: the version that somebody had in front; if another one runs now, ValueError.
    `state`: proposed if somebody else has to accept it. `more`: its examples, why, source and what it changes. `then` is done in the same transaction."""
    with db.tx() as c:
        _lock(c, company)
        old = _current(c, company).get(key)
        if not old:
            raise ValueError(f"{company} has no test {key}")
        if was not in (None, old["version"]):
            raise ValueError(f"{key} has changed meanwhile")
        version = _save(c, company, key, old["kind"], old["position"], body, origin, state, by, **more)
        then(c, version)
    return version


def add(db, company, name, body, by, then=lambda c, key: None, **more):
    """A new question, which waits until somebody accepts it. Its id is made from `name`."""
    with db.tx() as c:
        _lock(c, company)
        known = {r["id"] for r in c.execute("select distinct id from test_item where company = %s", (company,)).fetchall()}      # an id is never used again
        key = next(k for k in (name, *(f"{name}-{n}" for n in range(2, len(known) + 3))) if k not in known)
        last = c.execute("select coalesce(max(position), 0) as n from test_item where company = %s", (company,)).fetchone()["n"]
        _save(c, company, key, "questions", last + 1, body, "desk", "proposed", by, changes="new", **more)
        then(c, key)
    return key


def decide(db, company, key, version, state, by, answer="", then=lambda c: None):
    """What becomes of a version that waits: `accepted`, refused or dropped. ValueError if it does not wait any more."""
    with db.tx() as c:
        _lock(c, company)
        row = c.execute("select changes from test_item where company = %s and id = %s and version = %s and state = 'proposed'", (company, key, version)).fetchone()
        if not row:
            raise ValueError(f"{key} {version} does not wait any more")
        if state == "accepted":
            c.execute("update test_item set current = false where company = %s and id = %s and current", (company, key))
            state = "retired" if row["changes"] == "withdrawal" else "active"
        c.execute("update test_item set state = %s, current = %s, signed_by = %s, signed_at = now(), answer = %s where company = %s and id = %s and version = %s",
                  (state, state in ("active", "retired"), by, answer, company, key, version))
        then(c)


# ---- Those that change article with a draft that splits or joins some (draft_step)

def steps(db, draft):
    """What each step of a draft does with the tests, in order: [{"items": {id: [the article it had, the one it has now]}, "phrases": {...}}]."""
    return [r["tests"] for r in db.all("select body->'tests' as tests from draft_step where draft = %s order by id", draft)]


def steps_of(db, release):
    """The same for a release that was built to test a draft. Once it is published, the tests have changed already."""
    row = db.one("select d.id from release r join draft d on d.id = r.draft where r.id = %s and d.state <> 'published'", release)
    return steps(db, row["id"]) if row else []


def followed(all_, group, id, card):
    """The article of a test or a phrase after those steps. One that somebody has changed meanwhile stays as it is. All those of an article that was joined to another, `all`, go with it."""
    for step in all_:
        was, now = step[group].get(str(id)) or step.get("all") or (None, None)
        card = now if was and was == card else card
    return card


def apply(c, company, draft, by):
    """Leaves the tests and the phrases of a draft in their new articles, inside the transaction that publishes it."""
    all_ = [r["tests"] for r in c.execute("select body->'tests' as tests from draft_step where draft = %s order by id", (draft,)).fetchall()]
    if not all_:
        return
    _lock(c, company)
    waiting = c.execute("select id, version, body from test_item where company = %s and state = 'proposed'", (company,)).fetchall()
    for key, old in _current(c, company).items():
        card = old["body"].get("card")
        if (now := followed(all_, "items", key, card)) != card:
            _save(c, company, key, old["kind"], old["position"], {**old["body"], "card": now}, "desk", old["state"], by, examples=old["examples"], why="Its article was organised in another way")
    for w in waiting:      # what somebody has corrected goes on waiting, for the article where it is now
        card = w["body"].get("card")
        c.execute("update test_item set state = 'proposed', body = %s where company = %s and id = %s and version = %s", (as_jsonb({**w["body"], **({"card": followed(all_, "items", w["id"], card)} if card else {})}), company, w["id"], w["version"]))
    ids, gone = [int(k) for step in all_ for k in step["phrases"]], [step["all"][0] for step in all_ if step.get("all")]
    for r in c.execute("select id, article from phrase where company = %s and (id = any(%s) or article = any(%s))", (company, ids, gone)).fetchall():
        if (now := followed(all_, "phrases", r["id"], r["article"])) != r["article"]:
            c.execute("""update phrase set article = %s, topic = coalesce((select s.topic from source_card s join release r on r.id = s.release
                         where r.company = %s and r.active and s.kind = 'article' and s.id = %s), topic) where id = %s""", (now, company, now, r["id"]))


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
