"""Local web page for the PoC. Usage: python server.py [port]
It keeps no conversation in memory: they are all in the database."""
import functools
import json
import pathlib
import sys
import threading
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import evaluate
from assistant.agents import provider
from assistant.chat import Conversation, start
from assistant.db import Database
from assistant.knowledge import Company
from assistant.loading import FOLDER, check, companies, seed
from assistant.noticing import notice
from assistant.systems import Systems

PAGES = {"/": "page.html", "/how-it-works": "how-it-works.html"}


class App:
    def __init__(self, db=None, make_model=None, notice=notice):
        self.db, self.make_model, self.notice = db or Database(), make_model, notice
        self.db.prepare()
        self.company = functools.lru_cache(maxsize=50)(functools.partial(Company, self.db))    # by release: a release never changes
        self.run, self.starting = None, threading.Lock()     # the tests that are running, or the last ones

    def systems(self, company):
        row = self.db.one("select id from release where company = %s and active", company)
        if not row:
            raise ValueError(f"{company} is not loaded. Run: python load.py")
        return Systems(self.db, self.company(company, row["id"]))

    def info(self, _):
        result, settings = {}, check.read(FOLDER / "settings.yaml")
        for row in self.db.all("select company from release where active order by company"):
            systems = self.systems(row["company"])
            c, markets = systems.company, systems.company.info["markets"]
            result[row["company"]] = {
                "name": c.info["name"],
                "customers": {k: {"name": x["name"], "market": markets[x["market"]]["name"]} for k, x in systems.customers().items()},
                "agents": {k: {"team": c.cards["department"][a["department"]]["name"], "market": markets[a["market"]]["name"]} for k, a in systems.agents().items()},
                "examples": settings.get(row["company"], {}).get("examples", {}),
                "tests": self.sets(row["company"])}
        if not result:
            raise ValueError("Nothing is loaded. Run: python load.py")
        return {"companies": result, "model": provider()}

    def cases(self, given):
        return self.systems(given["company"]).cases()

    def start(self, given):
        key = start(self.systems(given["company"]), given.get("customer"), given.get("agent"), given.get("case"))
        return {"id": key, "verification": self.db.one("select session->>'verification' as v from conversation where id = %s", key)["v"]}

    def turn(self, given):
        return Conversation(self.db, given["id"], self.make_model() if self.make_model else None, self.company, self.notice)

    def message(self, given):
        with self.turn(given) as chat:
            return chat.send(str(given["text"])[:4000])

    def answer(self, given):
        with self.turn(given) as chat:
            return chat.answer(given["yes"] is True, given.get("failed") is True)

    def customer(self, given):
        """What the assistant can see of a customer right now."""
        systems = self.systems(given["company"])
        market = systems.customers()[given["customer"]]["market"]
        return systems.company.customer_data(systems.customer_things(given["customer"]), market, "customer")

    def sets(self, company):
        kinds = [kind for kind, *_ in evaluate.everything(company)] if company in companies() else []
        return {kind: kinds.count(kind) for kind in dict.fromkeys(kinds)}

    def tests(self, given):
        """Earlier runs, newest first, and whether one is running."""
        runs = []
        for path in sorted(evaluate.RUN.glob("evaluation-*.json"), reverse=True)[:30]:
            try:
                r = json.loads(path.read_text(encoding="utf-8"))
            except ValueError:      # being written right now
                continue
            if r.get("company", "banco-alisio") == given["company"]:
                runs.append({"name": path.name, "model": r["model"], "good": r["good"], "done": len(r["results"]), "cost": r.get("cost")})
        return {"runs": runs, "running": self.run.path.name if self.run and not self.run.finished else None}

    def test_run(self, given):
        """Starts tests with the real model. `again` is an earlier run: only what failed in it."""
        with self.starting:
            if self.run and not self.run.finished:
                raise ValueError("Some tests are already running")
            again = {(r["kind"], r["language"], r["asked"]) for r in self.report(given["again"])["results"] if r["problems"]} if given.get("again") else None
            self.run = evaluate.Evaluation(self.db, given["company"], given.get("only"), given.get("limit"), again)
            threading.Thread(target=self.run.run, daemon=True).start()
        return {"name": self.run.path.name}

    def test_stop(self, _):
        if self.run:
            self.run.stopped = True     # those already talking finish
        return {}

    def report(self, name):
        if self.run and self.run.path.name == name:
            return {**self.run.report(), "running": not self.run.finished}
        path = next((p for p in evaluate.RUN.glob("evaluation-*.json") if p.name == name), None)    # only a name from the folder, never a path
        if not path:
            raise ValueError("there is no such run")
        r = json.loads(path.read_text(encoding="utf-8"))
        return {"planned": len(r["results"]), "cost": evaluate.cost(r["model"], r.get("used", {})), **r, "running": False}

    def test_report(self, given):
        return self.report(given["name"])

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

    def do_GET(self):
        if self.path in PAGES and self.local():
            return self.reply(200, pathlib.Path(__file__).with_name(PAGES[self.path]).read_bytes(), "text/html")
        self.reply(404, {"error": "not found"})

    def do_POST(self):
        name = self.path.removeprefix("/api/")
        if not self.local() or self.headers.get("Content-Type") != "application/json":
            return self.reply(403, {"error": "not allowed"})
        if name not in ("info", "cases", "customer", "start", "message", "answer", "reset", "tests", "test_run", "test_stop", "test_report"):
            return self.reply(404, {"error": "not found"})
        try:
            given = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or "{}")
            self.reply(200, getattr(self.app, name)(given))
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
    print(f"Open http://localhost:{port}")
    app = App()
    try:
        serve(app, port).serve_forever()
    except KeyboardInterrupt:
        app.test_stop({})
