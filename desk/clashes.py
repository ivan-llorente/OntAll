"""When two documents give another value for the same thing, or a document does not say what is published. The model points it out; code decides whether it is a clash, and a person, which one is right.
Until they do, the pieces that say it cannot be signed. The answer is written in all of them, and it does not make anybody an author."""
import collections
import copy
import difflib
import re

import wording as reading
from assistant.db import as_jsonb
from assistant.loading import check

from . import drafts, people, proving, reviewing, risk, sources
from .content import number, release_of, text, title
from .errors import Changed, Mistake, NotAllowed
from .wording import FACT, GAP, texts_in

MARK = re.compile(r"\{clash (\d+)\}")       # where the value goes in a sentence
RANK = {"rules": 2, "helps": 1, "signal": 0}
PUBLISHED = 1                               # what customers get was signed, but few of its texts say where they come from: it weighs like "Helps"
AT_MOST = 200                               # letters of a value
WAITING = "('open', 'returned', 'in_review')"      # drafts that can still change


# ---- Values

def key(p):
    """A passage by its source and its words, to know it again in another version of the document."""
    return f"{p['source']}:{p['hash']}"


def worth(value):
    """What a value is worth, so that 1,500 € and 1.500 € are the same one."""
    return frozenset(str(x) for x, _ in risk.figures(value)) or reading.simple(value)


def says(value, words):
    """Whether a text gives that value."""
    figures = {str(x) for x, _ in risk.figures(value)}
    return figures <= {str(x) for x, _ in risk.figures(words)} if figures else reading.simple(value) in reading.simple(words)


def _units(value):
    return {"date" if isinstance(x, str) else x[1] for x, _ in risk.figures(value)} - {None}


def _comparable(a, b):
    """An amount and a time are not two values of the same thing."""
    mine, theirs, sums = _units(a), _units(b), {"euro", "percent"}
    return not mine or not theirs or bool(mine & theirs) or not (mine | theirs) & sums


def lost(db, company):
    """The passages that somebody has said that are out of date, and in what: {key: [values]}. If their words change, they are others."""
    found = collections.defaultdict(list)
    for r in db.all("select values, chosen from clash where company = %s and state = 'settled'", company):
        for n, x in enumerate(r["values"]):
            for k in x["keys"] if n != r["chosen"] else []:
                found[k].append(x["value"])
    return found


def shown(row, chosen=True):
    """What goes in the sentence in place of the mark: the value that was chosen or, until then, a gap."""
    if row["state"] == "settled" and chosen:
        x = row["values"][row["chosen"]]
        return x["text"] or x["value"]
    return f"[Missing: which one is right, {' or '.join(x['value'] for x in row['values'])}]"


# ---- Finding them, inside the transaction that writes the draft

def _known(c, company):
    return c.execute("select * from clash where company = %s order by id desc", (company,)).fetchall()


def _same(row, options, passages):
    """Whether it is the clash that somebody already knows: at least two of its values, in the same passages or in the same place of what is published."""
    found = set()
    for x in options:
        mine = {key(passages[i]) for i in x["passages"]}
        for n, y in enumerate(row["values"]):
            if worth(x["value"]) == worth(y["value"]) and (mine & set(y["keys"]) or x["published"] and x["published"] == y["published"]):
                found.add(n)
    return len(found) > 1


def _option(value, ids, passages, words=None, published=None):
    ids = list(dict.fromkeys(ids))
    return {"value": value, "text": words, "passages": ids, "keys": list(dict.fromkeys(key(passages[i]) for i in ids)), "sources": list(dict.fromkeys(passages[i]["source"] for i in ids)),
            "weight": max((passages[i]["weight"] for i in ids), key=RANK.get, default=None), "published": published}


