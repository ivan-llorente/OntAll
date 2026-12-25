"""What the web asks for: the calls of its pages and the files of the documentation. Usage: uv run python server.py [port]
The web is another program, in web/. This one keeps no conversation in memory: they are all in the database."""
import functools
import json
import os
import pathlib
import re
import sys
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import psycopg

import diagnosis
import docs
import evaluate
import experiments
import failures
import items
from assistant import checking, front, tracing
from assistant.agents import provider
from assistant.chat import SAME, Conversation, start
from assistant.db import URL, Database
from assistant.knowledge import Company
from assistant.loading import about, companies, seed
from assistant.noticing import notice
from assistant.settings import setting
from assistant.systems import Systems
from desk import api as desk
from desk import access, finding, people, portal, reserved, runs, scheduled, sign_on, signals, suggestions
from desk.errors import NotAllowed

HERE = pathlib.Path(__file__).parent
WEB = "http://localhost:3000"     # where the web is, to say it to whoever opens the address of this program in a browser
KINDS = {".md": "text/markdown", ".png": "image/png"}
BIGGEST = 30_000_000     # bytes of what a page sends: a document of 20 MB, as it travels
OF_THE_PORTAL = {"portal/demand": portal.demand, "portal/demands": portal.demands, "portal/saying": portal.saying}     # POST /api/<name> for its other web, that brings a key of its own
CALLS = ("info", "customer", "start", "message", "answer", "news", "reset", "tests", "test_run", "test_stop", "test_report")     # POST /api/<name>, apart from those of the customer's chat and of the staff


