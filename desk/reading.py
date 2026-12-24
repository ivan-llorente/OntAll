"""From a file to passages: each paragraph, row, note or message, as it was written and with its place in the document.
Nothing in a file is run, nothing is fetched, and there are limits on what it may unfold to. Nothing is written here either."""
import csv
import email
import email.policy
import html
import html.parser
import io
import itertools
import json
import re
import time
import unicodedata
import zipfile

from .errors import Mistake

KINDS = {"pdf": "PDF", "docx": "Word document", "html": "Web page", "md": "Markdown", "txt": "Text", "csv": "Table (CSV)", "xlsx": "Spreadsheet",
         "eml": "Email", "vtt": "Transcript", "json": "Messages (JSON)", "text": "Pasted text"}
SAME = {"htm": "html", "markdown": "md"}
BYTES, UNFOLDED, MEMBERS = 20_000_000, 100_000_000, 2_000       # of the file, and of what a DOCX or XLSX has inside
PASSAGES, LETTERS, LONGEST = 5_000, 3_000_000, 5_000            # in a document, and the letters of one passage
PAGES, PAGE_BYTES, SECONDS = 500, 5_000_000, 60                 # of a PDF
ROWS, COLUMNS = 50_000, 200                                     # of a sheet
DAMAGED = "This file could not be read. It may be damaged, or not be what its name says."


def read(file_name, content):
    """What a file says: {kind, title, passages, pages, unread, notices}. `unread` are the pages without text, and `notices` what was left out."""
    kind = kind_of(file_name)
    if len(content) > BYTES:
        raise Mistake("This file is too big: 20 MB at most.", "file")
    if not content.strip():
        raise Mistake("This file is empty.", "file")
    return _finished(kind, _guarded(READERS[kind], content))


def read_text(words):
    """The same for what somebody pastes."""
    if not isinstance(words, str) or not words.strip():
        raise Mistake("Paste some text first.", "text")
    if len(words) > LETTERS:
        raise Mistake("This text is too long.", "text")
    return _finished("text", _guarded(_text, words))


def kind_of(file_name):
    """The type, by the end of the name. The name is never used as a path; one that tries to be is refused all the same."""
    if not isinstance(file_name, str) or not 0 < len(file_name) <= 200 or re.search(r'[/\\:\x00-\x1f]|^\.', file_name):
        raise Mistake("The name of this file is not valid. Give it a simple one.", "file")
    end = file_name.rpartition(".")[2].lower() if "." in file_name else ""
    kind = SAME.get(end, end)
    if kind not in READERS:
        raise Mistake("This type of file cannot be read. These can: PDF, DOCX, HTML, Markdown, TXT, CSV, XLSX, EML, VTT and JSON.", "file")
    return kind


def _guarded(reader, content):
    out = Found()
    try:
        reader(out, content)
    except Mistake:
        raise
    except Exception as error:      # these come from strange files, inside each library
        raise Mistake(DAMAGED, "file") from error
    return out


class Found:
    """What a reader finds, in its order."""

    def __init__(self):
        self.passages, self.notices, self.unread, self.pages, self.title, self.section, self.letters = [], [], [], None, None, None, 0

    def add(self, kind, text, cells=None, **place):
        text = tidy(text)
        if not text:
            return
        self.letters += len(text)
        if len(self.passages) >= PASSAGES or self.letters > LETTERS:
            raise Mistake(f"This document is too long: {PASSAGES:,} passages at most. Load it in parts.", "file")
        if kind == "heading":
            self.section = text[:200]
            self.title = self.title or self.section
        elif self.section:
            place["section"] = self.section
        place = {k: tidy(v) if isinstance(v, str) else v for k, v in place.items() if v not in (None, "")}
        if cells:
            cells = [[tidy(h), tidy(v)] for h, v in cells]
        for part in [text] if kind == "row" else _pieces(text):
            self.passages.append({"kind": kind, "text": part, "place": place, "cells": cells, "notes": []})

    def row(self, headings, values, text=None, **place):
        """A row goes with its headings: without them a figure says nothing. `text`: as it was written, if it was."""
        headings, values = [str(h) for h in headings], [str(v) for v in values]
        if not any(v.strip() for v in values):
            return
        width = max(len(headings), len(values))
        cells = [[h, v] for h, v in itertools.zip_longest(headings, values, fillvalue="") if h.strip() or v.strip()]
        text = text or " | ".join(headings) + "\n" + " | ".join(values + [""] * (width - len(values)))
        self.add("row", text, cells, **place)


