"""A draft tried with invented customers: what is known of each one, the runs, what a person says of each failure, and what that leaves to do before the signature.
The rules are in rehearsing.py and what the model does in inventing.py. No model decides whether a failure counts, and none corrects the text."""
import concurrent.futures
import functools
import hashlib
import pathlib
import traceback

import evaluate
import items
from assistant.agents import provider
from assistant.db import as_jsonb
from assistant.loading import check
from assistant.settings import setting

from . import drafts, evidence, extracting, finding, inventing, people, rehearsing, risk, runs, testing
from .content import number, one_of, release_of, title
from .errors import Changed, Mistake, NotAllowed
from .understanding import flat

FEW = 5                       # passages taken from a document that the source of an article only names
MANY = 40                     # facts of an article
LONGEST = 2000                # letters of a reason
HERE = pathlib.Path(__file__).parent
ANSWERS = ("mistaken", "accept", "asked")
FULL = "The invented customers have to finish first."


def _many(n, one="invented customer"):
    return f"{n} {one}{'' if n == 1 else 's'}"


def _money(x):
    return "an unknown price" if x == float("inf") else f"about ${x:.2f}"


@functools.cache
def _own_code():
    return hashlib.sha256(b"".join((HERE / f"{x}.py").read_bytes() for x in ("inventing", "rehearsing"))).hexdigest()[:7]


def _engine():
    e = testing._engine()
    return {**e, "code": f"{e['code']}-{_own_code()}"}


def _cap(db, company):
    cap = setting(db, company, "rehearsal.cap")
    return None if cap == "none" else cap


def _rounds(db, company, round_="full"):
    return setting(db, company, "rehearsal.rounds") if round_ == "full" else 1


def spent(db, draft):
    return db.one("select coalesce(sum(cost), 0) as x from rehearsal_run where draft = %s", draft)["x"]


def _each(db, company, model):
    """About how much a conversation costs, by the last run with that model or by what was measured. None if its price is not known."""
    row = db.one("select r.cost / r.done as x from rehearsal_run r join draft d on d.id = r.draft where d.company = %s and r.model = %s and r.cost > 0 and r.done > 5 order by r.id desc limit 1", company, model)
    return row["x"] if row else evaluate.cost(model, inventing.USED)


# ---- What the source of an article says

def _readable(passages):
    """Without what customers must not know, and without what somebody has said that is out of date."""
    return {i: {**p, "text": text} for i, p in passages.items() if not p["time"] and not p["source_internal"] and not p["lost"] and p["kind"] != "heading"
            for text in [functools.reduce(lambda t, hidden: t.replace(hidden, ""), p["internal"], p["text"]).strip()] if text}


def _beside(chosen, passages):
    """Those passages and the ones just before and after them in the same section: the condition of a sentence is often in the next one."""
    near = {(p["source"], p["place"].get("section"), p["position"] + x) for p in chosen for x in (-1, 0, 1)}
    return [p for p in passages if (p["source"], p["place"].get("section"), p["position"]) in near]


def sources_of(db, company, draft, edits, info):
    """What there is to read of the source of each article: {id: {text, names, print}}. Those without a source that can be read are not there.
    The passages that prove it or, if it only names a document, those most like what customers ask. Never those most like the answer, because what the answer forgets would not be found."""
    said = {id: [s for part in (e["body"], *e["body"].get("by_market", {}).values()) for s in check.sources(part)] for (kind, id), e in edits.items() if kind == "article" and e["body"]}
    if not said:
        return {}
    proofs = {id: {p for r in db.all("select passages from evidence where draft = %s and kind = 'article' and card = %s", draft, id) for p in r["passages"]} for id in said}
    names = {s["where"] for all_ in said.values() for s in all_}
    ids = {r["id"] for r in db.all("""select id from source where company = %s and (name = any(%s) or id in (select v.source from source_version v join passage p on p.source_version = v.id where p.id = any(%s)))""",
                                   company, list(names), [p for all_ in proofs.values() for p in all_])}
    all_ = _readable(extracting.gather(db, company, None, ids)) if ids else {}
    found = {}
    for id, wheres in said.items():
        chosen = [all_[p] for p in proofs[id] if p in all_]
        named = [p for p in all_.values() if p["source_name"] in {s["where"] for s in wheres} and p["source"] not in {c["source"] for c in chosen}]
        if named:
            asked, *words = drafts._words(db, [" ".join([*edits["article", id]["body"]["questions"], *(s.get("sentence") or s.get("proves") or "" for s in wheres)]), *(p["text"] for p in named)])
            like = sorted(((len(asked & w), -n, p) for n, (p, w) in enumerate(zip(named, words, strict=True)) if asked & w), key=lambda x: x[:2], reverse=True)
            chosen += [p for n, _, p in like[:FEW] if n * 2 >= like[0][0]]
        there = sorted(_beside(chosen, all_.values()), key=lambda p: (p["source"], p["position"]))
        lines = [f"(Only in {people.listed([f'{info[m]["name"]}, {m}' for m in p['source_markets'] if m in info])}) {p['text']}" if p["source_markets"] else p["text"] for p in there]
        lines += [s["sentence"] for s in wheres if s.get("sentence") and not any(flat(s["sentence"]) in flat(x) for x in lines)]
        if lines:
            text = "\n".join(lines)
            found[id] = {"text": text, "names": list({(p["source_name"], p["source"]): {"name": p["source_name"], "source": p["source"]} for p in there}.values()) or [{"name": s["where"], "source": None} for s in wheres if s.get("sentence")],
                         "print": rehearsing.hashed([text, provider()["model"]])}
    return found


