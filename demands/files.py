"""The demands written in demands.yaml, in the folder of a company. All of them are invented: this repository is public."""
import datetime

from .bringing import Written
from .demand import Area, Demand, Refused, Text

WANTED, MORE = {"id", "area", "title", "asks", "why", "applies_when", "since"}, {"draft", "retired_on", "replaced_by"}
DATES = {"since", "retired_on"}


def read(data):
    """(areas, demands) of what the file says. Something missing, unknown or of another kind stops it: a demand with a hole must not look whole."""
    areas = {a["id"]: Area(a["id"], a["name"], a.get("ask")) for a in data.get("areas", [])}
    written = {}
    for x in data.get("demands", []):
        name = x.get("id") or x.get("title") or "a demand"
        if odd := (WANTED - x.keys()) | (x.keys() - WANTED - MORE):
            raise Refused(f"{name}: these fields are missing or unknown: {', '.join(sorted(odd))}")
        for field, value in x.items():
            kind = datetime.date if field in DATES else bool if field == "draft" else str
            if type(value) is not kind or value == "":
                raise Refused(f"{name}: {field} is not well written")
        if x["area"] not in areas:
            raise Refused(f"{name}: there is no area {x['area']}")
        if x["id"] in written:
            raise Refused(f"{name}: it is written twice")
        written[x["id"]] = Written(Demand(x["id"], areas[x["area"]], (), x.get("retired_on"), x.get("replaced_by")),
                                   Text(*(x[f] for f in ("title", "asks", "why", "applies_when", "since"))), x.get("draft", False))
    return list(areas.values()), list(written.values())
