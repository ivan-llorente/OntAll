"""Takes a company's cards from its files to the database. The content ingesters will write to the same place."""
import datetime
import pathlib
import sys

from psycopg.errors import ForeignKeyViolation

from .db import as_jsonb

FOLDER = pathlib.Path(__file__).resolve().parent.parent / "knowledge"
sys.path.insert(0, str(FOLDER))
import check  # noqa: E402  the cards' own checker and gate

LEFT_OUT = {"id", "_dep", "source", "needs_market_answer", "checks", "topic", "reviewed", "only_customers"}   # not for the model, or already in a column


def companies():
    return sorted(p.parent.name for p in FOLDER.glob("*/company.yaml"))


def read(company, name, missing=None):
    path = FOLDER / company / f"{name}.yaml"
    return missing if missing is not None and not path.exists() else check.read(path)


def teams(company):
    """The teams that the buttons of the customer's page call. See settings.yaml."""
    return (check.read(FOLDER / "settings.yaml").get(company) or {}).get("chat") or {}


def concepts_of(kind, card):
    if kind == "concept":
        return [card["id"]]
    if kind in ("product", "reason"):
        return [card["concept"]]
    return [card["target"]] if kind == "action" else card.get("concepts", [])


def seen(model, cards, market, assistant):
    """Rows of the table card. A small company without topics gets one for each concept."""
    view = check.for_assistant(model, check.in_market(cards, market), assistant)
    topics, questions = view["topic"], {}
    for a in view["article"].values():
        questions.setdefault(a.get("topic") or a["concepts"][0], []).extend(a["questions"])
    if not topics:
        topics = {k: {"id": k, "_dep": c["_dep"], "name": c["name"], "covers": "; ".join(questions.get(k, [])) or c["definition"], "concepts": [k]}
                  for k, c in view["concept"].items()}
    for kind, group in {**view, "topic": topics}.items():
        for key, card in group.items():
            topic = card.get("topic") or card["concepts"][0] if kind == "article" else None
            words = (card["name"], card["covers"], " ".join(questions.get(key, []))) if kind == "topic" else (None, None, None)
            yield (market, assistant, kind, key, card["_dep"], topic, concepts_of(kind, card),
                   as_jsonb({f: v for f, v in card.items() if f not in LEFT_OUT}), *words)


def from_files(company):
    """What a release is made of, read from the company's folder: its documents and its cards."""
    cards, errors = check.load(FOLDER / company)
    if errors:
        raise ValueError(problems(errors))
    return {"model": check.read(FOLDER / "model.yaml"), "company": read(company, "company"), "languages": read(company, "languages"),
            "effects": check.read(FOLDER / "settings.yaml")[company]["effects"]}, cards


def cards_of(db, release):
    """The same, read from a release. Equal to the files it came from."""
    documents = {r["name"]: r["body"] for r in db.all("select name, body from document where release = %s", release)}
    if not documents:
        raise ValueError(f"There is no release {release}")
    cards = {kind: {} for kind in ["department", *check.PLURAL]}
    for r in db.all("select kind, id, body from source_card where release = %s order by kind, position", release):
        card = r["body"]
        if "reviewed" in card:      # JSON has no dates
            card["reviewed"] = datetime.date.fromisoformat(card["reviewed"])
        cards[r["kind"]][r["id"]] = card
    return documents, cards


def check_all(company_documents, cards):
    """The problems of a company's cards, or an empty list."""
    model, info, languages = (company_documents[k] for k in ("model", "company", "languages"))
    errors = check.check_variants(model, cards, info["markets"]) + check.check_languages(cards, info, languages, model)
    for market in info["markets"]:
        errors = errors or check.check_cards(model, check.in_market(cards, market))
    return errors


def problems(errors):
    return "The cards have problems and were not loaded:\n" + "\n".join(errors)