# ---- What is known of a draft

@functools.lru_cache(maxsize=4)
def _reading(db, draft, content, base):
    """The draft as the customer's assistant would get it."""
    documents, published = drafts._cards(db, base)
    edits = drafts._edits(db, draft)
    return testing.Reading(drafts._papers(documents, edits), drafts._with(published, edits))


def _near(reading, market, topic):
    """All that the assistant gets of a topic there: a result does not count any more if any of it changes."""
    concepts = set((reading.rows[market]["topic"].get(topic) or {}).get("_concepts", []))
    return {kind: {id: x for id, x in group.items() if id == topic or x.get("topic") == topic or reading.topic_of[market].get(id) == topic or concepts & set(x.get("_concepts", []))} for kind, group in reading.rows[market].items()}


def _critical(db, company, reading):
    """The topics with a question about scams, money, taxes or life at risk."""
    marks = {k for k, m in items.marks(db, company).items() if m["critical"]}
    cards = {card[0] for kind, x in items.current(db, company) if x["id"] in marks and (card := evaluate.needs(reading.model, kind, x))} if marks else set()
    return cards | {t for g in reading.topic_of.values() for id, t in g.items() if id in cards}


def _changed(e, markets):
    """The countries where a customer would get another answer."""
    def said(m):
        was, now = (risk.in_market(x, m) for x in (e["before"], e["body"]))
        return now and (not was or was["answer"] != now["answer"])
    return [m for m in markets if said(m)]


def look(db, draft, edits):
    """The articles that change what customers are told, with what their source says and what each invented customer got.
    [{id, name, topic, source, facts, sentences, confirmed, customers: [{x, row, print, answered, talks, now}]}]. `facts`: None until the source is read."""
    company, base = draft["company"], drafts.active(db, draft["company"])
    documents, published = drafts._cards(db, base)
    info, there = documents["company"]["markets"], {id: _changed(e, documents["company"]["markets"]) for (kind, id), e in edits.items() if kind == "article" and e["body"]}
    asks = finding.customers(company) if any(there.values()) else {}      # nobody can be invented in a country without example data
    changed = {id: found for id, all_ in there.items() if (found := [m for m in all_ if m in asks])}
    if not changed:
        return []
    reading, sources = _reading(db, draft["id"], testing.fingerprint(edits), base), sources_of(db, company, draft["id"], {k: e for k, e in edits.items() if k[1] in changed}, info)
    known, engine = {r["card"]: r for r in db.all("select * from rehearsal_facts where draft = %s", draft["id"])}, _engine()
    rows = {(r["card"], r["key"]): r for r in db.all("select * from rehearsal where draft = %s", draft["id"])}
    talks, critical, confirmed, found = {}, _critical(db, company, reading), {r["card"]: r["sentences"] for r in db.all("select card, sentences from rehearsal_confirmed where draft = %s", draft["id"])}, []
    for t in db.all("select t.* from rehearsal_talk t join rehearsal r on r.id = t.rehearsal where r.draft = %s order by t.id", draft["id"]):
        talks.setdefault((t["rehearsal"], t["print"]), []).append(t)
    for id, markets in changed.items():
        e, source, read = edits["article", id], sources.get(id), known.get(id)
        facts = read["facts"] if source and read and read["print"] == source["print"] else None
        own = [m for m, x in e["body"].get("by_market", {}).items() if "answer" in x]
        article = {"id": id, "name": title("article", e["body"]), "topic": drafts._topic_of(e["body"]), "source": source, "facts": facts, "sentences": [], "confirmed": False, "customers": []}
        if not source or facts == []:
            article["sentences"] = [s["text"] for part in evidence.of_piece(documents, drafts._with(published, edits), "article", e) for s in part["sentences"] if s["new"] and s["fact"]]
            article["confirmed"] = not article["sentences"] or confirmed.get(id) == article["sentences"]
        for x in rehearsing.situations(id, facts or [], markets, own, {m: i["main"] for m, i in info.items()}):
            near, row = _near(reading, x["market"], article["topic"]), rows.get((id, x["key"]))
            depends = rehearsing.hashed([x["fact"], x["language"], x["way"], near, source["print"]])
            mine = talks.get((row["id"], rehearsing.hashed([depends, engine["model"], engine["code"]])), []) if row else []
            now = rehearsing.counted(mine)
            answer = row and row["answer"] if row and (row["answer"] == "mistaken" or row["answered"] == depends) else None
            article["customers"].append({"x": x, "row": row, "depends": depends, "print": rehearsing.hashed([depends, engine["model"], engine["code"]]), "talks": mine, "now": now, "answer": answer,
                                         "serious": rehearsing.serious(x["fact"], [p for t in mine for p in t["problems"]], article["topic"] in critical), "article": reading.rows[x["market"]]["article"].get(id, {}).get("answer", "")})
        found.append(article)
    return found