def _save(c, company, topic, question, subject, options, passages, known, state="open"):
    """The row of a clash: the one that there was, with the passages as they are called now, or a new one."""
    ids = [i for x in options for i in x["passages"]]
    for row in known:
        if (row["state"] == "noted") == (state == "noted") and _same(row, options, passages):
            values = [{**y, "passages": list(dict.fromkeys([*(i for x in options for i in x["passages"] if key(passages[i]) in y["keys"]), *(i for i in y["passages"] if i in passages)])) or y["passages"]} for y in row["values"]]
            return c.execute("update clash set values = %s, passages = %s where id = %s returning *", (as_jsonb(values), list(dict.fromkeys(i for y in values for i in y["passages"])), row["id"])).fetchone()
    begins, ends = [passages[i]["from"] for i in ids if passages[i]["from"]], [passages[i]["until"] for i in ids if passages[i]["until"]]
    row = c.execute("insert into clash (company, topic, question, subject, passages, values, state) values (%s, %s, %s, %s, %s, %s, %s) returning *",
                    (company, topic, question, as_jsonb({**subject, "period": {"from": max(begins, default=None), "until": min(ends, default=None)}}), list(dict.fromkeys(ids)), as_jsonb(options), state)).fetchone()
    known.insert(0, row)
    return row


def _shared(a, b, passages, everywhere):
    """The countries where two values are said of the same thing. What is said only of some countries is an exception to what is said of all of them, not a clash."""
    found = set()
    for i in a["passages"]:
        for j in b["passages"]:
            mine, theirs = (set(passages[n]["read"]["markets"]) for n in (i, j))
            found |= mine & theirs if mine and theirs else set() if mine or theirs else set(everywhere)
    return found


def found(c, company, topic, proof, said, known):
    """What the model says that does not agree, as code leaves it: {its number: {id, says, ids, others, countries}}. Without an id it is not a clash: `says` is the value that stands, or nothing."""
    passages, everywhere, result = proof.passages, list(proof.markets), {}
    for d in said:
        options = {}
        for x in d.values:
            value = drafts.clean(x.value).replace("[", "(").replace("]", ")").strip(" .")[:AT_MOST]
            ids = [i for i in x.passages if i in passages and value and says(value, proving.around(passages[i])) and not proof.unproved(value, [i])] if not MARK.search(value) else []
            if ids:
                options.setdefault(worth(value), (value, []))[1].extend(ids)
        options = [_option(value, ids, passages) for value, ids in options.values()]
        row = next((r for r in known if r["state"] != "noted" and _same(r, options, passages)), None)
        if row:
            row = _save(c, company, topic, "", {}, options, passages, known)
        else:      # what somebody has already said that is out of date does not begin it again
            options = [_option(x["value"], ids, passages) for x in options if (ids := [i for i in x["passages"] if not any(worth(v) == worth(x["value"]) for v in passages[i]["lost"])])]
            strong, weak = [_option(x["value"], [i for i in x["passages"] if passages[i]["weight"] != "signal"], passages) for x in options if x["weight"] != "signal"], [x for x in options if x["weight"] == "signal"]
            pairs = {(n, k): where for n, a in enumerate(strong) for k, b in enumerate(strong) if n < k and _comparable(a["value"], b["value"]) and (where := _shared(a, b, passages, everywhere))}
            subject = {"concept": drafts.clean(d.concept)[:80], "field": drafts.clean(d.field)[:80]}
            question = drafts.clean(d.question)[:300] or "Which one is right?"
            if pairs:
                there = set().union(*pairs.values())
                clashing = [x for n, x in enumerate(strong) if any(n in pair for pair in pairs)]
                clashing = [_option(x["value"], [i for i in x["passages"] if set(passages[i]["read"]["markets"] or everywhere) & there], passages) for x in clashing]
                row = _save(c, company, topic, question, {**subject, "countries": [m for m in everywhere if m in there]}, clashing, passages, known)
            else:
                general = [x for x in strong if any(not passages[i]["read"]["markets"] for i in x["passages"])] or strong
                if strong and weak and any(_comparable(a["value"], b["value"]) for a in strong for b in weak):
                    _save(c, company, topic, question, {**subject, "countries": everywhere}, [strong[0], *weak], passages, known, "noted")
                result[d.number] = {"id": None, "says": general[0]["value"] if len(general) == 1 else None, "ids": general[0]["passages"] if len(general) == 1 else [], "others": [], "countries": None, "each": strong}
                continue
        settled = row["state"] == "settled"
        ids = row["values"][row["chosen"]]["passages"] if settled else row["passages"]
        there = row["subject"].get("countries") or everywhere
        result[d.number] = {"id": row["id"], "says": shown(row), "ids": ids, "others": [i for i in row["passages"] if i not in ids], "countries": None if settled or set(there) == set(everywhere) else set(there)}
    return result


