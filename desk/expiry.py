"""Before which day somebody has to look again at what a piece says. The date is given when a change is signed, or by saying that the text is still correct, which makes no version and no release.
It is of the common text or of the own text of a country. When it passes, what states a price, a deadline or a requirement is stopped, with the mechanism of assistant/stops.py. The rest goes on, and its owner sees it overdue."""
import calendar
import dataclasses
import datetime
import functools

from assistant import hours, loading, stops, texts
from assistant.settings import setting

from . import drafts, people, publishing, risk
from .content import number, text, title
from .errors import Changed, Mistake, NotAllowed
from .evidence import NOT_PROVED, PROVED
from .wording import FACT, texts_in

NOTICES = (30, 7, 1)      # days before, when a notice is sent
RISK_TOO = 7              # from this one on, also to Risk, if the chat will stop using it
SOON = 30                 # days left when it goes in "Expiring soon"
CROWD = 5                 # articles of a topic that may expire on the same day without a warning
FURTHEST = 5              # years
ASKED = 30                # days of conversations that decide which one goes first
LONG, MANY = 500, 100     # letters of what it was checked against, and pieces said to be correct at once


# ---- The places of a piece: the common text, and each country that says something else

def _fields(documents, kind):
    """Those that say something. The rest are links between pieces and data for the rules."""
    return [f for f, wanted in documents["model"]["types"][kind]["fields"].items() if wanted in PROVED and f not in NOT_PROVED]


def places(documents, kind, card):
    """{place: the countries that it reaches}. The place "" is the common text, and it is not there if every country has its own."""
    if not card or kind == texts.KIND:
        return {}
    fields, own = _fields(documents, kind), card.get("by_market", {})
    exists = [m for m in documents["company"]["markets"] if m in card.get("markets", [m])]
    common = [m for m in exists if any(f in card and f not in own.get(m, {}) for f in fields)]
    return {**({"": common} if common else {}), **{m: [m] for m in exists if any(f in own.get(m, {}) for f in fields)}}


def says(documents, kind, card, place):
    """What is said there: [(field, value)]."""
    part = card.get("by_market", {}).get(place, {}) if place else card
    return [(f, part[f]) for f in _fields(documents, kind) if f in part]


def states(documents, kind, card, place):
    """Whether it states a figure, a deadline or a requirement, or is the message of a policy: what cannot be said once its date has passed."""
    return kind == "policy" or any(FACT.search(t) for _, v in says(documents, kind, card, place) for t in texts_in(v))


@dataclasses.dataclass
class Place:
    """The text of a piece in a place, with the date in force, if there is one."""
    kind: str
    id: str
    market: str          # "" for the common text
    card: dict
    where: list          # the countries that it reaches
    states: bool
    row: dict | None

    @property
    def by(self):
        return self.row and self.row["review_by"]

    @property
    def held(self):
        """Whether the chat could stop using it. The rest is not told to customers, or it is a rule that code goes on checking."""
        return self.states and self.kind in stops.HELD

    def passed(self, today):
        return bool(self.by) and self.by <= today


def _dates(run, company):
    """The date in force of each place, whatever the version with which it was given."""
    return {(r["kind"], r["card"], r["market"]): r for r in run("select distinct on (kind, card, market) * from review_date where company = %s order by kind, card, market, id desc", company)}


@functools.lru_cache(maxsize=4)
def _whole(db, release):
    """All the places of a release, which never changes."""
    return _all(*drafts._cards(db, release))


def _all(documents, cards):
    return [(kind, id, place, card, where, states(documents, kind, card, place)) for kind, group in cards.items() if kind in documents["model"]["types"] for id, card in group.items() for place, where in places(documents, kind, card).items()]


def _with_dates(all_, dates):
    return [Place(kind, id, place, card, where, high, dates.get((kind, id, place))) for kind, id, place, card, where, high in all_]


def current(db, company):
    """All the places of what is published now."""
    return _with_dates(_whole(db, drafts.active(db, company)), _dates(db.all, company))


