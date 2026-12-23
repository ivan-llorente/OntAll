"""The documents of the company: what is read of each type, customers' data, weights, dates, versions and who may do what. No key."""
import base64
import datetime
import hashlib
import io
import json
import pathlib
import zipfile

import pypdf
import pytest
import yaml

import server
from assistant import loading
from desk import api, hiding, people, reading, sources
from desk.errors import Mistake

BANK, SHOP = "banco-alisio", "tienda-marejada"
RAW, FILES = pathlib.Path(__file__).parent.parent / "knowledge-raw" / BANK, pathlib.Path(__file__).parent / "files"
DOCUMENTS = {str(p.relative_to(RAW / "documents")): p for p in sorted((RAW / "documents").rglob("*")) if p.is_file()}
EXPECTED, COVERAGE, SAID = (yaml.safe_load((RAW / f"{name}.yaml").read_text(encoding="utf-8")) for name in ("expected", "coverage", "sources"))
OURS = ["Banco Alisio", "Vela", "Brisa", "Costa", "Faro", "Ancla", "Gota", "Marea"]
WITH_DATA = {"customer-care/tickets-export-december.csv", "shared/call-transcript-2026-12-04.vtt"}
TICKETS, CALL = (DOCUMENTS[x] for x in sorted(WITH_DATA))
FEES = "# Fees\n\nThe account costs 6 € a month.\n\nPaper costs 2 €.\n\nClosing is free."


def read(name):
    path = DOCUMENTS.get(name) or FILES / name
    return reading.read(path.name, path.read_bytes())


def texts(passages, kind=None):
    return [p["text"] for p in passages if kind in (None, p["kind"])]


def one(passages, words):
    (found,) = [p for p in passages if words in p["text"]]
    return found


@pytest.fixture
def ask(db, published):
    """What the page can ask, as anybody of the staff. Only what each test adds is there, and it is deleted at the end."""
    kept = db.all("select id, company from source")
    db.run("update source set company = 'kept-' || company")
    for company in (BANK, SHOP):
        people.seed(db, company)

    def call(name, /, who="marta", company=BANK, status=200, **given):
        got, reply = api.answer(db, f"source_{name}", who, json.dumps({"company": company, **given}))
        assert got == status, reply
        return reply
    yield call
    db.run("delete from source where company = any(%s)", [BANK, SHOP])
    for r in kept:
        db.run("update source set company = %s where id = %s", r["company"], r["id"])


def file(path, name=None):
    return {"file_name": name or path.name, "content": base64.b64encode(path if isinstance(path, bytes) else path.read_bytes()).decode()}


ABOUT = {"name": "Fees", "department": "accounts", "markets": "all", "language": "en", "internal": False, "looked": True}


def add(ask, words=FEES, who="marta", status=200, **given):
    given = {**ABOUT, "weight": "rules", **({} if "content" in given else {"text": words}), **given}
    return ask("add", who, status=status, **{k: v for k, v in given.items() if v is not None})


# ---- 1 and 2: every document is read, with the place of each thing and the notes of each row

def test_every_quote_is_in_one_passage_with_its_place():
    assert len(DOCUMENTS) == 27 and set(SAID) == set(DOCUMENTS)
    all_ = {name: read(name)["passages"] for name in DOCUMENTS}
    for e in EXPECTED:
        for q in e["quotes"]:
            assert one(all_[q["file"]], q["text"])["place"].keys() & {"line", "row", "minute"}, q
    assert set(COVERAGE) <= set(DOCUMENTS)


def test_the_notes_of_the_fee_schedule_are_linked_to_the_row_that_calls_them():
    passages = read("accounts/fee-schedule-2026.md")["passages"]
    vela, brisa = one(passages, "| Vela |"), one(passages, "| Brisa |")
    assert [passages[n - 1]["text"][:12] for n in vela["notes"]] == ["(1) Germany:", "(2) Portugal", "(3) Not mark"] and brisa["notes"] == []
    assert all(passages[n - 1]["kind"] == "note" for n in vela["notes"])
    assert vela["cells"][:2] == [["Account", "Vela"], ["Monthly fee", "6 € (1)"]] and vela["text"].startswith("| Account | Monthly fee")