def insert_release(c, company, documents, cards, note="", origin="files", parent=None):
    """Checks the cards and saves them as a release that customers do not get, inside the caller's transaction. Returns its id."""
    errors = check_all(documents, cards)
    if errors:
        raise ValueError(problems(errors))
    model, markets = documents["model"], documents["company"]["markets"]
    release = c.execute("insert into release (company, note, origin, parent) values (%s, %s, %s, %s) returning id", (company, note, origin, parent)).fetchone()["id"]
    with c.cursor() as cur:
        cur.executemany("insert into document values (%s, %s, %s)", [(release, k, as_jsonb(v)) for k, v in documents.items()])
        cur.executemany("insert into source_card (release, kind, id, department, body, position) values (%s, %s, %s, %s, %s, %s)",
                        [(release, kind, k, x["_dep"], as_jsonb(x), n) for kind, group in cards.items() for n, (k, x) in enumerate(group.items())])
        cur.executemany("""insert into card values (%s, %s, %s, %s, %s, %s, %s, %s, %s,
                           setweight(to_tsvector('english', %s), 'A') || setweight(to_tsvector('english', %s), 'B') || setweight(to_tsvector('english', %s), 'C'))""",
                        [(release, *row) for market in markets for who in model["assistants"] for row in seen(model, cards, market, who)])
    return release


def build(db, company, documents, cards, note="", origin="files", parent=None):
    """A release to test, in a transaction of its own. Customers keep the one they have."""
    with db.tx() as c:
        return insert_release(c, company, documents, cards, note, origin, parent)


def load(db, company, note=""):
    """Publishes the cards of the files as a new release. If anything fails, the previous one stays."""
    documents, cards = from_files(company)
    with db.tx() as c:
        release = insert_release(c, company, documents, cards, note)
        activate(c, company, release)
    return release


def activate(c, company, release):
    c.execute("select pg_advisory_xact_lock(7262, hashtext(%s))", (company,))     # two at once take turns
    c.execute("update release set active = false where company = %s and active", (company,))
    if not c.execute("update release set active = true, activated = now() where company = %s and id = %s", (company, release)).rowcount:
        raise ValueError(f"{company} has no release {release}")


def delete(db, company, release):
    """Only a release that customers do not get and no conversation uses. The experiments that ran on it keep their results."""
    row = db.one("select active, (select count(*) from conversation where release = r.id) as talks from release r where company = %s and id = %s", company, release)
    if not row:
        raise ValueError(f"{company} has no release {release}")
    if row["active"]:
        raise ValueError(f"Release {release} is the one customers use, so it was not deleted")
    in_use = f"Release {release} was not deleted: {row['talks'] or 'some'} conversation{'s use' if row['talks'] != 1 else ' uses'} it"
    if row["talks"]:
        raise ValueError(in_use)
    try:
        if not db.run("delete from release where company = %s and id = %s and not active", company, release):
            raise ValueError(f"Release {release} has just changed, so it was not deleted. Look at it again")
    except ForeignKeyViolation:     # a conversation began meanwhile
        raise ValueError(in_use) from None


def seed(db, company, space=None):
    """The invented customers, as at the beginning, in a space of their own."""
    space, state = space or company, read(company, "state")
    clear(db, space)
    with db.tx() as c, c.cursor() as cur:
        cur.executemany("insert into human_agent values (%s, %s, %s)", [(space, k, as_jsonb(a)) for k, a in state.pop("agent").items()])
        cur.executemany("insert into thing values (%s, %s, %s, %s, %s)",
                        [(space, kind, k, x["owner"], as_jsonb(x)) for kind, group in state.items() for k, x in group.items()])


def clear(db, space):
    with db.tx() as c:
        c.execute("delete from snapshot s using conversation v where v.space = %s and starts_with(s.key, 'session/' || v.id || '/')", (space,))
        for table in ("thing", "human_agent", "conversation", "action_done", "to_sign", "support_case", "event"):
            c.execute(f"delete from {table} where space = %s", (space,))