# ---- What is published against a document

def value_at(card, field, market=""):
    """What a card says in a place named as in `evidence`: terms.fee, answer... In a country, its own text or the common one."""
    name, _, line = field.partition(".")
    for part in ((card.get("by_market", {}).get(market, {}),) if market else ()) + (card,):
        value = part.get(name)
        if line and isinstance(value, dict):
            value = value.get(line)
        if value is not None:
            return value
    return None


def _sentences(value):
    return [s for t in texts_in(value) for s in risk.sentences(t)]


def _figures_apart(was, now):
    """The figures that one sentence has instead of those of the other: ("6 €", "7 €"), or nothing."""
    a, b = risk.figures(was), risk.figures(now)
    gone, came = ([w for x, w in one if x not in {y for y, _ in other}] for one, other in ((a, b), (b, a)))
    gone, came = (people.listed(list(dict.fromkeys(x))) if x else None for x in (gone, came))
    return (gone, came) if gone and came and _comparable(gone, came) and _units(gone) & _units(came) else None


def _origins(c, company, kind, id, card, market, sentence):
    """The sources that a published sentence came from: their ids, and their names."""
    rows = c.execute("""select distinct v.source from evidence e join draft d on d.id = e.draft join passage p on p.id = any(e.passages) join source_version v on v.id = p.source_version
                        where d.company = %s and d.state = 'published' and e.kind = %s and e.card = %s and e.text = %s""", (company, kind, id, sentence)).fetchall()
    parts_ = (card, *([card.get("by_market", {}).get(market, {})] if market else []))
    return {r["source"] for r in rows}, {x["where"] for part in parts_ for x in check.sources(part) if x.get("proves") and risk.has_source(sentence, {"source": [x]})}


def against(c, company, topic, kind, id, name, card, body, rows, passages, known, documents, everywhere):
    """A sentence with another figure than the published one, that comes from other documents, is also a clash. It puts the gap in the body and in the rows, or the answer that there was already."""
    for r in rows if card else []:
        if r["how"] != "said" or r.get("template") or r["field"] in ("name", "questions", "markets") or GAP.search(r["text"]) or not FACT.search(r["text"]):
            continue
        now, olds = _sentences(value_at(body, r["field"], r["market"])), _sentences(value_at(card, r["field"], r["market"]))
        olds = [s for s in olds if s not in now]
        old = max(olds, key=lambda s: difflib.SequenceMatcher(None, s, r["text"], autojunk=False).ratio(), default=None)
        apart = old and _figures_apart(old, r["text"])
        ids = [i for i in r["ids"] if i in passages and passages[i]["weight"] != "signal"]
        if not apart or not ids:
            continue
        same, named = _origins(c, company, kind, id, card, r["market"], old)
        if any(passages[i]["source"] in same or passages[i]["source_name"] in named for i in ids):
            continue      # its own document has changed: that is news, not a clash
        place = {"kind": kind, "card": id, "field": r["field"], "market": r["market"]}
        options = [_option(apart[1], ids, passages, r["text"]), {**_option(apart[0], [], passages, old, place), "weight": None}]
        there = [r["market"]] if r["market"] else [m for m in everywhere if m in body.get("markets", everywhere) and value_at(body, r["field"]) == value_at(body, r["field"], m)]
        row = _save(c, company, topic, f"What is right in {name}?", {"concept": id, "field": r["field"], "countries": there}, options, passages, known)
        r["template"], r["base"] = f"{{clash {row['id']}}}", []
        told = shown(row)
        swap(body, r["field"], r["market"], r["text"], told)
        if told != r["text"]:
            _cite(body, r["market"], r["text"], None, [])
            r.update(text=told, how="gap" if row["state"] != "settled" else "kept", ids=row["passages"] if row["state"] != "settled" else [])