def after(day, months):
    """The same day some months later, or the last one of that month."""
    n = day.month - 1 + months
    year, month = day.year + n // 12, n % 12 + 1
    return datetime.date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


def _months(db, company, high):
    return setting(db, company, "review.high") if high else setting(db, company, "review.medium")


def in_words(day):
    return publishing.in_words(day)


def named(documents, kind, card, place):
    """“Vela fee”, or “Vela fee” in Portugal."""
    return f"“{title(kind, card)}”" + (f" in {documents['company']['markets'][place]['name']}" if place else "")


# ---- A date that somebody gives

def _day(value, first, field="review_by"):
    """The date that the page sends. `first`: the day on which the text begins to count."""
    try:
        day = datetime.date.fromisoformat(value) if isinstance(value, str) and len(value) == 10 else None
    except ValueError:
        day = None
    if not day:
        raise Mistake("That is not a date. Choose the day before which it has to be reviewed.", field)
    if day <= first:
        raise Mistake(f"The review has to be after {in_words(first)}.", field)
    if day > after(first, 12 * FURTHEST):
        raise Mistake(f"The review has to be in {FURTHEST} years at most.", field)
    return day


def crowds(db, company, all_, but=()):
    """How many articles of each topic expire each day: {topic: {"name", "days": {day: n}}}. Without those in `but`, that are going to get another date."""
    names, found = drafts._cards(db, drafts.active(db, company))[1], {}
    for topic, day, id in {(x.card.get("topic"), x.by.isoformat(), x.id) for x in all_ if x.kind == "article" and x.by and ("article", x.id) not in but}:
        about = found.setdefault(topic, {"name": (names["topic"].get(topic) or names["concept"].get(topic) or {}).get("name", topic), "days": {}})
        about["days"][day] = about["days"].get(day, 0) + 1
    return found


# ---- When a change is signed

def _level(why, risk_of_draft, kind, id):
    """The risk of one piece of a draft: that of its own reasons and of those that are about the whole draft. A piece without any was split or joined with another, that has them."""
    own = [w["level"] for w in why if (w.get("kind"), w.get("card")) == (kind, id)]
    return risk.highest([*own, *(w["level"] for w in why if not w.get("kind"))]) if own else risk_of_draft


def asked(db, draft, now):
    """The dates that whoever approves a change gives: for each piece, the places whose text changes. `needed`: it cannot be approved without it, because the risk is high or the date that it had has passed.
    `now`: what signing._now says of the draft."""
    company, documents = draft["company"], now["documents"]
    today, dates, found = publishing.today(company), _dates(db.all, company), []
    first = max(today, draft["publish_on"] or today)
    for (kind, id), e in now["edits"].items():
        if not (there := places(documents, kind, e["body"])):
            continue      # it is removed, or it is not a piece: the words and the fixed texts do not expire
        before, level = places(documents, kind, e["before"]), _level(draft["risk_why"], draft["risk"], kind, id)
        changed = [p for p in there if p not in before or says(documents, kind, e["before"], p) != says(documents, kind, e["body"], p)] or list(there)[:1]
        rows = []
        for p in changed:
            old, high = dates.get((kind, id, p)), level == "high" or states(documents, kind, e["body"], p)
            passed = bool(old) and old["review_by"] <= first
            rows.append({"market": p, "name": documents["company"]["markets"][p]["name"] if p else None, "now": old and old["review_by"].isoformat(), "passed": passed, "needed": level == "high" or passed,
                         "months": (months := _months(db, company, high)), "proposed": after(first, months).isoformat() if level != "low" or passed else None})
        found.append({"kind": kind, "card": id, "title": title(kind, e["body"]), "level": level, "topic": e["body"].get("topic") if kind == "article" else None, "places": rows})
    return {"pieces": found, "first": first.isoformat(), "topics": crowds(db, company, current(db, company), {(x["kind"], x["card"]) for x in found}) if found else {}, "most": CROWD, "stops": setting(db, company, "review.when_expired") == "stop"}


