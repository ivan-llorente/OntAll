"""What the web asks of the program in Python, and that every page of the menu exists in it. No key. The web has tests of its own, in web/."""
import http.client
import threading

import pytest

import explain
import server
from desk import api


@pytest.fixture(scope="module")
def get(db, named):
    web = server.serve(server.App(db, entry=named), 0)
    threading.Thread(target=web.serve_forever, daemon=True).start()

    def one(path, host=None, person="jon"):
        c = http.client.HTTPConnection("localhost", web.server_address[1])
        c.request("GET", path, headers={**({"Host": host} if host else {}), **({"Authorization": f"Bearer {person}"} if person else {})})
        r = c.getresponse()
        return r.status, r.headers.get("Location") or r.headers["Content-Type"].split(";")[0], r.read().decode()
    yield one
    web.shutdown()
    web.server_close()


def test_it_only_gives_what_the_web_asks_for(get):
    for path in ("/", "/inbox", "/static/style.css", "/server.py"):
        status, kind, text = get(path)
        assert (status, kind) == (404, "application/json") and server.WEB in text, path      # whoever opens it in a browser reads where the web is
    assert get("/docs/index.json", host="example.com")[0] == get("/", host="example.com")[0] == 404
    assert server.WEB not in get("/", host="example.com")[2]


def test_every_page_of_the_menu_is_in_the_web():
    web = server.HERE / "web"
    folders = {f.name for f in (web / "app/(staff)").iterdir() if f.is_dir()}
    for name in {*api.READY, *api.INSIDE, "profile"}:
        assert name in folders, f"{name} has no folder in web/app/(staff)"


def test_how_it_works_alone_looks_like_the_web():
    """If this fails, web/style.css has changed: run `uv run python explain.py`."""
    assert explain.embedded("shared") == explain.STYLE.read_text(encoding="utf-8")


def test_the_documentation(get):
    status, kind, text = get("/docs/screens/inbox.md")
    assert status == 200 and "text/markdown" in kind and "## In short" in text
    assert "screens/inbox" in get("/docs/index.json")[2] and "The model talks." in get("/docs/tour.html")[2]
    for path in ("/docs/../server.py", "/docs/..%2fserver.py", "/docs/pending.yaml", "/docs/screens/nothing.md", "/docs/screens/../../README.md", "/docs/"):
        assert get(path)[0] == 404, path


def test_the_documentation_is_only_for_who_works_here(get):
    for path in ("/docs/index.json", "/docs/screens/inbox.md", "/docs/tour.html", "/docs/nothing.md"):
        status, _, text = get(path, person=None)
        assert status == 401 and "Sign in" in text, path


def test_the_product_has_one_name():
    pages = {name: (server.HERE / "web" / name).read_text(encoding="utf-8") for name in ("app/(staff)/overview/page.tsx", "frame/frame.tsx", "lib/desk.ts")}
    for name in ("app/(staff)/layout.tsx", "frame/screen.tsx"):      # the titles of the tabs take it from one place
        assert "webName(" in (server.HERE / "web" / name).read_text(encoding="utf-8")
    pages["tour"] = explain.PAGE.read_text(encoding="utf-8")
    assert '"Company knowledge" : "OntAll"' in pages["lib/desk.ts"] and "<span>OntAll</span>" in pages["frame/frame.tsx"]
    assert all("OntAll" in text and "Service assistant" not in text for text in pages.values())