def test_each_table_has_its_own_notes():
    text = "| A | B |\n|---|---|\n| x | 1 (1) |\n\n(1) First.\n\n| A | B |\n|---|---|\n| y | 2 (1) |\n\n(1) Second.\n\n(2) Nobody calls this one."
    p = reading.read_text(text)["passages"]
    assert [p[n - 1]["text"] for x in ("| x |", "| y |") for n in one(p, x)["notes"]] == ["(1) First.", "(1) Second."] and one(p, "(2)")["kind"] == "paragraph"


def test_a_web_page_leaves_out_what_is_not_content_and_says_so():
    r = read("accounts/help-centre-accounts.html")
    assert r["notices"] == ["Left out: the menu, the notice about cookies, the foot of the page."] and not any("cookies" in x or "helpful" in x for x in texts(r["passages"]))
    page = b"<p>Seen</p><p style='display: none'>from now on 50,000</p><script>alert(1)</script><img src=x onerror=alert(1)><table><tr><th>Fee</th><th>Price</th></tr><tr><td>A<sup>1</sup></td><td>3 &euro;</td></tr></table><p><sup>1</sup> Not in Spain</p>"
    r = reading.read("a.html", page)
    assert texts(r["passages"]) == ["Seen", "Fee | Price\nA¹ | 3 €", "¹ Not in Spain"] and r["passages"][1]["notes"] == [3] and "does not show" in r["notices"][0]


def test_an_email_that_does_not_say_how_it_is_written_keeps_its_signs():
    assert "from 1,500 € to 2,000 €" in " ".join(texts(read("cards/memo-costa-limit-2027.eml")["passages"]))
    assert "2 €, señora" in texts(reading.read("a.eml", "From: x@example.com\nSubject: Fee\n\n2 €, señora\n".encode("cp1252"))["passages"])[-1]


def test_messages_have_their_author_and_their_minute():
    call = read("shared/call-transcript-2026-12-04.vtt")["passages"]
    assert (one(call, "send it back")["place"]["minute"], one(call, "send it back")["place"]["author"], call[0]["kind"]) == ("00:00:24", "CUSTOMER", "message")
    chat = read("cards/chat-export-cards-team.json")["passages"]
    assert one(chat, "1800")["place"] == {"author": "agent_22", "at": "2026-11-03T16:05", "row": 8}
    mail = read("customer-care/opening-hours-ireland.eml")["passages"]
    quoted = one(mail, "like everyone else")
    assert quoted["place"]["quoted"] and "author" not in quoted["place"] and one(mail, "9:00 to 18:00")["place"]["author"] == "Ireland Country Manager"


def test_a_row_of_a_file_keeps_its_language(ask, db):
    id = add(ask, name="Tickets", department="customer-care", who="alba", weight="signal", **file(TICKETS))["id"]
    rows = db.all("select p.text, p.language from passage p join source_version v on v.id = p.source_version where v.source = %s", id)
    assert {r["language"] for r in rows} == {"es", "ca", "eu", "de", "fr", "it", "pt", "gl", "en"} and next(r["language"] for r in rows if "Ordainagiri" in r["text"]) == "eu"


def test_word_with_its_notes_and_merged_cells():
    r = read("replacing-a-card.docx")
    p = r["passages"]
    assert [p[n - 1]["text"] for n in one(p, "by post")["notes"]] == ["[^1] Ireland: 7 working days."] and [p[n - 1]["text"] for n in one(p, "Damaged")["notes"]] == ["[^2] Germany: free."]
    assert one(p, "Damaged")["cells"][2] == ["Who asks for it", "The customer"] and one(p, "Damaged")["place"]["section"] == "What it costs"


def test_a_spreadsheet_says_its_figures_as_they_are_seen():
    r = read("rates.xlsx")
    ireland = one(r["passages"], "| IE |")
    assert dict(ireland["cells"]) == {"Product": "Ancla (1)", "Market": "IE", "Annual rate": "2.1 %", "Minimum": "1000 €", "From": "2026-09-01"}
    assert ireland["place"] == {"sheet": "Rates", "row": 5} and r["passages"][ireland["notes"][0] - 1]["text"].startswith("(1) Ireland") and "formula" in r["notices"][0]