def answered(given, found):
    """The dates of whoever approves, checked: {"kind/card": {place: day}}. In high risk, there is no approval without them."""
    said, first, result = given.get("review_by") or {}, datetime.date.fromisoformat(found["first"]), {}
    if not isinstance(said, dict) or any(not isinstance(x, dict) for x in said.values()):
        raise Mistake(drafts.ODD, "review_by")
    known = {f"{x['kind']}/{x['card']}": {p["market"] for p in x["places"]} for x in found["pieces"]}
    if any(key not in known or set(x) - known[key] for key, x in said.items()):
        raise Mistake("One of the dates is for something that this change does not touch. Look at it again.", "review_by")
    for x in found["pieces"]:
        key = f"{x['kind']}/{x['card']}"
        for p in x["places"]:
            value = said.get(key, {}).get(p["market"])
            if value:
                result.setdefault(key, {})[p["market"]] = _day(value, first).isoformat()
            elif p["needed"]:
                where = f" in {p['name']}" if p["name"] else ""
                raise Mistake(f"{'This is high risk' if x['level'] == 'high' else 'Its review date has passed'}: say before which day “{x['title']}”{where} has to be reviewed.", "review_by")
    return result


def signed(c, company, draft, request, signers):
    """Keeps the dates of a change that has just been published. If several people signed it, the earliest one that they gave."""
    chosen = {}
    for r in c.execute("select person, review_by from signature where request = %s and decision = 'approve' and person = any(%s) order by id", (request["id"], signers)).fetchall():
        for key, all_ in r["review_by"].items():
            for place, day in all_.items():
                kind, id = key.split("/", 1)
                if (kind, id, place) not in chosen or day < chosen[kind, id, place][0]:
                    chosen[kind, id, place] = (day, r["person"])
    for (kind, id, place), (day, person) in chosen.items():
        _save(c, company, kind, id, place, day, person, draft=draft["id"])


def _save(c, company, kind, id, place, day, person, against="", draft=None):
    c.execute("""insert into review_date (company, kind, card, version, market, review_by, checked_against, draft, by, at)
                 values (%s, %s, %s, (select coalesce(max(version), 1) from piece_version where company = %s and kind = %s and card = %s), %s, %s, %s, %s, %s, %s)""",
              (company, kind, id, company, kind, id, place, day, against, draft, person, hours.clock()))


# ---- What the chat stops using

def program(company):
    return people.Person(company, publishing.PROGRAM, publishing.PROGRAM, True, None, None, ())


def settle(c, db, company, documents, cards, who, by=None, release=None, now=None):
    """Leaves stopped what has expired and nothing else. Inside the transaction of whoever has the turn to publish. `by`: who has given another date or signed another text."""
    today, wanted = publishing.today(company, now), {}
    if setting(db, company, "review.when_expired") == "stop":
        rows = lambda sql, *values: c.execute(sql, values).fetchall()  # noqa: E731
        for x in _with_dates(_all(documents, cards), _dates(rows, company)):
            if x.held and x.passed(today):
                wanted[x.kind, x.id, tuple(x.where)] = x
    for s in c.execute("select * from stop where company = %s and by = %s and ended_at is null order by id for update", (company, stops.EXPIRED)).fetchall():
        key = (s["kind"], s["card"], tuple(s["markets"]))
        if key in wanted:
            del wanted[key]
            continue
        c.execute("update stop set ended_at = %s, ended_by = %s, solved_by_release = %s where id = %s", (now or hours.clock(), by or [who.id], release, s["id"]))
        people.note(c, company, who, "ended the stop of something that had expired", s["kind"], s["card"], {"stop": s["id"], **({"release": release} if release else {})})
    for (kind, id, where), x in wanted.items():
        made = c.execute("insert into stop (company, kind, card, department, markets, text_key, by, at, reason) values (%s, %s, %s, %s, %s, %s, %s, %s, %s) returning id",
                         (company, kind, id, x.card["_dep"], list(where), stops.EXPIRED, stops.EXPIRED, now or hours.clock(), f"It had to be reviewed before {in_words(x.by)}.")).fetchone()["id"]
        people.note(c, company, program(company), "stopped using something that has expired", kind, id, {"stop": made, "countries": list(where), "review_by": x.by.isoformat()})


