"""What the home page says: the two products, the rule that both of them follow, what they share and what waits for whoever is signed in.
Everybody can open it, also without having said who they are, so only names, plain counts and a rule that customers are told leave here."""
from assistant.loading import check
from flows import cards

from . import cases, flows, inbox, people, second

COUNTS = """select (select count(*) from person where company = %s) as people,
    (select count(*) from flow_case where company = %s and state not in ('finished', 'closed')) as open"""


def _with_flows(db, company):
    """This company if it has flows. If not, another one that has them, as an example of what they are."""
    if cards.there(company):
        return company
    rows = db.all("select company from release where active and company not like '%%~check' order by company")
    return next((r["company"] for r in rows if cards.there(r["company"])), None)


def _rule(desk):
    """A rule that an action of the assistant and a step of a flow both follow, as each country has it. None if they share none."""
    here = {m: check.in_market(desk.cards, m) for m in desk.markets}
    first = next(iter(here.values()))
    for id in first["policy"]:
        uses = [a for a in first["action"].values() if id in a["policies"]]
        ours, theirs = [a for a in uses if "uses" not in a], [a for a in uses if "uses" in a]
        if ours and theirs:
            return {"id": id, "countries": [{"id": m, "name": desk.markets[m], "says": here[m]["policy"][id]["rule"]} for m in here],
                    "assistant": ours[0]["name"], "flow": desk.flows[theirs[0]["target"]]["name"], "step": theirs[0]["name"]}
    return None


def _waiting(db, company, who):
    """How much waits for this person, in the two products. What they may not open is not here."""
    found = []
    if people.somewhere(who, "handle_case"):
        mine = [c for c in flows.CALLS["flows_list"](db, company, who, {})["cases"] if c["yours"]]
        found += [{"product": "flows", "page": "flows", "name": "Flow cases", "n": len(mine)}] if cards.there(company) else []
        found.append({"product": "assistant", "page": "cases", "name": "Cases of customers", "n": cases.list_(db, company, who, {})["totals"]["mine"]})
    if people.somewhere(who, "sign_second"):
        found.append({"product": "assistant", "page": "signatures", "name": "Second signatures", "n": len(second.list_(db, company, who, {})["signatures"])})
    if any(people.somewhere(who, verb) for verb in ("sign_as_owner", "sign_as_market", "sign_as_risk", "sign_as_actions", "sign_language")):
        found.append({"product": "assistant", "page": "inbox", "name": "Changes to sign", "n": inbox.list_(db, company, who, {})["totals"]["sign"]})
    return found


def portal(db, company, who, given):
    example = _with_flows(db, company)
    desk = flows.Desk(db, example, who) if example else None
    names = {r["kind"]: r["n"] for r in db.all("select c.kind, count(*) as n from source_card c join release r on r.id = c.release where r.company = %s and r.active group by c.kind", company)}
    if desk and example == company:      # with the cards that only the flows have
        names |= {k: len(desk.cards[k]) for k in ("concept", "policy")}
    return {"counts": {**db.one(COUNTS, company, company), **{k: names.get(k, 0) for k in ("article", "concept", "policy", "action")}},
            "flows": desk and {"company": example, "name": db.one("select d.body->>'name' as name from document d join release r on r.id = d.release where r.company = %s and r.active and d.name = 'company'", example)["name"],
                               "here": example == company, "names": [f["name"] for f in desk.flows.values()], "rule": _rule(desk)},
            "waiting": _waiting(db, company, who) if who else []}


CALLS = {"portal": portal}