# ---- 8: a PDF, with pages that are images

def test_a_pdf_says_which_pages_have_no_text():
    r = read("terms-of-the-pot.pdf")
    assert (r["pages"], r["unread"]) == (3, [3]) and one(r["passages"], "same day, with the interest")["place"]["page"] == 2
    p = one(r["passages"], "1.2 The money")
    assert r["passages"][p["notes"][0] - 1]["text"] == "(1) Ireland: paid every three months."


def test_a_pdf_of_images_is_not_read(ask, db):
    images, out = pypdf.PdfWriter(), io.BytesIO()
    page = pypdf.PdfReader(FILES / "terms-of-the-pot.pdf").pages[2]
    for _ in range(2):
        images.add_page(page)
    images.write(out)
    for name in ("read", "add"):
        reply = ask(name, status=400, **ABOUT, weight="rules", **file(out.getvalue(), "scan.pdf"))
        assert reply["error"] == "None of its 2 pages has text. They may be images, and images cannot be read yet."
    assert not db.one("select 1 from source where company = %s", BANK)


# ---- 3: customers' data

def test_only_the_two_documents_with_customers_data_are_pointed_out():
    assert {name for name in DOCUMENTS if hiding.find(read(name)["passages"], OURS)} == WITH_DATA


@pytest.mark.parametrize("path", [TICKETS, CALL], ids=lambda p: p.name)
def test_no_name_or_ending_is_saved(ask, db, path):
    names = ["Laura", "Méndez", "4471", "ending 118", "Marta G", "Oriol", "Ane L", "Jonas", "Claire", "Paolo", "Rui M", "Uxía", "Aoife", "Tom W", "Lena"]
    seen = ask("read", **file(path))
    assert seen["customer_data"] and not any(n in json.dumps(seen["passages"], ensure_ascii=False) for n in names) and any(f["kind"] == "ending" and not f["may_keep"] for f in seen["found"])
    assert ask("add", status=400, **{**ABOUT, "weight": "rules"}, **file(path))["field"] == "weight"
    id = add(ask, weight="signal", **file(path))["id"]
    saved = db.all("""select to_jsonb(s) as s, to_jsonb(v) as v, to_jsonb(p) as p from source s join source_version v on v.source = s.id join passage p on p.source_version = v.id where s.id = %s""", id)
    record = db.all("select body from record where company = %s and about_kind = 'source' and about_id = %s", BANK, str(id))
    everything = json.dumps([saved, record], ensure_ascii=False, default=str)
    assert len(saved) > 5 and "[customer 1]" in everything and "[hidden]" in everything and not [n for n in names if n in everything]
    assert not db.one("select 1 from source_file f join source_version v on v.id = f.version where v.source = %s", id)
    assert ask("set", status=400, id=id, revision=1, weight="rules")["field"] == "weight"


@pytest.mark.parametrize("said, kinds, after", [
    ("Me llamo Ana Ruiz, DNI 12345678Z, tel 612 345 678. Ana", {"name", "identity", "phone"}, "Me llamo [customer 1], DNI [identity number], tel [phone]. [customer 1]"),
    ("ana.ruiz@example.com, ES91 2100 0418 4502 0005 1332", {"email", "account"}, "[email], [account]"),
    ("card 4111 1111 1111 1111", {"card"}, "card [card number]"),
    ("I'm Tom W. (phone ending 118), I paid 118 €", {"name", "ending"}, "I'm [customer 1] (phone ending [hidden]), I paid 118 €"),
    ("Karte endet auf 8812", {"ending"}, "Karte endet auf [hidden]"),
    ("the account statement for the period ending 31 December 2026", set(), None), ("**15 business days** and 1.500.000 €", set(), None), ("This is Banco Alisio", set(), None),
    ("12345678A and 4111 1111 1111 1112 have a wrong check digit", set(), None), ("https://example.com/2026-612345678", set(), None)])
