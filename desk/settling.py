"""What came out of the documents, for a person to look at: the pieces of a topic beside the passages that prove them, and the passages that no piece uses."""
import collections

from . import drafts, extracting, people, risk, sources, wording
from .content import ORDER, number, one_of, release_of, text, title
from .errors import Mistake, NotAllowed

WAYS = ("piece", "existing", "not_knowledge", "asked", "no_kind")      # out for a passage without a place
STATES = ("used", "not_knowledge", "history", "future", "loose", "unread", "waiting")
HIDDEN = "This passage is of a source with internal content. Only people of its department read it."
TITLE = "It is a title. It is read with what is under it."


# ---- Where each passage has ended

def states(db, company, passages=None):
    """{passage: (state, why)} of every passage that counts today, once each: used, not_knowledge, history, future or loose and, until everything has been read and written, unread or waiting."""
    passages = extracting.gather(db, company) if passages is None else passages
    used = {r["p"] for r in db.all("select distinct unnest(e.passages) as p from evidence e join draft d on d.id = e.draft where d.company = %s and d.state = any(%s)", company, list(extracting.LIVE))}
    written = collections.defaultdict(set)
    for r in db.all("select topic, passages from extraction where company = %s and topic is not null and state = 'done'", company):
        written[r["topic"]] |= set(r["passages"])
    said, topics = {r["passage"]: r for r in db.all("select * from loose_passage")}, extracting.topics_of(release_of(db, company, drafts.active(db, company)))

    def state(i, p):
        read, person = p["read"], said.get(i)
        if i in used:
            return "used", ""
        if p["time"]:
            return p["time"], ""
        if p["kind"] == "heading":
            return "not_knowledge", TITLE
        if person and person["decision"] == "not_knowledge":
            return "not_knowledge", "Somebody of the staff said so."
        if not read:
            return "unread", ""
        if not read["knowledge"]:
            return "not_knowledge", read["why"]
        if any(i not in written[t] for t in read["topics"] if t in topics):
            return "waiting", ""
        return "loose", ""
    return {i: state(i, p) for i, p in passages.items()}


def counted(found):
    return {s: n for s in STATES if (n := sum(x == s for x, _ in found.values())) or s in STATES[:5]}


def _place(p, sees):
    return {"id": p["id"], "source": p["source"], "source_name": p["source_name"], "weight": p["weight"], "language": p["language"], "place": p["place"], "date": p["since"] and p["since"].isoformat(),
            "text": p["text"] if sees else None, "cells": p["cells"] if sees else None, "hidden": None if sees else HIDDEN}


# ---- The pieces of a topic beside their passages

def _parts(kind, wanted, card):
    """The texts of a part of a piece, sentence by sentence: [(field, its name, [sentences])]."""
    for f in sorted((f for f in card if wanted.get(f) in ("text", "list", "map")), key=lambda f: (f != "questions", ORDER.index(wanted[f]), f)):
        value = card[f]
        if wanted[f] == "map":
            yield from ((f"{f}.{k}", f"{wording.label(f)}: {k.replace('_', ' ')}", risk.sentences(str(v))) for k, v in value.items())
        else:
            yield f, wording.label(f), [str(x) for x in value] if wanted[f] == "list" else [value] if f == "name" else risk.sentences(value)


def _piece(c, kind, id, edit, rows, weights):
    """A piece field by field, and by country, with the passages of each sentence. What has none says so."""
    body, before, wanted, markets, fields = edit["body"], edit["before"] or {}, drafts.fields_of(c.model, kind), c.info["markets"], []
    proved = {(r["field"], r["market"], r["text"]): r["passages"] for r in rows}
    changed = set(drafts.differing(edit["before"], body, markets))
    for m, part, was in [("", body, before), *((m, x, before.get("by_market", {}).get(m, {})) for m, x in body.get("by_market", {}).items())]:
        old = {f: set(s) for f, _, s in _parts(kind, wanted, was)}
        for f, name, sentences in _parts(kind, wanted, part):
            linked = [(s, proved.get((f, m, s), [])) for s in sentences]
            if (f"by_market.{m}" if m else f.partition(".")[0]) not in changed and not any(ids for _, ids in linked):
                continue
            fields.append({"field": f, "country": markets[m]["name"] if m else None, "name": name, "internal": f.partition(".")[0] in c.model["internal"]["fields"] or kind in c.model["internal"]["types"], "sentences": [
                {"text": s, "passages": ids, "mark": "gap" if wording.GAP.search(s) else ("published" if s in old.get(f, ()) else "none") if not ids
                 else "no_rule" if f.partition(".")[0] not in ("questions", "name") and s not in old.get(f, ()) and wording.FACT.search(s) and not any(weights.get(i) == "rules" for i in ids) else None} for s, ids in linked]})
    where = next((r for r in rows if r["field"] == "markets"), None)
    if "markets" in changed or where:
        fields.append({"field": "markets", "country": None, "name": "Where it exists", "internal": False,
                       "sentences": [{"text": ", ".join(markets[m]["name"] for m in body.get("markets", markets)) or "Nowhere", "passages": where["passages"] if where else [], "mark": None if where else "none"}]})
    return {"kind": kind, "id": id, "name": title(kind, body), "new": not edit["before"], "by_ai": edit["by"] == extracting.AI, "fields": fields}