def _customers(found, round_="full"):
    return [(a, c) for a in found for c in a["customers"] if round_ == "full" or c["x"]["round"] == "short"]


def unanswered(found):
    """The customers that do not get the right answer, while nobody has said what to do. Waiting for the owner is not an answer."""
    return [c for _, c in _customers(found) if c["now"]["wrong"] and c["answer"] not in rehearsing.SET_ASIDE]


def lacks(found, round_, rounds):
    """Whether that round is not complete: a source that nobody has read, or a customer without all its results."""
    return any(a["source"] and a["facts"] is None for a in found) or any(c["now"]["n"] < rounds and c["answer"] != "mistaken" for _, c in _customers(found, round_))


# ---- Before the signature

def _off(db, company):
    return setting(db, company, "rehearsal.starts") == "never"


def ready(db, draft, edits):
    """What is left to do before asking for the signature: {ok, reasons}. The full round is not one of the reasons: asking for the signature starts it."""
    if _off(db, draft["company"]):
        return {"ok": True, "reasons": []}
    found, reasons = look(db, draft, edits), []
    if n := len(unanswered(found)):
        reasons.append(f"{_many(n)} {'does' if n == 1 else 'do'} not get the right answer. Correct the text, or say what to do with {'it' if n == 1 else 'each one'}.")
    reasons += [f"“{a['name']}” has no source that can be read, so nobody can compare it. Confirm its figures and conditions, or say which document it comes from." for a in found if a["sentences"] and not a["confirmed"]]
    if (going := _going(draft["id"])) and going.sends:
        reasons.append("The invented customers are asking. If all goes well, it is sent by itself.")
    if not reasons and not (engine := _engine())["ready"] and lacks(found, "full", _rounds(db, draft["company"])):
        reasons.append(f"The invented customers have not asked, because {engine['key']} is not set.")
    return {"ok": not reasons, "reasons": reasons}


def complete(db, draft, edits):
    """Whether every invented customer has asked all the times that the settings say."""
    return _off(db, draft["company"]) or not lacks(look(db, draft, edits), "full", _rounds(db, draft["company"]))