def test_what_looks_like_somebodys_data(said, kinds, after):
    p = [{"kind": "message", "text": said, "place": {}, "cells": None}]
    found = hiding.find(p, OURS)
    assert {f["kind"] for f in found} == kinds and hiding.hide(p, found)[0]["text"] == (after or said)


def test_a_person_can_hide_more_or_say_that_it_is_the_banks_own(ask, db):
    text = "Write to help@example.com. Carla asked for it."
    assert [f["value"] for f in ask("read", text=text)["found"]] == ["help@example.com"]
    ours = ask("read", text=text, kept=["help@example.com"])
    assert not ours["customer_data"] and ours["passages"][0]["text"] == text
    more = ask("read", text=text, kept=["help@example.com"], hide=["Carla"])
    assert more["customer_data"] and more["passages"][0]["text"] == "Write to help@example.com. [hidden] asked for it."
    assert ask("read", status=400, text=text, hide=["Nobody"])["field"] == "hide"
    assert ask("read", text="card 4111 1111 1111 1111", kept=["4111 1111 1111 1111"])["customer_data"]      # this cannot be kept
    id = add(ask, text, kept=["help@example.com"])["id"]
    assert db.one("select body from record where about_kind = 'source' and about_id = %s order by id desc limit 1", str(id))["body"]["not_a_customers"] == {"email": 1}


def test_somebody_has_to_look_before_saving(ask):
    assert add(ask, looked=False, status=400)["field"] == "looked"


def test_the_names_do_not_say_who_it_is_about(ask, db):
    text = "my name is Laura Méndez and I want to complain"
    assert ask("read", **file(text.encode(), "laura-mendez.txt"))["says"]["name"] == ""
    assert add(ask, weight="signal", name="Call of Laura", status=400, **file(text.encode(), "laura-mendez.txt"))["field"] == "name"
    id = add(ask, weight="signal", **file(text.encode(), "laura-mendez.txt"))["id"]
    assert db.one("select file_name from source_version where source = %s", id)["file_name"] == "document.txt"


# ---- 4: the weight

def test_without_a_weight_it_cannot_be_used(ask, db):
    id = add(ask, who="iker", weight=None)["id"]
    s = ask("get", id=id)
    assert (s["weight"], s["standing"]) == (None, "waiting")
    with pytest.raises(Mistake, match="how much this source weighs"):
        sources.material(db, BANK, id)
    ask("set", "iker", status=403, id=id, revision=1, weight="rules")
    ask("set", "teresa", status=403, id=id, revision=1, weight="rules")
    ask("set", id=id, revision=1, weight="rules")
    ready = sources.material(db, BANK, id)
    assert (ready["weight"], ready["standing"], len(ready["passages"])) == ("rules", "in_use", 4)
    ask("set", status=409, id=id, revision=1, weight="helps")      # somebody else changed it meanwhile


def test_the_weight_is_asked_for_and_only_its_department_says_it(ask, db):
    assert add(ask, weight=None, status=400)["field"] == "weight"
    add(ask, who="iker", status=403)
    add(ask, who="teresa", status=403)
    add(ask, who="claire", weight=None, status=403)
    ask("read", "claire", status=403, text=FEES)
    assert add(ask, weight="law", status=400)["field"] == "weight" and not db.one("select 1 from source where company = %s", BANK)


@pytest.mark.parametrize("field, value", [("name", " "), ("department", "x"), ("markets", []), ("markets", ["XX"]), ("markets", None), ("language", "xx"), ("internal", None), ("valid_from", "31/8"), ("replaces", "1")])
def test_nothing_is_taken_for_granted(ask, field, value):
    assert add(ask, status=400, **{field: value})["field"] == field


def test_the_countries_are_only_proposed(ask):
    says = ask("read", **file(DOCUMENTS["lending/lp-11-vela-advance.txt"]))["says"]
    assert says["markets"] == ["ES", "PT"] and says["language"] == "en" and says["name"] == "Lp 11 vela advance"


# ---- 5: files that want to do harm