def tidy(text):
    """The same words, without what cannot be seen: it would hide a name from whoever looks for it, and the database does not take some of it."""
    text = unicodedata.normalize("NFC", str(text).replace("\r\n", "\n").replace("\r", "\n").replace("\t", " "))
    text = "".join(" " if unicodedata.category(x) == "Zs" else x for x in text if x == "\n" or unicodedata.category(x) not in ("Cc", "Cf", "Cs", "Cn"))
    return re.sub(r"\n\s*\n+", "\n", "\n".join(re.sub(" {2,}", " ", line).strip() for line in text.split("\n"))).strip()


def _pieces(text):
    """A text without paragraphs is cut at the end of a sentence."""
    while len(text) > LONGEST:
        cut = max(text.rfind(x, LONGEST // 2, LONGEST) for x in (". ", ".\n", "\n", "; ", " ")) + 1 or LONGEST
        yield text[:cut].strip()
        text = text[cut:].strip()
    if text:
        yield text


def _finished(kind, out):
    if out.pages and len(out.unread) == out.pages:
        raise Mistake(("Its only page has" if out.pages == 1 else f"None of its {out.pages} pages has") + " text. They may be images, and images cannot be read yet.", "file")
    if not out.passages:
        raise Mistake("There is no text in this document.", "file")
    for n, p in enumerate(out.passages, 1):
        p["position"] = n
    _link_notes(out.passages)
    return {"kind": kind, "title": out.title, "passages": out.passages, "pages": out.pages, "unread": out.unread, "notices": out.notices}


# ---- Notes: each one is linked from whatever calls it, because the exception of a country is often only there

MARK = r"\(\d{1,2}\)|\[\d{1,2}\]|\[\^[\w-]{1,20}\]|[⁰¹²³⁴⁵⁶⁷⁸⁹]{1,2}|[†‡]"
STARTS = re.compile(rf"({MARK}|\*{{1,3}}(?=[^\s*][^*]*$)):?\s*(?=\S)", re.S)
CALLS = re.compile(rf"{MARK}|(?<=[^\s*|])\*{{1,3}}(?=[\s|,.;)]|$)")


def _link_notes(passages):
    written = {}      # mark: where there is a note that begins with it
    for p in passages:
        if p["kind"] in ("paragraph", "note", "message") and (found := STARTS.match(p["text"])):
            written.setdefault(found[1], []).append(p["position"])
    for p in passages:
        own = STARTS.match(p["text"]) if p["position"] in {x for places in written.values() for x in places} else None
        for mark in dict.fromkeys(CALLS.findall(p["text"], own.end() if own else 0)):
            after = [n for n in written.get(mark, []) if n > p["position"]]      # each table may begin again with its (1)
            if after and after[0] not in p["notes"]:
                p["notes"].append(after[0])
    called = {n for p in passages for n in p["notes"]}
    for p in passages:
        if p["position"] in called:
            p["kind"] = "note"


# ---- Text

def _decoded(content):
    if content.startswith((b"\xff\xfe", b"\xfe\xff")):
        return content.decode("utf-16")
    if b"\0" in content:
        raise Mistake(DAMAGED, "file")
    try:
        return content.decode("utf-8-sig")
    except UnicodeDecodeError:
        return content.decode("cp1252", errors="replace")


ITEM = re.compile(r"(?:[-*+•]|\d{1,3}[.)])\s+\S|\d+(?:\.\d+)+\.?\s+[^\W\d_a-zß-ÿ]|\*\*[^*]+\*\*|[^\W\d_a-zß-ÿ]{2,20}:\s|" + rf"(?:{MARK}):?\s*\S")      # a bullet, a clause such as 3.1, a name in bold, WHO: speaks, or a note
RULE = re.compile(r"([-=_*])(?:\s*\1){2,}")
UNDER = re.compile(r"\|?\s*:?-+:?\s*(?:\|\s*:?-+:?\s*)*\|?")      # the line under the headings of a table


def _text(out, content, kind="paragraph", **where):
    """Markdown and plain text, that is often written the same way."""
    lines = (content if isinstance(content, str) else _decoded(content)).splitlines()
    held, begins, quoted, fenced, n = [], 0, False, False, 0

    def flush():
        if held:
            out.add(kind, "\n".join(held), line=begins, **({"quoted": True} if quoted else where))      # who wrote what is quoted is not who sends it
            held.clear()

    while n < len(lines):
        line, following = lines[n].strip(), lines[n + 1].strip() if n + 1 < len(lines) else ""
        n += 1
        if kind == "message":      # what an email quotes from another one
            now = line.startswith(">")
            line = line.lstrip("> ") if now else line
            if now != quoted:
                flush()
                quoted = now
        if line.startswith("```"):
            flush()
            fenced = not fenced
        elif fenced and line:
            begins = begins if held else n
            held.append(line)
        elif not line or RULE.fullmatch(line):
            flush()
        elif found := re.match(r"#{1,6}\s+(.*?)\s*#*$", line):
            flush()
            out.add("heading", found[1], line=n, **where)
        elif not held and re.fullmatch(r"=+|-{3,}", following):
            out.add("heading", line, line=n, **where)
            n += 1
        elif "|" in line and "|" in following and UNDER.fullmatch(following):
            flush()
            headings, first = _cells(line), n
            n += 1
            while n < len(lines) and "|" in lines[n]:
                n += 1
                out.row(headings, _cells(lines[n - 1]), f"{line}\n{lines[n - 1].strip()}", line=n, row=n - first - 1, **where)
        else:
            if ITEM.match(line):
                flush()
            begins = begins if held else n
            held.append(line)
    flush()


def _markdown(out, content):
    """The same, without what a page of Markdown does not show: its comments and, at the top, the lines about the page itself. Of those, its title and its dates say something."""
    text = _decoded(content).lstrip("\ufeff\n\r ")
    if found := re.match(r"---[ \t]*\r?\n(.*?)\r?\n(?:---|\.\.\.)[ \t]*(?:\r?\n|$)", text, re.S):
        lines = dict(re.findall(r"^([\w -]{1,40}):[ \t]*(\S.*?)[ \t]*$", found[1], re.M))
        if lines:      # a line on top, and a text between two of them, is only that
            text = "\n" * found[0].count("\n") + text[found.end():]      # each passage keeps its line
            for name, value in lines.items():
                value = value.strip("'\"")
                if name.lower() == "title":
                    out.add("heading", value, line=1)
                elif re.search(r"\d{4}", value) and re.search(r"date|updated|review|valid|fecha|expir|effective", name, re.I):
                    out.add("paragraph", f"{name}: {value}", line=1)
    fences = re.split(r"(^[ \t]*```.*?(?:^[ \t]*```|\Z))", text, flags=re.S | re.M)      # in an example of code a comment is part of it
    shown = "".join(x if n % 2 else re.sub(r"<!--.*?(?:-->|\Z)", lambda m: "\n" * m[0].count("\n"), x, flags=re.S) for n, x in enumerate(fences))
    if shown != text:
        out.notices.append("The comments of the page, which its readers do not see, are left out.")
    _text(out, shown)


def _cells(line):
    return [x.strip().replace("\\|", "|") for x in re.split(r"(?<!\\)\|", re.sub(r"(?<!\\)\|$", "", line.strip().removeprefix("|")))]


def _csv(out, content):
    text = _decoded(content)
    lines = text.splitlines(keepends=True)
    first = re.sub(r'"[^"]*"', "", next(x for x in lines if x.strip()))
    rows, before, headings = csv.reader(lines, delimiter=max(",;\t|", key=first.count)), 0, None
    for row in rows:
        begins, before = before + 1, rows.line_num
        written = "".join(lines[begins - 1:before]).strip()
        if headings is None:
            if not any(row):
                continue
            head = written if all(row) and not any(re.search(r"\d", x) and not re.search(r"[^\W\d_]", x) for x in row) else ""
            headings, count = (row, 0) if head else ([f"Column {n}" for n in range(1, len(row) + 1)], 0)
            if head:
                continue
        count += 1
        out.row(headings, row, f"{head}\n{written}" if head else written, line=begins, row=count)


# ---- Web pages

class _Page(html.parser.HTMLParser):
    LEFT = {"nav": "the menu", "footer": "the foot of the page", "script": "", "style": "", "template": "", "noscript": "", "svg": "", "iframe": "a frame with another page", "object": "", "select": ""}
    INLINE = {"a", "abbr", "b", "bdi", "bdo", "cite", "code", "data", "del", "dfn", "em", "font", "i", "img", "ins", "kbd", "label", "mark", "q", "s", "samp", "small", "span", "strong", "sub", "sup", "time", "u", "var", "wbr"}
    VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
    UP = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")

    def __init__(self, out):
        super().__init__(convert_charrefs=True)
        self.out, self.held, self.line, self.skip, self.head, self.raised, self.left = out, [], 1, None, False, False, {}
        self.tables, self.row, self.headings, self.count = 0, None, None, 0

    def handle_starttag(self, tag, attrs):
        if self.skip:
            self.skip[1] += tag == self.skip[0]
            return
        attrs = {k: v or "" for k, v in attrs}
        hidden = "hidden" in attrs or re.search(r"display\s*:\s*none|visibility\s*:\s*hidden", attrs.get("style", "")) is not None
        cookies = re.search(r"\bcookie", f"{attrs.get('class', '')} {attrs.get('id', '')}", re.I)
        if tag not in self.VOID and (tag in self.LEFT or hidden or cookies):
            self.end()
            self.skip, why = [tag, 1], "text that the page does not show" if hidden else "the notice about cookies" if cookies else self.LEFT[tag]
            if why:
                self.left[why] = True
            return
        if tag == "title":
            self.head = True
        elif tag == "br":
            self.held.append("\n")
        elif tag == "sup":
            self.raised = True
        elif tag not in self.INLINE and tag not in ("table", "tr", "td", "th", "thead", "tbody", "tfoot"):
            self.end()
        elif tag == "table":
            if not self.tables:
                self.end()
                self.headings, self.count = None, 0
            self.tables += 1
        elif tag == "tr" and self.tables == 1:
            self.close_row()
            self.row = []
            self.line = self.getpos()[0]
        elif tag in ("td", "th") and self.tables == 1 and self.row is not None:
            self.close_cell()
            self.row.append([tag, []])

    def handle_endtag(self, tag):
        if self.skip:
            self.skip[1] -= tag == self.skip[0]
            if not self.skip[1]:
                self.skip = None
        elif tag == "title":
            self.head = False
        elif tag == "sup":
            self.raised = False
        elif tag == "table" and self.tables:
            if self.tables == 1:
                self.close_row()
            self.tables -= 1
        elif tag == "tr" and self.tables == 1:
            self.close_row()
        elif tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self.end("heading")
        elif tag not in self.INLINE and tag not in ("td", "th"):
            self.end()

    def handle_data(self, data):
        if self.skip:
            return
        if self.head:
            self.out.title = self.out.title or tidy(data) or None
            return
        if self.raised:
            data = data.translate(self.UP) if re.fullmatch(r"\s*\d{1,2}\s*", data) else data
        if not self.held and self.row is None and data.strip():
            self.line = self.getpos()[0]
        self.held.append(re.sub(r"\s+", " ", data))

    def close_cell(self):
        if self.row:
            self.row[-1][1] += self.held
        self.held = []

    def close_row(self):
        if self.row is None:
            return
        self.close_cell()
        row, self.row = [(tag, tidy("".join(x)).replace("\n", " ")) for tag, x in self.row], None
        values = [v for _, v in row]
        if len(values) == 1:      # a table used to place things
            self.out.add("paragraph", values[0], line=self.line)
        elif self.headings is None and values:
            self.headings = values
        elif values:
            self.count += 1
            self.out.row(self.headings, values, line=self.line, row=self.count)

    def end(self, kind="paragraph"):
        if self.row is not None:      # inside a cell, a paragraph is only a space
            self.held.append(" ")
            return
        self.out.add(kind, "".join(self.held), line=self.line)
        self.held = []


def _html(out, content):
    text = _decoded(content)
    page = _Page(out)
    page.feed(text)
    page.close()
    page.close_row()
    page.end()
    if page.left:
        out.notices.append(f"Left out: {', '.join(page.left)}.")
    if page.skip:
        out.notices.append("A part of this page is not closed, so what comes after it was left out too. Look at whether the end is missing.")


# ---- Messages

def _body(part):
    """Its text. A message that does not say how it is written is read like any other file, or its accents and its € would be lost."""
    return part.get_content() if part.get_content_charset() else _decoded(part.get_payload(decode=True) or b"")


def _eml(out, content):
    message = email.message_from_bytes(content, policy=email.policy.default)
    if not message.keys():
        raise Mistake(DAMAGED, "file")
    who = {"author": str(message.get("From") or "").replace('"', ""), "at": str(message.get("Date") or "")}
    if message.get("Subject"):
        out.add("heading", str(message["Subject"]))
    body = message.get_body(("plain", "html"))
    if body is not None and body.get_content_type() == "text/html":
        inside = Found()
        _html(inside, _body(body).encode())
        out.notices += inside.notices
        for p in inside.passages:
            out.add("row" if p["kind"] == "row" else "message", p["text"], p["cells"], **who)
    elif body is not None:
        _text(out, _body(body), "message", **who)
    if attached := len(list(message.iter_attachments())):
        out.notices.append(f"It has {_many(attached, 'attachment')}, not read. Load them apart.")


TIME = re.compile(r"((?:\d+:)?\d{2}:\d{2})[.,]\d{3}\s+-->")
SPEAKER = re.compile(r"([^\W\d_][\w .'’-]{0,40}):\s+(?=\S)")


def _vtt(out, content):
    text = _decoded(content).lstrip()
    if not text.startswith("WEBVTT"):
        raise Mistake(DAMAGED, "file")
    minute, author, n = None, None, 0
    for n, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if found := TIME.match(line):
            minute, author = found[1], None
        elif not line:
            minute = None
        elif minute:       # outside a cue there are only notes and styles
            for name, said in re.findall(r"(?:<v(?:\.[^\s>]{0,100})?\s+([^>]{0,100})>)?((?:(?!<v[\s.]).)+|.)", line):
                said = html.unescape(re.sub(r"</?[^<>]{0,200}>", "", said)).strip()
                found = None if name else SPEAKER.match(said)
                author = name or (found[1] if found else author)
                out.add("message", said[found.end():] if found else said, minute=minute, author=author, line=n)


TEXTS, AUTHORS, TIMES = ("text", "message", "body", "content"), ("user", "author", "from", "sender", "name", "role"), ("ts", "time", "date", "timestamp", "created_at")


def _json(out, content):
    found = json.loads(_decoded(content))
    if isinstance(found, dict):
        found = next((v for v in found.values() if isinstance(v, list) and v and all(isinstance(x, dict) for x in v)), None)
    if not isinstance(found, list) or not found or not all(isinstance(x, dict) for x in found):
        raise Mistake("This JSON is not a list of messages.", "file")
    lost = 0
    for n, m in enumerate(found, 1):
        said, who, at = (next((m[k] for k in names if isinstance(m.get(k), (str, int, float)) and not isinstance(m.get(k), bool)), None) for names in (TEXTS, AUTHORS, TIMES))
        if isinstance(said, str) and said.strip():
            out.add("message", said, author=None if who is None else str(who), at=None if at is None else str(at), row=n)
        else:
            lost += 1
    if not out.passages:
        raise Mistake("This JSON is not a list of messages.", "file")
    if lost:
        out.notices.append(f"{_many(lost, 'message')} without text left out.")


def _many(n, word):
    return f"{n:,} {word}{'' if n == 1 else 's'}"


# ---- PDF, DOCX and XLSX. The libraries are only loaded here

def _pdf(out, content):
    import pypdf
    if b"%PDF-" not in content[:1024]:
        raise Mistake(DAMAGED, "file")
    began, small = time.monotonic(), {name: PAGE_BYTES * 4 for name in ("zlib_maximum_output_length", "lzw_maximum_output_length", "run_length_maximum_output_length", "array_based_stream_maximum_output_length")}
    with pypdf.apply_configuration(**small):
        try:
            pdf = pypdf.PdfReader(io.BytesIO(content))
            if pdf.is_encrypted and not pdf.decrypt(""):
                raise pypdf.errors.FileNotDecryptedError
            out.pages = len(pdf.pages)
        except (pypdf.errors.FileNotDecryptedError, pypdf.errors.DependencyError):
            raise Mistake("This PDF is protected with a password. Load one without it.", "file") from None
        if out.pages > PAGES:
            raise Mistake(f"This document is too long: {PAGES} pages at most. Load it in parts.", "file")
        for n, page in enumerate(pdf.pages, 1):
            inside = page.get_contents()
            if inside is not None and len(inside.get_data()) > PAGE_BYTES or time.monotonic() - began > SECONDS:
                raise Mistake("This PDF takes too long to read. Load it in parts, or as another type of file.", "file")
            lines = [x.strip() for x in page.extract_text().splitlines()]
            if any(re.search(r"\w", x) for x in lines):
                _page(out, lines, n)
            else:
                out.unread.append(n)
    out.notices.append("A PDF does not say where its tables are, so each row is read as a line, without its headings. Check them.")


def _page(out, lines, page):
    """A PDF has lines, not paragraphs. One ends where a sentence does before the line is full."""
    full, held, begins = max(map(len, lines)), [], 0

    def flush():
        if held:
            out.add("paragraph", " ".join(held), page=page, line=begins)
            held.clear()

    for n, line in enumerate(lines, 1):
        following = next((x for x in lines[n:] if x), "")
        if not line:
            flush()
            continue
        title = len(line) <= 70 and len(line) < full * .7 and not re.search(r"[.,;:!?]$", line) and re.fullmatch(r"(?:\d+(?:\.\d+)*\.?\s+)?[^\W\d_a-zß-ÿ][^\d|]*", line)
        if title and following and not re.match(r"[a-zß-ÿ]", following) and (not held or re.search(r"[.!?:]$", held[-1])):
            flush()
            out.add("heading", line, page=page, line=n)
            continue
        if held and (ITEM.match(line) or re.search(r"[.!?:]$", held[-1]) and len(held[-1]) < full * .8):
            flush()
        begins = begins if held else n
        held.append(line)
    flush()


def _unzipped(content, needs):
    """Refuses a compressed file that would unfold to too much, or whose XML defines things of its own, which is how a few lines become gigabytes."""
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as inside:
            members = inside.infolist()
            if len(members) > MEMBERS or sum(m.file_size for m in members) > UNFOLDED:
                raise Mistake("This file unfolds to too much. It cannot be read.", "file")
            if needs not in {m.filename for m in members}:
                raise Mistake(DAMAGED, "file")
            for m in members:
                if m.filename.endswith((".xml", ".rels")):
                    xml = inside.read(m)       # never more than what it declares
                    if any(word.encode(code) in xml for word in ("<!DOCTYPE", "<!ENTITY") for code in ("utf-8", "utf-16-le", "utf-16-be")):
                        raise Mistake(DAMAGED, "file")
    except zipfile.BadZipFile:
        raise Mistake("This file could not be read. It may be damaged, or protected with a password.", "file") from None


W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
OFF = {f"{W}pPr", f"{W}moveFrom", f"{W}del", "{http://schemas.openxmlformats.org/markup-compatibility/2006}Fallback"}      # what is repeated or no longer there


def _docx(out, content):
    import docx
    from docx.oxml import parse_xml
    _unzipped(content, "word/document.xml")
    document = docx.Document(io.BytesIO(content))
    styles, seen = {s.style_id: s.name for s in document.styles}, {"n": 0, "hidden": 0, "images": 0}
    order = {}      # of the notes: Word shows their order and not their id

    def mark(kind, id):
        return f"[^{'e' if kind == 'endnotes' else ''}{order.setdefault((kind, id), sum(k == kind for k, _ in order) + 1)}]"

    def words(node):
        """The text of a paragraph, with a mark such as [^1] where it calls a note."""
        found = []
        for x in node:
            if x.tag in OFF:
                continue
            if x.tag == f"{W}r" and x.find(f"{W}rPr/{W}vanish") is not None:
                seen["hidden"] += any(t.text for t in x.iter(f"{W}t"))
                continue
            if x.tag == f"{W}t":
                found.append(x.text or "")
            elif x.tag in (f"{W}tab", f"{W}br", f"{W}cr"):
                found.append(" " if x.tag == f"{W}tab" else "\n")
            elif x.tag in (f"{W}footnoteReference", f"{W}endnoteReference"):
                found.append(mark("endnotes" if "endnote" in x.tag else "footnotes", x.get(f"{W}id")))
            else:
                seen["images"] += x.tag in (f"{W}drawing", f"{W}pict")
                found.append(words(x))
                if x.tag == f"{W}p":      # inside a text box
                    found.append("\n")
        return "".join(found)

    def walk(node):
        for x in node:
            if x.tag == f"{W}p":
                seen["n"] += 1
                style, level = x.find(f"{W}pPr/{W}pStyle"), x.find(f"{W}pPr/{W}outlineLvl")
                name = styles.get(style.get(f"{W}val")) or "" if style is not None else ""
                heading = re.fullmatch(r"(?i)heading \d|title", name) or level is not None and level.get(f"{W}val") != "9"
                out.add("heading" if heading else "paragraph", words(x), paragraph=seen["n"])
            elif x.tag == f"{W}tbl":
                table(x)
            elif x.tag in (f"{W}sdt", f"{W}sdtContent", f"{W}ins", f"{W}customXml"):
                walk(x)

    def table(node):
        rows, above = [], {}
        for tr in node.iter(f"{W}tr"):
            if next(tr.iterancestors(f"{W}tbl")) is not node:      # of a table inside this one, whose text is already in its cell
                continue
            values = []
            for tc in (x for x in tr.iter(f"{W}tc") if next(x.iterancestors(f"{W}tr")) is tr):
                merged, span = tc.find(f"{W}tcPr/{W}vMerge"), tc.find(f"{W}tcPr/{W}gridSpan")
                said = " ".join(words(p) for p in tc.iter(f"{W}p"))
                if merged is not None and merged.get(f"{W}val") != "restart":
                    said = above.get(len(values), "")
                above[len(values)] = said
                values += [tidy(said).replace("\n", " ")] * min(int(span.get(f"{W}val")) if span is not None else 1, COLUMNS)
            rows.append(values)
        if not rows:
            return
        if len(rows) == 1 or max(map(len, rows)) == 1:       # a box, not a table
            for values in rows:
                out.add("paragraph", " ".join(values))
            return
        for n, values in enumerate(rows[1:], 1):
            out.row(rows[0], values, row=n)

    walk(document.element.body)
    for part in document.part.rels.values():
        kind = part.reltype.rpartition("/")[2]
        if part.is_external or kind not in ("footnotes", "endnotes", "header", "footer"):
            continue
        root = parse_xml(part.target_part.blob)
        if kind in ("header", "footer"):
            if any(tidy(t.text or "") for t in root.iter(f"{W}t")):
                notice = "Left out: the head and the foot of the pages."
                out.notices += [notice] if notice not in out.notices else []
            continue
        for note in root:
            if (kind, note.get(f"{W}id")) in order:      # the others are the lines that Word draws between them
                out.section = None
                out.add("note", mark(kind, note.get(f"{W}id")) + " " + " ".join(words(p) for p in note.iter(f"{W}p")))
    if seen["images"]:
        out.notices.append(f"It has {_many(seen['images'], 'image')}, not read.")
    if seen["hidden"]:
        out.notices.append("Left out: text that Word does not show.")


def _xlsx(out, content):
    import openpyxl
    _unzipped(content, "xl/workbook.xml")
    book, formulas = (openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=values, keep_links=False) for values in (True, False))
    empty = 0
    try:
        for sheet in book.worksheets:
            headings, gap, out.section, count = None, True, None, 0
            written = formulas[sheet.title].iter_rows(max_col=COLUMNS + 1)
            for n, row in enumerate(sheet.iter_rows(max_col=COLUMNS + 1), 1):
                if n > ROWS or len(row) > COLUMNS and row[COLUMNS].value is not None:
                    raise Mistake(f"The sheet “{sheet.title}” is too big: {ROWS:,} rows and {COLUMNS} columns at most.", "file")
                values = [_shown(x) for x in row]
                empty += sum(1 for x in next(written, ()) if x.data_type == "f" and not (x.column <= len(values) and values[x.column - 1]))
                while values and not values[-1]:
                    values.pop()
                full = [x for x in values if x]
                if not full:
                    gap = True
                    continue
                if len(full) == 1 and (gap or headings is None):      # a title above the table, or a note below
                    out.add("paragraph", full[0], sheet=sheet.title, row=n)
                    continue
                if gap and all(x.data_type in ("s", "inlineStr", "str") for x in row if x.value is not None):
                    headings, gap, count = values, False, 0
                    continue
                gap = False
                out.row(headings or [f"Column {i}" for i in range(1, len(values) + 1)], values, sheet=sheet.title, row=n)
    finally:
        book.close()
        formulas.close()
    if empty:
        out.notices.append(f"{_many(empty, 'cell')} with a formula and no result saved: empty here. Open the file in the program that made it, save it and load it again.")


def _shown(cell):
    """The value as the sheet shows it, as far as its figures go: 0.021 is 2.1 % if the cell says so."""
    value, form = cell.value, re.sub(r'"([^"]*)"', r"\1", getattr(cell, "number_format", None) or "")
    if value is None:
        return ""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return tidy(value.isoformat(" ").removesuffix(" 00:00:00") if hasattr(value, "date") else value).replace("\n", " ")
    if "%" in form:
        return f"{round(value * 100, 6):.12g} %"
    coin = re.search(r"\[\$([^\]-]+)|([€$£])", form)
    return f"{round(value, 6):.12g}" + (f" {(coin[1] or coin[2]).strip()}" if coin else "")


READERS = {"pdf": _pdf, "docx": _docx, "html": _html, "md": _markdown, "txt": _text, "csv": _csv, "xlsx": _xlsx, "eml": _eml, "vtt": _vtt, "json": _json}


# ---- What a document says of itself. It is only proposed: a person confirms it

COMMON = {"en": "the and of to is that for it with you your are not be this", "de": "der die und das ist nicht ich mit für auf ein eine den von zu", "fr": "le les et des est une pour je vous dans pas du que mon sur",
          "it": "il di che è per una non sono del con della ho mi gli alla", "es": "el los y de que en una por con para se las del me lo", "ca": "els i de que amb per una les és el tinc meva al dels aquest",
          "gl": "o os e de que unha para non do da coa ao teño é polo", "eu": "eta da bat ez du dut nahi zer nire hau dira izan baina edo dago", "pt": "o os e de que uma para não do da com em você é um"}
COMMON = {k: set(v.split()) for k, v in COMMON.items()}


def language_of(text, known, least=2):
    """The language of a text by its commonest words, or None if it is not clear."""
    words = re.findall(r"[^\W\d_]+", text.lower())
    score = sorted(((sum(w in COMMON[k] for w in words), k) for k in known if k in COMMON), reverse=True)
    if not score or score[0][0] < least or len(score) > 1 and score[0][0] < score[1][0] * 1.25:
        return None
    return score[0][1]


def countries_in(text, names):
    """The countries that a text names, by name or by code. A code only counts apart, as in "IT only" or "ES, PT:"."""
    return [k for k, name in names.items() if re.search(rf"\b{re.escape(name)}\b", text) or re.search(rf"(?:^|[\s,(|;])(?:{re.escape(k)})(?=\s*(?:[:,;|)]|only\b|and\b)|$)", text, re.M)]


SAYS = re.compile(r"\b(?:in force|valid (?:from|until|to)|applies from|effective|replaces|reviewed|last review|en vigor|vigente|válid[ao] (?:desde|hasta|até)|gültig (?:ab|bis)|en vigueur|in vigore|em vigor)\b", re.I)


def dates_in(passages):
    """The sentences that seem to say from when or until when it counts."""
    found = [s.strip() for p in passages if p["kind"] != "row" for s in re.split(r"(?<=[.!?·])\s+|\n", p["text"]) if SAYS.search(s) and re.search(r"\d", s)]
    return [s[:200] for s in dict.fromkeys(found)][:3]
