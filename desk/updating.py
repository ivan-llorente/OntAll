"""What another version of a document changes in what is written: only the pieces that rest on a passage that changed or is no longer there.
Before anybody presses the button it is known how many they are, and those are the ones that change. They come out as drafts, and what is published stays."""
import collections
import copy

import evaluate
from assistant.agents import provider
from assistant.db import as_jsonb

from . import clashes, drafts, extracting, people, proving, risk, runs, sources
from .content import number, title
from .errors import Mistake, NotAllowed
from .extracting import AI, Extraction, _asks
from .wording import FACT, GAP, texts_in

DONE = "('open', 'returned', 'in_review', 'scheduled', 'published')"


# ---- What rests on each passage

def _parts(card):
    """The texts of a card, sentence by sentence: (field as in evidence, country, sentence)."""
    for m, part in [("", card), *card.get("by_market", {}).items()]:
        for f, v in part.items():
            if f in risk.NOT_WORDS:
                continue
            for name, value in ((f"{f}.{k}", x) for k, x in v.items()) if isinstance(v, dict) else [(f, v)]:
                yield from ((name, m, s) for t in texts_in(value) for s in dict.fromkeys((*risk.sentences(t), t)))


def _links(db, company, source):
    """The sentences that rest on a source, published or in an open draft of the AI: {(draft or None, kind, id): {(field, country, text): {passage}}}. The passages are those of the version from which each one was written."""
    published, found = drafts._cards(db, drafts.active(db, company))[1], collections.defaultdict(lambda: collections.defaultdict(set))
    rows = db.all("""select e.kind, e.card, e.field, e.market, e.text, e.passages, e.draft, d.state from evidence e join draft d on d.id = e.draft where d.company = %s and e.card <> '' and e.text <> ''
                     and (d.state = 'published' or d.origin = 'ai' and d.state in ('open', 'returned')) and e.field not in ('questions', 'name', 'markets') order by e.draft desc, e.id desc""", company)
    mine = {r["id"]: r for r in db.all("select p.id, p.text, v.id as version, v.number from passage p join source_version v on v.id = p.source_version where v.source = %s", source["id"])}
    seen = set()
    for r in rows:
        draft = None if r["state"] == "published" else r["draft"]
        place = (draft, r["kind"], r["card"], r["field"], r["market"], r["text"])
        if place in seen:      # what proved it before, in an earlier draft
            continue
        seen.add(place)
        card = published[r["kind"]].get(r["card"]) if draft is None else (db.one("select body from draft_edit where (draft, kind, card) = (%s, %s, %s)", draft, r["kind"], r["card"]) or {}).get("body")
        if card and any(r["text"] in t for t in texts_in(clashes.value_at(card, r["field"], r["market"]))) and set(r["passages"]) & mine.keys():
            found[draft, r["kind"], r["card"]][r["field"], r["market"], r["text"]] |= set(r["passages"])
    quoted = {}      # what each card itself says that proves it, with the words of the document
    for i, p in sorted(mine.items()):
        quoted[drafts.clean(p["text"])[:500]] = i      # the last version that said it
    for kind, group in published.items():
        for id, card in group.items():
            for m, part in [("", card), *card.get("by_market", {}).items()]:
                for x in risk.check.sources(part):
                    if x["where"] == source["name"] and x.get("proves") and x.get("sentence") in quoted:
                        for field, market, s in _parts(card):
                            if market == m and s == x["proves"] and (None, kind, id, field, market, s) not in seen:
                                found[None, kind, id][field, market, s].add(quoted[x["sentence"]])
    return found, mine


# ---- What happens to each one

def _means(text):
    return collections.Counter(w.lower() for w in risk.WORD.findall(text) if w.lower() in risk.MEANS)


def _moved(old, new):
    """Whether a passage now says something else, besides its words: a "not" more or less, or a figure that it did not have."""
    was, now = [x for x, _ in risk.figures(old["text"])], [x for x, _ in risk.figures(new["text"])]
    return _means(old["text"]) != _means(new["text"]) or len(now) > len(was)


def _countries(card, field, market, markets):
    """Those whose customers get that text."""
    f = field.partition(".")[0]
    return {market} if market else {m for m in card.get("markets", markets) if f not in card.get("by_market", {}).get(m, {})}