# ---- Writing in a card

def swap(body, field, market, old, new):
    """Puts a sentence in place of another one, there where `evidence` says that it is. Whether it was there."""
    part, (name, _, line) = body if not market else body.get("by_market", {}).get(market, {}), field.partition(".")
    value = part.get(name)
    if line and isinstance(value, dict) and isinstance(value.get(line), str) and old in value[line]:
        part[name] = {**value, line: value[line].replace(old, new, 1)}
    elif isinstance(value, list) and any(isinstance(x, str) and old in x for x in value):
        at = next(n for n, x in enumerate(value) if isinstance(x, str) and old in x)
        part[name] = [*value[:at], value[at].replace(old, new, 1), *value[at + 1:]]
    elif isinstance(value, str) and old in value:
        part[name] = value.replace(old, new, 1)
    else:
        return False
    return True


def _cite(body, market, old, new, passages):
    """The sources of the card: without those that proved the old sentence, and with those that prove the new one. As when the AI writes it, only what rules proves a fact."""
    part = body if not market else body.get("by_market", {}).get(market)
    if part is None:
        return
    kept = [x for x in check.sources(part) if x.get("proves") != old]
    for p in passages if new and not GAP.search(new) else []:
        if p["weight"] == "rules" or not FACT.search(new):
            kept.append({"where": p["source_name"], "proves": new, **({} if p["hidden"] else {"sentence": drafts.clean(p["text"])[:500]})})
    part.pop("source", None)
    if kept := [x for n, x in enumerate(kept) if x not in kept[:n]]:
        part["source"] = kept


def cited(c, ids):
    """What is needed of some passages to name them as a source."""
    rows = c.execute("""select p.id, p.text, s.name as source_name, s.weight, s.internal or coalesce(cardinality(r.internal), 0) > 0 as hidden from passage p join source_version v on v.id = p.source_version
                        join source s on s.id = v.source left join passage_read r on r.passage = p.id where p.id = any(%s) order by p.id""", (list(ids),)).fetchall()
    return rows


def used(c, draft, kind, id, body, rows):
    """Keeps where a piece of a draft says what does not agree. What it does not say any more is not kept."""
    for u in c.execute("select * from clash_use where draft = %s and kind = %s and card = %s", (draft, kind, id)).fetchall():
        there = {r["id"]: r for r in c.execute("select * from clash where id = any(%s)", ([int(n) for n in MARK.findall(u["template"])],)).fetchall()}
        if not any(_filled(u["template"], there) in t for t in texts_in(value_at(body, u["field"], u["market"]))):
            c.execute("delete from clash_use where (clash, draft, kind, card, field, market, template) = (%s, %s, %s, %s, %s, %s, %s)", tuple(u[k] for k in ("clash", "draft", "kind", "card", "field", "market", "template")))
    for r in rows:
        for n in dict.fromkeys(MARK.findall(r.get("template") or "")):
            c.execute("insert into clash_use values (%s, %s, %s, %s, %s, %s, %s, %s) on conflict do nothing", (int(n), draft, kind, id, r["field"], r["market"], r["template"], r["base"]))


def _filled(template, rows):
    return MARK.sub(lambda m: shown(rows[int(m[1])]), template)


def _tidy(body):
    """A country that ends with the common text has no text of its own."""
    own = {m: {f: v for f, v in x.items() if f == "source" or v != body.get(f)} for m, x in body.get("by_market", {}).items()}
    own = {m: x for m, x in own.items() if x.keys() - {"source"}}
    return {**{k: v for k, v in body.items() if k != "by_market"}, **({"by_market": own} if own else {})}


def _unsourced(card):
    return card and {k: v for k, v in card.items() if k not in ("source", "by_market")} | {"by_market": {m: {k: v for k, v in x.items() if k != "source"} for m, x in card.get("by_market", {}).items()}}


