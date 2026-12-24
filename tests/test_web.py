"""The addresses of the web, those that changed and the files that the pages need. No key."""
import http.client
import re
import threading

import pytest

import explain
import server
from desk import api


@pytest.fixture(scope="module")
def get(db):
    web = server.serve(server.App(db), 0)
    threading.Thread(target=web.serve_forever, daemon=True).start()

    def one(path, host=None):
        c = http.client.HTTPConnection("localhost", web.server_address[1])
        c.request("GET", path, headers={"Host": host} if host else {})
        r = c.getresponse()
        return r.status, r.headers.get("Location") or r.headers["Content-Type"].split(";")[0], r.read().decode()
    yield one
    web.shutdown()
    web.server_close()


def test_every_page_is_the_same_frame(get):
    frame = (server.WEB / "index.html").read_text(encoding="utf-8")
    for path in (*(f"/{name}" for name in {*api.SECTIONS, *api.INSIDE} - {"reviews"}), "/", "/?company=tienda-marejada", "/profile", "/drafts/12?kind=article", "/reviews/12", "/bench/lucia", "/experiments/12?against=3", "/content/article/a.b?company=tienda-marejada", "/cases/"):
        assert get(path) == (200, "text/html", frame), path
    assert get("/nothing") == get("/evaluate.py") == (404, "text/html", frame)       # which says that there is no such page


@pytest.mark.parametrize("old, new", [
    ("/agent", "/cases"), ("/agent/", "/cases"), ("/console", "/profile"), ("/console?company=x", "/profile?company=x"),
    ("/console/content", "/content"), ("/console/content/topic/a.b?company=x&market=ES", "/content/topic/a.b?company=x&market=ES"), ("/how-it-works.html", "/how-it-works"), ("/reviews?company=x", "/inbox?company=x"),
    ("/console//example.com", "/example.com")])      # never to another site
def test_the_earlier_addresses_still_lead_to_their_page(get, old, new):
    assert get(old)[:2] == (302, new)


def test_the_files_of_the_web(get):
    assert get("/static/frame.js")[1] == "text/javascript" and get("/static/style.css")[1] == "text/css"
    assert "The model talks." in get("/static/how-it-works.html")[2]
    for path in ("/static/nothing.js", "/static/../server.py", "/static/server.py", "/static/", "/static/%2e%2e/explain.py"):
        assert get(path)[:2] == (404, "application/json"), path
    assert get("/chat", host="example.com")[0] == get("/static/frame.js", host="example.com")[0] == get("/", host="example.com")[0] == 404


def test_every_page_built_has_its_module_and_what_it_imports(get):
    for name in (*api.READY, *api.INSIDE, "profile", "home"):
        status, _, text = get(f"/static/{name}.js")
        assert status == 200 and "export async function show(" in text, name
        for file in re.findall(r'from "\./([a-z-]+\.js)"', text):
            assert get(f"/static/{file}")[0] == 200, file


def test_how_it_works_alone_looks_like_the_web():
    """If this fails, web/style.css has changed: run `uv run python explain.py`."""
    assert explain.embedded("shared") == explain.STYLE.read_text(encoding="utf-8")


def test_the_documentation(get):
    status, kind, text = get("/docs/screens/inbox.md")
    assert status == 200 and "text/markdown" in kind and "## In short" in text
    assert "screens/inbox" in get("/docs/index.json")[2]
    for path in ("/docs/../server.py", "/docs/..%2fserver.py", "/docs/pending.yaml", "/docs/screens/nothing.md", "/docs/screens/../../README.md", "/docs/"):
        assert get(path)[0] == 404, path


def test_the_product_has_one_name():
    pages = {name: (server.WEB / name).read_text(encoding="utf-8") for name in ("index.html", "frame.js", "home.js")}
    pages["tour"] = explain.PAGE.read_text(encoding="utf-8")
    assert "<title>OntAll</title>" in pages["index.html"] and "<span>OntAll</span>" in pages["index.html"]
    assert all("OntAll" in text and "Service assistant" not in text for text in pages.values())