def compared(db, company, source):
    """What the last version of a source changes: {version, on, changes, pieces: {(kind, id): {how, sentences, draft, countries}}, lost, quiet}. `how`: again, if the piece has to be written again, or link, if only the words that prove it are others."""
    last = db.one("select id, number, valid_from from source_version where source = %s order by number desc limit 1", source["id"])
    before = db.one("select id, number from source_version where source = %s and number < %s order by number desc limit 1", source["id"], last["number"])
    if not before:
        return None
    today = db.one("select current_date as d")["d"]
    on = last["valid_from"] if last["valid_from"] and last["valid_from"] > today else None
    now = sources._passages(db, last["id"])
    links, mine = _links(db, company, source)
    documents, published = drafts._cards(db, drafts.active(db, company))
    markets, fates = documents["company"]["markets"], {}
    for version in {mine[i]["version"] for x in links.values() for ids in x.values() for i in ids if i in mine} | {before["id"]}:
        fates[version] = c = sources.compare(sources._passages(db, version), now) if version != last["id"] else {"same": [(p, p) for p in now], "changed": [], "removed": [], "new": []}
        c["of"] = {**{a["id"]: ("same", a, b) for a, b in c["same"]}, **{a["id"]: ("changed", a, b) for a, b in c["changed"]}, **{a["id"]: ("removed", a, None) for a in c["removed"]}}
    known = {p["id"]: {**p, "source_name": source["name"], "source_markets": source["markets"], "internal": []} for p in now}
    olds = {i for x in links.values() for ids in x.values() for i in ids if i in mine}
    known |= {p["id"]: {**p, "source_name": source["name"], "source_markets": source["markets"], "internal": []} for v in {mine[i]["version"] for i in olds} for p in sources._passages(db, v)}
    proof = proving.Proof(documents, published, known)

    def gone(text, old, new):
        """What the document said of that sentence and does not say any more."""
        said = lambda ids: {text[a:b] for a, b, _ in proof.unproved(text, ids)}  # noqa: E731
        return said(new) - said(old)
    done = {(x["kind"], x["id"]) for r in db.all(f"""select e.steps from extraction e join draft d on d.id = e.draft where e.company = %s and e.version = %s and e.state = 'done' and d.state in {DONE}""", company, last["id"]) for x in r["steps"].get("pieces", [])}
    pieces, lost, quiet = {}, [], []
    for (draft, kind, id), sentences in links.items():
        card = published[kind].get(id) if draft is None else db.one("select body from draft_edit where (draft, kind, card) = (%s, %s, %s)", draft, kind, id)["body"]
        for (field, market, text), ids in sentences.items():
            here = {i: fates[mine[i]["version"]]["of"][i] for i in ids if i in mine}
            others = [i for i in ids if i not in mine]
            kept, changed = [b["id"] for fate, _, b in here.values() if fate == "same"], [(a, b) for fate, a, b in here.values() if fate == "changed"]
            row = {"draft": draft, "kind": kind, "id": id, "field": field, "market": market, "text": text, "passages": [*kept, *(b["id"] for _, b in changed)], "others": others, "countries": _countries(card, field, market, markets)}
            if not changed and len(kept) == len(here):
                continue
            if not kept and not changed:
                if others:
                    quiet.append(row)
                elif draft is None:
                    lost.append(row)
                else:
                    pieces.setdefault((kind, id), []).append({**row, "how": "again"})
                continue
            plain = GAP.sub(" ", text)
            if gone(plain, list(here), row["passages"]) or any(_moved(a, b) for a, b in changed):
                pieces.setdefault((kind, id), []).append({**row, "how": "again"})
            elif changed and draft is None and any(x.get("proves") == text and x.get("sentence") == drafts.clean(a["text"])[:500] for part in (card, *card.get("by_market", {}).values()) for x in risk.check.sources(part) for a, _ in changed):
                pieces.setdefault((kind, id), []).append({**row, "how": "link", "quotes": [(drafts.clean(a["text"])[:500], drafts.clean(b["text"])[:500]) for a, b in changed]})
            else:
                quiet.append(row)
    pieces = {k: {"how": "again" if any(r["how"] == "again" for r in rows) else "link", "sentences": rows, "countries": set().union(*(r["countries"] for r in rows))} for k, rows in pieces.items() if k not in done}
    already = {(r["kind"], r["card"], r["field"], r["market"], r["text"]) for r in db.all("select kind, card, field, market, text from proof_lost where company = %s and why = 'removed' and source = %s", company, source["id"])}
    lost = [r for r in lost if (r["kind"], r["id"], r["field"], r["market"], r["text"]) not in already]
    return {"version": last, "before": before, "on": on, "changes": {k: fates[before["id"]][k] for k in ("same", "changed", "new", "removed")}, "total": len(now), "pieces": pieces, "lost": lost, "quiet": quiet, "markets": markets, "published": published}