class App:
    def __init__(self, db=None, make_model=None, notice=notice, entry=None, other=None):
        self.db, self.make_model, self.notice, self.entry = db or Database(), make_model, notice, entry or sign_on.SignOn()
        self.other = other or portal.Portal()      # the other web of the portal
        self.db.prepare()
        self.company = functools.lru_cache(maxsize=50)(functools.partial(Company, self.db))    # by release: a release never changes
        self.run = None     # the tests that are running, or the last ones

    def systems(self, company):
        row = self.db.one("select id from release where company = %s and active", company)
        if not row:
            raise ValueError(f"{company} is not loaded. Run: uv run python load.py")
        return Systems(self.db, self.company(company, row["id"]))

    def may(self, name, given, id):
        """The test bench and the experiments show what is not published and cost money, so whoever asks needs a permission in that company."""
        if name == "test_stop":
            company = self.run and self.run.company.folder
        elif name == "test_report":
            company = (self.db.one("select company from experiment where id = %s", given["id"]) or {}).get("company")
        elif name in ("message", "answer", "news"):      # of a conversation: that of an experiment has a space of its own
            company = (self.db.one("select r.company from conversation c join release r on r.id = c.release where c.id = %s", given["id"]) or {}).get("company")
        else:
            company = given["company"]
        who = company and people.person(self.db, company, id)
        if company and not (who and people.may(who, "read")):
            raise NotAllowed(people.NO)

    def info(self, _, person=None):
        """The companies, and which model answers. The customers to test with, only for whoever may test."""
        result = {}
        for row in self.db.all("select company from release where active and company not like '%%~check' order by company"):
            systems = self.systems(row["company"])
            c, markets = systems.company, systems.company.info["markets"]
            who = people.person(self.db, row["company"], person) if person else None
            if not who or people.only_reads(who):
                result[row["company"]] = {"name": c.info["name"], "customers": {}, "examples": {}, "tests": {}}
                continue
            result[row["company"]] = {
                "name": c.info["name"],
                "customers": {k: {"name": x["name"], "market": markets[x["market"]]["name"]} for k, x in systems.customers().items()},
                "examples": about(row["company"]).get("examples", {}),
                "tests": self.sets(row["company"])}
        if not result:
            raise ValueError("Nothing is loaded. Run: uv run python load.py")
        return {"companies": result, "model": provider()}

    def start(self, given):
        key = start(self.systems(given["company"]), given.get("customer"), test=True)      # the test bench
        return {"id": key, "verification": self.db.one("select session->>'verification' as v from conversation where id = %s", key)["v"]}

    def turn(self, given, language=SAME):
        return Conversation(self.db, given["id"], self.make_model() if self.make_model else None, self.company, self.notice, language)

    def message(self, given):
        with self.turn(given) as chat:
            return chat.send(str(given["text"])[:4000])

    def answer(self, given):
        with self.turn(given) as chat:
            return chat.answer(given.get("yes") is True, given.get("failed") is True, given.get("silent") is True, given.get("change"), given.get("system"))

    def news(self, given):
        """What was known later about a change that nobody confirmed."""
        return checking.news(self.db, str(given["id"]), given.get("after"))

    def customer(self, given):
        """What the assistant can see of a customer right now."""
        systems = self.systems(given["company"])
        market = systems.customers()[given["customer"]]["market"]
        return systems.company.customer_data(systems.customer_things(given["customer"]), market, "customer")

    def sets(self, company):
        kinds = [kind for kind, *_ in evaluate.everything(self.db, company)] if company in companies() else []
        return {kind: kinds.count(kind) for kind in dict.fromkeys(kinds)}

    def tests(self, given):
        """The history, newest first, which one is running, and what can be tested: the releases, first the published one, and the models, first that of the chat."""
        releases = self.db.all("select id, note, loaded, active, activated from release where company = %s order by active desc, id desc", given["company"])
        runs = experiments.history(self.db, given["company"])
        return {"releases": releases, "models": evaluate.choices(runs), "runs": runs, "repeat": setting(self.db, given["company"], "tests.repeat_failure"), "running": self.run.id if self.run and not self.run.finished else None}

    def test_run(self, given):
        """Starts tests with the real model. `again` is an earlier one: only what did not pass in it. `release` says with which cards, and `model` with which model.
        `repeat`: whether what fails is asked again, to know if it always does."""
        self.run = runs.begin(lambda: evaluate.Evaluation(self.db, given["company"], given.get("only"), given.get("limit"), given.get("again"), note=str(given.get("note") or "")[:200],
                                                          release=given.get("release"), model=given.get("model"), repeat=given.get("repeat") is not False))
        return {"id": self.run.id}

    def test_stop(self, _):
        if self.run:
            self.run.stopped = True     # those already talking finish
        return {}

    def test_report(self, given, person=None):
        """An experiment with its replies. `person`: who asks for it, because not everybody may read the reserved questions."""
        running = bool(self.run and self.run.id == given["id"] and not self.run.finished)     # asked first: if it ends meanwhile, the page asks again
        report = experiments.report(self.db, given["id"])
        report = reserved.masked(self.db, report, people.person(self.db, report["company"], person) if person else None)
        return {**report, "running": running, "topics": items.coverage(self.db, report["company"], report["release"]), "names": self.names(report["company"]), "failures": failures.shown(self.db, report), "broke": None if running else diagnosis.summary(self.db, report)}

    def names(self, company):
        """How countries and languages are called. Nothing if the company has no published cards: the page then shows their codes."""
        published = self.db.one("select 1 from release where company = %s and active", company)
        return desk.names_in(self.db, company) if published else {"markets": {}, "languages": {}}

    def reset(self, given):
        if given["company"] in companies():
            seed(self.db, given["company"])
        return {}


