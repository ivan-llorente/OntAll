"""Takes a company's cards from its files to the database. The content ingesters will write to the same place."""
import datetime
import os
import pathlib
import sys

import yaml
from psycopg.errors import ForeignKeyViolation

from . import texts, variants
from .db import as_jsonb

FOLDER = pathlib.Path(os.environ.get("KNOWLEDGE") or pathlib.Path(__file__).resolve().parent.parent / "knowledge")      # KNOWLEDGE: another folder of companies, as the tests have
sys.path.insert(0, str(FOLDER))
import check  # noqa: E402  the cards' own checker and gate

LEFT_OUT = {"id", "_dep", "source", "needs_market_answer", "checks", "exception", "second_signature", "signature_minutes", "topic", "reviewed", "only_customers", "opening", "products", "backend"}   # not for the model, or already in a column


def companies():
    return sorted(p.parent.name for p in FOLDER.glob("*/company.yaml"))


def read(company, name, missing=None):
    path = FOLDER / company / f"{name}.yaml"
    return missing if missing is not None and not path.exists() else check.read(path)


def about(company):
    """What settings.yaml says of a company, or the one of its own folder, if it came from documents (bring.py)."""
    return check.read(FOLDER / "settings.yaml").get(company) or read(company, "settings", missing={}) or {}


def teams(company):
    """The teams that the buttons of the customer's page call. See settings.yaml."""
    return about(company).get("chat") or {}


def maintainer(company):
    """Who looks after the assistant itself: the id of a person, or None. See settings.yaml."""
    return about(company).get("maintainer")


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
    if not cards["topic"]:      # and not where its topics have no articles yet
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
            "effects": about(company)["effects"]}, cards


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


class Edited(ValueError):
    """What is published was changed in the console, and the files do not have it."""


def undone(db, company, cards, documents=None):
    """The active release, and what people changed in it from the console that these cards do not have: [(kind, id, card or nothing, title of the draft)].
    With `documents`, also the words and the fixed texts that they do not have."""
    row = active = db.one("select id, origin, parent from release where company = %s and active", company)
    came = []      # the releases from the console, up to the files that they began from
    while row and row["origin"] == "draft":
        came.append(row["id"])
        row = db.one("select id, origin, parent from release where id = %s", row["parent"])
    if not came:
        return active, []
    (papers, now), (old, first) = cards_of(db, active["id"]), cards_of(db, row["id"]) if row else (None, None)      # that first one may have been deleted
    edits = db.all("select e.kind, e.card, e.body, d.title from draft d join draft_edit e on e.draft = d.id where d.release = any(%s) order by d.release", came)
    titles = {(r["kind"], id): r["title"] for r in edits for id in (r["body"] or {} if r["kind"] == texts.KIND else [r["card"]])}
    def said(card):      # the date of the last review alone is not a change of the content
        return card and {k: v for k, v in card.items() if k != "reviewed"}
    found = []
    for kind in now:
        for id in dict.fromkeys([*now[kind], *(first or cards)[kind]]):
            mine = said(now[kind].get(id))
            if (not first or mine != said(first[kind].get(id))) and mine != said(cards[kind].get(id)):
                found.append((kind, id, mine, titles.get((kind, id))))
    if documents:
        there, began, files = (texts.flat(x["languages"]) if x else None for x in (papers, old, documents))
        found += [(texts.KIND, address, said, titles.get((texts.KIND, address))) for address, said in there.items()
                  if (began is None or said != began.get(address)) and address in files and said != files[address]]
    return active, found


