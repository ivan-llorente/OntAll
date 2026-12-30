"""Serves the cards from the database by topic: the model gets a map and opens only what it needs."""
import json
import os
import threading

from .loading import check

ONE = {all_: kind for kind, all_ in check.PLURAL.items()}      # articles: article
INDEX_LIMIT = int(os.environ.get("INDEX_LIMIT", 150))   # above this many topics, the prompt carries the teams and the model looks topics up


class Company:
    """One release of one company. It never changes, so what is read once can be kept in memory."""
    stops = ()      # what is stopped is not of the release: stops.py

    def __init__(self, db, folder, release=None):
        row = {"id": release} if release else db.one("select id from release where company = %s and active", folder)
        if not row:
            raise ValueError(f"{folder} is not loaded. Run: uv run python load.py")
        self.db, self.folder, self.release, self.kept, self.lock = db, folder, row["id"], {}, threading.Lock()
        documents = {r["name"]: r["body"] for r in db.all("select name, body from document where release = %s", self.release)}
        self.model, self.info, self.languages, self.effects = (documents[k] for k in ("model", "company", "languages", "effects"))
        self.cards = {kind: {} for kind in [*self.model["types"], "escalation"]}      # what code decides with, with all their markets: actions, policies, escalations and who looks at what
        for r in db.all("select kind, id, body from source_card where release = %s and kind in ('action', 'policy', 'department', 'concept', 'escalation', 'incident', 'role', 'review') order by kind, position", self.release):
            self.cards[r["kind"]][r["id"]] = r["body"]

    def group(self, market, assistant, kind):
        """All the cards of one kind. For the kinds that stay small; articles are only read by topic."""
        key = (market, assistant, kind)
        if key not in self.kept and market is None:      # the country is not known: what there is in any of them, as in the first that has it
            every = {}
            for m in self.info["markets"]:
                for id, card in self.group(m, assistant, kind).items():
                    seen = every.setdefault(id, card)
                    if kind == "topic" and card["covers"] not in seen["covers"]:
                        every[id] = {**seen, "covers": f"{seen['covers']}; {card['covers']}"}
            self.kept[key] = every
        if key not in self.kept:
            rows = self.db.all("select id, department, concepts, body from card where release = %s and market = %s and assistant = %s and kind = %s order by id",
                               self.release, *key)
            with self.lock:
                self.kept[key] = {r["id"]: {**r["body"], "_dep": r["department"], "_concepts": r["concepts"]} for r in rows}
        return self.kept[key]

    def has_index(self, market, assistant):
        key = (market, assistant, "how many")
        if key not in self.kept:
            self.kept[key] = self.db.one("select count(distinct id) as n from card where release = %s and market = coalesce(%s, market) and assistant = %s and kind = 'topic'",
                                         self.release, market, assistant)["n"]
        return self.kept[key] <= INDEX_LIMIT

    def not_offered(self, market, assistant):
        def gone(c):
            return market not in c.get("markets", [market]) and c.get("only", assistant) == assistant
        products = self.db.all("select body from source_card where release = %s and kind = 'product' and body ? 'markets' order by id", self.release)
        return {"product": [r["body"] for r in products if gone(r["body"])], "action": [a for a in self.cards["action"].values() if gone(a)]}

    def hidden(self, assistant):
        """Data that code reads and this assistant must not see."""
        if self.model["assistants"][assistant]["sees_internal"]:
            return set()
        return {f"{k}.{d}" for k, c in self.cards["concept"].items() for d in c.get("internal_data", [])}

    def department(self, dep, language):
        return self.languages.get("departments", {}).get(dep, {}).get(language) or self.cards["department"][dep]["name"]

    @staticmethod
    def map_line(key, topic):
        """What the map says of a topic: all that the assistant knows of it before opening it."""
        return f"- `{key}`: {topic['name']}. {topic['covers']}. About: {', '.join(topic['_concepts'])}"

    @staticmethod
    def concept_line(key, concept, words):
        """What the map says of a concept: what it is and how customers call it, in all the languages together."""
        return f"- {key}: {concept['definition']}. {', '.join(sorted({w for group in words.values() for w in group}, key=str.lower))}."

    def map(self, market, assistant):
        """The table of contents that goes in the prompt: what exists and how customers call it, without the answers. Without a market, that of all of them."""
        topics, lines = self.group(market, assistant, "topic") if self.has_index(market, assistant) else {}, []
        lines.append("Topics" if topics else "Teams. There are too many topics to list: use find_topics")
        for dep, d in self.group(market, assistant, "department").items():
            lines.append(f"{d['name']} ({dep}): {d['covers']}")
            lines += [self.map_line(k, t) for k, t in topics.items() if t["_dep"] == dep]
        lines.append("\nWhat each thing is, and how customers call it")
        products = self.group(market, assistant, "product").values()
        for key, c in self.group(market, assistant, "concept").items():
            names = [p["name"] for p in products if p["concept"] == key]
            lines.append(self.concept_line(key, c, self.languages["words"][key]) + (f" Products: {', '.join(names)}." if names else ""))
        gone = [] if market is None else [c["name"] for group in self.not_offered(market, assistant).values() for c in group]
        if gone:
            lines.append(f"\nNot offered in this market: {', '.join(gone)}")
        return "\n".join(lines)

    def find_topics(self, market, assistant, words, limit=8):
        """Looks words up in the names, scope and questions of the topics. It finds where to look, never the answer."""
        return self.db.all("""
            with q as (select to_tsquery('simple', string_agg(quote_literal(w), ' | ')) as q from unnest(tsvector_to_array(to_tsvector('english', %s))) w)
            select topic, name, covers, department from (
                select distinct on (id) id as topic, body->>'name' as name, body->>'covers' as covers, department, ts_rank(words, q.q) as fits from card, q
                where release = %s and market = coalesce(%s, market) and assistant = %s and kind = 'topic' and words @@ q.q order by id, fits desc) t
            order by fits desc, topic limit %s""", words, self.release, market, assistant, limit)

    def everywhere(self, assistant, key):
        """What a topic gives when the country is not known: (what it gives, whether that depends on the country). Only what is the same in all of them is given."""
        kept = (assistant, "everywhere", key)
        if kept not in self.kept:
            found = [self.topic(m, assistant, key) for m in self.info["markets"]]
            same = all(x == found[0] for x in found)
            self.kept[kept] = (found[0] if same else None, not same)
        return self.kept[kept]

    def depends_on_country(self, assistant, key):
        return self.everywhere(assistant, key)[1]

    def topic(self, market, assistant, key):
        """The answers of one topic and the cards tied to its concepts. This is a walk through links, not a text search."""
        if market is None:
            return self.everywhere(assistant, key)[0]
        who = (self.release, market, assistant)
        rows = self.db.all("""select kind, id, department, concepts, body from card
            where release = %s and market = %s and assistant = %s and (kind = 'topic' and id = %s or kind = 'article' and topic = %s) order by id""", *who, key, key)
        topic = next((r for r in rows if r["kind"] == "topic"), None)
        if not topic:
            return None
        dep, concepts = topic["department"], set(topic["concepts"])

        def tied(kind, belongs):
            return {k: {f: v for f, v in c.items() if f[0] != "_"} for k, c in self.group(market, assistant, kind).items() if belongs(k, c)}

        def by_concept(_, c):
            return concepts & set(c["_concepts"])

        actions = tied("action", by_concept)
        rules = {p for a in actions.values() for p in a["policies"]}
        found = {
            "articles": {r["id"]: {"questions": r["body"]["questions"], "answer": r["body"]["answer"]} for r in rows if r["kind"] == "article"},
            "concepts": tied("concept", by_concept),
            "products": tied("product", by_concept),
            "reasons": tied("reason", by_concept),
            "actions": {k: {"name": a["name"], "effect": a["effect"], "rules": a["policies"]} for k, a in actions.items()},
            "policies": tied("policy", lambda k, _: k in rules),
            "services": tied("service", lambda _, c: c["_dep"] == dep),
            "department": tied("department", lambda k, _: k == dep),
            "procedures": tied("procedure", lambda _, c: c["_dep"] == dep),     # the customer's assistant has none
        }
        return {k: v for k, v in found.items() if v}

    def usable(self, market, assistant, topics):
        """The articles and products of those topics, which are what a reply can rest on: {id: [kinds]}. Internal ones are not in the customer's rows."""
        found = {}
        for key in topics:
            opened = self.topic(market, assistant, key) or {}
            for kind in ("article", "product"):
                for id in opened.get(f"{kind}s", {}):
                    found.setdefault(id, set()).add(kind)
        return {id: sorted(kinds) for id, kinds in found.items()}

    def pieces(self, market, assistant, used):
        """What the customer may see of the pieces that a reply used: [{kind, id}]. The text is the one of their country, as it was written."""
        found, market = [], market or next(iter(self.info["markets"]))       # without a country, only what is the same in all of them was opened
        for u in used:
            row = self.db.one("""select c.body, s.body as whole from card c join source_card s using (release, kind, id)
                where c.release = %s and c.market = %s and c.assistant = %s and c.kind = %s and c.id = %s""", self.release, market, assistant, u["kind"], u["id"])
            if not row:
                continue
            card, whole, field = row["body"], row["whole"], "answer" if u["kind"] == "article" else "description"
            own = whole.get("by_market", {}).get(market, {})
            sources = check.sources(own if "source" in own or field in own else whole)     # the common source does not prove what a country says apart
            found.append({"name": card.get("name") or card["questions"][0], "text": card[field], "terms": card.get("terms") or {},
                          "reviewed": own.get("reviewed") or whole.get("reviewed"),
                          "links": [s["where"] for s in sources if s["where"].startswith(("https://", "http://"))]})
        return found

    def phone(self, market, department):
        """The number to call a team, if a service of it has one. Without a country, only if it is the same in all of them."""
        found = {next((s["phone"] for s in self.group(m, "customer", "service").values() if s["_dep"] == department and s.get("phone")), None)
                 for m in ([market] if market else self.info["markets"])}
        return found.pop() if len(found) == 1 else None

    def customer_data(self, things, market, assistant):
        """The customer's own things. A reason code comes with the card that explains it."""
        concepts, reasons, hidden, result = self.group(market, assistant, "concept"), self.group(market, assistant, "reason"), self.hidden(assistant), {}
        for kind, group in things.items():
            if kind in concepts:
                for key, thing in group.items():
                    own = {f: v for f, v in thing.items() if f != "owner" and f"{kind}.{f}" not in hidden}
                    for value in list(own.values()):
                        if isinstance(value, str) and value in reasons:
                            own["explanation"] = reasons[value]["say"]
                    result.setdefault(kind, {})[key] = own
        return result


def as_json(value):
    return json.dumps(value, ensure_ascii=False, default=str)


__all__ = ["Company", "as_json", "check"]
