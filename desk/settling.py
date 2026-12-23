"""What came out of the documents, for a person to look at: the pieces of a topic beside the passages that prove them, and the passages that no piece uses."""
import collections

from assistant.settings import setting

from . import clashes, drafts, extracting, people, risk, sources, wording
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
    # By their document and their words, so that another version of it does not begin again with what is the same
    keys = lambda what: f"select distinct {what}v.source || ':' || p.hash as p from passage p join source_version v on v.id = p.source_version"  # noqa: E731
    used = {r["p"] for r in db.all(f"{keys('')} join evidence e on p.id = any(e.passages) join draft d on d.id = e.draft where d.company = %s and d.state = any(%s)", company, list(extracting.LIVE))}
    written = collections.defaultdict(set)
    for r in db.all(f"{keys('x.topic, ')} join extraction x on p.id = any(x.passages) where x.company = %s and x.topic is not null and x.state = 'done'", company):
        written[r["topic"]].add(r["p"])
    said, topics = {r["passage"]: r for r in db.all("select * from loose_passage")}, extracting.topics_of(release_of(db, company, drafts.active(db, company)))

    def state(i, p):
        read, person = p["read"], said.get(i)
        if clashes.key(p) in used:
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
        if p["lost"]:
            return "history", "Somebody has said that another document is right."
        if any(clashes.key(p) not in written[t] for t in read["topics"] if t in topics):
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


def _topics(db, company, who, c):
    """Every topic in the order in which customers ask, with what there is to do in each one."""
    topics, known, cards, markets = extracting.topics_of(c), sources._all(db, company), drafts._cards(db, c.release)[1], c.info["markets"]
    live = collections.defaultdict(list)
    for d in db.all(f"""select d.id, d.card, d.state, d.publish_on, count(e.*) as pieces from draft d join draft_edit e on e.draft = d.id where d.company = %s and d.origin = 'ai' and d.kind = 'topic' and d.state in {drafts.ALIVE}
                        group by d.id order by d.id""", company):
        live[d["card"]].append(d)
    clashing = {r["topic"]: r["n"] for r in db.all(f"""select k.topic, count(*) as n from clash k where k.company = %s and k.state in ('open', 'asked')
                                                       and exists (select 1 from clash_use u join draft d on d.id = u.draft where u.clash = k.id and d.state in {drafts.ALIVE}) group by 1""", company)}
    exists = collections.defaultdict(set)
    for a in cards["article"].values():
        exists[drafts._topic_of(a)] |= set(a.get("markets", markets))
    many = lambda n, what: f"{n} {what}{'' if n == 1 else 'es' if what == 'clash' else 's'}"  # noqa: E731
    found = []
    for t in sources._start(c, known, every=True):
        mine, n = live[t["id"]], clashing.get(t["id"], 0)
        to_sign, waiting, dated = (sum(d["pieces"] for d in mine if d["state"] in states) for states in (drafts.OPEN, ("in_review",), ("scheduled",)))
        says = [*([f"{many(to_sign, 'piece')} to sign"] if to_sign else []), *([many(n, "clash")] if n else []), *([f"{many(waiting, 'piece')} waiting for a signature"] if waiting else []), *([f"{many(dated, 'piece')} signed for a day"] if dated else [])]
        there = len(exists[t["id"]])
        found.append({**t, "state": "review" if mine or n else "published" if there else "none", "todo": bool(to_sign or n), "owns": extracting._owns(c, who, topics[t["id"]]["department"]) if t["id"] in topics else False,
                      "says": ", ".join(says) or (f"Published in {there} of {len(markets)} countries" if there else "Not started")})
    return found


def _next(found, topic):
    """The one that comes after it with something to do, first of those that are theirs. After the last one, the first."""
    at = next((n for n, t in enumerate(found) if t["id"] == topic), -1)
    after = [t for t in (*found[at + 1:], *found[:max(at, 0)]) if t["todo"]]
    chosen = next((t for t in after if t["owns"]), None) or next(iter(after), None)
    return chosen and {k: chosen[k] for k in ("id", "name", "says")}


