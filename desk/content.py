"""Reading the content: the cards as written, with all their markets, and what the assistant gets from them.
Everything comes from the published release, and every reply says which one it is. Nothing here changes a card."""
import functools
import json
import re

from assistant.knowledge import INDEX_LIMIT, Company
from assistant.loading import check
from assistant.texts import KIND

from . import people
from .errors import Missing, Mistake

IN_TREE, IN_TOPIC, IN_SEARCH = 50, 20, 20      # how many come at a time
READER = "customer"                            # whose view "What the assistant sees" shows
KINDS = [k for k in check.PLURAL if k not in ("topic", "article")]
ORDER = ["text", "date", "level", "flag", "assistant", "opening", "list", "map", "conditions", "exception", "signature", "minutes", "relations", "ref"]      # of the fields on a page: the database does not keep model.yaml's
EDITED = ("topic", "article", "product", "service", "reason", "procedure", "concept", "department")      # the others have their own editor
MARK = "\x02", "\x03"                          # around the words found. No card can have them: YAML does not allow them


@functools.lru_cache(maxsize=8)
def release_of(db, company, release):
    return Company(db, company, release)     # it never changes


def on_published(work, verb="read"):
    """Makes a call of the API from a function that reads one release."""
    def call(db, company, who, given):
        people.need(who, verb)
        c = release_of(db, company, db.one("select id from release where company = %s and active", company)["id"])
        return {"release": c.release, **work(c, who, given)}
    return call


# ---- What the page sends

def text(given, name, needed=True):
    value = given.get(name)
    if value is None and not needed:
        return None
    if not isinstance(value, str) or not value.strip() or "\0" in value:
        raise Mistake("The server did not understand what the page sent.", name)
    return value


def one_of(given, name, known, says):
    value = text(given, name, needed=False)
    if value is not None and value not in known:
        raise Mistake(says, name)
    return value


def market_in(c, given):
    return one_of(given, "market", c.info["markets"], "This company does not work in that country.")


def department_in(c, given):
    return one_of(given, "department", c.cards["department"], "There is no such department.")


def number(given, name):
    value = given.get(name, 0)
    if not isinstance(value, int) or isinstance(value, bool) or not 0 <= value < 10**9:
        raise Mistake("The server did not understand what the page sent.", name)
    return value


# ---- The cards

def own_topics(c):
    """Whether somebody wrote the topics. A small company has none, and the program makes one from each concept."""
    return bool(c.db.one("select 1 from source_card where release = %s and kind = 'topic' limit 1", c.release))


def made_topics(c, market=None):
    """Those that the program made, as they are in one market, or in the first one that has them."""
    markets = [market] if market else list(c.info["markets"])
    rows = c.db.all("""select distinct on (id) id, department, body from card where release = %s and assistant = %s and kind = 'topic' and market = any(%s)
                       order by id, array_position(%s, market)""", c.release, READER, markets, markets)
    return {r["id"]: r for r in rows}


def topic_of(c, id):
    if own_topics(c):
        row = c.db.one("select id, department, body from source_card where release = %s and kind = 'topic' and id = %s", c.release, id)
        return row and {**row, "made": False}
    row = made_topics(c).get(id)
    return row and {**row, "made": True}


def card_of(c, kind, id):
    return c.db.one("select id, department, topic, body from source_card where release = %s and kind = %s and id = %s", c.release, kind, id)


def markets_of(c, card):
    return [m for m in c.info["markets"] if m in card.get("markets", [m])]


def in_market(card, market):
    """The card as it is there, or nothing. The same merge that makes the releases."""
    return check.in_market({"article": {"x": card}, "topic": {}}, market)["article"].get("x")


def title(kind, card):
    """How to call a piece: not every kind has a name."""
    if kind == KIND:
        return "Words and fixed texts"
    return card.get("name") or (card.get("questions") or [None])[0] or card.get("means") or card.get("when") or card.get("rule") or card["id"]


def titles(c, kind, ids):
    """Links to those pieces, in the order given. One that does not exist goes as its id."""
    found = {r["id"]: r["body"] for r in c.db.all("select id, body from source_card where release = %s and kind = %s and id = any(%s)", c.release, kind, list(ids))}
    return [{"kind": kind, "id": id, "name": title(kind, found[id]) if id in found else id} for id in ids]