def due(db, now=None):
    """What the clock does: it stops what has expired and sends the notices of the day. Somebody has to look at the clock, and here it is the server (desk/scheduled.py)."""
    for r in db.all("select company from release where active and company not like '%%~check' order by company"):
        company = r["company"]
        with db.tx() as c:
            loading.take_turn(c, company)
            documents, cards = drafts._cards(db, drafts.active(db, company))
            settle(c, db, company, documents, cards, program(company), now=now)
            _notify(c, db, company, now)


# ---- Who

def _covers(p, keys, x):
    """With which of those permissions they answer for the text in all the countries that it reaches, or nothing."""
    return next((key for key in keys if p.active and all(people.may(p, f"sign_as_{key}", x.card["_dep"], m, x.kind) for m in x.where)), None)


def _orders(x):
    """Who can say that a text is still correct, the first ones first: as when a change of it is signed, but always an owner before anybody else for what is content."""
    return [["risk"], ["actions", "owner"], ["market"]] if x.kind in risk.RULES else [["owner", "market"], ["risk"]] if x.market else [["owner"], ["market"], ["risk"]]


def _last(db, company, all_):
    """Who signed each place last: {(kind, card, place): {people}}, and the version of each piece: {(kind, card): number}. Whoever said that it was correct or, if a version came later, whoever signed that one. Nobody, if it came from the files."""
    keys = list({(x.kind, x.id) for x in all_})
    kinds, ids = [k for k, _ in keys], [i for _, i in keys]
    said = {(r["kind"], r["card"], r["market"]): r for r in db.all("""select distinct on (kind, card, market) kind, card, market, by, version from review_date where company = %s and draft is null
        and (kind, card) in (select * from unnest(%s::text[], %s::text[])) order by kind, card, market, id desc""", company, kinds, ids)}
    versions = {(r["kind"], r["card"]): r for r in db.all("""select distinct on (v.kind, v.card) v.kind, v.card, v.version, (select array_agg(distinct s.person) from signature_request q join signature s on s.request = q.id
          where q.ended = 'published' and s.decision = 'approve' and q.draft in (select id from draft where id = v.draft or with_draft = v.draft)) as signed
        from piece_version v where v.company = %s and (v.kind, v.card) in (select * from unnest(%s::text[], %s::text[])) order by v.kind, v.card, v.version desc""", company, kinds, ids)}
    numbers, last = {k: r["version"] for k, r in versions.items()}, {}
    for x in all_:
        key = (x.kind, x.id, x.market)
        last[key] = {said[key]["by"]} if key in said and said[key]["version"] >= numbers.get(key[:2], 0) else set((versions.get(key[:2]) or {}).get("signed") or [])
    return last, numbers


def keepers(staff, x, last):
    """Who can say that it is still correct: {person: with which permission}. An owner who did not sign it last time or, if there is none, anybody else who can sign it."""
    for keys in _orders(x):
        if found := {p.id: key for p in staff if p.id not in last and (key := _covers(p, keys, x))}:
            return found
    return {}


def _told(staff, x, days):
    """Who gets a notice: those who look after it every day and, a week before the chat stops using it, also Risk."""
    keys = _orders(x)[0] + (["owner"] if x.kind in risk.RULES else [])
    found = [p.id for p in staff if _covers(people.own(p), keys, x)] or list(keepers(staff, x, ()))
    return list(dict.fromkeys([*found, *(p.id for p in staff if days <= RISK_TOO and x.states and _covers(people.own(p), ["risk"], x))]))


# ---- The notices

def _notify(c, db, company, now=None):
    """One for each of the three days, once. If the server was closed that day, when it opens. A date that was given later than one of those days has no notice for it."""
    today, staff = publishing.today(company, now), None
    for x in current(db, company):
        left = (x.by - today).days if x.by else None
        if not left or not 0 < left <= max(NOTICES):
            continue
        days = min(n for n in NOTICES if left <= n)
        if x.by - datetime.timedelta(days) <= publishing.today(company, x.row["at"]):
            continue
        staff = staff or people.staff(db, company)
        for person in _told(staff, x, days):
            c.execute("insert into review_notice (review_date, days, person, at) values (%s, %s, %s, %s) on conflict do nothing", (x.row["id"], days, person, now or hours.clock()))