def summary(db, draft, edits):
    """What whoever signs has to know, as it is now. It is kept with the request."""
    if _off(db, draft["company"]):
        return {"state": "off"}
    found, info, last = look(db, draft, edits), _info(db, draft["company"]), db.one("select model, finished from rehearsal_run where draft = %s and done > 0 order by id desc limit 1", draft["id"])
    if not found:
        return {"state": "nothing"}
    names, rows = drafts._names(db, draft["company"]), []
    for a, c in _customers(found):
        if not c["row"]:
            continue
        one = next((t for t in c["talks"] if t["state"] == rehearsing.WRONG), None) or next((t for t in c["talks"] if t["state"] != rehearsing.ERROR), None)
        rows.append({**_shown(a, c, info), "said": one["said"] if one else [], "by": names.get(c["row"]["by"], c["row"]["by"])})
    aside = [r for r in rows if r["answer"] in rehearsing.SET_ASIDE]
    return {"state": "tried" if rows else "unchecked", "rows": sorted(rows, key=lambda r: r["answer"] not in rehearsing.SET_ASIDE), "right": sum(r["state"] == rehearsing.FINE and not r["wrong"] for r in rows), "aside": len(aside),
            "rounds": _rounds(db, draft["company"]), "countries": len({r["country"] for r in rows}), "model": last and last["model"], "at": last and last["finished"] and last["finished"].isoformat(),
            "sources": sorted({n["name"] for a in found if a["source"] and a["facts"] for n in a["source"]["names"]}), "unchecked": [{"name": a["name"], "confirmed": bool(a["sentences"])} for a in found if not a["facts"]]}


def sent_with(c, db, draft, request, edits):
    """Inside the transaction that sends the draft: whoever signs sees this, and not what comes later."""
    c.execute("update signature_request set rehearsal = %s where id = %s", (as_jsonb(summary(db, draft, edits)), request))


def agreed(request, given):
    """Whoever approves has to say that they have read the failures that the author set aside."""
    n = (request["rehearsal"] or {}).get("aside")
    if n and given.get("customers") is not True:
        raise Mistake(f"Read first what the author says of {_many(n)} that did not get the right answer, and say whether you agree.", "customers")


# ---- A run

def _going(draft):
    """The run of a draft that has its turn or waits for it."""
    found = runs.waiting(lambda r: isinstance(r, Trying) and r.draft == draft and not r.finished)
    return found and found[0]


