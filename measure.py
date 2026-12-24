"""How far does it go? Fills the database with invented topics and measures what the assistant asks of it. No model, no cost.
Usage: uv run python measure.py [articles ...]      for example: uv run python measure.py 10000 100000
It deletes what it creates. The texts are random words: this measures speed, not whether the model picks the right topic.

       uv run python measure.py --conversations 2000      invented conversations, to see the page “What to fix” with something in it. 0 deletes them
They stay, instead of the invented ones that there were, and apart from the real ones: the page shows them only if it is asked for, and no figure has both."""
import argparse
import concurrent.futures
import datetime
import random
import statistics
import time
import uuid

from assistant.db import Database, as_jsonb
from assistant.guard import Session
from assistant.knowledge import Company
from assistant.loading import clear, seed
from assistant.systems import Systems
from desk import content, drafts, quality, signals, suggesting
from desk.conversations import INVENTED
from desk.people import Person, person

PER_TOPIC = 10
COMPANY = "banco-alisio"


def fill(db, base, articles):
    """A copy of the bank for one market, with many more topics around it."""
    rng = random.Random(7)
    vocabulary = ["".join(rng.choice("bcdfglmnprst") + rng.choice("aeiou") for _ in range(rng.randint(2, 4))) for _ in range(20000)]
    common = [1 / (n + 10) for n in range(len(vocabulary))]       # as in any language, few words are very frequent
    text = iter(rng.choices(vocabulary, common, k=articles * 32 + articles // PER_TOPIC * 13))

    def words(n):
        return " ".join(next(text) for _ in range(n))

    with db.tx() as c:
        release = c.execute("insert into release (company, note) values ('measure', 'invented') returning id").fetchone()["id"]
        c.execute("insert into document select %s, name, body from document where release = %s", (release, base))
        c.execute("insert into source_card (release, kind, id, department, body, position) select %s, kind, id, department, body, position from source_card where release = %s", (release, base))
        c.execute("insert into card select %s, market, assistant, kind, id, department, topic, concepts, body, words from card where release = %s and market = 'ES'", (release, base))
        written = []
        with c.cursor() as cur, cur.copy("copy card (release, market, assistant, kind, id, department, topic, concepts, body) from stdin") as copy:
            for t in range(articles // PER_TOPIC):
                topic = {"name": words(3), "covers": words(10)}
                copy.write_row((release, "ES", "customer", "topic", f"t{t}", "accounts", None, ["account"], as_jsonb(topic)))
                written.append(("topic", f"t{t}", {**topic, "concepts": ["account"]}, t))
                for a in range(PER_TOPIC):
                    article = {"questions": [words(7)], "answer": words(25)}
                    copy.write_row((release, "ES", "customer", "article", f"t{t}-{a}", "accounts", f"t{t}", ["account"], as_jsonb(article)))
                    written.append(("article", f"t{t}-{a}", {**article, "topic": f"t{t}", "concepts": ["account"], "reviewed": "2026-01-01"}, t * PER_TOPIC + a))
        with c.cursor() as cur, cur.copy("copy source_card (release, kind, id, department, body, position) from stdin") as copy:     # as written, for the console
            for kind, id, body, position in written:
                copy.write_row((release, kind, id, "accounts", as_jsonb({"id": id, "_dep": "accounts", **body}), position))
        c.execute("""update card set words = setweight(to_tsvector('english', body->>'name'), 'A') || setweight(to_tsvector('english', body->>'covers'), 'B')
                     where release = %s and kind = 'topic' and words is null""", (release,))
    with db.pool.connection() as c:
        c.autocommit = True
        c.execute("vacuum analyze card")
        c.execute("vacuum analyze source_card")
        c.autocommit = False
    return release, vocabulary


def timed(work, times=200):
    took = []
    for n in range(times):
        began = time.perf_counter()
        work(n)
        took.append((time.perf_counter() - began) * 1000)
    return f"{statistics.median(took):6.1f} ms  (95 % under {sorted(took)[int(times * .95) - 1]:.1f})"


# ---- Invented conversations

NAMES = [first + " " + last for first in ("Ada", "Bruno", "Clara", "Dario", "Emma", "Fabio", "Greta", "Hugo", "Ines", "Jonas", "Katia", "Leo", "Marta", "Nils", "Olga", "Pau") for last in ("Alder", "Bosco", "Castro", "Dorn", "Esteve", "Ferro", "Gallo", "Hein", "Ibarra", "Jansen")]
NOBODY_KNOWS = [     # what no article answers: (what the reader understands, department, {language: what the customer writes})
    ("The cash machine kept the card and it did not come out", "cards", {"es": ["El cajero se ha quedado mi tarjeta", "El cajero se tragó la tarjeta y no sale"], "en": ["The cash machine kept my card"], "de": ["Der Automat hat meine Karte einbehalten"], "fr": ["Le distributeur a avalé ma carte"],
      "it": ["Lo sportello ha trattenuto la mia carta"], "pt": ["A caixa automática ficou com o meu cartão"], "ca": ["El caixer s’ha quedat la meva targeta"], "gl": ["O caixeiro quedou coa miña tarxeta"], "eu": ["Kutxazainak nire txartela gorde du"]}),
    ("The app does not open since the phone was updated", "customer-care", {"es": ["La app no abre desde que actualicé el móvil"], "en": ["The app will not open since I updated my phone"], "de": ["Die App startet seit dem Update nicht mehr"], "fr": ["L’application ne s’ouvre plus depuis la mise à jour"],
      "it": ["L’app non si apre dopo l’aggiornamento"], "pt": ["A aplicação não abre desde a atualização"], "ca": ["L’app no s’obre des de l’actualització"], "gl": ["A app non abre dende a actualización"], "eu": ["Aplikazioa ez da irekitzen eguneratzetik"]}),
]
OUTSIDE = {"de": "Ich habe eine Frage", "fr": "J’ai une question", "it": "Ho una domanda", "pt": "Tenho uma pergunta", "ca": "Tinc una pregunta", "gl": "Teño unha pregunta", "eu": "Galdera bat daukat", "es": "Tengo una pregunta", "en": "I have a question"}
REPLY = {"es": "Esto es lo que dice el artículo sobre eso.", "en": "This is what the article says about it.", "de": "Das steht dazu im Artikel.", "fr": "Voici ce que dit l’article.", "it": "Ecco cosa dice l’articolo.", "pt": "É isto que o artigo diz.", "ca": "Això és el que en diu l’article.", "gl": "Isto é o que di o artigo.", "eu": "Hau da artikuluak dioena."}


def invent(db, company, many, rng):
    """That many conversations of the last 15 days, as the chat would have left them, with something wrong in some of them. They have a space of their own, so nothing else counts them."""
    space, now = company + INVENTED, datetime.datetime.now(datetime.UTC)
    clear(db, space)
    db.run("delete from fault_report where company = %s", space)
    db.run("delete from signal_run where company = %s and invented", company)
    db.run("delete from signal_group where company = %s and invented", company)
    if not many:
        return
    base = Company(db, company)
    _, cards = drafts._cards(db, base.release)
    of = {}
    for a in cards["article"].values():
        of.setdefault(drafts._topic_of(a), []).append(a)
    topics = sorted(t for t in of if t)
    rng.shuffle(topics)
    bad, topics = topics[:4], topics[:60]      # one that nobody uses, one that is opened by mistake, one that leaves people asking and one with a fault
    phrases = {}
    for r in db.all("select topic, article, language, text from phrase where company = %s and state = 'kept' and origin <> 'ai'", company):
        phrases.setdefault((r["topic"], r["language"]), []).append(r["text"])
    departments, markets = list(cards["department"]), list(base.info["markets"].items())
    lost = [(says, d if d in departments else departments[0], words) for says, d, words in NOBODY_KNOWS]
    rules = [(a["id"], a["policies"][0], a["_dep"], a["target"]) for a in cards["action"].values() if a.get("policies")]
    people, talks, events, things, cases, reports, done = max(1, many * 4 // 5), [], [], [], [], [], []
    owners = []
    for n in range(people):
        market, info = rng.choices(markets, [len(markets) - k for k in range(len(markets))])[0]
        owners.append((f"i{n}", market, rng.choices(info["languages"], [6 if x == info["main"] else 1 for x in info["languages"]])[0]))
        things.append((space, "customer", f"i{n}", f"i{n}", as_jsonb({"name": rng.choice(NAMES), "market": market, "owner": f"i{n}"})))

    def asks(topic, language):
        own = phrases.get((topic, language))
        return rng.choice(own) if own else f"{OUTSIDE.get(language, OUTSIDE['en'])}: {rng.choice(of[topic])['questions'][0]}"

    for n in range(many):
        customer, market, language = rng.choice(owners)
        key, at = f"{space}-{n}-{uuid.uuid4().hex[:8]}", now - datetime.timedelta(minutes=rng.randint(40, 15 * 24 * 60))
        began, what = at, rng.choices(["fine", "unused", "confused", "again", "fault", "no_answer", "promise", "unfair"], [70, 5, 4, 6, 3, 8, 1, 3])[0]

        def tell(kind, key=key, **body):
            nonlocal at
            at += datetime.timedelta(seconds=rng.randint(1, 9))
            events.append((space, key, at, as_jsonb({"kind": kind, "at": at.isoformat(timespec="seconds"), **body})))
            return at

        def answer(opened, used, key=key, market=market, language=language, tell=tell):
            for t in opened:
                tell("topic", topic=t, cards=[a["id"] for a in of[t]], release=base.release, pieces=[["topic", t, 1], *(["article", a["id"], 1] for a in of[t])])
            rests = [{"kind": "article", "id": rng.choice(of[used])["id"]}] if used else []
            text = REPLY.get(language, REPLY["en"])
            tell("sources", used=rests, refused=[])
            tell("reply", first=[], results=[], reply=text, notices=[], question=None, used=rests, looked=opened, language=language, market=market)
            tell("shown", origin="model", text=text, language=language)
            return rests

        def handed(reason, department, summary, words, key=key, market=market, customer=customer, language=language, tell=tell):
            id = uuid.uuid4().hex
            cases.append((id, space, key, reason, tell("handover", case=id, to=department, reason=reason), as_jsonb({"customer": customer, "market": market, "customer_language": language, "human_language": language, "reason": reason, "department": department,
                          "summary_en": summary, "original_words": words, "already_said": [], "attempt": None, "escalation": None, "target": None})))
            return id

        topic = rng.choice(topics[4:] or topics) if what != "fine" or rng.random() < .97 else rng.choice(topics)
        if what in ("no_answer", "promise"):
            summary, department, words = rng.choices(lost, [3, 1])[0]
            said = rng.choice(words.get(language, words["en"]))
            tell("said", text=said)
            if what == "no_answer":
                handed("no_answer", department, f"{summary}. The customer wants to know what to do.", said)
            else:
                tell("shown", origin="approved_text", text="I have passed your case to a colleague.", language=language, to=department)
        elif what == "unfair" and rules:
            action, rule, department, target = rng.choice(rules[:3])
            said = asks(topic, language)
            tell("said", text=said)
            tell("decision", action=action, target=f"{target}-{customer}", result="denied", rule=rule, to=department, steps=[])
            id = handed("refused", department, "The customer does not agree with a refusal.", said)
            done.append((id, action, f"{target}-{customer}", as_jsonb({}), "invented", "invented", "done", at + datetime.timedelta(minutes=20)))
        else:
            if what in ("unused", "confused", "again", "fault"):
                topic = bad[("unused", "confused", "again", "fault").index(what) % len(bad)]
            tell("said", text=asks(topic, language))
            if what == "confused":      # it says that it rests on the second one
                other = rng.choice([t for t in topics if t != topic] or topics)
                rests = answer([topic, other], other)
            else:
                rests = answer([topic], topic if what != "unused" else None)
            if what == "again":
                tell("said", text=asks(topic, language))
                answer([topic], topic)
            if what == "fault":
                reports.append((space, key, "customer", rng.choice(["not_true", "not_clear", "missing"]), as_jsonb(rests), market, language, at))
        talks.append((key, space, base.release, began, at, as_jsonb({"customer": customer, "market": market, "language": language, "agent": None, "assistant": "customer"})))
    with db.tx() as c, c.cursor() as cur:
        for table, columns, rows in (("thing", "space, kind, id, owner, body", things), ("conversation", "id, space, release, started, last_at, session", talks), ("event", "space, conversation, at, body", events),
                                     ("support_case", "id, space, conversation, same, at, body", cases), ("case_action", "case_id, action, target, parameters, by, agent, state, at", done)):
            with cur.copy(f"copy {table} ({columns}) from stdin") as copy:
                for row in rows:
                    copy.write_row(row)
        cur.executemany("""insert into fault_report (company, conversation, from_kind, kind, cards, market, language, at, message)
                           select %s, %s, %s, %s, %s, %s, %s, %s, (select max(id) from event where conversation = %s and body->>'kind' = 'reply')""", [(*r, r[1]) for r in reports])
    with db.pool.connection() as c:
        c.autocommit = True
        c.execute("vacuum analyze conversation, event, thing, support_case")
        c.autocommit = False


def conversations(db, many):
    began = time.perf_counter()
    invent(db, COMPANY, many, random.Random(3))
    if not many:
        return print("The invented conversations are deleted")
    print(f"{many:,} invented conversations (written in {time.perf_counter() - began:.0f} s)")
    began = time.perf_counter()
    signals.compute(db, COMPANY, invented=True)
    groups = db.one("select count(*) as n from signal_group where company = %s and invented", COMPANY)["n"]
    print(f"  counted once  {time.perf_counter() - began:6.1f} s   {groups} groups, in the background: nobody waits for it")
    lena = next(p for p in (person(db, COMPANY, r["id"]) for r in db.all("select id from person where company = %s", COMPANY)) if p and any(x["key"] == "quality" for x in p.permissions))
    print("  the list     ", timed(lambda n: quality.list_(db, COMPANY, lena, {"invented": True}), 10))
    print("  what is solved", timed(lambda n: quality.solved(db, COMPANY, lena, {"invented": True}), 10))
    print("  the languages", timed(lambda n: quality.said(db, COMPANY, lena, {"invented": True}), 10))
    first = quality.list_(db, COMPANY, lena, {"invented": True})["groups"][0]["id"]
    print("  one group    ", timed(lambda n: quality.get(db, COMPANY, lena, {"id": first}), 10))
    print("They are in the page “What to fix”, with “Show the invented ones”. To delete them: uv run python measure.py --conversations 0")


def main():
    asked = argparse.ArgumentParser()
    asked.add_argument("articles", nargs="*", type=int)
    asked.add_argument("--conversations", type=int, help="invented conversations. 0 deletes them")
    asked = asked.parse_args()
    db = Database()
    db.prepare()
    if asked.conversations is not None:
        try:
            return conversations(db, max(0, asked.conversations))
        finally:
            db.close()
    base, rng = Company(db, COMPANY).release, random.Random(1)
    for articles in asked.articles or [10_000, 100_000]:
        began, release = time.perf_counter(), None
        try:
            release, vocabulary = fill(db, base, articles)
            company, topics = Company(db, "measure", release), articles // PER_TOPIC
            company.topic("ES", "customer", "t0")
            print(f"{articles:,} articles in {topics:,} topics (loaded in {time.perf_counter() - began:.0f} s); prompt map {len(company.map('ES', 'customer')) / 1000:.0f} KB")
            print("  find topics  ", timed(lambda n: company.find_topics("ES", "customer", " ".join(rng.choices(vocabulary[:3000], k=5)))))
            print("  open a topic ", timed(lambda n: company.topic("ES", "customer", f"t{rng.randrange(topics)}")), flush=True)
            reader = Person("measure", "reader", "Reader", True, None, None, ())      # what the console asks for
            print("  console: list ", timed(lambda n: content.tree(company, reader, {"department": "accounts", "page": rng.randrange(max(1, topics // content.IN_TREE))}), 20))
            print("  console: topic", timed(lambda n: content.topic(company, reader, {"topic": f"t{rng.randrange(topics)}", "market": "ES"}), 50))
            print("  console: words", timed(lambda n: content.search(company, reader, {"words": " ".join(rng.choices(vocabulary[:300], k=2))}), 50))
            print("  console: one very common word", timed(lambda n: content.search(company, reader, {"words": vocabulary[n]}), 5), flush=True)
            began = time.perf_counter()
            found = suggesting.find(db, *drafts._cards(db, release))      # after publishing, in the background: nobody waits for it
            print(f"  suggestions   {time.perf_counter() - began:6.1f} s   {len(found):,} kept", flush=True)
        finally:
            db.run("delete from release where id = %s or (company = 'measure' and not active)", release)
    space = f"measure-{uuid.uuid4().hex}"
    try:
        seed(db, COMPANY, space)
        systems = Systems(db, Company(db, COMPANY), space)
        db.run("insert into thing select space, kind, id || n, owner || n, body || jsonb_build_object('owner', owner || n) from thing, generate_series(1, 20000) n where space = %s and owner = 'lucia'", space)
        db.run("analyze thing")
        action = {"id": "goodwill-credit", "target": "account"}

        def credit(n):
            who = f"lucia{n % 20000 + 1}"
            systems.run(f"{space}-{n}", Session("m", who, "ES", "es"), action, f"a-{who}", {"amount": 1, "why": "x"}, lambda state: {"result": "allowed"})

        print("Actions, with 20,000 customers\n  one by one   ", timed(credit))
        began, many = time.perf_counter(), 4000
        with concurrent.futures.ThreadPoolExecutor(10) as pool:
            list(pool.map(credit, range(1000, 1000 + many)))
        print(f"  ten at once    {many / (time.perf_counter() - began):,.0f} per second")
    finally:
        clear(db, space)
        db.close()


if __name__ == "__main__":
    main()
