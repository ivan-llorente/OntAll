"""Bringing the demands that are written in a file. Nobody has approved them, and they say so. A demand that is no longer in the file stays: it is retired, never deleted."""
import dataclasses

from .demand import Demand, check


@dataclasses.dataclass(frozen=True)
class Written:
    """A demand as a file says it, with a single text."""
    demand: Demand      # without versions
    text: object
    draft: bool = False


def bring(store, company, areas, written, day):
    """Keeps what is new or has changed, all or nothing. Returns how many versions came in. `store`: the demands of postgres.py, inside a transaction."""
    before, new, after = {d.id: d for d in store.all(company)}, {}, {}
    for w in written:
        old = before.get(w.demand.id)
        versions = old.versions if old else ()
        if version := dataclasses.replace(w.demand, versions=versions).rewritten(w.text, w.draft, day):
            new[w.demand.id] = version
            versions = (*(v for v in versions if v.number != version.number), version)
        after[w.demand.id] = dataclasses.replace(w.demand, versions=versions)
    check([*after.values(), *(d for id, d in before.items() if id not in after)])
    store.keep(company, areas, list(after.values()), new)
    return len(new)