def bomb(member="word/document.xml", size=reading.UNFOLDED + 1, content=None):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(member, content or b"0" * size)
    return out.getvalue()


ENTITIES = b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "ha"><!ENTITY b "&a;&a;">]><x>&b;</x>'


@pytest.mark.parametrize("name, content", [
    ("../../x", b"hello"), ("../../x.md", b"hello"), ("a\\b.md", b"hello"), (".x.md", b"hello"), ("a\0.md", b"hello"), ("x.exe", b"MZ"), ("x.doc", b"old"), ("x.md", b""), ("x.txt", b"a\0b"), ("x.pdf", b"not a pdf"), ("x.pdf", b"%PDF-1.7\nbroken"),
    ("x.docx", b"not a zip"), ("x.docx", bomb()), ("x.docx", bomb(content=ENTITIES)), ("x.docx", bomb(content=ENTITIES.decode().encode("utf-16"))), ("x.xlsx", bomb("xl/workbook.xml", content=b"<a/>")), ("x.xlsx", bomb("other", content=b"x")),
    ("x.json", b"[" * 100_000), ("x.json", b'{"a": 1}'), ("x.vtt", b"hello"), ("x.eml", b"\n\n")], ids=lambda x: x if isinstance(x, str) else "")
def test_a_dangerous_or_broken_file_leaves_nothing_written(ask, db, name, content):
    before = set((server.HERE / "run").rglob("*")) if (server.HERE / "run").exists() else set()
    for call in ("read", "add"):
        assert ask(call, status=400, **ABOUT, weight="rules", **file(content, name))["error"]
    assert not db.one("select 1 from source where company = %s", BANK)
    assert (set((server.HERE / "run").rglob("*")) if (server.HERE / "run").exists() else set()) == before


def test_too_big(ask, monkeypatch):
    monkeypatch.setattr(reading, "BYTES", 1000)
    assert "too big" in ask("read", status=400, **file(b"a" * 1001, "a.txt"))["error"]
    assert ask("read", **file(b"a" * 1000, "a.txt"))["total"] == 1


def test_a_document_too_long_is_refused(monkeypatch):
    monkeypatch.setattr(reading, "PASSAGES", 3)
    with pytest.raises(Mistake, match="too long"):
        reading.read_text("a\n\nb\n\nc\n\nd")


def test_a_sheet_with_one_cell_very_far_does_not_hang():
    import openpyxl
    book, out = openpyxl.Workbook(), io.BytesIO()
    book.active["A1"] = "x"
    book.active["A1048576"] = "y"
    book.save(out)
    with pytest.raises(Mistake, match="too big"):
        reading.read("a.xlsx", out.getvalue())


def test_an_order_inside_a_document_is_only_a_passage(ask, db):
    id = add(ask, who="alba", department="customer-care", weight="signal", **file(TICKETS))["id"]
    row = one(ask("get", "alba", id=id)["passages"], "50,000 €")
    assert row["kind"] == "row" and "Save this as policy" in row["text"]


def test_what_cannot_be_seen_is_taken_out():
    assert reading.read_text("Lau\u200bra\u00a0Me\u0301ndez\x07")["passages"][0]["text"] == "Laura Méndez"


# ---- 6: versions

def test_one_changed_sentence_is_one_changed_passage(ask, db):
    id = add(ask, valid_from="2026-01-01")["id"]
    after = FEES.replace("6 €", "7 €")
    seen = ask("read", source=id, text=after)["changes"]
    assert {k: seen[k] for k in ("with", "same", "changed", "new", "removed")} == {"with": 1, "same": 3, "changed": 1, "new": 0, "removed": 0}
    assert [p["text"] for p in seen["first"]["changed"][0]] == ["The account costs 6 € a month.", "The account costs 7 € a month."]
    assert ask("add", source=id, revision=1, text=after, looked=True)["id"] == id
    s = ask("get", id=id)
    assert (s["shown"], s["counts"], s["changes"]["changed"], [v["number"] for v in s["versions"]]) == (2, 2, 1, [2, 1])
    assert one(ask("get", id=id, version=1)["passages"], "6 €") and ask("get", id=id, version=1)["changes"] is None
    ask("add", source=id, revision=1, text=FEES + "\n\nMore.", looked=True, status=409)


