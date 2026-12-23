"""How far does it go? Fills the database with invented topics and measures what the assistant asks of it. No model, no cost.
Usage: python measure.py [articles ...]      for example: python measure.py 10000 100000
It deletes what it creates. The texts are random words: this measures speed, not whether the model picks the right topic."""
import concurrent.futures
import random
import statistics
import sys
import time
import uuid

from assistant.db import Database, as_jsonb
from assistant.guard import Session
from assistant.knowledge import Company
from assistant.loading import clear, seed
from assistant.systems import Systems
from desk import content, drafts, suggesting
from desk.people import Person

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


def main():
    db = Database()
    db.prepare()
    base, rng = Company(db, COMPANY).release, random.Random(1)
    for articles in [int(a) for a in sys.argv[1:]] or [10_000, 100_000]:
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