def queue(db, company, who, given):
    """The topics one after another, and how far the first load has gone. When it will end is not said, because nobody knows it."""
    people.need(who, "read")
    found = _topics(db, company, who, release_of(db, company, drafts.active(db, company)))
    count = collections.Counter(t["state"] for t in found)
    return {"topics": found, "progress": {k: count[k] for k in ("published", "review", "none")}, "next": _next(found, None)}


def opened(db, company, who, given):
    """They have read a piece that the AI wrote."""
    people.need(who, "read")
    row = db.one("select id from draft where company = %s and id = %s", company, number(given, "draft"))
    if not row:
        raise Mistake("There is no such draft.", "draft")
    drafts.opened(db, row["id"], who, text(given, "kind"), text(given, "card"))
    return {}


def review(db, company, who, given):
    """The last draft that the AI wrote of a topic, or how to begin if there is none. What the documents do not agree on goes first, then the pieces with a high risk and then the rest."""
    people.need(who, "read")
    c = release_of(db, company, drafts.active(db, company))
    topic, topics = text(given, "topic"), extracting.topics_of(c)
    if topic not in topics:
        raise Mistake("There is no such topic in what customers get now.", "topic")
    about, passages, cards = topics[topic], extracting.gather(db, company, None), drafts._cards(db, c.release)[1]
    all_ = db.all("select * from draft where company = %s and origin = 'ai' and kind = 'topic' and card = %s and state <> 'discarded' order by state in ('open', 'returned', 'in_review', 'scheduled') desc, publish_on nulls first, id desc", company, topic)
    draft = next((d for d in all_ if d["id"] == given.get("draft")), next(iter(all_), None))
    found = states(db, company, passages)
    mine = [i for i, p in passages.items() if p["read"] and topic in p["read"]["topics"]]
    result = {"topic": topic, "name": about["name"], "owns": extracting._owns(c, who, about["department"]), "read": len(mine), "loose": sum(found[i][0] == "loose" for i in mine), "draft": None,
              "clashes": clashes.of_topic(c, who, topic, drafts._names(db, company)), "next": _next(_topics(db, company, who, c), topic),
              "drafts": [{"id": d["id"], "title": d["title"], "state": d["state"], "on": d["publish_on"] and d["publish_on"].isoformat()} for d in all_ if d["state"] in (*drafts.OPEN, *drafts.WAITING)]}
    if not draft:
        return result
    edits, rows = drafts._edits(db, draft["id"]), db.all("select * from evidence where draft = %s order by id", draft["id"])
    by_piece, weights = collections.defaultdict(list), {i: p["weight"] for i, p in passages.items()}
    for r in rows:
        by_piece[r["kind"], r["card"]].append(r)
    pieces = [_piece(c, kind, id, e, by_piece[kind, id], weights) for (kind, id), e in edits.items() if e["body"]]
    documents, words, waits, closed = drafts._cards(db, c.release)[0], risk._vocabulary(db, c.release), drafts.unsettled(db, company, edits), drafts.unopened(db, draft, who, edits)
    for p in pieces:
        k = p["kind"], p["id"]
        why = risk.of_edit(p["kind"], edits[k]["before"], edits[k]["body"], documents, words, setting(db, company, "unsourced_figure"))
        p |= {"risk": risk.highest([level for level, _ in why]), "why": why[0][1] if why else "", "waits": waits.get(k), "opened": k not in closed}
    pieces.sort(key=lambda p: (not p["waits"], p["risk"] != "high"))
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
    return {**result, "draft": {**{k: draft[k] for k in ("id", "title", "state", "revision")}, "on": draft["publish_on"] and draft["publish_on"].isoformat()}, "waiting": len(waits), "unopened": len(closed), "at": last["at"].isoformat(), "passages": left, "pieces": pieces, "told": told, "refused": last["steps"].get("refused", []),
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


CALLS = {"topic_queue": queue, "piece_open": opened, "extract_review": review, "extract_passages": of_piece, "loose_list": loose_list, "loose_count": loose_count, "loose_decide": loose_decide}