def notices(db, company, who):
    """Those that this person has not looked at, together if they are of the same day. Only the last one of each date, and only while that date counts."""
    rows = db.all("""select distinct on (n.review_date) n.* from review_notice n join review_date d on d.id = n.review_date where d.company = %s and n.person = %s order by n.review_date, n.days""", company, who.id)
    rows = {r["review_date"]: r for r in rows if not r["seen"]}
    if not rows:
        return
    today, documents, groups = publishing.today(company), drafts._cards(db, drafts.active(db, company))[0], {}
    for x in current(db, company):
        if x.row and x.row["id"] in rows and not x.passed(today):
            groups.setdefault((x.by, rows[x.row["id"]]["days"]), []).append(x)
    for (day, days), all_ in sorted(groups.items(), key=lambda g: g[0]):
        yield {"what": "expires", "days": days, "review_by": day.isoformat(), "left": (day - today).days, "notices": [x.row["id"] for x in all_], "stops": sum(x.held for x in all_) if setting(db, company, "review.when_expired") == "stop" else 0,
               "pieces": [{"kind": x.kind, "card": x.id, "name": named(documents, x.kind, x.card, x.market)} for x in all_], "at": max(rows[x.row["id"]]["at"] for x in all_).isoformat(), "kinds": sorted({x.kind for x in all_}),
               "markets": [m for m in documents["company"]["markets"] if any(m in x.where for x in all_)], "can_draft": False}


def seen(db, company, who, given):
    """They have looked at some notices."""
    ids = given.get("notices")
    if not isinstance(ids, list) or not ids or any(not isinstance(x, int) or isinstance(x, bool) for x in ids):
        raise Mistake(drafts.ODD, "notices")
    with db.tx() as c:
        n = c.execute("update review_notice n set seen = now() from review_date d where d.id = n.review_date and d.company = %s and n.person = %s and n.review_date = any(%s) and n.seen is null", (company, who.id, ids)).rowcount
        if not n:
            raise Changed("There is nothing for you to look at there any more.")
        people.note(c, company, who, "looked at what expires soon", "review", ids[0], {"dates": ids})
    return {}


# ---- What the pages show

class _View:
    """The places of some pieces as the pages show them to one person."""

    def __init__(self, db, company, who, all_):
        self.db, self.company, self.who, self.staff, self.names = db, company, who, people.staff(db, company), drafts._names(db, company)
        self.today, self.documents = publishing.today(company), drafts._cards(db, drafts.active(db, company))[0]
        self.last, self.versions = _last(db, company, all_)
        self.stops, self.months = setting(db, company, "review.when_expired") == "stop", {high: _months(db, company, high) for high in (True, False)}

    def place(self, x):
        able = keepers(self.staff, x, self.last[x.kind, x.id, x.market])
        return {"market": x.market, "name": self.documents["company"]["markets"][x.market]["name"] if x.market else None, "where": x.where, "version": self.versions.get((x.kind, x.id), 0),
                "review_by": x.by and x.by.isoformat(), "left": x.by and (x.by - self.today).days, "passed": x.passed(self.today), "states": x.states, "stops": self.stops and x.held, "checked_against": x.row["checked_against"] if x.row else "",
                "by": x.row and self.names.get(x.row["by"], x.row["by"]), "can": self.who.id in able, "who": sorted(self.names[p] for p in able if p != self.who.id), "proposed": after(self.today, self.months[x.states]).isoformat()}

    def whole(self, x):
        """With what it says, to know whether it is still correct without leaving the page."""
        markets = self.documents["company"]["markets"]
        return {"kind": x.kind, "card": x.id, "title": title(x.kind, x.card), "topic": x.card.get("topic") if x.kind == "article" else None, **self.place(x),
                "says": [{"name": drafts._field_name(f, markets), "text": drafts._said(self.documents, drafts._cards(self.db, drafts.active(self.db, self.company))[1], x.kind, f, v)} for f, v in says(self.documents, x.kind, x.card, x.market)],
                "change": x.kind in drafts.EDITED and drafts.may_change(self.who, x.kind, x.card["_dep"], markets), "sources": loading.check.sources(x.card.get("by_market", {}).get(x.market, {}) if x.market else x.card)}