def internal(c, kind, card):
    """Whether the customer's assistant never gets this piece, in any market."""
    return not c.model["assistants"][READER]["sees_internal"] and (kind in c.model["internal"]["types"] or card.get("only", READER) != READER)


def may_change(who, kind, department, markets):
    """Whether they may change this piece at least in one country. It is for showing the button: each change is checked by itself."""
    return kind in EDITED and any(people.may(who, "propose", department, m, kind) for m in (None, *(markets if kind != "topic" else [])))      # a topic is the same everywhere


def row_of(c, card):
    """An article in a table. Its common answer goes only if it applies somewhere."""
    exists = markets_of(c, card)
    own = [m for m in exists if "answer" in card.get("by_market", {}).get(m, {})]
    return {"id": card["id"], "questions": card["questions"], "answer": card["answer"] if len(own) < len(exists) else None, "exists": exists, "own": own}


def place(c, who):
    """The country to begin with: the first one of the person's permissions, or of the company."""
    mine = [m for p in who.permissions for m in p["markets"]]
    return next((m for m in mine if m in c.info["markets"]), next(iter(c.info["markets"])))


def what_it_sees(c, topic, market):
    """What the customer's assistant gets of a topic there, made by the functions that it uses."""
    opened, listed = c.topic(market, READER, topic), c.has_index(market, READER)
    line = c.map_line(topic, c.group(market, READER, "topic")[topic]) if opened and listed else None
    ties = {kind: [{"kind": kind, "id": id, "name": title(kind, {**card, "id": id})} for id, card in (opened or {}).get(check.PLURAL[kind], {}).items()]
            for kind in ("product", "reason", "policy", "action")}
    return {"market": market, "exists": bool(opened), "listed": listed, "limit": INDEX_LIMIT, "line": line,
            "opens": json.dumps(opened, ensure_ascii=False, default=str, indent=2) if opened else None}, {k: v for k, v in ties.items() if v}


# ---- The calls