class Trying:
    """One round with a draft as it is now. What is done is kept, and the next round asks only for the rest."""

    def __init__(self, db, draft, who, round_, sends=None, itself=False, allowed=False, parallel=4):
        self.db, self.company, self.draft, self.revision, self.who, self.round, self.sends, self.allowed, self.parallel = db, draft["company"], draft["id"], draft["revision"], who, round_, sends, allowed, parallel
        self.stopped, self.finished, self.planned, self.done, self.over, self.engine = False, False, 0, 0, None, _engine()
        self.models = {k: evaluate.Counted(self.engine) for k in ("assistant", "customer", "judge")}
        self.id = db.one("""insert into rehearsal_run (draft, revision, round, by, itself, sends, provider, model, code, allowed) values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s) returning id""",
                         self.draft, self.revision, round_, who, itself, sends and as_jsonb(sends), self.engine["provider"], self.engine["model"], self.engine["code"], allowed)["id"]

    def current(self):
        """The draft, if it is still what this run began with."""
        row = self.db.one("select * from draft where id = %s", self.draft)
        return row if row and row["revision"] == self.revision and row["state"] in drafts.OPEN else None

    def goes(self):
        return not self.stopped and not self.over and bool(self.current())

    def used(self):
        used = {}
        for m in self.models.values():
            for k, n in m.total().items():
                used[k] = used.get(k, 0) + n
        return used, evaluate.cost(self.engine["model"], used)

    def note(self):
        used, cost = self.used()
        self.db.run("update rehearsal_run set planned = %s, done = %s, used = %s, cost = %s where id = %s", self.planned, self.done, as_jsonb(used), cost, self.id)

    def run(self):
        stuck = None
        try:
            stuck = self.work() if self.current() else None
        except Mistake as error:
            stuck = str(error)
        except Exception as error:
            traceback.print_exc()
            stuck = f"The model did not answer, so it is not complete. {type(error).__name__}: {error}"[:500]
        finally:
            try:
                self.note()
                self.db.run("update rehearsal_run set stuck = %s, over = %s, finished = now() where id = %s", stuck, self.over, self.id)
            finally:
                self.finished = True
        if self.sends:
            self.send(stuck)

    def limit(self, jobs):
        """Whether what is left goes over the limit of the draft. If it does, it stops here, and says how much it would cost."""
        cap = None if self.allowed else _cap(self.db, self.company)
        self.over = rehearsing.over(spent(self.db, self.draft), _each(self.db, self.company, self.engine["model"]), jobs, cap)
        return bool(self.over)

    def work(self):
        draft, edits = self.current(), drafts._edits(self.db, self.draft)
        rounds, info = _rounds(self.db, self.company, self.round), _info(self.db, self.company)
        if self.limit(1):
            return None
        release = drafts.release_for(self.db, self.draft)
        self.db.run("update rehearsal_run set started = now(), release = %s where id = %s", release, self.id)
        company, published = release_of(self.db, self.company, release), release_of(self.db, self.company, drafts.active(self.db, self.company))
        with concurrent.futures.ThreadPoolExecutor(self.parallel) as pool:
            list(pool.map(self.read, [(a, info) for a in look(self.db, draft, edits) if a["source"] and a["facts"] is None]))
            found = look(self.db, draft, edits)
            mute = [(a, c, info) for a, c in _customers(found, self.round) if not c["row"]]
            asked = [(a, c) for a, c in _customers(found, self.round) if c["answer"] != "mistaken"]
            self.planned = sum(max(0, rounds - c["now"]["n"]) for _, c in asked)
            self.note()      # what reading has cost is part of what was spent
            if self.limit(self.planned) or not self.goes():
                return None
            list(pool.map(self.voice, mute))
            found, sources = look(self.db, draft, edits), {}
            for a in found:
                if a["source"]:
                    sources.setdefault(a["topic"], []).append(a["source"]["text"])
            jobs = [(n, a, c) for a, c in _customers(found, self.round) if c["row"] and c["answer"] != "mistaken" for n in range(c["now"]["n"], rounds)]
            lost = sum(pool.map(lambda job: self.talk(job[1], job[2], company, published, sources), sorted(jobs, key=lambda x: x[0])))      # everybody once, and then again
        return f"{lost} of {self.planned} conversations have no result, because the model did not answer. It is not complete." if lost else None

    def read(self, given):
        a, info = given
        if self.goes():
            facts, dropped = inventing.facts_of(self.models["judge"], a["source"]["text"], list(info["markets"]))
            self.db.run("""insert into rehearsal_facts (draft, card, print, facts, dropped) values (%s, %s, %s, %s, %s)
                           on conflict (draft, card) do update set print = excluded.print, facts = excluded.facts, dropped = excluded.dropped, at = now()""", self.draft, a["id"], a["source"]["print"], as_jsonb(facts[:MANY]), dropped + len(facts[MANY:]))

    def voice(self, given):
        a, c, info = given
        if self.goes():
            x = c["x"]
            customer = inventing.customer_of(self.models["customer"], a["name"], a["source"]["text"], x, info["markets"][x["market"]]["name"], info["languages"][x["language"]])
            self.db.run("insert into rehearsal (draft, card, key, situation, customer) values (%s, %s, %s, %s, %s) on conflict do nothing", self.draft, a["id"], x["key"], as_jsonb(x), as_jsonb(customer))

    def talk(self, a, c, company, published, sources):
        """One conversation. Returns whether it has no result."""
        if not self.goes():
            return False
        try:
            r = inventing.talk(company, published, c["x"], c["row"]["customer"], sources, c["article"], a["topic"], self.models)
        except Exception as error:
            r = {"state": rehearsing.ERROR, "said": [], "problems": [{"kind": "error", "what": f"{type(error).__name__}: {error}"[:300], "why": ""}], "place": None}
        self.db.run("insert into rehearsal_talk (rehearsal, run, print, state, said, problems, place) values (%s, %s, %s, %s, %s, %s, %s)", c["row"]["id"], self.id, c["print"], r["state"], as_jsonb(r["said"]), as_jsonb(r["problems"]), r["place"])
        self.done += 1
        self.note()
        cap = None if self.allowed else _cap(self.db, self.company)
        if cap is not None and self.done < self.planned and spent(self.db, self.draft) >= cap:      # each one has cost more than was thought
            each = _each(self.db, self.company, self.engine["model"])
            self.over = float("inf") if each is None else each * (self.planned - self.done)
        return r["state"] == rehearsing.ERROR

    def send(self, stuck):
        """Sends the request for a signature that was waiting, or says why it was not sent. It never goes out if something is missing."""
        from . import signing      # it asks here what is left
        draft = self.current()
        if not draft:
            why = "You changed the draft while the invented customers were asking, so it was not sent to be signed. Ask again when you finish."
        elif self.stopped:
            why = "The invented customers were stopped, so it was not sent to be signed."
        elif self.over:
            why = f"It was not sent to be signed: the invented customers would cost {_money(self.over)}, over the limit of the draft."
        elif stuck:
            why = f"It was not sent to be signed. {stuck}"
        else:
            why = None
            try:
                got = signing.ask(self.db, self.company, people.person(self.db, self.company, self.who), {**self.sends, "id": self.draft, "revision": self.revision, "sure": True}, tried=True)
                assert got["state"] in drafts.WAITING
            except (Mistake, Changed, NotAllowed) as error:
                why = f"It was not sent to be signed. {str(error).removeprefix('It cannot be sent yet. ')}"
            except Exception:
                traceback.print_exc()
                why = "It was not sent to be signed: something failed in the server. Ask again."
        if why:
            self.db.run("update rehearsal_run set stuck = %s where id = %s", why, self.id)


