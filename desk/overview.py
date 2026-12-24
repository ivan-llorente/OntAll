"""What the home page says: how much there is in each part of the system, and some published questions whose answer depends on the country.
Everybody who works in the company can open that page, so only what customers get and plain counts leave here, and the counts only for whoever has a permission."""
import functools

import experiments
from assistant import stops

from . import content, people

EXAMPLES = 3       # questions on the page
SHORT = 180        # characters: a longer answer does not fit beside the title
COUNTS = """select
    (select count(*) from source where company = %s and state = 'in_use') as documents,
    (select count(*) from source where company = %s and state = 'in_use' and weight is null) as unweighed,
    (select count(*) from draft where company = %s and state in ('open', 'returned')) as drafts,
    (select count(*) from draft where company = %s and state = 'in_review') as to_sign,
    (select count(*) from conversation where space = %s and not test) as talks,
    (select count(*) from support_case where space = %s and closed is null and not waiting) as cases,
    (select count(*) from test_item where company = %s and current and state = 'active') as tests"""


@functools.lru_cache(maxsize=8)
def _pieces(db, company, release):
    """The articles that customers get, with their answer in each country, those that change most between countries first. A release never changes."""
    c, result = content.release_of(db, company, release), []
    for r in db.all("select id, topic, department, body from source_card where release = %s and kind = 'article' order by position, id", release):
        card = r["body"]
        if content.internal(c, "article", card) or not card.get("questions"):
            continue
        answers = {m: content.in_market(card, m)["answer"] for m in content.markets_of(c, card)}
        if answers and all(len(a) <= SHORT and "[Missing" not in a for a in answers.values()):
            result.append({"id": r["id"], "topic": r["topic"], "department": r["department"], "question": card["questions"][0], "reviewed": card.get("reviewed"), "answers": answers})
    return sorted(result, key=lambda x: (-len(set(x["answers"].values())), -sum(map(len, x["answers"].values()))))


def _examples(db, company, c):
    """One of each department, so that they are not all about the same thing. Nothing that is stopped now."""
    stopped, chosen = stops.active(db.all, company), {}
    for x in _pieces(db, company, c.release):
        answers = {m: a for m, a in x["answers"].items() if not stops.of(stopped, "article", x["id"], m) and not stops.of(stopped, "topic", x["topic"], m)}
        if answers and x["department"] not in chosen:
            chosen[x["department"]] = {**x, "answers": [{"market": m, "name": c.info["markets"][m]["name"], "text": a} for m, a in answers.items()]}
        if len(chosen) == EXAMPLES:
            break
    return [{**x, "topic_id": x["topic"], "topic": content.title("topic", {**content.topic_of(c, x["topic"])["body"], "id": x["topic"]})} for x in chosen.values()]


def overview(db, company, who, given):
    c = content.release_of(db, company, db.one("select id from release where company = %s and active", company)["id"])
    if people.only_reads(who):      # not even how many drafts there are
        return {"examples": _examples(db, company, c), "counts": None, "last": None}
    pieces = {r["kind"]: r["n"] for r in db.all("select kind, count(*) as n from source_card where release = %s group by kind", c.release)}
    last = next((r for r in experiments.history(db, company) if r["finished"] and r["done"] and r["purpose"] == "run"), None)
    return {"examples": _examples(db, company, c),
            "counts": {**db.one(COUNTS, *[company] * COUNTS.count("%s")), "articles": pieces.get("article", 0), "topics": pieces.get("topic", 0), "policies": pieces.get("policy", 0), "actions": pieces.get("action", 0),
                       "markets": len(c.info["markets"]), "languages": len(c.languages["languages"])},
            "last": last and {k: last[k] for k in ("id", "good", "done", "model")}}


CALLS = {"overview": overview}
