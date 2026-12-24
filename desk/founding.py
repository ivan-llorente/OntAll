"""A company from a proposal (understanding.py): the files of a new one, or what is added to one that is already there. Its content comes later, as drafts that somebody signs.
What the page and the code say is the same in any company, so its texts are copied from those that the examples have."""
import datetime
import functools

import yaml

from assistant.loading import FOLDER, activate, check, companies, insert_release, read

from . import drafts, people

GENERAL = ("automatic", "confirm", "verify", "handover", "expired", "offer_person")      # the approved texts that are of no company
FILES = ("company", "languages", "people", "settings", "state", "questions", "cases")
FEW = "# Written by bring.py from the documents of the company, after somebody accepted it.\n"


@functools.cache
def general():
    """languages.yaml of the example with more languages: the texts of the page and of the code, which speak of no company."""
    return max((read(c, "languages") for c in companies() if not made_here(c)), key=lambda x: len(x["languages"]))


def languages():
    return general()["languages"]


def made_here(company):
    """Whether its folder was written by bring.py. Git does not see it: its documents may not be public."""
    return (FOLDER / company / ".gitignore").exists()


def _only(texts, known):
    return {name: {x: own[x] for x in known} for name, own in texts.items() if isinstance(own, dict) and set(known) <= own.keys()}


def _words(words):
    return {kind: words[part] for kind, part in (("words", "concept"), ("departments", "department"), ("markets", "market")) if words.get(part)}


def documents_of(proposal, owner):
    """What goes in each file of a new company."""
    about, known, of_all = proposal["company"], proposal["company"]["languages"], general()
    markets = {k: {f: v for f, v in m.items() if f != "time_zone"} for k, m in about["markets"].items()}
    zones, teams = {k: m["time_zone"] for k, m in about["markets"].items() if m.get("time_zone")}, list(proposal["departments"])
    return {
        "company": {"name": about["name"], "sector": about.get("sector") or "", "summary": about.get("summary") or "", "markets": markets},
        "languages": {"languages": {x: of_all["languages"][x] for x in known}, **_words(proposal["words"]), "approved_texts": _only({k: v for k, v in of_all["approved_texts"].items() if k in GENERAL}, known),
                      "interface_texts": _only(of_all["interface_texts"], known), "action_texts": {"fixed": _only(of_all["action_texts"]["fixed"], known), "lasts": _only(of_all["action_texts"]["lasts"], known), "states": {}, "actions": {}}},
        # Nobody signs what they wrote, and whoever gives access signs nothing: that is why there are three
        "people": {"owner": {"name": owner, "responsible": "Management", "permissions": [{"key": "owner"}, {"key": "risk"}]}, "quality": {"name": f"{owner} (tests)", "responsible": "Management", "permissions": [{"key": "quality"}]},
                   "access": {"name": f"{owner} (access)", "responsible": "Management", "permissions": [{"key": "access"}]}},
        "settings": {"maintains": teams[0], "maintainer": "quality", "chat": {"unsure": teams[0], "complaints": teams[0]}, "timezone": next(iter(zones.values()), "UTC"), "time_zones": zones, "effects": {}, "examples": {}},
        # One invented customer in each country, to try the chat with
        "state": {"customer": {f"test-{k.lower()}": {"owner": f"test-{k.lower()}", "name": f"Test customer {k}", "market": k, "state": "active"} for k in markets}, "agent": {}},
        "questions": [], "cases": []}


def cards_of(proposal):
    """The ontology as cards, by kind."""
    return {"department": {k: {**d, "owner": d.get("owner") or "Nobody yet", "_dep": k} for k, d in proposal["departments"].items()}, **{kind: {k: dict(x) for k, x in proposal[f"{kind}s"].items()} for kind in ("concept", "topic")}}


def wrong(documents, cards):
    """The problems of the ontology, before anything is written."""
    whole = {**{kind: {} for kind in ["department", *check.PLURAL]}, **cards}
    model = check.read(FOLDER / "model.yaml")
    return list(dict.fromkeys(check.check_languages(whole, documents["company"], documents["languages"], model) + check.check_variants(model, whole, documents["company"]["markets"]) + check.check_cards(model, whole)
                              + [f"{kind} {k}: there is no department {x['_dep']}" for kind in ("concept", "topic") for k, x in cards[kind].items() if x["_dep"] not in cards["department"]]))


def found(company, proposal, owner):
    """Writes the folder of a new company. If something does not fit, nothing is written."""
    folder = FOLDER / company
    if folder.exists():
        raise ValueError(f"There is already a folder {folder}")
    documents, cards = documents_of(proposal, owner), cards_of(proposal)
    if errors := wrong(documents, cards):
        raise ValueError("The proposal has problems, and nothing was written:\n" + "\n".join(errors))
    text = lambda x: yaml.safe_dump(x, allow_unicode=True, sort_keys=False, width=160)  # noqa: E731
    folder.mkdir()
    (folder / ".gitignore").write_text("# The content of a real company does not go to the repository. Delete this file if it has to.\n*\n", encoding="utf-8")
    for name in FILES:
        (folder / f"{name}.yaml").write_text(FEW + text(documents[name]), encoding="utf-8")
    plain = lambda x: {k: v for k, v in x.items() if k != "_dep"}  # noqa: E731
    for k, d in cards["department"].items():
        own = {check.PLURAL[kind]: [plain(x) for x in cards[kind].values() if x["_dep"] == k] for kind in ("concept", "topic")}
        name = k if f"{k}.yaml" not in check.NOT_CARDS else f"team-{k}"
        (folder / f"{name}.yaml").write_text(FEW + text({"department": plain(d), **{p: x for p, x in own.items() if x}}), encoding="utf-8")
    return folder


def extend(db, company, proposal):
    """Adds the new departments, concepts and topics to what is published. Customers notice nothing: a topic without articles is not in the map. Returns the release, or None if there is nothing new."""
    new = cards_of(proposal)
    if not any(new.values()):
        return None
    before = drafts.active(db, company)
    documents, cards = drafts._cards(db, before)
    for kind, group in new.items():
        if twice := group.keys() & cards[kind].keys():
            raise ValueError(f"{company} already has these: {', '.join(sorted(twice))}")
        cards[kind].update(group)
    words = documents["languages"]
    documents["languages"] = {**words, **{name: {**(words.get(name) or {}), **own} for name, own in _words({k: v for k, v in proposal["words"].items() if k != "market"}).items()}}
    with db.tx() as c:
        release = insert_release(c, company, documents, cards, f"Ontology for new documents, {datetime.date.today()}", "draft", before)
        activate(c, company, release)
        people.note(c, company, people.Person(company, "bring", "The command line", True, None, None, ()), "added to the ontology", "release", release, {k: list(x) for k, x in new.items() if x})
    return release


def there(db, company):
    """What a company already has, for the next documents: (its company.yaml with its languages, {department, concept, topic})."""
    documents, cards = drafts._cards(db, drafts.active(db, company))
    if cards["article"] and not cards["topic"]:
        raise ValueError(f"{company} keeps its articles without topics, so there is nowhere to put new ones. Give it topics first.")
    return {**documents["company"], "languages": list(documents["languages"]["languages"])}, {k: cards[k] for k in ("department", "concept", "topic")}

