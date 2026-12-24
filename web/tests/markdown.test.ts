import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import { test } from "node:test";
import { parse, slug } from "../lib/markdown.ts";
import { search } from "../lib/search.ts";

const to = (path: string) => `/how-it-works/${path}`, one = (text: string) => parse(text, "screens/inbox", to);

test("the pieces of a page", () => {
  assert.deepEqual(one("## In short\nIt is **the `tray`**.\nIt goes on."), [
    { kind: "h2", id: "in-short", inside: ["In short"] },
    { kind: "p", inside: ["It is ", { kind: "strong", inside: ["the ", { kind: "code", text: "tray" }] }, ". It goes on."] }]);
  assert.deepEqual(one("3. Three\n4. Four"), [{ kind: "ol", start: 3, items: [["Three"], ["Four"]] }]);
  assert.deepEqual(one("```\na < b\n```"), [{ kind: "pre", text: "a < b" }]);
});
test("a table keeps the name of each column, for the phones", () => {
  assert.deepEqual(one("| **What** | Why |\n| --- | --- |\n| a \\| b | c |"), [{ kind: "table", head: [[{ kind: "strong", inside: ["What"] }], ["Why"]], names: ["What", "Why"], rows: [[["a | b"], ["c"]]] }]);
});
test("where the links lead", () => {
  const href = (text: string) => { const [p] = one(text); return p.kind === "p" && typeof p.inside[0] === "object" && "href" in p.inside[0] ? [p.inside[0].to, p.inside[0].href] : null; };
  assert.deepEqual(href("[x](cases.md)"), ["page", "/how-it-works/screens/cases"]);
  assert.deepEqual(href("[x](../processes/theft.md#in-short)"), ["page", "/how-it-works/processes/theft#in-short"]);
  assert.deepEqual(href("[x](#inbox.next)"), ["here", "#inbox.next"]);
  assert.deepEqual(href("[x](https://example.com/a)"), ["out", "https://example.com/a"]);
});
test("marks and figures are not text", () => {
  assert.deepEqual(one("For 30<!-- = desk.inbox.KEPT --> days<!-- inbox.next -->"), [{ kind: "p", inside: ["For 30", " days", { kind: "mark", id: "inbox.next" }] }]);
  assert.equal(slug("What `check.py` does, <!-- a.b -->and why"), "what-checkpy-does-and-why");
});
test("every page of the documentation is understood, and it always ends", () => {
  const folder = new URL("../../docs/", import.meta.url), files = readdirSync(folder, { recursive: true, encoding: "utf8" }).filter(f => f.endsWith(".md"));
  assert.ok(files.length > 100);
  for (const f of files) assert.ok(parse(readFileSync(new URL(f, folder), "utf8").replace(/^---\n.*?\n---\n/s, ""), f.replace(/\.md$/, ""), to).length, f);
  assert.equal(one("# A title that is not used\n|").length, 2);
});
test("a search puts first the page that is called so", () => {
  const pages = [{ path: "a", title: "Cases", summary: "It is not the inbox" }, { path: "b", title: "Inbox" }, { path: "c", title: "Shift", also: [403] }];
  assert.deepEqual(search(pages, "inbox").map(x => x.page.path), ["b", "a"]);
  assert.equal(search(pages, "inbox")[1].where, "It is not the inbox");
});