def tree(c, who, given):
    """The departments with what they hold. The open ones bring their topics, or their pieces of another `kind`, a page at a time.
    `department` asks for one more; `at`, for the page where a piece is. Without them, the person's own departments come open."""
    kind = one_of(given, "kind", ["topic", *KINDS], "There is no such kind of piece.") or "topic"
    asked, page, at = department_in(c, given), number(given, "page"), given.get("at")
    if at is not None:
        if not isinstance(at, dict):
            raise Mistake("The server did not understand what the page sent.", "at")
        at_kind, at_id = text(at, "kind"), text(at, "id")
        found = card_of(c, "article", at_id) if at_kind == "article" else None
        at_kind, at_id = ("topic", found["topic"]) if found else (at_kind, at_id)
        at = at_id if at_kind == kind else None
    made = made_topics(c) if kind == "topic" and not own_topics(c) else None
    counts = {k: {} for k in ("article", *check.PLURAL)}
    for r in c.db.all("select kind, department, count(*) as n from source_card where release = %s and kind <> 'department' group by kind, department", c.release):
        counts[r["kind"]][r["department"]] = r["n"]
    if not counts["topic"]:
        for t in (made if made is not None else made_topics(c)).values():
            counts["topic"][t["department"]] = counts["topic"].get(t["department"], 0) + 1

    where = None
    if at is not None:
        row = made.get(at) if made is not None else c.db.one("select department, position from source_card where release = %s and kind = %s and id = %s", c.release, kind, at)
        if row:
            where = row["department"]
            before = [t for t in made.values() if t["department"] == where and t["id"] < at] if made is not None else None
            place_of_it = len(before) if before is not None else c.db.one(
                "select count(*) as n from source_card where release = %s and kind = %s and department = %s and (position, id) < (%s, %s)", c.release, kind, where, row["position"], at)["n"]

    def items(department, page):
        if made is not None:
            rows = [t for t in made.values() if t["department"] == department][page * IN_TREE:(page + 1) * IN_TREE]
        else:
            rows = c.db.all("select id, body from source_card where release = %s and kind = %s and department = %s order by position, id limit %s offset %s",
                            c.release, kind, department, IN_TREE, page * IN_TREE)
        articles = {r["topic"]: r["n"] for r in c.db.all("select topic, count(*) as n from source_card where release = %s and kind = 'article' and topic = any(%s) group by topic",
                                                         c.release, [r["id"] for r in rows])} if kind == "topic" else {}
        return {"page": page, "size": IN_TREE, "items": [{"id": r["id"], "name": title(kind, r["body"]), **({"articles": articles.get(r["id"], 0)} if kind == "topic" else {})} for r in rows]}

    if asked:
        return {"department": asked, "total": counts[kind].get(asked, 0), **items(asked, page)}
    names = {k: d["name"] for k, d in c.cards["department"].items()}
    mine = [d for p in who.permissions for d in p["departments"] if d in names]
    opened = [where] if where else mine or [d for d in names if counts[kind].get(d)][:1]
    return {"kind": kind, "made": made is not None, "write": people.may(who, "propose", kind="article"), "at": at if where else None, "topics": sum(counts["topic"].values()), "articles": sum(counts["article"].values()),
            "kinds": [{"id": k, "name": check.PLURAL[k].capitalize(), "total": sum(counts[k].values())} for k in KINDS],
            "markets": {k: m["name"] for k, m in c.info["markets"].items()},
            "departments": [{"id": d, "name": name, "total": counts[kind].get(d, 0), **({"articles": counts["article"].get(d, 0)} if kind == "topic" else {}),
                             **({"open": items(d, place_of_it // IN_TREE if d == where else 0)} if d in opened else {})} for d, name in names.items()]}


def topic(c, who, given):
    """A topic with its articles, a page at a time, and what the assistant sees of it in one market."""
    id, market, page = text(given, "topic"), market_in(c, given), number(given, "page")
    found = topic_of(c, id)
    if not found:
        raise Missing("There is no such topic in what customers get now.", id, "topic")
    rows = c.db.all("select body from source_card where release = %s and kind = 'article' and topic = %s order by position, id limit %s offset %s", c.release, id, IN_TOPIC, page * IN_TOPIC)
    total = c.db.one("select count(*) as n from source_card where release = %s and kind = 'article' and topic = %s", c.release, id)["n"]
    sees, ties = what_it_sees(c, id, market or place(c, who))
    return {"topic": {"id": id, "name": found["body"]["name"], "covers": found["body"]["covers"], "department": c.cards["department"][found["department"]]["name"], "made": found["made"],
                      "change": not found["made"] and may_change(who, "topic", found["department"], c.info["markets"]), "write": people.may(who, "propose", found["department"], kind="article"),
                      "concepts": titles(c, "concept", found["body"].get("concepts", [id]))},
            "markets": {k: m["name"] for k, m in c.info["markets"].items()}, "page": page, "size": IN_TOPIC, "total": total,
            "articles": [row_of(c, r["body"]) for r in rows], "sees": sees, "opens_with": ties}


def article(c, who, given):
    id, market = text(given, "article"), market_in(c, given)
    row = card_of(c, "article", id)
    if not row:
        raise Missing("There is no such article in what customers get now.", id, "article")
    card, exists = row["body"], markets_of(c, row["body"])
    by_country = []
    for m, about in c.info["markets"].items():
        there, own = in_market(card, m), card.get("by_market", {}).get(m, {})
        by_country.append({"id": m, "name": about["name"], "state": "none" if there is None else "own" if "answer" in own else "same",
                           **({"answer": own["answer"]} if there and "answer" in own else {}), **({"questions": own["questions"]} if there and "questions" in own else {}),
                           **({"sources": check.sources(own)} if there and "source" in own else {})})
    first = place(c, who)
    sees, ties = what_it_sees(c, row["topic"], market or (first if first in exists else (exists or [first])[0]))
    about = topic_of(c, row["topic"])
    return {"article": {"id": id, "questions": card["questions"], "answer": card["answer"], "common_in": [x["name"] for x in by_country if x["state"] == "same"],
                        "reviewed": card["reviewed"], "sources": check.sources(card), "department": c.cards["department"][row["department"]]["name"], "change": may_change(who, "article", row["department"], c.info["markets"]),
                        "topic": {"id": row["topic"], "name": about["body"]["name"] if about else row["topic"], "made": bool(about and about["made"])}, "concepts": titles(c, "concept", card["concepts"])},
            "by_country": by_country, "markets": {k: m["name"] for k, m in c.info["markets"].items()}, "sees": sees, "opens_with": ties}


def field_of(c, kind, name, wanted, value, card):
    """A field ready to be shown: links, or lines of text."""
    if wanted.startswith("ref"):
        other = wanted.split()[1]
        return {"links": titles(c, other, value if isinstance(value, list) else [value])}
    if wanted == "relations":
        found = titles(c, "concept", [r["to"] for r in value])
        return {"links": [{**x, "before": r["verb"]} for x, r in zip(found, value, strict=True)]}
    if wanted == "conditions":
        return {"lines": [f"{datum} {operator} {', '.join(map(str, v)) if isinstance(v, list) else v}" for datum, operator, v in value]}
    if wanted == "exception":
        return {"lines": [f"Authorised by: {value['by']}", *(f"Up to: {a} {op} {b}" for a, op, b in value["up_to"])]}
    if wanted == "signature" and isinstance(value, list):
        return {"lines": [f"When {' '.join(map(str, value))}"]}
    if wanted == "opening":
        return {"lines": [check.hours_text([x]) for x in value]}
    if isinstance(value, dict):
        return {"lines": [f"{k.replace('_', ' ')}: {v}" for k, v in value.items()]}
    if name == "data":      # those that are internal go in their own field, with its label
        value = [v for v in value if v not in card.get("internal_data", [])]
    return {"lines": [str(v) for v in value] if isinstance(value, list) else [{True: "Yes", False: "No"}.get(value, str(value)) if isinstance(value, bool) else str(value)]}


def card(c, who, given):
    """A piece of any other kind, with the fields that model.yaml gives it."""
    if isinstance(kind := given.get("kind"), str) and kind not in (*KINDS, "department"):
        raise Missing("There is no such kind of piece.", kind, "kind")
    kind, id = text(given, "kind"), text(given, "id")
    row = card_of(c, kind, id) if kind else None
    if not row:
        raise Missing("There is no such piece in what customers get now.", id, "id")
    body, hidden, names = row["body"], c.model["internal"]["fields"], {k: m["name"] for k, m in c.info["markets"].items()}
    exists = markets_of(c, body)

    def fields(part):
        whole = {**body, **part}
        return [{"name": f.replace("_", " ").capitalize(), "internal": f in hidden, **field_of(c, kind, f, wanted, part[f], whole)}
                for f, wanted in sorted(c.model["types"][kind]["fields"].items(), key=lambda x: (ORDER.index(x[1].split()[0].replace("refs", "ref")), x[0])) if f in part and f != "name"]

    own = {m: body.get("by_market", {}).get(m, {}) for m in exists}
    return {"card": {"kind": kind, "id": id, "title": title(kind, body), "department": c.cards["department"][row["department"]]["name"], "internal": internal(c, kind, body),
                     "sources": check.sources(body), "change": may_change(who, kind, row["department"], c.info["markets"]), "fields": fields(body)},
            "by_country": [{"id": m, "name": name, "state": "none" if m not in exists else "own" if own[m] else "same",
                            **({"fields": fields(own[m]), "sources": check.sources(own[m])} if own.get(m) else {})} for m, name in names.items()]}


# ---- Search

def search(c, who, given):
    """Looks for words in the texts and ids, those of every market or of one. All the words have to be there; each may be the beginning of a longer one, except figures and very short ones."""
    market, department = market_in(c, given), department_in(c, given)
    typed = given.get("words")
    if not isinstance(typed, str) or not typed.strip():
        raise Mistake("Write what you are looking for.", "words")
    typed = typed.replace("\0", " ").strip()[:200]
    words = " ".join(re.findall(r"\d+\.\d+|[^\W_]+", typed))      # only letters and figures reach the database
    query = c.db.one("select string_agg(quote_literal(w) || case when w ~ '^[0-9]' or length(w) < 3 then '' else ':*' end, ' & ') as q from unnest(tsvector_to_array(to_tsvector('english', %s))) w", words)["q"] or ""
    values = {"release": c.release, "q": query, "id": typed.lower(), "department": department, "market": market, "kinds": ["topic", "article", *KINDS], "limit": IN_SEARCH}
    with c.db.tx() as connection:
        rows = connection.execute("""
            with q as (select to_tsquery('simple', %(q)s) as q),
            found as (
                select kind, id, ts_rank(words, q) as rank from source_card, q where release = %(release)s and words @@ q
                union all select kind, id, 9 from source_card where release = %(release)s and kind = any(%(kinds)s) and id = %(id)s),
            best as (select kind, id, max(rank) as rank from found group by kind, id),
            fit as (
                select s.kind, s.id, s.body, s.topic, b.rank from best b join source_card s on s.release = %(release)s and s.kind = b.kind and s.id = b.id, q
                where s.kind = any(%(kinds)s) and (%(department)s::text is null or s.department = %(department)s)
                  and (%(market)s::text is null or (
                    coalesce(s.body->'markets' ? %(market)s, true)
                    and (s.kind <> 'topic' or exists (select 1 from card where release = %(release)s and market = %(market)s and assistant = 'customer' and kind = 'topic' and id = s.id))
                    and (b.rank = 9 or not s.body ? 'by_market'       -- its words have to be in what applies there, not in another country's text
                         or card_words(s.id, (s.body - 'by_market') || coalesce(s.body->'by_market'->%(market)s, '{}')) @@ q.q)))),
            numbered as (select *, count(*) over (partition by kind) as total, row_number() over (partition by kind order by rank desc, id) as n from fit)
            select kind, id, body, topic, total from numbered where n <= %(limit)s order by kind, n""", values).fetchall()
        if not own_topics(c):
            made = [t for t in made_topics(c, market).values() if not department or t["department"] == department]
            hits = {r["id"] for r in connection.execute("""select id from unnest(%s::text[], %s::jsonb[]) as t(id, body)
                                                           where id = %s or card_words(id, body) @@ to_tsquery('simple', %s)""",
                                                        ([t["id"] for t in made], [json.dumps(t["body"]) for t in made], typed.lower(), query)).fetchall()}
            made = [t for t in made if t["id"] in hits]
            rows += [{"kind": "topic", "id": t["id"], "body": t["body"], "topic": None, "total": len(made)} for t in made[:IN_SEARCH]]

    texts = []      # all marked in one go
    def marked(value):
        texts.append(value)
        return len(texts) - 1

    groups = {}
    for r in rows:
        kind, body = r["kind"], (in_market(r["body"], market) or r["body"]) if market else r["body"]
        item = {"id": r["id"], "names": [marked(q) for q in body["questions"]] if kind == "article" else [marked(title(kind, body))]}
        if kind == "article":
            shown = row_of(c, body)
            own = {} if market else {m: body["by_market"][m]["answer"] for m in shown["own"]}
            item |= {"text": marked(shown["answer"]) if shown["answer"] else None, "own": {m: marked(a) for m, a in own.items()}}
        else:
            says = next((body[f] for f in ("covers", "description", "definition", "say", "if_fails", "effect", "signal") if body.get(f)), None)
            item |= {"text": marked(says) if says else None, "own": {}}
        groups.setdefault(kind, {"total": r["total"], "items": []})["items"].append(item)
    if texts:
        rows = c.db.all("select ts_headline('english', t, to_tsquery('simple', %s), %s) as t from unnest(%s::text[]) with ordinality as x(t, n) order by n",
                        query, f"HighlightAll=true, StartSel={MARK[0]}, StopSel={MARK[1]}", [t.replace("<", "\x04") for t in texts])     # or the parser would drop what looks like a tag
        texts = [re.split("[\x02\x03]", r["t"].replace("\x04", "<")) for r in rows]      # odd ones are the words found
    for group in groups.values():
        for item in group["items"]:
            names, own = [texts[n] for n in item.pop("names")], {m: texts[n] for m, n in item["own"].items()}
            item["name"] = next((t for t in names if len(t) > 1), names[0])
            item["text"] = texts[item["text"]] if item["text"] is not None else None
            item["own"] = {m: t for m, t in own.items() if len(t) > 1 or not item["text"]}      # a country's text, if it is where the words are
    empty = {"total": 0, "items": []}
    return {"words": typed, "topics": groups.pop("topic", empty), "articles": groups.pop("article", empty), "size": IN_SEARCH,
            "markets": {k: m["name"] for k, m in c.info["markets"].items()},
            "others": [{"kind": k, "name": check.PLURAL[k].capitalize(), **groups[k]} for k in KINDS if k in groups]}


CALLS = {f"content_{f.__name__}": on_published(f, people.PUBLISHED) for f in (tree, topic, article, card, search)}