def get(db, company, who, given):
    """The dates of one piece."""
    people.need(who, "read")
    kind, id = text(given, "kind"), text(given, "card")
    every = current(db, company)
    all_ = [x for x in every if (x.kind, x.id) == (kind, id)]
    page = _View(db, company, who, all_)
    return {"places": [page.place(x) for x in all_], "topic": next((x.card.get("topic") for x in all_ if x.kind == "article"), None), **about(db, company, {(kind, id)})}


def about(db, company, but=()):
    """What a page needs to ask for a date: how many articles of each topic expire each day, and from which day on."""
    return {"topics": crowds(db, company, current(db, company), but), "most": CROWD, "first": publishing.today(company).isoformat()}


def _asked(db, company, ids):
    """How many customers have opened each piece in the last days, by country: {(card, country): n}."""
    rows = db.all("""select x.id, v.session->>'market' as market, count(distinct coalesce(v.session->>'customer', v.id::text)) as n
                     from event e join conversation v on v.id = e.conversation cross join lateral jsonb_array_elements_text(e.body->'cards') x(id)
                     where e.space = %s and not v.test and v.session->>'agent' is null and e.at > %s and e.body->>'kind' = 'topic' and jsonb_typeof(e.body->'cards') = 'array' and x.id = any(%s) group by 1, 2""",
                  company, hours.clock() - datetime.timedelta(ASKED), list(ids))
    return {(r["id"], r["market"]): r["n"] for r in rows}


def soon(db, company, who):
    """What expires in less than a month and what has expired, for those who look after it or can say that it is still correct. First what customers ask about most."""
    today = publishing.today(company)
    all_ = [x for x in current(db, company) if x.by and (x.by - today).days < SOON]
    if not all_:
        return []
    page, asked_ = _View(db, company, who, all_), _asked(db, company, {x.id for x in all_})
    mine = [x for x in all_ if who.id in keepers(page.staff, x, page.last[x.kind, x.id, x.market]) or who.id in _told(page.staff, x, RISK_TOO)]
    stopped = {(r["kind"], r["card"], tuple(r["markets"])) for r in db.all("select kind, card, markets from stop where company = %s and by = %s and ended_at is null", company, stops.EXPIRED)}
    rows = [{**page.whole(x), "what": "expiring", "kinds": [x.kind], "markets": x.where, "risk": "high" if x.states else "medium", "stopped": (x.kind, x.id, tuple(x.where)) in stopped,
             "asked": sum(asked_.get((x.id, m), 0) for m in [*x.where, None])} for x in mine]
    return sorted(rows, key=lambda r: (-r["asked"], r["review_by"], r["kind"], r["card"], r["market"]))


def undated(db, company, who, given):
    """The pieces without a review date, by department and topic, to give them one. With `topic` or `kind`, those of one of them."""
    people.need(who, "read")
    every = current(db, company)
    cards, documents = drafts._cards(db, drafts.active(db, company))[1], drafts._cards(db, drafts.active(db, company))[0]
    asked_, group = given.get("department"), given.get("group")
    def of(x):
        return x.card.get("topic") or "" if x.kind == "article" else f":{x.kind}"
    if group is not None:
        if not isinstance(group, str) or not isinstance(asked_, str):
            raise Mistake(drafts.ODD, "group")
        all_ = [x for x in every if of(x) == group and x.card["_dep"] == asked_ and not x.by]
        page = _View(db, company, who, all_)
        return {"pieces": [page.whole(x) for x in all_], **about(db, company)}
    found = {}
    for x in every:
        n = found.setdefault(x.card["_dep"], {}).setdefault(of(x), [0, 0])
        n[0] += not x.by
        n[1] += 1
    def called(k):
        return loading.check.PLURAL.get(k[1:], k[1:]).capitalize() if k.startswith(":") else (cards["topic"].get(k) or cards["concept"].get(k) or {}).get("name", k or "Articles")
    mine = {d for p in who.permissions for d in p["departments"]}
    rows = [{"id": d, "name": cards["department"][d]["name"], "mine": d in mine, "groups": sorted(({"id": k, "name": called(k), "undated": n, "all": whole} for k, (n, whole) in all_.items() if n), key=lambda g: (g["id"].startswith(":"), g["name"]))}
            for d, all_ in found.items()]
    order = list(cards["department"])
    return {"departments": sorted((r for r in rows if r["groups"]), key=lambda r: (not r["mine"], order.index(r["id"]))), "undated": sum(not x.by for x in every), "all": len(every), "countries": {m: a["name"] for m, a in documents["company"]["markets"].items()}}