def review(db, company, who, given):
    """The last draft that the AI wrote of a topic, or how to begin if there is none."""
    people.need(who, "read")
    c = release_of(db, company, drafts.active(db, company))
    topic, topics = text(given, "topic"), extracting.topics_of(c)
    if topic not in topics:
        raise Mistake("There is no such topic in what customers get now.", "topic")
    about, passages, cards = topics[topic], extracting.gather(db, company, None), drafts._cards(db, c.release)[1]
    draft = db.one("select * from draft where company = %s and origin = 'ai' and kind = 'topic' and card = %s and state <> 'discarded' order by state in ('open', 'returned', 'in_review') desc, id desc limit 1", company, topic)
    found = states(db, company, passages)
    mine = [i for i, p in passages.items() if p["read"] and topic in p["read"]["topics"]]
    result = {"topic": topic, "name": about["name"], "owns": extracting._owns(c, who, about["department"]), "read": len(mine), "loose": sum(found[i][0] == "loose" for i in mine), "draft": None}
    if not draft:
        return result
    edits, rows = drafts._edits(db, draft["id"]), db.all("select * from evidence where draft = %s order by id", draft["id"])
    by_piece, weights = collections.defaultdict(list), {i: p["weight"] for i, p in passages.items()}
    for r in rows:
        by_piece[r["kind"], r["card"]].append(r)
    pieces = [_piece(c, kind, id, e, by_piece[kind, id], weights) for (kind, id), e in edits.items() if e["body"]]
    last = db.one("select steps, at from extraction where draft = %s and state = 'done' order by id desc limit 1", draft["id"]) or {"steps": {}, "at": draft["created"]}
    shown = {(p["kind"], p["id"]) for p in pieces}
    told = [{"kind": x["kind"], "of": title(x["kind"], cards[x["kind"]][x["id"]]) if x["id"] in cards[x["kind"]] else None,
             "sentences": [{"text": s["text"], "countries": [c.info["markets"][m]["name"] for m in s["countries"]], "passages": next((r["passages"] for r in by_piece[x["kind"], x["id"] or ""] if r["text"] == s["text"]), [])} for s in x["says"]]}
            for x in last["steps"].get("described", [])]
    order = list(dict.fromkeys(i for p in (*pieces, {"fields": told}) for f in p["fields"] for s in f["sentences"] for i in s["passages"]))
    see = {s["id"]: sources._reads(who, s) for s in sources._all(db, company)}
    left = []
    for i in order:
        if i in passages:
            left.append(_place(passages[i], see.get(passages[i]["source"], False)))
        else:      # its document has changed or is not used any more. The words are kept, for whoever could read them
            row = db.one("select p.id, p.text, p.cells, p.place, p.language, s.id as source, s.name as source_name, s.weight, s.internal, s.department, null::date as since from passage p join source_version v on v.id = p.source_version join source s on s.id = v.source where p.id = %s and s.company = %s", i, company)
            left.append({**_place(row, sources._reads(who, row)), "old": True} if row else {"id": i, "source": None, "source_name": "A document that is no longer there", "weight": None, "language": "", "place": {}, "date": None, "text": None, "cells": None, "hidden": "It cannot be shown.", "old": True})
    same = [x for x in last["steps"].get("pieces", []) if x["how"] == "same" and (x["kind"], x["id"]) not in shown]
    return {**result, "draft": {k: draft[k] for k in ("id", "title", "state", "revision")}, "at": last["at"].isoformat(), "passages": left, "pieces": pieces, "told": told, "refused": last["steps"].get("refused", []),
            "same": [{"kind": x["kind"], "id": x["id"], "name": title(x["kind"], cards[x["kind"]][x["id"]])} for x in same if x["id"] in cards[x["kind"]]],
            "gaps": sum(s["mark"] == "gap" for p in pieces for f in p["fields"] for s in f["sentences"]), "may_edit": any(drafts.may_change(who, kind, e["body"]["_dep"], c.info["markets"]) for (kind, _), e in edits.items() if e["body"])}