# ---- Doing it

def _topic(c, topics, db, company, kind, card):
    """Where a piece is written: an article, in its topic; the rest, in one of its department about the same."""
    if kind == "topic":
        return card["id"]
    if kind == "article" and drafts._topic_of(card) in topics:
        return drafts._topic_of(card)
    about = extracting._concepts(kind, card)
    order = sorted(topics, key=lambda t: (not about & set(topics[t]["concepts"]), topics[t]["department"] != card["_dep"]))
    return order[0] if order else None


def lose(c, company, rows, source, why, since=None):
    """Published sentences that have lost their proof. They stay as they are until somebody decides."""
    for r in rows:
        c.execute("""insert into proof_lost (company, kind, card, field, market, text, source, why, since) values (%s, %s, %s, %s, %s, %s, %s, %s, coalesce(%s, current_date)) on conflict do nothing""",
                  (company, r["kind"], r["id"], r["field"], r["market"], r["text"], source, why, since))


def without_rule(db, company, source):
    """The published sentences that state something only because this source rules. If it stops, nothing that rules proves them."""
    links, mine = _links(db, company, source)
    rules = {r["id"] for r in db.all("select p.id from passage p join source_version v on v.id = p.source_version join source s on s.id = v.source where s.company = %s and s.weight = 'rules' and s.state = 'in_use' and s.id <> %s", company, source["id"])}
    return [{"kind": kind, "id": id, "field": f, "market": m, "text": t} for (draft, kind, id), all_ in links.items() if draft is None for (f, m, t), ids in all_.items() if FACT.search(t) and not ids & rules]


class Redo(Extraction):
    """Writes again the pieces that another version of a source touches, topic by topic, and nothing else. If the model does not change one, code takes out of it what is no longer proved."""

    def __init__(self, db, company, who, source, found):
        super().__init__(db, company, who, {source["id"]}, None, found["on"])
        self.source, self.found, self.version = source, found, found["version"]["id"]

    def run(self):
        try:
            if any(x["how"] == "again" for x in self.found["pieces"].values()):
                self.read()
            if self.stopped or self.error:
                return
            passages, groups = extracting.gather(self.db, self.company, self.who, self.ids if self.on else None, self.on), collections.defaultdict(dict)
            for (kind, id), x in self.found["pieces"].items():
                card = self.found["published"][kind].get(id) or self.db.one("select body from draft_edit where (draft, kind, card) = (%s, %s, %s)", x["sentences"][0]["draft"], kind, id)["body"]
                groups[_topic(self.c, self.topics, self.db, self.company, kind, {**card, "id": id})][kind, id] = {**x, "card": card}
            for topic, pieces in groups.items():
                if self.stopped:
                    return
                self.again(topic, pieces, passages)
        except Exception as failure:
            self.error = self.error or f"{type(failure).__name__}: {failure}"[:500]
            self.db.run("update extraction set state = 'failed', error = %s, finished = now() where run = %s and state = 'running'", f"Something went wrong ({type(failure).__name__}). What was done before is kept.", self.run_id)
            raise
        finally:
            self.db.run("update extraction set state = 'stopped', finished = now() where run = %s and state in ('waiting', 'running')", self.run_id)
            self.finished = True

    def again(self, topic, pieces, passages):
        ids = {i for x in pieces.values() for s in x["sentences"] for i in (*s["passages"], *s["others"]) if i in passages and (passages[i]["read"] or passages[i]["time"] is None)}
        mine = {i: {**passages[i], "read": passages[i]["read"] or {"knowledge": True, "topics": [topic], "concepts": [], "markets": [], "unsaid": False, "internal": [], "kinds": [], "subject": ""}} for i in sorted(ids)}
        id = self.begin(topic, mine, f"{self.version} {topic} again")
        self.db.run("update extraction set version = %s, sources = %s where id = %s", self.version, [self.source["id"]], id)
        write, steps, model = {k for k, x in pieces.items() if x["how"] == "again"}, {"again": True, "replies": []}, None
        about = self.topics[topic]
        if write and mine:
            model = evaluate.Counted(self.engine)
            prompt = extracting.WRITE_PROMPT.format(company=self.c.info["name"], language=self.c.languages["languages"].get(self.c.model["knowledge_language"], self.c.model["knowledge_language"]), fields=extracting.as_json({k: self._fields(k) for k in extracting.KINDS}))
            given = {"topic": {"id": topic, "name": about["name"], "about": about["covers"], "concepts": about["concepts"]}, "countries": {k: m["name"] for k, m in self.c.info["markets"].items()}, "only": "A document has changed. Change these pieces where it does not say the same any more, and write no other.",
                     "pieces_that_exist": [{"kind": kind, "id": k, **{f: v for f, v in drafts.plain(pieces[kind, k]["card"]).items() if f not in ("id", "_dep", "topic", "reviewed", "source", "checks", "conditions")}} for kind, k in sorted(write)],
                     "passages": [extracting._shown(p, self._said(p)) for p in mine.values()]}
            try:
                steps["replies"] = [_asks(model, prompt, given, extracting.Pieces).model_dump()]
            except Exception as failure:
                self.error = f"The model did not write the pieces of “{about['name']}” ({type(failure).__name__}). What was written before is kept."
                return self.end(id, "failed", self.error)
            self.spent(id, model, steps)
        draft, came = extracting.apply(self.db, self.company, self.who, topic, mine, steps["replies"], self.on, set(pieces))
        written = {(x["kind"], x["id"]) for x in came["pieces"] if x["how"] != "same"}
        with self.db.tx() as c:
            c.execute("select pg_advisory_xact_lock(7264, hashtext(%s))", (self.company,))
            for (kind, k), x in pieces.items():
                if _by_code(c, self.db, self.company, draft, kind, k, x, mine, (kind, k) in written):
                    came["pieces"] = [p for p in came["pieces"] if (p["kind"], p["id"]) != (kind, k)] + [{"kind": kind, "id": k, "how": "changed"}]
            c.execute("update draft set revision = revision + 1, state = 'open', updated = now(), updated_by = %s where id = %s", (AI, draft))
            drafts._clear(c, draft)
        self.db.run("update extraction set steps = %s where id = %s", as_jsonb({**steps, **came}), id)
        self.end(id, "done", draft=draft)
        # The rest of its topic has nothing new to write, unless there are passages that nobody has used
        if not self.on:
            for t, (now, key) in extracting.ready_topics(self.db, self.company, passages, self.engine, [topic]).items():
                before = {r["k"] for r in self.db.all("""select distinct v.source || ':' || p.hash as k from passage p join source_version v on v.id = p.source_version join extraction x on p.id = any(x.passages)
                                                         where x.company = %s and x.topic = %s and x.state = 'done'""", self.company, t)}
                if {clashes.key(p) for p in now.values()} <= before:
                    self.end(self.begin(t, now, key), "done", draft=draft)