def _write(c, db, company, who, before, after, support):
    """The answer in all the drafts that say it. A sentence that a person has written again meanwhile is theirs, and it is not touched. Returns the pieces that changed."""
    uses = c.execute(f"select u.* from clash_use u join draft d on d.id = u.draft where u.clash = %s and d.state in {WAITING} order by u.draft, u.kind, u.card, u.field, u.market", (after["id"],)).fetchall()
    documents, published = drafts._cards(db, drafts.active(db, company))
    markets, touched = documents["company"]["markets"], []
    for draft in dict.fromkeys(u["draft"] for u in uses):
        if c.execute(f"select state in {WAITING} as open from draft where id = %s for update", (draft,)).fetchone()["open"] is not True:
            continue
        written = False
        for kind, id in dict.fromkeys((u["kind"], u["card"]) for u in uses if u["draft"] == draft):
            edit = c.execute("select * from draft_edit where draft = %s and kind = %s and card = %s", (draft, kind, id)).fetchone()
            was = edit["before"] if edit else drafts.plain(published[kind].get(id))
            body, changed = copy.deepcopy(edit["body"] if edit else was), False
            for u in [u for u in uses if (u["draft"], u["kind"], u["card"]) == (draft, kind, id)] if body else []:
                all_ = {r["id"]: r for r in c.execute("select * from clash where id = any(%s)", ([int(n) for n in MARK.findall(u["template"])],)).fetchall()}
                old, new = _filled(u["template"], {**all_, after["id"]: before}), _filled(u["template"], {**all_, after["id"]: after})
                if old == new or not swap(body, u["field"], u["market"], old, new):
                    continue
                proof = [*u["passages"], *(i for r in {**all_, after["id"]: after}.values() for i in (r["values"][r["chosen"]]["passages"] if r["state"] == "settled" else r["passages"])), *support]
                _cite(body, u["market"], old, new, cited(c, proof))
                c.execute("delete from evidence where draft = %s and kind = %s and card = %s and field = %s and market = %s and text = %s", (draft, kind, id, u["field"], u["market"], old))
                if proof := list(dict.fromkeys(proof)):
                    c.execute("""insert into evidence (draft, kind, card, field, market, sentence, text, passages, original) select %s, %s, %s, %s, %s, 1, %s, %s, coalesce(string_agg(text, e'\\n' order by id), '') from passage where id = any(%s)""",
                              (draft, kind, id, u["field"], u["market"], new, proof, proof))
                changed = True
            if not changed:
                continue
            body, written = _tidy(body), True
            touched.append((kind, id))
            if was and not drafts.differing(_unsourced(was), _unsourced(body), markets):      # what is published is right: nothing is left to propose
                c.execute("delete from draft_edit where draft = %s and kind = %s and card = %s", (draft, kind, id))
            else:      # whoever had written it goes on being its author. Answering does not make anybody one
                c.execute("""insert into draft_edit (draft, kind, card, op, body, before, by) values (%s, %s, %s, 'put', %s, %s, 'ai')
                             on conflict (draft, kind, card) do update set body = excluded.body, at = now()""", (draft, kind, id, as_jsonb(body), as_jsonb(was) if was else None))
                if edit:      # whoever had read it knows what they have answered
                    c.execute("update piece_opened set at = now() where (draft, kind, card, person) = (%s, %s, %s, %s) and at >= %s", (draft, kind, id, who.id, edit["at"]))
        if written:
            c.execute("update draft set revision = revision + 1, state = 'open', updated = now(), updated_by = %s where id = %s", (who.id, draft))
            drafts.end_request(c, draft, who)
            drafts._clear(c, draft)
    return touched


# ---- What the page asks for

def _all_cards(c):
    """Those of the release. `c.cards` only has the kinds with which the assistant decides, so not the topics."""
    return drafts._cards(c.db, c.release)[1]


def _place(c, row):
    """The department of its topic. If the topic is not there any more, the first one."""
    cards = _all_cards(c)
    card = cards["topic"].get(row["topic"]) or cards["concept"].get(row["topic"])
    return card and card["_dep"]


def _answers(c, who, row):
    """An owner of the department, in some country."""
    dep = _place(c, row)
    return any(people.may(who, "sign_as_owner", dep, m) for m in (None, *c.info["markets"])) if dep else people.somewhere(who, "sign_as_owner")


def _reviewing(c, staff):
    return reviewing.Reviewing(_all_cards(c), staff)