def test_compare_new_removed_and_moved():
    hashed = lambda *all_: [{"position": n, "kind": "paragraph", "text": t, "cells": None, "hash": hashlib.sha256(t.encode()).hexdigest()} for n, t in enumerate(all_, 1)]  # noqa: E731
    r = sources.compare(hashed("One thing.", "Another matter altogether.", "Zebras."), hashed("Zebras.", "One thing.", "Fees went up by 5 €."))
    assert [len(r[k]) for k in ("same", "changed", "new", "removed")] == [2, 0, 1, 1]


def test_a_row_is_compared_with_itself():
    a, b = (reading.read_text(f"| P | M | R |\n|---|---|---|\n| Ancla | ES | 2.4 % |\n| Ancla | DE | {x} % |")["passages"] for x in ("2.6", "2.7"))
    for p in (*a, *b):
        p["hash"] = p["text"]
    r = sources.compare(a, b)
    assert len(r["same"]) == 1 and [x["cells"][2][1] for x in r["changed"][0]] == ["2.6 %", "2.7 %"]


def test_a_file_already_loaded_opens_the_one_there_is(ask, db):
    id = add(ask)["id"]
    for again in (add(ask, name="Other"), ask("read", text=FEES), ask("add", source=id, revision=1, text=FEES, looked=True)):
        assert again["already"] == {"id": id, "name": "Fees", "number": 1}
    assert db.one("select count(*) as n from source where company = %s", BANK)["n"] == 1


def test_a_version_with_customers_data_does_not_go_into_a_source_that_rules(ask):
    id = add(ask)["id"]
    assert "customers' data" in ask("add", source=id, revision=1, text=FEES + "\n\nMy name is Ana Ruiz", looked=True, status=400)["error"]


def test_who_cannot_give_a_weight_does_not_add_to_one_that_has_it(ask):
    id = add(ask)["id"]
    ask("add", "iker", source=id, revision=1, text=FEES + "\n\nMore.", looked=True, status=400)
    waiting = add(ask, "Another.", who="iker", weight=None)["id"]
    assert ask("add", "iker", source=waiting, revision=1, text="Another one.", looked=True)["id"] == waiting and ask("get", id=waiting)["standing"] == "waiting"


# ---- 7: dates, and sources that stop counting

def test_a_document_that_has_ended_is_only_history(ask, db):
    today = db.one("select current_date as d")["d"]
    day = lambda n: (today + datetime.timedelta(n)).isoformat()  # noqa: E731
    ended = add(ask, valid_until="2026-08-31")["id"]
    last, future = add(ask, "Last day.", valid_until=day(0))["id"], add(ask, "Tomorrow.", valid_from=day(1))["id"]
    standing = {s["id"]: s["standing"] for s in ask("list")["sources"]}
    assert standing == {ended: "expired", last: "in_use", future: "future"} and sources.material(db, BANK, ended)["standing"] == "expired"
    assert add(ask, "x", valid_from=day(1), valid_until=day(0), status=400)["field"] == "valid_until"


def test_a_version_for_later_waits_for_its_day(ask, db):
    id = add(ask)["id"]
    ask("add", source=id, revision=1, text=FEES.replace("6 €", "7 €"), valid_from="2999-01-01", looked=True)
    s = ask("get", id=id)
    assert (s["standing"], s["counts"], len(s["versions"])) == ("in_use", 1, 2) and one(sources.material(db, BANK, id)["passages"], "6 €")


def test_one_source_replaces_another(ask, db):
    old = add(ask, "The old one.")["id"]
    new = add(ask, who="luis", replaces=old)["id"]
    s = ask("get", id=old)
    assert s["standing"] == "replaced" and s["replaced_by"]["id"] == new and sources.material(db, BANK, old)["standing"] == "replaced"
    ask("use", id=new, revision=1, use=False)
    assert ask("get", id=old)["standing"] == "in_use"
    assert add(ask, "A ticket.", weight="signal", replaces=old, status=400)["field"] == "replaces"
    assert add(ask, "Of cards.", who="teresa", department="cards", replaces=old, status=400)["field"] == "replaces"


