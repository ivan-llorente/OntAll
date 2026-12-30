"""How often the AI is right when it says that something else is already said, with 54 invented articles about an invented bank. It calls the API and costs money. It has a database of its own, with the bank of the tests (tests/knowledge/), which goes away at the end.
Usage: uv run python measure_disagreements.py [--model claude-haiku-5-5] [--parallel N]
Each set has articles that do not agree with what is published, and traps. The bar to keep it on, for each set: at least 8 of 10 seen, at most 1 of 10 traps that stop somebody, and the right label in 9 of 10 of those seen.
The first set has been used to correct the product, and the second one has not: it is the fair one.
They were written to compare options: a company should measure it again with articles of its own."""
import argparse
import concurrent.futures
import os
import pathlib

from tests import apart

if __name__ == "__main__":
    apart.begin()      # the bank of the tests is bigger than the one of the example, and these articles are about it

import evaluate  # noqa: E402
import load  # noqa: E402
from assistant.agents import provider  # noqa: E402
from assistant.db import Database  # noqa: E402
from assistant.loading import check  # noqa: E402
from desk import disagreements  # noqa: E402

COMPANY, CASES = "banco-de-pruebas", pathlib.Path(__file__).parent / "tests/files/disagreements.yaml"
BAR = {"seen": 0.8, "false": 0.1, "label": 0.9}


def look_at(db, case):
    """What the program would know of an article that somebody is writing, without a draft."""
    first = (case.get("against") or [None])[0]
    published = disagreements.drafts._cards(db, disagreements.drafts.active(db, COMPANY))[1]["article"]
    like = published.get(first) or next(iter(published.values()))
    body = {"id": "measured", "_dep": like["_dep"], "topic": case["topic"], "questions": [case["asks"]], "answer": case["answer"], "concepts": like["concepts"], **({"markets": case["markets"]} if "markets" in case else {})}
    return disagreements.Look(db, {"id": 0, "company": COMPANY}, {("article", "measured"): {"before": None, "body": body}})


def shown(look, says=None):
    """What whoever writes would see: what code finds alone, and what the AI adds to it."""
    code, says = {(c.other.kind, c.other.id): c for c in look.clashes("measured")}, says or {}
    both = {k: disagreements.disagreeing.together(code.get(k), *says.get(k, ("", None, ""))[1:]) for k in {*code, *says}}
    return {k: (c.label if c else "nothing", c) for k, c in both.items()}


def score(case, says):
    """What became of a case: whether the clash was seen, whether something was pointed out that is not one, and whether its label is right."""
    clashes = {k[1]: label for k, (label, found) in says.items() if found and found.blocks}
    doubts = [k[1] for k, (_, found) in says.items() if found and found.label == disagreements.disagreeing.DOUBT]
    against = case.get("against") or []
    seen = [clashes[x] for x in against if x in clashes]
    wanted = case.get("label")
    return {"id": case["id"], "set": case.get("set", "first"), "trap": not against, "seen": bool(seen), "false": not against and bool(clashes), "label": bool(seen) and all(x in ([wanted] if isinstance(wanted, str) else wanted) for x in seen), "said": clashes, "doubts": doubts}


def summary(all_):
    real, traps = [x for x in all_ if not x["trap"]], [x for x in all_ if x["trap"]]
    seen = sum(x["seen"] for x in real)
    result = {"seen": seen, "of": len(real), "false": sum(x["false"] for x in traps), "traps": len(traps), "label": sum(x["label"] for x in real)}
    return {**result, "passes": seen >= BAR["seen"] * len(real) and result["false"] <= BAR["false"] * len(traps) and result["label"] >= BAR["label"] * seen}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--model", help="another model, to compare it")
    parser.add_argument("--parallel", type=int, default=6, help="how many articles at once")
    given = parser.parse_args()
    if given.model:
        os.environ["MODEL_ID"] = given.model
    engine = provider()
    if not engine["ready"]:
        raise SystemExit(f"{engine['key']} is not set, so the model cannot be called.")
    db, model, cases = Database(), evaluate.Counted(engine), check.read(CASES)
    db.prepare()
    load.bring(db, COMPANY)

    def one(case):
        look = look_at(db, case)
        try:
            says = disagreements.compared(engine, model, look, "measured", {k: look.views(*k) for k in look.candidates("measured", disagreements.setting(db, COMPANY, "disagree.candidates"))})
            return {**score(case, shown(look, says)), "alone": score(case, shown(look))}
        except Exception as error:
            return {**score(case, {}), "failed": f"{type(error).__name__}: {error}"[:300]}
    with concurrent.futures.ThreadPoolExecutor(given.parallel) as pool:
        all_ = list(pool.map(one, cases))
    db.close()
    if failed := [x for x in all_ if "failed" in x]:      # half a measure is not a measure
        raise SystemExit(f"{len(failed)} of {len(all_)} articles got no answer from {engine['model']}, so there is no result. The first: {failed[0]['failed']}")
    for x in all_:
        fine = not x["false"] if x["trap"] else x["seen"] and x["label"]
        print("ok " if fine else "BAD", x["id"], x["said"] or "nothing", f"Only shown, both can be true: {x['doubts']}" if x["doubts"] else "")
    used = model.total()
    print(f"\n{engine['model']}")
    for name in ("first", "second"):
        s = summary([x for x in all_ if x["set"] == name])
        alone = summary([x["alone"] for x in all_ if x["set"] == name])
        print(f"The {name} set: code alone, {alone['seen']} of {alone['of']} seen and {alone['false']} of {alone['traps']} traps pointed out. With the AI, {s['seen']} of {s['of']} seen, {s['label']} of them with the right label, {s['false']} of {s['traps']} traps pointed out. {'It passes the bar.' if s['passes'] else 'It does not pass the bar.'}")
    print(f"{used['calls']} calls, cost: {evaluate.cost(engine['model'], used)}")


if __name__ == "__main__":
    main()