def looks(c, row, staff):
    """{person: why} of whoever looks at it, as the cards say: they are asked, they may answer, and they are told if the source with less weight was chosen."""
    return _reviewing(c, staff).of("contradiction", _place(c, row), row["subject"].get("countries") or [])


def _called(c, row, staff):
    return _reviewing(c, staff).named("contradiction", _place(c, row), row["subject"].get("countries") or [])


def _signed(db, id):
    return bool(db.one("select 1 from clash_use u join draft d on d.id = u.draft join draft_edit e on (e.draft, e.kind, e.card) = (u.draft, u.kind, u.card) where u.clash = %s and d.state in ('published', 'scheduled')", id))


def _company(db, company):
    return release_of(db, company, drafts.active(db, company))


def _rank(x):
    return PUBLISHED if x["published"] else RANK[x["weight"]]


def view(c, who, row, names, known=None, staff=None):
    """A clash for the page. With the same weight, no value goes first because of who says it: they go by what they say."""
    db, all_ = c.db, {s["id"]: s for s in (known if known is not None else sources._all(c.db, c.folder))}
    ranks = [_rank(x) for x in row["values"]]
    equal = len(set(ranks)) == 1
    order = sorted(range(len(ranks)), key=lambda n: (0 if equal else -ranks[n], row["values"][n]["value"]))
    values = [{"n": n, "value": x["value"], "text": x["text"], "passages": x["passages"], "published": bool(x["published"]), "less": ranks[n] < max(ranks),
               "sources": [{"id": s, "name": all_[s]["name"], "weight": all_[s]["weight"]} for s in x["sources"] if s in all_]} for n in order for x in [row["values"][n]]]
    documents, published = drafts._cards(db, c.release)
    uses = db.all(f"select distinct u.kind, u.card, u.draft, e.body from clash_use u join draft d on d.id = u.draft left join draft_edit e on (e.draft, e.kind, e.card) = (u.draft, u.kind, u.card) where u.clash = %s and d.state in {WAITING} order by u.kind, u.card", row["id"])
    pieces = [{"kind": u["kind"], "id": u["card"], "draft": u["draft"], "name": title(u["kind"], u["body"] or published[u["kind"]].get(u["card"], {"id": u["card"]}))} for u in uses]
    dep, signed, staff = _place(c, row), _signed(db, row["id"]), staff if staff is not None else people.staff(db, c.folder)
    support = row["document"] and all_.get(row["document"])
    return {**{k: row[k] for k in ("id", "topic", "question", "state", "revision", "chosen", "lighter")}, "values": values, "equal": equal, "countries": [c.info["markets"][m]["name"] for m in row["subject"].get("countries") or [] if m in c.info["markets"]],
            "everywhere": set(row["subject"].get("countries") or []) >= set(c.info["markets"]), "team": c.cards["department"][dep]["name"] if dep else None, "pieces": pieces, "signed": signed,
            "document": support and {"id": support["id"], "name": support["name"]}, "reviewers": _called(c, row, staff), "by": names.get(row["by"], row["by"]), "at": row["at"] and row["at"].isoformat(),
            "answers": row["state"] != "noted" and not signed and (_answers(c, who, row) or who.id in looks(c, row, staff)), "asks": row["state"] == "open" and _answers(c, who, row), "says": _told(row, all_)}


def _told(row, all_):
    """What the answer means, in words."""
    if row["state"] != "settled":
        return None
    x = row["values"][row["chosen"]]
    named = lambda y: people.listed([f"“{all_[s]['name']}”" for s in y["sources"] if s in all_] or ["What is published" if y is x else "what is published"])  # noqa: E731
    others = [y for n, y in enumerate(row["values"]) if n != row["chosen"] and y["sources"]]
    gone = people.listed([named(y) for y in others]) if others else None
    many = len(others) > 1 or any(len(y["passages"]) > 1 for y in others)
    first = f"{named(x)} {'stays as it is' if x['published'] else 'rule' if len(x['sources']) > 1 else 'rules'}: {x['value']}."
    return first + (f" The passage{'s' if many else ''} of {gone} {'are' if many else 'is'} marked as out of date and will not be proposed again." if gone else "")