class Handler(BaseHTTPRequestHandler):
    app = None

    def log_message(self, *_):
        pass

    def reply(self, status, body, kind="application/json"):
        body = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False, default=str).encode()
        self.send_response(status)
        self.send_header("Content-Type", f"{kind}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def local(self):   # other web pages open in the same browser must not be able to use this server
        return self.headers.get("Host", "").rsplit(":", 1)[0] in ("127.0.0.1", "localhost")

    def who(self):
        """Who asks: their id and their name. None, once it has been answered that nobody gets in."""
        try:
            found = self.app.entry.who(self.headers.get("Authorization"))
        except sign_on.Closed:
            traceback.print_exc()
            self.close_connection = True      # what came with it is not read
            self.reply(503, {"error": "The company's sign-on does not answer. Try again in a moment."})
            return None
        if not found:
            self.close_connection = True
            self.reply(401, {"error": "Sign in to go on."})
        return found

    def do_GET(self):
        path = self.path.partition("?")[0]
        if self.local() and path.startswith("/docs/"):
            return self.documentation(path.removeprefix("/docs/")) if self.who() else None
        self.reply(404, {"error": f"This is what the web asks for its data. The web is at {WEB}, and it is started in the folder web with: npm run dev"} if self.local() and not path.startswith("/api/") else {"error": "not found"})

    def documentation(self, name):
        """The files of docs/ that How it works shows; index.json, what there is in them; and the tour, that is not with them because it is also opened by itself."""
        if name == "index.json":
            return self.reply(200, docs.index())
        if name == "tour.html":
            return self.reply(200, (HERE / "how-it-works.html").read_bytes(), "text/html")
        file = docs.FOLDER / name
        if not re.fullmatch(r"([a-z]+/)?[a-z0-9-]+\.(md|png)", name) or not file.is_file():
            return self.reply(404, {"error": "not found"})
        self.reply(200, file.read_bytes(), KINDS[file.suffix])

    def do_POST(self):
        name = self.path.removeprefix("/api/")
        if not self.local() or self.headers.get("Content-Type") != "application/json":
            return self.reply(403, {"error": "not allowed"})
        if int(self.headers.get("Content-Length", 0)) > BIGGEST:
            self.close_connection = True      # it is not read
            return self.reply(413, {"error": "This is too big: 20 MB at most."})
        if name.startswith("chat/"):
            return self.reply(*front.answer(self.app, name.removeprefix("chat/"), self.rfile.read(int(self.headers.get("Content-Length", 0)))))
        if name in OF_THE_PORTAL:
            who = self.app.other.who(self.headers.get("Authorization"))
            body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
            return self.reply(*OF_THE_PORTAL[name](self.app.db, who, body)) if who else self.reply(401, {"error": "This is only for the other web of the portal."})
        who = self.who()      # the customer's chat is above: customers do not work here
        if not who:
            return None
        id, called = who
        if name.startswith("desk/"):
            body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
            return self.reply(*desk.answer(self.app.db, name.removeprefix("desk/"), id, body, called))
        if name not in CALLS:
            return self.reply(404, {"error": "not found"})
        try:
            given = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or "{}")
            if name != "info":
                self.app.may(name, given, id)
            self.reply(200, getattr(self.app, name)(given, id) if name in ("info", "test_report") else getattr(self.app, name)(given))
        except NotAllowed as error:
            self.reply(error.status, {"error": people.refused(self.app.db, given.get("company"), id, str(error))})
        except Exception as error:   # shown in the page: this is a tool for whoever is testing
            traceback.print_exc()
            self.reply(500, {"error": f"{type(error).__name__}: {error}"})


def serve(app, port):
    Handler.app = app
    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    p = provider()
    print(f"Model: {p['provider']} {p['model']}" + ("" if p["ready"] else f"  ({p['key']} is not set: the page opens, but nobody will answer)"))
    print("Checking the database, and updating it if needed...", flush=True)
    try:
        psycopg.connect(os.environ.get("DATABASE_URL") or URL, connect_timeout=5).close()      # once, before the pool, which would try for a long time
    except psycopg.OperationalError as error:
        sys.exit(f"The database does not answer. Start it with: docker compose up -d --wait\n({str(error).strip()})")
    app = App()
    evaluate.bring_in(app.db)
    for company in companies():     # databases from before have no people or no tests
        people.seed(app.db, company)
        items.seed(app.db, company)
        finding.questions(app.db, company)      # after the tests, because their questions are also phrases
        if app.db.one("select 1 from release where company = %s and active", company):
            suggestions.later(app.db, company)      # if they are not there yet
    scheduled.begin(app.db)     # what was signed for a day is published on it
    access.begin(app.db)        # the reviews of the permissions, and what nobody has answered in them
    tracing.begin(app.db)       # what was promised, and what has been kept long enough
    signals.begin(app.db)       # what is seen in the conversations, every hour
    checking.begin(app.db, app.company)     # it goes on with whatever another server left without confirming
    web = serve(app, port)      # from here on it takes what arrives, so the address is only said now
    print(f"Ready at http://localhost:{port}. Now the web, in another terminal: cd web && npm run dev. Then open {WEB}", flush=True)
    try:
        web.serve_forever()
    except KeyboardInterrupt:
        app.test_stop({})
        runs.stop()