def of_piece(db, company, who, given):
    """The passages behind a piece of a draft, for whoever is writing it: only those that they may read."""
    people.need(who, "read")
    rows = db.all("""select distinct p.id, p.text, s.id as source, s.name, s.weight, s.internal, s.department from evidence e join passage p on p.id = any(e.passages) join source_version v on v.id = p.source_version
                     join source s on s.id = v.source where e.draft = %s and e.kind = %s and e.card = %s and s.company = %s order by p.id""", number(given, "draft"), text(given, "kind"), text(given, "card"), company)
    return {"passages": [{k: r[k] for k in ("id", "text", "source", "name", "weight")} for r in rows if sources._reads(who, r)]}


# ---- The passages without a place

def loose_list(db, company, who, given):
    """By subject, those that no piece uses, and how all of them have ended."""
    people.need(who, "read")
    c = release_of(db, company, drafts.active(db, company))
    passages, see = extracting.gather(db, company), {s["id"]: s for s in sources._all(db, company)}
    found, said = states(db, company, passages), {r["passage"]: r for r in db.all("select * from loose_passage")}
    names, groups, unseen = drafts._names(db, company), {}, 0
    for i, p in passages.items():
        if found[i][0] != "loose":
            continue
        if not sources._reads(who, see[p["source"]]):
            unseen += 1
            continue
        r, d = p["read"], said.get(i)
        topic = next((t for t in r["topics"]), None)
        name = d and d["subject"] or r["subject"] or p["place"].get("section") or p["source_name"]
        groups.setdefault(name.casefold(), {"name": name[0].upper() + name[1:], "passages": []})["passages"].append(
            {**_place(p, True), "topic": topic, "department": p["department"], "settles": _settles(who, p, d), "asked": d and d["decision"] == "asked" and {"id": d["asked_to"], "name": names.get(d["asked_to"], d["asked_to"]), "by": names.get(d["by"], d["by"])}, "no_kind": bool(d and d["decision"] == "no_kind")})
    rows = sorted(groups.values(), key=lambda g: (not any(p["asked"] and p["asked"]["id"] == who.id for p in g["passages"]), -len(g["passages"]), g["name"]))
    topics, cards = extracting.topics_of(c), drafts._cards(db, c.release)[1]
    return {"groups": rows, "counts": counted(found), "total": len(found), "unseen": unseen, "no_kind": sum(p["no_kind"] for g in rows for p in g["passages"]), "asked_you": sum(bool(p["asked"]) and p["asked"]["id"] == who.id for g in rows for p in g["passages"]),
            "topics": [{"id": k, "name": t["name"]} for k, t in sorted(topics.items(), key=lambda x: x[1]["name"]) if people.may(who, "propose", t["department"], kind="article")],
            "pieces": [{"kind": kind, "id": id, "name": title(kind, card)} for kind in _kinds() for id, card in cards[kind].items() if drafts.may_change(who, kind, card["_dep"], c.info["markets"])],
            "people": [{"id": p.id, "name": p.name} for p in people.staff(db, company) if p.active and p.id != who.id and people.somewhere(p, "propose")]}


def loose_count(db, company, who, given):
    """How many passages there are in each state, without them."""
    people.need(who, "read")
    found = states(db, company)
    asked = [r["passage"] for r in db.all("select passage from loose_passage where decision = 'asked' and asked_to = %s", who.id)]
    return {"counts": counted(found), "total": len(found), "asked_you": sum(found.get(i, ("",))[0] == "loose" for i in asked)}


def _kinds():
    return [k for k in extracting.KINDS if k not in extracting.ONLY_TOLD]