def begin(db, draft, who, round_, sends=None, itself=False, allowed=False):
    """In line behind those that are going on. One run at a time for each draft: a full one takes the place of a short one."""
    if not _engine()["ready"]:
        raise Mistake(f"{_engine()['key']} is not set, so the model cannot be called.")
    if going := _going(draft["id"]):
        if going.round == "full" and going.revision == draft["revision"] and not going.stopped:
            raise Mistake("The invented customers are already asking about this draft.")
        going.stopped = True
    return runs.wait(Trying(db, draft, who.id, round_, sends, itself, allowed))


# ---- What the page sends

def _info(db, company):
    documents = drafts._cards(db, drafts.active(db, company))[0]
    return {"markets": documents["company"]["markets"], "languages": documents["languages"]["languages"]}


def _draft(db, company, given):
    row = db.one("select * from draft where company = %s and id = %s", company, number(given, "id"))
    if not row:
        raise Mistake("There is no such draft.", "id")
    return row


def _mine(db, who, draft):
    """Whoever writes it, while it is being written."""
    if not drafts.may_ask(who, draft, drafts.authors(db, draft["id"])):
        raise NotAllowed("Only somebody who has written this draft can do this.")
    if draft["state"] not in drafts.OPEN:
        raise Changed("This draft is not being written any more. Look at it again.")


def _around(text, quote):
    """The words of the source inside their sentence, in three parts: a condition alone says little."""
    sentence = next((s for s in risk.sentences(text) if quote in s), quote)
    before, _, after = sentence.partition(quote)
    return [before, quote, after]


def _shown(a, c, info):
    """A customer, for the page."""
    x, row, now, bad = c["x"], c["row"], c["now"], next((t for t in c["talks"] if t["state"] == rehearsing.WRONG), None)
    return {"id": row["id"], "article": a["name"], "card": a["id"], "country": info["markets"][x["market"]]["name"], "market": x["market"], "language": info["languages"][x["language"]], "way": x["way"],
            **{k: row["customer"][k] for k in ("asks", "wants", "hides")}, "fact": x["fact"]["says"], "quote": x["fact"]["quote"], "sentence": _around(a["source"]["text"], x["fact"]["quote"]), "sources": a["source"]["names"], "n": now["n"], "wrong": now["wrong"], "state": now["state"],
            "problems": bad["problems"] if bad else [], "place": bad["place"] if bad else None, "answer": c["answer"], "reason": row["reason"] if c["answer"] else "", "reply": row["reply"] if c["answer"] == "asked" else None}


def get(db, company, who, given):
    """What the panel of a draft shows."""
    people.need(who, "read")
    draft = _draft(db, company, given)
    if draft["state"] not in drafts.OPEN or _off(db, company):
        return {"state": "off" if _off(db, company) else "closed"}
    edits, info, engine, names, cap = drafts._edits(db, draft["id"]), _info(db, company), _engine(), drafts._names(db, company), _cap(db, company)
    found, rounds, last = look(db, draft, edits), _rounds(db, company), db.one("select * from rehearsal_run where draft = %s order by id desc limit 1", draft["id"])
    can, going = drafts.may_ask(who, draft, drafts.authors(db, draft["id"])), runs.waiting(lambda r: isinstance(r, Trying) and r.draft == draft["id"] and not r.finished)
    customers = [{**_shown(a, c, info), "serious": c["serious"], "said": (next((t for t in c["talks"] if t["state"] == rehearsing.WRONG), None) or (c["talks"] or [{"said": []}])[-1])["said"], "by": names.get(c["row"]["by"], c["row"]["by"])} for a, c in _customers(found) if c["row"]]
    unread, each = any(a["source"] and a["facts"] is None for a in found), _each(db, company, engine["model"])
    missing = {r: sum(max(0, n - c["now"]["n"]) for _, c in _customers(found, r) if c["answer"] != "mistaken") for r, n in (("short", 1), ("full", rounds))}
    problems = drafts._problems(*drafts.cards_with(db, draft["id"], drafts.active(db, company)), edits, company) if found else []
    lost = last and not last["finished"] and not going
    tried = bool(last) and last["revision"] == draft["revision"]
    return {"state": "nothing" if not found else "open", "can": can, "engine": {k: engine[k] for k in ("model", "key", "ready")}, "rounds": rounds, "cap": cap, "spent": spent(db, draft["id"]),
            "customers": customers, "waiting": sum(c["row"] is None for _, c in _customers(found)), "missing": missing, "unread": unread, "buildable": not problems,
            "cost": {r: None if each is None else each * n for r, n in missing.items()}, "left": len(unanswered(found)),
            "articles": [{"card": a["id"], "name": a["name"], "sources": a["source"]["names"] if a["source"] else [], "sentences": a["sentences"], "confirmed": a["confirmed"]} for a in found if a["source"] is None or a["facts"] == []],
            "auto": bool(found) and can and engine["ready"] and not problems and not going and not tried and setting(db, company, "rehearsal.starts") == "itself" and (unread or bool(missing["short"])),
            "run": going and {"round": going[0].round, "planned": going[0].planned, "done": going[0].done, "before": going[1], "stopping": going[0].stopped, "sends": bool(going[0].sends)},
            "last": last and tried and not going and {"round": last["round"], "over": None if last["over"] == float("inf") else last["over"], "is_over": last["over"] is not None, "sends": bool(last["sends"]), "stuck": "The server was stopped before it finished. What was done is kept." if lost else last["stuck"]} or None}