def of_topic(c, who, topic, names, known=None):
    """Those that somebody has to answer, the answered ones that can still change, and what is only noted."""
    rows = c.db.all(f"""select k.* from clash k where k.company = %s and k.topic = %s and (exists (select 1 from clash_use u join draft d on d.id = u.draft where u.clash = k.id and d.state in {WAITING})
                        or k.state <> 'settled' and cardinality(k.passages) > 0 and not exists (select 1 from clash_use where clash = k.id)) order by k.state = 'settled', k.id""", c.folder, topic)
    now = {p["id"] for v in (known if known is not None else sources._all(c.db, c.folder)) if v["standing"] not in ("stopped",) for p in c.db.all("select id from passage where source_version = %s", v["version"])} if rows else set()
    staff = people.staff(c.db, c.folder)
    return [view(c, who, r, names, known, staff) for r in rows if c.db.one("select 1 from clash_use where clash = %s", r["id"]) or all(set(x["passages"]) & now or x["published"] for x in r["values"])]


def list_(c, who, given):
    people.need(who, "read")
    return {"clashes": of_topic(c, who, text(given, "topic"), drafts._names(c.db, c.folder))}


def _one(c, given, tx=None):
    ask, id = tx.execute if tx else None, number(given, "id")
    row = ask("select * from clash where company = %s and id = %s for update", (c.folder, id)).fetchone() if tx else c.db.one("select * from clash where company = %s and id = %s", c.folder, id)
    if not row:
        raise Mistake("There is no such clash.")
    return row


def _support(c, who, row, x, given):
    """The document that supports the value with less weight, and its passages that give it."""
    if not given.get("document"):
        raise Mistake("You have chosen the source with less weight. A document that supports it is needed.", "document")
    s = sources._one(c.db, c.folder, number(given, "document"))
    if s["id"] in x["sources"]:
        raise Mistake("It has to be another document: this one is already what does not agree.", "document")
    if not sources._reads(who, s) or s["standing"] != "in_use" or s["weight"] not in ("rules", "helps"):
        raise Mistake("That document cannot prove it: it has to be in use, and more than a signal.", "document")
    ids = [p["id"] for p in sources._passages(c.db, s["version"]) if says(x["value"], p["text"])]
    if not ids:
        raise Mistake(f"“{s['name']}” does not say {x['value']}.", "document")
    return s["id"], ids


def _need(c, who, row):
    staff = people.staff(c.db, c.folder)
    if not _answers(c, who, row) and who.id not in looks(c, row, staff):
        raise NotAllowed(f"Only the owner of its department, or {_called(c, row, staff)}, can answer it.")


def _fresh(db, company, row, given, who):
    if number(given, "revision") != row["revision"]:
        raise Changed(f"{'You have' if row['by'] == who.id else drafts._names(db, company).get(row['by'], 'Somebody') + ' has'} already answered. Look at it again.", {"revision": row["revision"]})


def settle(db, company, who, given):
    """Which one is right. It is written in every piece that says it, and it can be changed until one of them is signed."""
    c = _company(db, company)
    row, chosen = _one(c, given), given.get("chosen")
    _need(c, who, row)
    if row["state"] == "noted" or not isinstance(chosen, int) or isinstance(chosen, bool) or not 0 <= chosen < len(row["values"]):
        raise Mistake("Choose one of the values.", "chosen")
    x, ranks = row["values"][chosen], [_rank(y) for y in row["values"]]
    lighter = ranks[chosen] < max(ranks)
    document, support = _support(c, who, row, x, given) if lighter else (None, [])
    with db.tx() as tx:
        tx.execute("select pg_advisory_xact_lock(7264, hashtext(%s))", (company,))      # nobody writes pieces from documents meanwhile
        row = _one(c, given, tx)
        _fresh(db, company, row, given, who)
        if _signed(db, row["id"]):
            raise Mistake("A piece that says it is already signed. Change that piece in a draft.")
        after = tx.execute("""update clash set state = 'settled', chosen = %s, lighter = %s, document = %s, by = %s, at = now(), revision = revision + 1 where id = %s returning *""", (chosen, lighter, document, who.id, row["id"])).fetchone()
        touched = _write(tx, db, company, who, row, after, support)
        people.note(tx, company, who, "settled a clash between documents", "clash", row["id"], {"value": x["value"], "lighter": lighter, **({"document": document} if document else {}), "pieces": len(touched)})
    return view(c, who, after, drafts._names(db, company))


