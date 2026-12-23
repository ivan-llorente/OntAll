"""Takes a company's cards from its files to the database. The content ingesters will write to the same place."""
import pathlib
import sys

from .db import as_jsonb

FOLDER = pathlib.Path(__file__).resolve().parent.parent / "knowledge"
sys.path.insert(0, str(FOLDER))
import check  # noqa: E402  the cards' own checker and gate

LEFT_OUT = {"id", "_dep", "source", "needs_market_answer", "checks", "topic", "reviewed"}   # not for the model, or already in a column


def companies():
    return sorted(p.parent.name for p in FOLDER.glob("*/company.yaml"))


def read(company, name, missing=None):
    path = FOLDER / company / f"{name}.yaml"
    return missing if missing is not None and not path.exists() else check.read(path)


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


def load(db, company, note=""):
    """Checks the cards and publishes them as a new release. If anything fails, the previous one stays."""
    model, info, languages = check.read(FOLDER / "model.yaml"), read(company, "company"), read(company, "languages")
    cards, errors = check.load(FOLDER / company)
    errors = errors or check.check_variants(model, cards, info["markets"]) + check.check_languages(cards, info, languages)
    for market in info["markets"]:
        errors = errors or check.check_cards(model, check.in_market(cards, market))
    if errors:
        raise ValueError("The cards have problems and were not loaded:\n" + "\n".join(errors))
    documents = {"model": model, "company": info, "languages": languages, "effects": check.read(FOLDER / "settings.yaml")[company]["effects"]}
    with db.tx() as c:
        c.execute("select pg_advisory_xact_lock(7262, hashtext(%s))", (company,))
        release = c.execute("insert into release (company, note) values (%s, %s) returning id", (company, note)).fetchone()["id"]
        with c.cursor() as cur:
            cur.executemany("insert into document values (%s, %s, %s)", [(release, k, as_jsonb(v)) for k, v in documents.items()])
            cur.executemany("insert into source_card (release, kind, id, department, body, position) values (%s, %s, %s, %s, %s, %s)",
                            [(release, kind, k, x["_dep"], as_jsonb(x), n) for kind, group in cards.items() for n, (k, x) in enumerate(group.items())])
            cur.executemany("""insert into card values (%s, %s, %s, %s, %s, %s, %s, %s, %s,
                               setweight(to_tsvector('english', %s), 'A') || setweight(to_tsvector('english', %s), 'B') || setweight(to_tsvector('english', %s), 'C'))""",
                            [(release, *row) for market in info["markets"] for who in model["assistants"] for row in seen(model, cards, market, who)])
        activate(c, company, release)
    return release


def activate(c, company, release):
    c.execute("update release set active = false where company = %s and active", (company,))
    if not c.execute("update release set active = true where company = %s and id = %s", (company, release)).rowcount:
        raise ValueError(f"{company} has no release {release}")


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