def start(db, company, who, given):
    """Starts a round. `itself`: the page asks for it when somebody stops writing. `sure`: it may go over the limit of this draft, and the request that was waiting for it goes on."""
    draft, round_ = _draft(db, company, given), one_of(given, "round", ("short", "full"), drafts.ODD) or "full"
    _mine(db, who, draft)
    if number(given, "revision") != draft["revision"]:
        raise Changed("The draft has changed meanwhile. Look at it again.")
    if _off(db, company):
        raise Mistake("The invented customers are turned off in Settings.")
    itself, sure = given.get("itself") is True, given.get("sure") is True
    if itself and (setting(db, company, "rehearsal.starts") != "itself" or _going(draft["id"])):
        return get(db, company, who, given)
    last = db.one("select * from rehearsal_run where draft = %s order by id desc limit 1", draft["id"])
    sends = last["sends"] if sure and last and last["over"] is not None and last["revision"] == draft["revision"] and last["by"] == who.id else None
    begin(db, draft, who, round_, sends, itself, sure)
    if sure:
        with db.tx() as c:
            people.note(c, company, who, "let the invented customers go over the limit", "draft", draft["id"], {"spent": round(spent(db, draft["id"]), 2)})
    return get(db, company, who, given)


def stop(db, company, who, given):
    draft = _draft(db, company, given)
    if not drafts.may_ask(who, draft, drafts.authors(db, draft["id"])):
        raise NotAllowed("Only somebody who has written this draft can do this.")
    if going := _going(draft["id"]):
        going.stopped = True      # what is already asking finishes
    return get(db, company, who, given)


def answer(db, company, who, given):
    """What a person says of a customer that did not get the right answer. An empty answer takes back the one that there was."""
    draft, said = _draft(db, company, given), given.get("answer")
    _mine(db, who, draft)
    reason = drafts.clean(given.get("reason") or "", one_line=False)[:LONGEST]
    c = next((c for a, c in _customers(look(db, draft, drafts._edits(db, draft["id"]))) if c["row"] and c["row"]["id"] == given.get("customer")), None)
    if not c or not c["now"]["wrong"] and not c["answer"]:
        raise Changed("This customer does not fail any more. Look at it again.")
    if said is not None and said not in ANSWERS:
        raise Mistake(drafts.ODD, "answer")
    if said in rehearsing.SET_ASIDE and not reason:
        raise Mistake("Say why. Whoever signs will read it.", "reason")
    if said == "accept" and c["serious"]:
        raise Mistake("A figure, a scam or money cannot be accepted as it is. Correct the text, or say why the customer is wrong.", "answer")
    with db.tx() as t:
        t.execute("update rehearsal set answer = %s, reason = %s, by = %s, at = now(), answered = %s, reply = null where id = %s", (said, reason, who.id, c["depends"], c["row"]["id"]))
        people.note(t, company, who, "answered for an invented customer" if said else "took back an answer for an invented customer", "draft", draft["id"], {"customer": c["row"]["id"], **({"answer": said, "why": reason} if said else {})})
    return get(db, company, who, given)