def ask(db, company, who, given):
    """They do not know: whoever looks at contradictions there is asked. The pieces that say it wait."""
    c = _company(db, company)
    row = _one(c, given)
    if not _answers(c, who, row):
        raise NotAllowed("Only the owner of its department can ask.")
    if row["state"] != "open":
        raise Mistake("It is already answered." if row["state"] == "settled" else "Somebody has already been asked." if row["state"] == "asked" else "There is nothing to answer.")
    staff = people.staff(db, company)
    asked = looks(c, row, staff)
    to = next((p for p in staff if p.id != who.id and p.id in asked), None)      # all of them get it. This one is kept as the first
    if not to:
        raise Mistake(f"There is nobody else of {_called(c, row, staff)} to ask. Ask the access administrator.")
    with db.tx() as tx:
        row = _one(c, given, tx)
        _fresh(db, company, row, given, who)
        after = tx.execute("update clash set state = 'asked', asked_to = %s, by = %s, at = now(), revision = revision + 1 where id = %s returning *", (to.id, who.id, row["id"])).fetchone()
        people.note(tx, company, who, "asked about a clash between documents", "clash", row["id"], {"to": to.id})
    return view(c, who, after, drafts._names(db, company))


# ---- What waits and what does not

def apart(db, company, who, given):
    """Takes to another draft the pieces that wait for an answer, so that the rest can go on."""
    with drafts._editing(db, company, given) as (c, draft):
        edits = drafts._edits(db, draft["id"])
        wait = [k for k in edits if k in drafts.unsettled(db, company, edits)]
        if not people.somewhere(who, "propose") or not all(drafts.may_change(who, kind, (edits[kind, id]["body"] or edits[kind, id]["before"])["_dep"], drafts._cards(db, drafts.active(db, company))[0]["company"]["markets"]) for kind, id in wait):
            raise NotAllowed(people.NO)
        if not wait or len(wait) == len(edits):
            raise Mistake("No piece of this draft waits for an answer." if not wait else "All its pieces wait for an answer, so nothing can go on without them.")
        documents, published = drafts._cards(db, drafts.active(db, company))
        rest = {k: e for k, e in edits.items() if k not in wait}
        was, now = (drafts._problems(documents, drafts._with(published, x), x) for x in (edits, rest))
        if new := [p for p in now if p not in was]:
            raise Mistake(f"They cannot go on by themselves: {new[0]['text']}")
        other = c.execute("""insert into draft (company, title, kind, card, author, base_release, updated_by, origin, publish_on) select company, title, kind, card, author, base_release, %s, origin, publish_on from draft where id = %s returning id""", (who.id, draft["id"])).fetchone()["id"]
        for kind, id in wait:
            for table in ("draft_edit", "evidence", "clash_use", "piece_opened"):
                c.execute(f"update {table} set draft = %s where draft = %s and kind = %s and card = %s", (other, draft["id"], kind, id))
        c.execute("insert into draft_author select %s, person from draft_author where draft = %s", (other, draft["id"]))
        c.execute("update draft set revision = 1 where id = %s", (other,))
        c.execute("update draft set revision = revision + 1, state = 'open', updated = now(), updated_by = %s where id = %s", (who.id, draft["id"]))
        drafts.end_request(c, draft["id"], who)
        drafts._clear(c, draft["id"])
        people.note(c, company, who, "set apart the pieces that wait for an answer", "draft", draft["id"], {"to": other, "pieces": len(wait)})
    return {"draft": draft["id"], "waiting": other, "pieces": len(wait)}


CALLS = {"clash_list": lambda db, company, who, given: list_(_company(db, company), who, given), "clash_settle": settle, "clash_ask": ask, "clash_apart": apart}
