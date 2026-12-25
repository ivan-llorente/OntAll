"""The demands in the database, and looking for words in some texts with its dictionary of English."""
import re

from .demand import Area, Demand, Text, Version

MARK = "\x02", "\x03"      # around the words found. No text can have them


class Store:
    """`db`: the database, or a connection inside a transaction."""

    def __init__(self, db):
        self.rows = db.all if hasattr(db, "all") else lambda sql, *values: db.execute(sql, values).fetchall()
        self.db = db

    def areas(self, company):
        return [Area(r["id"], r["name"], r["ask"]) for r in self.rows("select id, name, ask from demand_area where company = %s order by position, id", company)]

    def all(self, company):
        areas, versions = {a.id: a for a in self.areas(company)}, {}
        for r in self.rows("select *, approved_at::date as approved from demand_version where company = %s order by demand, version", company):
            text = Text(r["title"], r["asks"], r["why"], r["applies_when"], r["since"])
            versions.setdefault(r["demand"], []).append(Version(r["version"], text, r["written_on"], r["draft"], r["approved_by"], r["approved"]))
        return [Demand(r["id"], areas[r["area"]], tuple(versions.get(r["id"], ())), r["retired_on"], r["replaced_by"])
                for r in self.rows("select id, area, retired_on, replaced_by from demand where company = %s order by position, id", company)]

    def keep(self, company, areas, demands, new):
        """Inside a transaction. `new`: {id: the version to write}, over a draft with that number if there is one."""
        run = self.db.execute
        for n, a in enumerate(areas):
            run("""insert into demand_area (company, id, name, ask, position) values (%s, %s, %s, %s, %s)
                   on conflict (company, id) do update set name = excluded.name, ask = excluded.ask, position = excluded.position""", (company, a.id, a.name, a.ask, n))
        for n, d in enumerate(demands):
            run("""insert into demand (company, id, area, position, retired_on, replaced_by) values (%s, %s, %s, %s, %s, %s)
                   on conflict (company, id) do update set area = excluded.area, position = excluded.position, retired_on = excluded.retired_on, replaced_by = excluded.replaced_by""",
                (company, d.id, d.area.id, n, d.retired_on, d.replaced_by))
        for id, v in new.items():
            run("delete from demand_version where company = %s and demand = %s and version = %s and draft", (company, id, v.number))
            run("insert into demand_version (company, demand, version, draft, title, asks, why, applies_when, since, written_on) values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                (company, id, v.number, v.draft, v.text.title, v.text.asks, v.text.why, v.text.applies_when, v.text.since, v.written))


class English:
    """Every word typed has to be there, and each may be the beginning of a longer one."""

    def __init__(self, db):
        self.db = db

    def _query(self, typed):
        words = " ".join(re.findall(r"[^\W_]+", typed))      # only letters and figures reach the database
        return self.db.one("select string_agg(quote_literal(w) || ':*', ' & ') as q from unnest(tsvector_to_array(to_tsvector('english', %s))) w", words)["q"]

    def some(self, words, texts):
        queries = [q for w in words if (q := self._query(w))]
        if not queries or not texts:
            return []
        return [r["id"] for r in self.db.all("""
            with t as (select id, setweight(to_tsvector('english', title), 'A') || to_tsvector('english', rest) as v from unnest(%s::text[], %s::text[], %s::text[]) as x(id, title, rest)),
            q as (select distinct q::tsquery as q from unnest(%s::text[]) q)
            select id from t join q on v @@ q group by id order by count(*) desc, sum(ts_rank(v, q)) desc, id""",
            list(texts), [t[0] for t in texts.values()], [" ".join(t[1:]) for t in texts.values()], queries)]

    def find(self, typed, texts):
        query = self._query(typed)
        if not query:
            return {}
        rows = self.db.all("""
            with q as (select to_tsquery('simple', %s) as q),
            t as (select id, n, t from unnest(%s::text[], %s::int[], %s::text[]) as x(id, n, t)),
            hit as (select id, ts_rank(setweight(to_tsvector('english', string_agg(t, ' ') filter (where n = 0)), 'A') || to_tsvector('english', string_agg(t, ' ') filter (where n > 0)), q) as rank
                    from t, q group by id, q having to_tsvector('english', string_agg(t, ' ')) @@ q)
            select id, ts_headline('english', t, q, %s) as t from hit join t using (id), q order by rank desc, id, n""",
            query, *map(list, zip(*((id, n, t) for id, all_ in texts.items() for n, t in enumerate(all_)))) if texts else ([], [], []), f"HighlightAll=true, StartSel={MARK[0]}, StopSel={MARK[1]}")
        found = {}
        for r in rows:
            found.setdefault(r["id"], []).append(re.split("[\x02\x03]", r["t"]))
        return found