def _by_code(c, db, company, draft, kind, id, x, passages, written):
    """What the model left as it was: a gap where the document no longer says it, and the new words where only they have changed. Whether it wrote."""
    edit = c.execute("select * from draft_edit where (draft, kind, card) = (%s, %s, %s)", (draft, kind, id)).fetchone()
    published = drafts.plain(drafts._cards(db, drafts.active(db, company))[1][kind].get(id))
    body = copy.deepcopy(edit["body"] if edit else published or drafts.plain(x["card"]))
    was = copy.deepcopy(body)
    documents, cards = drafts._cards(db, drafts.active(db, company))
    proof = proving.Proof(documents, cards, passages)
    for s in x["sentences"]:
        if s["text"] not in "\n".join(texts_in(clashes.value_at(body, s["field"], s["market"]))):
            continue
        part = body if not s["market"] else body["by_market"][s["market"]]
        ids, now = [i for i in (*s["passages"], *s["others"]) if i in passages], s["text"]
        if s["how"] == "again":
            now = proof.with_gaps(s["text"], ids)[0] if ids else proving.MISSING["proof"]
            if now == s["text"] and not written:      # its figures are there, but the passage means something else
                now = "[Missing: whether this is still true, because the document says it another way]"
            if now != s["text"]:
                clashes.swap(body, s["field"], s["market"], s["text"], now)
                clashes._cite(body, s["market"], s["text"], None, [])
        elif s["how"] == "link":
            new = dict(s["quotes"])
            part["source"] = [{**y, "sentence": new[y["sentence"]]} if y.get("proves") == s["text"] and y.get("sentence") in new else y for y in risk.check.sources(part)]
        c.execute("delete from evidence where (draft, kind, card, field, market, text) = (%s, %s, %s, %s, %s, %s)", (draft, kind, id, s["field"], s["market"], s["text"]))
        if ids:
            c.execute("insert into evidence (draft, kind, card, field, market, sentence, text, passages, original) values (%s, %s, %s, %s, %s, 1, %s, %s, %s)", (draft, kind, id, s["field"], s["market"], now, ids, "\n".join(passages[i]["text"] for i in ids)))
    if body == was:
        return False
    c.execute("""insert into draft_edit (draft, kind, card, op, body, before, by) values (%s, %s, %s, 'put', %s, %s, 'ai') on conflict (draft, kind, card) do update set body = excluded.body, at = now()""",
              (draft, kind, id, as_jsonb(body), as_jsonb(published) if published else None))
    return True