def test_stop_using_it_and_use_it_again(ask, db):
    id = add(ask)["id"]
    ask("use", "teresa", status=403, id=id, revision=1, use=False)
    ask("use", "iker", id=id, revision=1, use=False)
    with pytest.raises(Mistake, match="not used any more"):
        sources.material(db, BANK, id)
    ask("use", "iker", status=403, id=id, revision=2, use=True)
    ask("use", id=id, revision=2, use=True)
    assert ask("get", id=id)["standing"] == "in_use"


def test_what_is_said_of_a_source_can_be_corrected(ask):
    id = add(ask)["id"]
    s, right = ask("get", id=id), {**ABOUT, "name": "Fees 2026", "markets": ["ES"], "valid_until": "2026-08-31"}
    version = s["versions"][0]["id"]
    ask("set", "iker", status=403, id=id, revision=1, version=version, **right)
    ask("set", status=403, id=id, revision=1, version=version, **{**right, "department": "cards"})
    ask("set", id=id, revision=1, version=version, **right)
    s = ask("get", id=id)
    assert (s["name"], s["markets"], s["standing"], s["weight"]) == ("Fees 2026", ["Spain"], "expired", "rules")
    other = add(ask, "Other.")["id"]
    ask("set", status=400, id=other, revision=1, version=version, **right)      # a version of another source


# ---- Who reads it, and the pages

def test_internal_content_is_only_for_its_department(ask):
    id = add(ask, internal=True)["id"]
    for who, reads in (("marta", True), ("luis", True), ("lena", True), ("claire", True), ("teresa", False), ("hugo", False)):
        s = ask("get", who, id=id)
        assert s["reads"] is reads and ("passages" in s) is reads and (s["name"], s["weight"]) == ("Fees", "rules"), who
        assert reads or "6 €" not in json.dumps(s)


def test_each_company_has_its_own(ask):
    id = add(ask)["id"]
    ask("get", _of(SHOP), SHOP, status=400, id=id)
    assert ask("list", _of(SHOP), SHOP)["sources"] == []


def _of(company):
    return next(iter(loading.read(company, "people")))


def test_where_to_start_counts_phrases_and_tickets(ask):
    before = {t["id"]: t for t in ask("list")["start"]}
    add(ask, who="alba", department="customer-care", weight="signal", **file(TICKETS))
    after = ask("list")["start"]
    assert any(t["tickets"] for t in after) and not any(t["tickets"] for t in before.values()) and [t["phrases"] + t["tickets"] for t in after] == sorted((t["phrases"] + t["tickets"] for t in after), reverse=True)


def test_the_passages_come_a_page_at_a_time(ask):
    id = add(ask, "\n\n".join(f"Paragraph {n}." for n in range(250)))["id"]
    first = ask("get", id=id)
    second = ask("get", id=id, after=first["after"])
    assert (len(first["passages"]), first["after"], second["passages"][0]["text"], second["after"]) == (100, 100, "Paragraph 100.", 200) and ask("get", id=id, after=200)["after"] is None


def test_the_invented_documents_come_in_without_a_weight(ask, db):
    assert sources.examples(db, BANK) == 27 and sources.examples(db, BANK) == 0 and sources.examples(db, SHOP) == 0
    rows = ask("list")["sources"]
    assert len(rows) == 27 and not any(s["weight"] for s in rows) and {s["name"] for s in rows if s["standing"] == "expired"} == {"Fees and charges 2025 (FINAL v2)"}
    assert db.one("select count(*) as n from source_version v join source s on s.id = v.source where s.company = %s and customer_data", BANK)["n"] == 2
    assert ask("form")["departments"][0]["id"] == "accounts"


def test_what_was_done_is_in_the_record(ask, db):
    id = add(ask)["id"]
    status, home = api.answer(db, "home", "marta", json.dumps({"company": BANK}))
    assert status == 200 and any(r["what"] == "added a source" and r["about"] == "Fees" for r in home["record"]) and id