def load(db, company, note="", replace=False):
    """Publishes the cards of the files as a new release. If anything fails, the previous one stays.
    It does not undo what people changed from the console, unless it is told to `replace` it."""
    documents, cards = from_files(company)
    with db.tx() as c:
        take_turn(c, company)      # nobody publishes between looking and loading
        active, lost = undone(db, company, cards, documents)
        if lost and not replace:
            raise Edited(f"{company}: the published content was edited in the console (release {active['id']}). Loading the files would undo {len(lost)} change{'s' if len(lost) != 1 else ''}:\n"
                         + "\n".join(f"  {kind} {id}{'' if card else ', which was removed'}{f': {title}' if title else ''}" for kind, id, card, title in lost)
                         + f"\nTo keep them, take them to the files first: uv run python load.py {company} --export FOLDER. To undo them: --replace")
        release = insert_release(c, company, documents, cards, note)
        activate(c, company, release, "files")
    return release


def take_turn(c, company):
    """Whoever publishes something of a company waits here until the one before has finished."""
    c.execute("select pg_advisory_xact_lock(7262, hashtext(%s))", (company,))


def export(db, company, folder):
    """Writes the published cards, and languages.yaml, as files that load.py reads back to the same ones. Returns their names."""
    folder = pathlib.Path(folder)
    if folder.exists() and (not folder.is_dir() or any(folder.iterdir())):
        raise ValueError(f"{folder} is not an empty folder, so nothing was written")
    row = db.one("select id from release where company = %s and active", company)
    if not row:
        raise ValueError(f"{company} has nothing published")
    (documents, cards), names = cards_of(db, row["id"]), []
    folder.mkdir(parents=True, exist_ok=True)
    for id, department in cards["department"].items():
        def tidy(card):
            return {"id": card["id"], **{k: v for k, v in card.items() if k not in ("id", "_dep")}}
        own = {check.PLURAL[kind]: [tidy(x) for x in cards[kind].values() if x["_dep"] == id] for kind in check.PLURAL}
        names.append(f"{id}.yaml")
        (folder / names[-1]).write_text(yaml.safe_dump({"department": tidy(department), **{k: v for k, v in own.items() if v}}, allow_unicode=True, sort_keys=False, width=160), encoding="utf-8")
    first = read(company, "languages", missing={}) if company in companies() else {}
    (folder / "languages.yaml").write_text(yaml.safe_dump(_ordered(documents["languages"], first), allow_unicode=True, sort_keys=False, width=160), encoding="utf-8")
    return [*names, "languages.yaml"]


def _ordered(value, like):
    """The same, with the order of the file that there was: the database does not keep that of a map."""
    if isinstance(value, dict) and isinstance(like, dict):
        return {k: _ordered(value[k], like.get(k)) for k in [*(k for k in like if k in value), *(k for k in value if k not in like)]}
    if isinstance(value, list) and isinstance(like, list) and len(value) == len(like):
        return [_ordered(a, b) for a, b in zip(value, like, strict=True)]
    return value


def activate(c, company, release, how=None):
    """Customers get this release from now on, and each piece that changes with it has a new version. `how`: "files" or "draft". Without it, somebody chose it in the terminal."""
    take_turn(c, company)
    row = c.execute("select active, activated, draft, note from release where company = %s and id = %s", (company, release)).fetchone()
    if not row:
        raise ValueError(f"{company} has no release {release}")
    if row["active"]:
        return
    before = c.execute("update release set active = false where company = %s and active returning id", (company,)).fetchone()
    c.execute("update release set active = true, activated = now() where id = %s", (release,))
    how = how or ("restored" if row["activated"] else "terminal")
    made = c.execute("insert into publication (company, release, how, draft, note) values (%s, %s, %s, %s, %s) returning id",
                     (company, release, how, row["draft"] if how == "draft" else None, row["note"])).fetchone()["id"]
    c.execute("select save_versions(%s)", (made,))
    c.execute("select save_autonomy(%s, %s, %s)", (company, release, not c.execute("select 1 from publication where company = %s and id < %s limit 1", (company, made)).fetchone()))
    variants.published(c, company, made, c.execute("select body->'markets' as m from document where release = %s and name = 'company'", (release,)).fetchone()["m"])
    texts.published(c, company, made, release, before and before["id"], how, about(company))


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
