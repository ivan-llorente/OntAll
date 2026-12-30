"""Finds out what the cards of a flow leave without a way out, before any case gets there. Each one is a question for operations: nobody has written what is done then.
It tries every situation that the limits of the cards tell apart, such as just above and just below an amount, with every step that anybody could do."""
import collections
import itertools

from assistant.loading import check

from .planning import STRONG, Case, Planner, changes, value_of

MOST = 6000      # situations that are looked at. Beyond that, it says that it has not seen them all


def _limits(planner, origin):
    """For each datum of a thing that the rules read, the values that they tell apart: a number is tried at the limit and just above, a yes or no both ways, and a word as it is and as another one."""
    found, staff = collections.defaultdict(list), [p for p in planner.staff.values()]
    policies = [c for a in planner.actions for p in a["policies"] for c in planner.cards["policy"][p]["checks"]]
    own = [c for a in planner.actions for c in [*a["conditions"], *check.signature_when(a), *check.signature_when(a, "proof")]]
    for left, op, right in [*policies, *own]:
        kind, _, field = left.partition(".")
        if kind != origin:
            continue
        values = [p[right.partition(".")[2]] for p in staff] if isinstance(right, str) and right.startswith("agent.") else right if isinstance(right, list) else [right]
        for v in values:
            if isinstance(v, bool):
                found[field] += [v, not v]
            elif not isinstance(v, (int, float)):
                found[field] += [v] if isinstance(v, str) else []
            else:
                found[field] += [v, v + 0.01 if isinstance(v, float) else v + 1]
    return {k: list(dict.fromkeys(v)) for k, v in found.items()}


def _things(planner, origin, concept):
    """Each thing of a kind that the rules would treat in another way."""
    limits = _limits(planner, origin)
    for field, values in limits.items():
        if field == "state":
            limits[field] = [*values, *(x for x in concept.get("states", []) if x not in values)][:len(values) + 1]
    for these in itertools.product(*limits.values()):
        yield dict(zip(limits, these, strict=True))


def _answers(action, planner, facts, context):
    """What may be known after a step: each choice of a person, each answer that the rules tell apart, and that nobody answers."""
    if action.get("choices"):
        return [changes(action, {}, context, choice) for choice in action["choices"]]
    if action.get("wait"):
        return [*(changes(action, {"answer": x}, context) for x in action["wait"].get("answers") or [None]), action["wait"]["if_silent"]]
    asked = {k: v for k, v in action["sets"].items() if isinstance(v, str) and v.startswith("$")}
    if not asked:
        return [changes(action, {}, context)]
    limits, fixed = _limits(planner, planner.case.flow), {k: value_of(v, context) for k, v in action["sets"].items() if k not in asked}
    numbers = [facts[k] for k in facts if isinstance(facts[k], (int, float)) and not isinstance(facts[k], bool)]
    options = {k: limits.get(k) or [*numbers, "known"] for k in asked}
    return [{**fixed, **dict(zip(options, these, strict=True))} for these in itertools.product(*options.values())]


def dead_ends(model, cards, flow, market, staff, signers):
    """{questions: [{says, step, when, times}], seen, stuck, whole}. A situation is without a way out if nobody of the team may do anything that leads to the goal."""
    here = check.in_market(cards, market)
    concept, base = here["concept"][flow], Case("?", flow, market, dict.fromkeys(here["concept"][flow]["data"]))
    probe = Planner(model, cards, base, {}, staff, signers)
    with_customer = list(concept["starts"]) != ["schedule"]
    kinds = [*(["customer"] if with_customer else []), *(concept.get("about") or [])]
    questions, seen, stuck = {}, 0, 0
    people = [k for k, p in staff.items() if p["kind"] == "person" and k not in signers][:2]
    for these in itertools.product(*(list(_things(probe, k, here["concept"][k])) for k in kinds)):
        things = dict(zip(kinds, these, strict=True))
        world = {k: {"?": {"owner": "?", "market": market, "name": "?", **thing}} for k, thing in things.items()}
        for registered in people if "registered_by" in base.facts and with_customer else [None]:
            facts = {**base.facts, **{f: "?" for asks in concept["starts"].values() for f in asks}, "owner": "?" if with_customer else None, **({"registered_by": registered} if "registered_by" in base.facts else {})}
            done, queue = set(), collections.deque([(facts, STRONG if with_customer else "none")])
            while queue and seen < MOST:
                now, verification = queue.popleft()
                if (key := repr(now)) in done:
                    continue
                done.add(key)
                seen += 1
                planner = Planner(model, cards, Case("?", flow, market, now, "?" if with_customer else None, verification, [registered] if registered else []), world, staff, signers)
                if planner.finished():
                    continue
                able = [a for a in planner.actions if planner.who_may(a)]
                if not able:
                    stuck += 1
                    known = {k.replace("_", " "): v for k, v in now.items() if v not in (None, "?") and k not in ("owner", "registered_by")}
                    for action, rule, says in planner.obstacles() or [({"name": ""}, repr(known), "No card says how to go on.")]:      # without a rule that says why, each thing that the case may know is another question
                        one = questions.setdefault((action["name"], rule), {"step": action["name"], "says": says, "times": 0, "when": {**{f"{k} {f}".replace("_", " "): v for k, t in things.items() for f, v in t.items()}, **known}})
                        one["times"] += 1
                context = planner.context(now)
                queue.extend(({**now, **found}, verification) for a in able for found in _answers(a, planner, now, context))
    return {"questions": sorted(questions.values(), key=lambda q: -q["times"]), "seen": seen, "stuck": stuck, "whole": seen < MOST}
