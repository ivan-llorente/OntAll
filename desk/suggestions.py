"""The suggestions of the published content, the map of its topics and the articles that somebody has linked. suggesting.py sees them; here they are worked out
once for each release, after it is published and without making anybody wait, and people decide on them."""
import collections
import threading
import time
import traceback

from psycopg.errors import ForeignKeyViolation

from assistant.db import as_jsonb
from assistant.loading import check

from . import drafts, finding, organise, people, suggesting
from .content import department_in, made_topics, may_change, number, one_of, own_topics, release_of, text, title
from .errors import Changed, Mistake, NotAllowed

SHOWN, OF_A_RULE = 5, 2       # suggestions in the list, and how many of the same rule: otherwise one rule would fill it
LOOKED = 50                   # of each rule, those that are read to choose those five
ROWS, ASIDE = 50, 100         # topics of the map that come at a time, and suggestions set aside that are listed
LONGEST = 500                 # letters of a reason
STATES = {"later": "left a suggestion for later", "fine": "said that something is fine as it is", "open": "brought a suggestion back"}
OF_TOPICS = ("overlap", "same", "contradict", "covers")      # the rules that the map shows
OF_PAIRS = ("overlap", "same", "contradict")                 # linking the two articles is an answer to them


# ---- Working them out

def compute(db, company, release=None):
    """Those of the published release, or of the one given, if they are not there yet. What somebody set aside goes on so while what the rule read has not changed."""
    release = release or drafts.active(db, company)
    if done(db, release):
        return release
    began = time.perf_counter()
    links = db.all("select * from twin where company = %s order by article_a, article_b", company)
    found = suggesting.find(db, *drafts._cards(db, release), links)
    with db.tx() as c:
        c.execute("select pg_advisory_xact_lock(7270, hashtext(%s))", (company,))      # two at once would write them twice
        if c.execute("insert into suggestion_run (release, company, seconds) values (%s, %s, %s) on conflict do nothing", (release, company, time.perf_counter() - began)).rowcount:
            before = {r["mark"]: r for r in c.execute("select distinct on (mark) mark, state, reason, by, at from suggestion where company = %s and mark = any(%s) order by mark, id desc",
                                                      (company, [x["mark"] for x in found])).fetchall()}
            nobody = {"state": "open", "reason": "", "by": None, "at": None}
            with c.cursor() as cur:
                cur.executemany("insert into suggestion (company, release, rule, pieces, found, affects, mark, state, reason, by, at) values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                                [(company, release, x["rule"], as_jsonb(x["pieces"]), as_jsonb(x["found"]), x["affects"], x["mark"], *(before.get(x["mark"], nobody)[k] for k in nobody)) for x in found])
    return release


def done(db, release):
    return bool(db.one("select 1 from suggestion_run where release = %s", release))


_turn, _working, _failed = threading.Lock(), set(), set()      # by database and company, and by database and release


def later(db, company):
    """In the background, until the release that customers have has its own. Nobody waits for it: neither whoever publishes nor whoever opens a page."""
    key = (db.url, company)
    with _turn:
        if key in _working:      # it looks again when it ends
            return
        _working.add(key)

    def go():
        while True:
            release = None
            try:
                release = drafts.active(db, company)
                compute(db, company, release)
            except ForeignKeyViolation:      # it has just been deleted
                pass
            except Exception:
                traceback.print_exc()
                _failed.add((db.url, release))
            with _turn:
                try:
                    now = db.one("select id from release where company = %s and active", company)
                    if not now or (db.url, now["id"]) in _failed or done(db, now["id"]):
                        return _working.discard(key)
                except Exception:      # the database is closed, or down
                    return _working.discard(key)
    threading.Thread(target=go, daemon=True, name="suggestions").start()


def _state(db, company, release, again=False):
    """ready, working or failed. If nobody has begun, it begins."""
    if done(db, release):
        return "ready"
    if again:
        _failed.discard((db.url, release))
    if (db.url, release) in _failed:
        return "failed"
    later(db, company)
    return "working"


# ---- Reading them

class Page:
    """The published content, with who is looking."""

    def __init__(self, db, company, who):
        people.need(who, "read")
        self.db, self.company, self.who, self.release = db, company, who, drafts.active(db, company)
        self.documents, self.cards = drafts._cards(db, self.release)
        self.markets = self.documents["company"]["markets"]
        self.names = drafts._names(db, company)
        self.linked = {(t["article_a"], t["article_b"]): t for t in db.all("select * from twin where company = %s", company)}

    def twin(self, a, b):
        return self.linked.get(tuple(sorted((a, b))))

    def change(self, kind, id):
        card = self.cards.get(kind, {}).get(id)
        return bool(card) and may_change(self.who, kind, card["_dep"], self.markets)

    def decides(self, row):
        """Whether they may set it aside: whoever may change what it would change. For a description that is the topic, not the articles that it does not mention."""
        return any(self.change(p["kind"], p["id"]) for p in row["pieces"][:1 if row["rule"] == "covers" else 2])

    def shown(self, row):
        """A suggestion for the page, or nothing if its articles have been linked since."""
        found = row["found"]
        if row["rule"] in OF_PAIRS:
            pairs = [p for p in found["pairs"] if not self.twin(p["a"]["id"], p["b"]["id"])]
            if not pairs:
                return None
            if pairs[0] is not found["pairs"][0]:
                p = pairs[0]
                found = {**found, "why": f"“{p['a']['name']}” and “{p['b']['name']}” both talk about: {people.listed(p['words'])}."}
            found = {**found, "pairs": pairs}
        return {"id": row["id"], "rule": row["rule"], "pieces": row["pieces"], "affects": row["affects"], "state": row["state"], **found, "can": self.decides(row),
                "change": [self.change(p["kind"], p["id"]) for p in row["pieces"][:2]]}


def confused(db, company, release):
    """What the last test of the topics (05) says of this content: how many phrases each topic has tested, and how many of them opened each other one."""
    if not db.one("select 1 from finding_run where release = %s limit 1", release):
        return {}, {}
    c = release_of(db, company, release)
    _, results = finding._results(db, c, finding.kept(c))
    tested, opened = collections.Counter(), collections.Counter()
    for r in results.values():
        tested[r["expected"]] += r["verdict"] != "error"
        opened.update((r["expected"], t) for t in r["opened"] if r["verdict"] == "wrong")
    return tested, opened


def _tested(tested, opened, name, a, b):
    """In words, for two topics."""
    return [f"In the last test, {opened[x, y]} of {tested[x]} phrases of “{name(x)}” opened “{name(y)}”." for x, y in ((a, b), (b, a)) if opened and opened[x, y]]


def list_(db, company, who, given):
    """What the system suggests, up to five. `again`: it failed, and somebody wants to try once more."""
    page = Page(db, company, who)
    state = _state(db, company, page.release, given.get("again") is True)
    if state != "ready":
        return {"state": state, "release": page.release, "items": []}
    rows = db.all("""select * from (select *, row_number() over (partition by rule order by affects desc, id) as n from suggestion where release = %s and state = 'open') x
                     where n <= %s order by affects desc, id""", page.release, LOOKED)
    all_ = [x for r in rows if (x := page.shown(r))]
    if any(x["rule"] == "overlap" for x in all_):
        tested, opened = confused(db, company, page.release)
        for x in all_:
            if x["rule"] == "overlap" and opened:
                a, b = (p["id"] for p in x["pieces"][:2])
                x["affects"] += opened[a, b] + opened[b, a]
                x["tested"] = _tested(tested, opened, lambda t: {p["id"]: p["name"] for pair in x["pairs"] for p in (pair["a"]["topic"], pair["b"]["topic"])}[t], a, b)      # noqa: B023  used at once
        all_.sort(key=lambda x: -x["affects"])      # equals stay as they were
    count, chosen, pairs = collections.Counter(), [], set()
    for x in all_:
        pair = x["rule"] in OF_PAIRS and frozenset((x["pairs"][0]["a"]["id"], x["pairs"][0]["b"]["id"]))
        if len(chosen) == SHOWN or count[x["rule"]] == OF_A_RULE or pair and pair in pairs:      # the same two articles are said once
            continue
        chosen.append(x)
        count[x["rule"]] += 1
        pairs.add(pair)
    return {"state": state, "release": page.release, "items": chosen}


def of_topic(db, company, who, given):
    """What can be improved in each article of a topic: {article: [suggestions]}. Those of the topic itself go in the articles that they are about."""
    page, id = Page(db, company, who), text(given, "topic")
    state = _state(db, company, page.release, given.get("again") is True)
    if state != "ready":
        return {"state": state, "release": page.release, "articles": {}}
    mine = [k for k, a in page.cards["article"].items() if (a.get("topic") if page.cards["topic"] else a["concepts"][0]) == id]
    rows = db.all("""select distinct s.* from suggestion s join unnest(%s::text[]) a on s.pieces @> jsonb_build_array(jsonb_build_object('kind', 'article', 'id', a))
                     where s.release = %s and s.state = 'open' order by s.affects desc, s.id""", mine, page.release) if mine else []
    found, inside = {}, set(mine)
    for x in filter(None, map(page.shown, rows)):
        about = [p["id"] for p in x["pieces"] if p["kind"] == "article" and p["id"] in inside]
        if x["rule"] == "overlap":      # another pair may be the first one now
            about = [x["pairs"][0][k]["id"] for k in "ab" if x["pairs"][0][k]["id"] in inside]
        for a in about:
            found.setdefault(a, []).append(x)
    return {"state": state, "release": page.release, "articles": found}


def set_(db, company, who, given):
    """Somebody sets a suggestion aside, or brings it back. `was`: how the page showed it."""
    id, reason = given.get("id"), drafts.clean(given.get("reason") or "", one_line=False)
    state, was = (one_of(given, k, STATES, drafts.ODD) for k in ("state", "was"))
    if not state or not was or len(reason) > LONGEST:
        raise Mistake(drafts.ODD if len(reason) <= LONGEST else f"The reason is too long: {LONGEST} letters at most.", "reason" if len(reason) > LONGEST else "state")
    row = db.one("select * from suggestion where company = %s and id = %s", company, id) if isinstance(id, int) and not isinstance(id, bool) else None
    if not row:
        raise Mistake("That suggestion is not there any more. Reload the page.", "id")
    page = Page(db, company, who)
    if not page.decides(row):
        raise NotAllowed(people.NO)
    with db.tx() as c:
        now = c.execute("select state, by from suggestion where id = %s for update", (id,)).fetchone()
        if now["state"] != was:
            raise Changed(f"{page.names.get(now['by'], 'Somebody')} has already decided on it. Look at it again.")
        c.execute("update suggestion set state = %s, reason = %s, by = %s, at = now() where company = %s and mark = %s and release >= %s",      # also in the one published meanwhile
                  (state, reason if state != "open" else "", who.id, company, row["mark"], row["release"]))
        people.note(c, company, who, STATES[state], "suggestion", id, {"says": row["found"]["says"], **({"why": reason} if reason else {})})
    return {"state": state}


# ---- The map of topics

def _tests(db, company, release, made):
    """How many test questions and other phrases each topic has. The questions are counted as in the experiments (items.coverage)."""
    of = "coalesce(a.topic, a.body->'concepts'->>0)" if made else "a.topic"
    questions = db.all(f"""select {of} as topic, count(*) as n from test_item i join source_card a on a.release = %s and a.kind = 'article' and a.id = i.body->>'card'
                           where i.company = %s and i.current and i.state = 'active' and i.kind = 'questions' group by 1""", release, company)
    phrases = db.all(f"""select coalesce({of}, p.topic) as topic, count(*) as n from phrase p left join source_card a on a.release = %s and a.kind = 'article' and a.id = p.article
                         where p.company = %s and p.state = 'kept' and p.origin <> 'question' group by 1""", release, company)
    return tuple({r["topic"]: r["n"] for r in rows} for rows in (questions, phrases))


def map_(db, company, who, given):
    """The topics of a department, with what there is to look at in each one."""
    page = Page(db, company, who)
    c = release_of(db, company, page.release)
    asked, at = department_in(c, given), number(given, "page")
    made = not own_topics(c)
    topics = {k: {"dep": t["department"], **t["body"]} for k, t in made_topics(c).items()} if made else {k: {"dep": t["_dep"], **t} for k, t in page.cards["topic"].items()}
    questions, phrases = _tests(db, company, page.release, made)
    of = collections.defaultdict(list)
    for id, t in topics.items():
        of[t["dep"]].append(id)
    names = {k: d["name"] for k, d in page.cards["department"].items() if check.attends(d)}
    mine = asked or next((d for p in who.permissions for d in p["departments"] if of.get(d)), None) or next((d for d in names if of[d]), next(iter(names)))
    state = _state(db, company, page.release, given.get("again") is True)
    looks = collections.defaultdict(list)
    for x in filter(None, map(page.shown, db.all("select * from suggestion where release = %s and state = 'open' and rule = any(%s) order by affects desc, id", page.release, list(OF_TOPICS)) if state == "ready" else [])):
        if x["rule"] == "covers":
            looks[x["pieces"][0]["id"]].append({"rule": "covers", "suggestion": x})
        else:
            p = x["pairs"][0]
            for one, other in ((p["a"], p["b"]), (p["b"], p["a"])):
                look = {"rule": x["rule"], "with": other["topic"], "a": p["a"]["id"], "b": p["b"]["id"]}
                if look not in looks[one["topic"]["id"]]:
                    looks[one["topic"]["id"]].append(look)
    articles = collections.Counter(a["concepts"][0] if made else a.get("topic") for a in page.cards["article"].values())
    rows = [{"id": id, "name": topics[id]["name"], "covers": topics[id]["covers"], "articles": articles[id], "questions": questions.get(id, 0), "phrases": phrases.get(id, 0), "look": looks[id]} for id in of[mine][at * ROWS:(at + 1) * ROWS]]
    aside = db.all("select * from suggestion where release = %s and state <> 'open' order by at desc, id limit %s", page.release, ASIDE) if state == "ready" else []
    return {"state": state, "release": page.release, "made": made, "write": not made and people.proposes(who, "topic"), "department": mine, "page": at, "size": ROWS, "total": len(of[mine]), "rows": rows,
            "departments": [{"id": d, "name": name, "topics": len(of[d]), "without": sum(not questions.get(t) for t in of[d])} for d, name in names.items()],
            "aside": [{"id": r["id"], "says": r["found"]["says"], "state": r["state"], "reason": r["reason"], "by": page.names.get(r["by"], r["by"]), "at": r["at"].isoformat(), "can": page.decides(r)} for r in aside]}


# ---- Two articles, face to face

def _two(page, given):
    a, b = text(given, "a"), text(given, "b")
    if a == b or any(x not in page.cards["article"] for x in (a, b)):
        raise Mistake("Choose two different articles." if a == b else "One of these articles is not in what customers get now.", "b" if a == b or a in page.cards["article"] else "a")
    return a, b


def pair(db, company, who, given):
    """Two articles with what each one says in each country, and the topics where they are."""
    page = Page(db, company, who)
    ids = _two(page, given)
    cards, topics, made = [page.cards["article"][x] for x in ids], [], not page.cards["topic"]
    kind = "concept" if made else "topic"
    all_ = {k: t["body"] for k, t in made_topics(release_of(db, company, page.release)).items()} if made else page.cards["topic"]
    for card in cards:
        id = card["concepts"][0] if made else card["topic"]
        t = all_.get(id) or page.cards["concept"][id]
        topics.append({"id": id, "kind": kind, "name": t["name"], "covers": t.get("covers", ""), "department": page.cards["department"][page.cards[kind][id]["_dep"]]["name"], "change": page.change(kind, id)})
    differ, countries = suggesting.mismatch(*cards, page.markets), []
    for m, about in page.markets.items():
        there = [{"answer": organise.in_full(x, m)["answer"], "own": "answer" in organise.own(x, m)} if m in organise.exists(x, page.markets) else None for x in cards]
        countries.append({"id": m, "name": about["name"], "a": there[0], "b": there[1], "figures": differ.get(m)})
    twin, apart = page.twin(*ids), topics[0]["id"] != topics[1]["id"]
    tested, opened = confused(db, company, page.release) if apart else ({}, {})
    return {"a": {"id": ids[0], "name": title("article", cards[0]), "topic": topics[0], "change": page.change("article", ids[0])}, "b": {"id": ids[1], "name": title("article", cards[1]), "topic": topics[1], "change": page.change("article", ids[1])},
            "apart": apart, "countries": countries, "loses": [x["name"] for x in countries if (x["a"] or x["b"]) and (not x["a"] or not x["b"] or x["a"]["own"] or x["b"]["own"])],
            "twin": twin and {"by": page.names.get(twin["by"], twin["by"]), "at": twin["at"].isoformat(), "differ": [page.markets[m]["name"] for m in page.markets if m in twin["differ"]]},
            "tested": _tested(tested, opened, lambda t: all_[t]["name"], topics[0]["id"], topics[1]["id"]), "asked": bool(tested and (tested[topics[0]["id"]] or tested[topics[1]["id"]]))}


def _may_link(page, ids):
    if not any(page.change("article", x) for x in ids):
        raise NotAllowed(people.NO)


def link(db, company, who, given):
    """Keep both, and warn when they stop matching. The figures that only one of them gives now are on purpose."""
    page = Page(db, company, who)
    ids = sorted(_two(page, given))
    _may_link(page, ids)
    differ = suggesting.counted(suggesting.mismatch(*(page.cards["article"][x] for x in ids), page.markets))
    with db.tx() as c:
        if c.execute("insert into twin (company, article_a, article_b, by, differ) values (%s, %s, %s, %s, %s) on conflict do nothing", (company, *ids, who.id, as_jsonb(differ))).rowcount:
            people.note(c, company, who, "linked two articles", "article", ids[0], {"with": ids[1], "differ": differ})
    return pair(db, company, who, given)


def unlink(db, company, who, given):
    page = Page(db, company, who)
    ids = sorted((text(given, "a"), text(given, "b")))
    _may_link(page, ids)
    with db.tx() as c:
        if c.execute("delete from twin where (company, article_a, article_b) = (%s, %s, %s)", (company, *ids)).rowcount:
            c.execute("""delete from suggestion where company = %s and release = %s and rule = 'twins' and pieces @> jsonb_build_array(jsonb_build_object('kind', 'article', 'id', %s::text))
                         and pieces @> jsonb_build_array(jsonb_build_object('kind', 'article', 'id', %s::text))""", (company, page.release, *ids))      # nobody has to be warned any more
            people.note(c, company, who, "unlinked two articles", "article", ids[0], {"with": ids[1]})
    return {}


def broken(db, company, edits, cards, markets, names):
    """The links that a draft would break, for whoever signs it: the figures of an article that it changes would no longer match those of the other one. `cards`: as the draft leaves them."""
    changed, found = [id for kind, id in edits if kind == "article"], []
    for t in db.all("select * from twin where company = %s and (article_a = any(%s) or article_b = any(%s)) order by article_a, article_b", company, changed, changed) if changed else []:
        a, b = (cards["article"].get(t[k]) for k in ("article_a", "article_b"))
        differ = suggesting.parted(a, b, t["differ"], markets) if a and b else {}
        if differ:
            if a["id"] not in changed:      # first the one that changes
                a, b, differ = b, a, {m: {"a": x["b"], "b": x["a"]} for m, x in differ.items()}
            found.append({"a": {"id": a["id"], "name": title("article", a)}, "b": {"id": b["id"], "name": title("article", b)}, "by": names.get(t["by"], t["by"]), "says": suggesting.in_words(differ, markets)})
    return found


CALLS = {"suggestion_list": list_, "suggestion_topic": of_topic, "suggestion_set": set_, "topic_map": map_, "topic_pair": pair, "twin_add": link, "twin_remove": unlink}