# ---- "Still correct"

def keep(db, company, who, given):
    """The text stays, with another date. One signature, that is not that of whoever signed it last time. It makes no version and no release, and it ends the stop if it had expired."""
    asked_, against = given.get("pieces"), given.get("checked_against")
    if not isinstance(asked_, list) or not 0 < len(asked_) <= MANY or any(not isinstance(p, dict) for p in asked_):
        raise Mistake("Choose at least one piece." if asked_ == [] else drafts.ODD, "pieces")
    against = drafts.clean(against, one_line=False) if isinstance(against, str) else ""
    if not against:
        raise Mistake("Say what you have checked it against: a document, an address, a person.", "checked_against")
    if len(against) > LONG:
        raise Mistake(f"That is too long: {LONG} letters at most.", "checked_against")
    day = _day(given.get("review_by"), publishing.today(company))
    with db.tx() as c:
        loading.take_turn(c, company)      # nobody publishes another text meanwhile
        documents, cards = drafts._cards(db, drafts.active(db, company))
        there, staff = {(x.kind, x.id, x.market): x for x in current(db, company)}, people.staff(db, company)
        chosen = {(text(p, "kind"), text(p, "card"), p.get("market") if isinstance(p.get("market"), str) else ""): number(p, "version") for p in asked_}
        last, versions = _last(db, company, [there[k] for k in chosen if k in there])
        for key, version in chosen.items():
            x = there.get(key)
            if not x or versions.get(key[:2], 0) != version:
                raise Changed(f"{named(documents, x.kind, x.card, x.market) if x else 'One of the pieces'} has changed meanwhile. Read it again before you say that it is still correct.")
            able = keepers(staff, x, last[key])
            if who.id not in able:
                names = drafts._names(db, company)
                raise NotAllowed(f"{'You signed it last time, so somebody else looks at it now' if who.id in last[key] else 'You cannot say this of'} {named(documents, x.kind, x.card, x.market)}. "
                                 + (f"It is for: {people.listed(sorted(names[p] for p in able))}." if able else "Nobody else can. Ask the access administrator for another person, or change it."))
            _save(c, company, *key, day, who.id, against)
            people.note(c, company, who, "said that something is still correct", x.kind, x.id, {"review_by": day.isoformat(), "checked_against": against, "version": version, **({"country": x.market} if x.market else {})})
        settle(c, db, company, documents, cards, who)
    return {"review_by": day.isoformat(), "n": len(chosen)}


def by_version(db, company, kind, id):
    """The dates that were given to each version, for its history: {version: [{"market", "review_by", "by", "checked_against"}]}. The last one of each place."""
    names, found = drafts._names(db, company), {}
    for r in db.all("select distinct on (version, market) * from review_date where company = %s and kind = %s and card = %s order by version, market, id desc", company, kind, id):
        found.setdefault(r["version"], []).append({"market": r["market"], "review_by": r["review_by"].isoformat(), "by": names.get(r["by"], r["by"]), "checked_against": r["checked_against"]})
    return found


CALLS = {"expiry_get": get, "expiry_undated": undated, "expiry_keep": keep, "expiry_seen": seen}
