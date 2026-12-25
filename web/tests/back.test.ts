import assert from "node:assert/strict";
import { test } from "node:test";
import { backTo } from "../lib/back.ts";

test("back leads to a piece of the other web, called by its own address", () => {
  assert.deepEqual(backTo("/epics/OFE-2/requirements?x=1#file-prd"), { product: "work", path: "/epics/OFE-2/requirements?x=1#file-prd", name: "OFE-2" });
  assert.deepEqual([backTo("/stories/OFE-21")!.name, backTo("/repos/acme/offers")!.name, backTo("/repos/acme/offers/decision/dec-040")!.name, backTo("/repos/acme/offers/term/offer%1Fcards")!.name], ["OFE-21", "acme/offers", "DEC-040", "offer, cards"]);
  assert.equal(backTo("/repos/acme/offers")!.product, "team-knowledge");
});

test("what is no piece of the other web leads nowhere", () => {
  for (const wrong of [null, "", "OFE-2", "https://elsewhere.test/epics/OFE-2", "//elsewhere.test/epics/OFE-2", "/\\elsewhere.test/epics/OFE-2", "/sign-out", "/epics", "/epics/a/b/c", "/constructor/x", `/epics/${"x".repeat(400)}`]) assert.equal(backTo(wrong), null, String(wrong));
});