# ---- What the page asks for

def _short(p):
    return {"position": p["position"], "text": p["text"]}


def _source(db, company, who, given):
    s = sources._one(db, company, number(given, "source"))
    if not sources._reads(who, s):
        raise NotAllowed("Only people of its department read this source.")
    return s


def told(db, company, source, found):
    """In words and figures, what will happen. The number of pieces is the number that will change."""
    markets, pieces, titles = found["markets"], found["pieces"], found["published"]
    where = set().union(*(x["countries"] for x in pieces.values())) if pieces else set()
    touched = len(found["changes"]["changed"]) + len(found["changes"]["removed"])
    n = len(pieces)

    def name(kind, id, row):
        return title(kind, titles[kind].get(id) or db.one("select body from draft_edit where (draft, kind, card) = (%s, %s, %s)", row["draft"], kind, id)["body"])
    return {"version": found["version"]["number"], "with": found["before"]["number"], "on": found["on"] and found["on"].isoformat(), "changed": touched, "total": found["total"], "new": len(found["changes"]["new"]), "pieces": n, "countries": [markets[m]["name"] for m in markets if m in where],
            "says": f"Changes {touched} of {found['total']} passages. " + (f"They affect {n} piece{'' if n == 1 else 's'} and {len(where)} countr{'y' if len(where) == 1 else 'ies'}." if n else "They affect no piece."),
            "list": [{"kind": kind, "id": id, "name": name(kind, id, x["sentences"][0]), "how": x["how"], "countries": [markets[m]["name"] for m in markets if m in x["countries"]], "sentences": [s["text"] for s in x["sentences"]]} for (kind, id), x in pieces.items()],
            "lost": [{"kind": r["kind"], "id": r["id"], "name": name(r["kind"], r["id"], r), "text": r["text"]} for r in found["lost"]]}


def compare(db, company, who, given):
    """What the last version changes in what is written, before anybody presses the button."""
    s = _source(db, company, who, given)
    found = compared(db, company, s) if s["weight"] in ("rules", "helps") else None
    if not found:
        return {"nothing": True}
    calls, engine = len({_topic(None, extracting.topics_of(clashes._company(db, company)), db, company, k, {**(found["published"][k].get(i) or {"_dep": s["department"], "concepts": []}), "id": i}) for (k, i), x in found["pieces"].items() if x["how"] == "again"}), provider()
    n = len({i for x in found["pieces"].values() if x["how"] == "again" for r in x["sentences"] for i in r["passages"]})
    each = extracting._each(db, company, engine["model"], False)
    return {**told(db, company, s, found), "nothing": not found["pieces"] and not found["lost"], "calls": calls, "cost": each * n if each is not None else None, "engine": {k: engine[k] for k in ("model", "key", "ready")}, "busy": runs.busy(),
            "may": sources._weighs(who, s["department"], s["markets"])}


def apply(db, company, who, given):
    """Writes again the pieces that it touches, as drafts, and tells the owners of the sentences that have lost their proof."""
    s = _source(db, company, who, given)
    if not sources._weighs(who, s["department"], s["markets"]):
        raise NotAllowed("Only the owner of its department can change the pieces that rest on this source.")
    found = compared(db, company, s) if s["weight"] in ("rules", "helps") else None
    if not found or not found["pieces"] and not found["lost"]:
        raise Mistake("This version changes nothing of what is written.")
    if number(given, "version") != found["version"]["number"]:
        raise Mistake("Somebody has added another version. Look at what it changes.")
    if any(x["how"] == "again" for x in found["pieces"].values()) and not (engine := provider())["ready"]:
        raise Mistake(f"{engine['key']} is not set, so the model cannot be called.")
    if runs.busy():
        raise Mistake("Some tests are already running. Wait until they finish, or stop them.")
    with db.tx() as c:
        lose(c, company, found["lost"], s["id"], "removed", found["on"])
        people.note(c, company, who, "applied another version of a source", "source", s["id"], {"version": found["version"]["number"], "pieces": len(found["pieces"]), "lost": len(found["lost"])})
    if found["pieces"]:
        runs.begin(lambda: Redo(db, company, who, s, found))
    return {**told(db, company, s, found), "running": bool(found["pieces"])}


CALLS = {"source_compare": compare, "source_apply": apply}