def confirm(db, company, who, given):
    """The figures and conditions of an article without a source that can be read: somebody has looked at them."""
    draft = _draft(db, company, given)
    _mine(db, who, draft)
    a = next((a for a in look(db, draft, drafts._edits(db, draft["id"])) if a["id"] == given.get("card") and a["sentences"]), None)
    if not a or given.get("sentences") != a["sentences"]:
        raise Changed("The text has changed meanwhile. Look at it again.")
    with db.tx() as c:
        c.execute("""insert into rehearsal_confirmed (draft, card, sentences, by) values (%s, %s, %s, %s) on conflict (draft, card) do update set sentences = excluded.sentences, by = excluded.by, at = now()""", (draft["id"], a["id"], as_jsonb(a["sentences"]), who.id))
        people.note(c, company, who, "confirmed figures without a source", "draft", draft["id"], {"card": a["id"], "sentences": len(a["sentences"])})
    return get(db, company, who, given)


# ---- For the inbox

def _owns(who, dep, market):
    return people.may(who, "sign_as_owner", dep, None, "article") or people.may(who, "sign_as_market", dep, market, "article")


def for_owner(db, company, who):
    """What somebody does not know and asks whoever answers for that topic."""
    if not (people.somewhere(who, "sign_as_owner") or people.somewhere(who, "sign_as_market")):
        return
    names, info = drafts._names(db, company), _info(db, company)
    for d in db.all(f"select * from draft d where company = %s and state in {drafts.ALIVE} and exists (select 1 from rehearsal where draft = d.id and answer = 'asked' and reply is null and by <> %s) order by id", company, who.id):
        edits = drafts._edits(db, d["id"])
        for a, c in _customers(look(db, d, edits)):
            if c["answer"] == "asked" and not c["row"]["reply"] and c["row"]["by"] != who.id and _owns(who, edits["article", a["id"]]["body"]["_dep"], c["x"]["market"]):
                yield {"what": "customer", "customer": c["row"]["id"], "draft": d["id"], "title": a["name"], "kind": "article", "card": a["id"], "kinds": ["article"], "markets": [c["x"]["market"]], "at": c["row"]["at"].isoformat(), "by": names.get(c["row"]["by"], c["row"]["by"]),
                       "asks": c["row"]["customer"]["asks"], "says": c["row"]["reason"], **{k: v for k, v in _shown(a, c, info).items() if k in ("country", "sentence", "sources", "problems")}, "can_draft": False}


def not_sent(db, company, who):
    """The requests of this person that waited for the invented customers and did not go out."""
    for r in db.all(f"""select r.*, d.title from rehearsal_run r join draft d on d.id = r.draft where d.company = %s and r.by = %s and r.sends is not null and (r.stuck is not null or r.finished is null) and d.state in ('open', 'returned')
                        and r.id = (select max(id) from rehearsal_run where draft = d.id) order by r.id desc""", company, who.id):
        if r["finished"] or not _going(r["draft"]):
            yield {"what": "not_sent", "draft": r["draft"], "title": r["title"], "kind": "article", "card": "", "kinds": ["article"], "markets": [], "at": (r["finished"] or r["asked"]).isoformat(), "by": drafts._names(db, company).get(r["by"]),
                   "says": r["stuck"] or "It was not sent to be signed: the server was stopped before the invented customers finished. Ask again."}


def reply(db, company, who, given):
    """The owner answers. It changes nothing by itself: whoever writes decides."""
    row = db.one("select r.*, d.id as d from rehearsal r join draft d on d.id = r.draft where d.company = %s and r.id = %s", company, number(given, "customer"))
    text = drafts.clean(given.get("text") or "", one_line=False)[:LONGEST]
    if not row or row["id"] not in [x["customer"] for x in for_owner(db, company, who)]:
        raise Changed("Nobody waits for this answer any more.")
    if not text:
        raise Mistake("Write what is right.", "text")
    with db.tx() as c:
        c.execute("update rehearsal set reply = %s where id = %s", (as_jsonb({"by": who.name, "text": text}), row["id"]))
        people.note(c, company, who, "answered about an invented customer", "draft", row["d"], {"customer": row["id"], "says": text})
    return {}


CALLS = {"rehearsal_get": get, "rehearsal_start": start, "rehearsal_stop": stop, "rehearsal_answer": answer, "rehearsal_confirm": confirm, "rehearsal_reply": reply}