def _settles(who, p, said=None):
    """Who may say that it is nothing: the owner of its department, or whoever was asked."""
    return bool(said and said["decision"] == "asked" and said["asked_to"] == who.id) or people.may(who, "sign_as_owner", p["department"]) or any(people.may(who, "sign_as_owner", p["department"], m) for m in p["source_markets"])


def loose_decide(db, company, who, given):
    """One of the five ways out of a passage without a place."""
    way, id = one_of(given, "decision", WAYS, drafts.ODD), number(given, "passage")
    p = extracting.gather(db, company, who).get(id)
    if not way or not p or states(db, company, {id: p})[id][0] != "loose":
        raise Mistake("This passage is not waiting for a place any more. Look at the list again.")
    said = db.one("select * from loose_passage where passage = %s", id)
    opened = to = None
    if way in ("not_knowledge", "no_kind") and not _settles(who, p, said):
        raise NotAllowed("Only the owner of its department, or whoever was asked, can decide it.")
    if way == "asked":
        people.need(who, "read")
        if not people.somewhere(who, "propose"):
            raise NotAllowed(people.NO)
        to = one_of(given, "to", {x.id: x for x in people.staff(db, company) if x.active and sources._reads(x, {"internal": p["source_internal"], "department": p["department"]})}, "This person cannot read that document.")
        if not to:
            raise Mistake("Say who to ask.", "to")
    if way == "piece":
        opened = drafts.new(db, company, who, {"kind": "article", "topic": text(given, "topic"), "name": text(given, "name")})
        _begun(db, company, who, opened, p)
    if way == "existing":
        kind, card = one_of(given, "kind", _kinds(), "There is no such kind of piece."), text(given, "card")
        opened = {**drafts.open_(db, company, who, {"kind": kind, "card": card}), "kind": kind, "card": card}
    with db.tx() as c:
        c.execute("""insert into loose_passage (passage, subject, decision, asked_to, draft, by) values (%s, %s, %s, %s, %s, %s) on conflict (passage) do update set
                     decision = excluded.decision, asked_to = excluded.asked_to, draft = excluded.draft, by = excluded.by, at = now()""", (id, p["read"]["subject"], way, to, opened and opened["id"], who.id))
        if opened and not c.execute("select 1 from evidence where draft = %s and kind = %s and card = %s and %s = any(passages)", (opened["id"], opened["kind"], opened["card"], id)).fetchone():
            c.execute("insert into evidence (draft, kind, card, field, sentence, text, passages, original) values (%s, %s, %s, '', 0, '', %s, %s)", (opened["id"], opened["kind"], opened["card"], [id], p["text"]))
        people.note(c, company, who, {"piece": "began a piece from a passage", "existing": "added a passage to a piece", "not_knowledge": "said that a passage is not knowledge", "asked": "asked somebody about a passage",
                                      "no_kind": "said that no kind of piece fits a passage"}[way], "source", p["source"], {"passage": id, **({"to": to} if to else {}), **({"draft": opened["id"]} if opened else {})})
    return {"draft": opened}


def _begun(db, company, who, opened, p):
    """The answer begins with the words of the passage, if customers may read them as they are: in the language of the knowledge, and with some weight."""
    c = release_of(db, company, drafts.active(db, company))
    if p["weight"] == "signal" or p["source_internal"] or p["internal"] or p["cells"] or p["language"] != c.model["knowledge_language"]:
        return
    now = db.one("select e.body, d.revision from draft_edit e join draft d on d.id = e.draft where d.id = %s and e.kind = %s and e.card = %s", opened["id"], opened["kind"], opened["card"])
    said = drafts.clean(p["text"])
    source = [{"where": p["source_name"], "proves": said, "sentence": said[:500]}] if p["weight"] == "rules" else None
    drafts.put(db, company, who, {**opened, "revision": now["revision"], "body": {**now["body"], "answer": said, **({"source": source} if source else {})}})
    with db.tx() as tx:
        for n, s in enumerate(risk.sentences(said), 1):
            tx.execute("insert into evidence (draft, kind, card, field, sentence, text, passages, original) values (%s, %s, %s, 'answer', %s, %s, %s, %s)", (opened["id"], opened["kind"], opened["card"], n, s, [p["id"]], p["text"]))


CALLS = {"extract_review": review, "extract_passages": of_piece, "loose_list": loose_list, "loose_count": loose_count, "loose_decide": loose_decide}
