import { type APIRequestContext, expect, type Page, test } from "@playwright/test";

const COMPANY = "banco-alisio", AT = `company=${COMPANY}`;
let failed: string[];

test.beforeEach(({ page }) => {      // no page may fail in silence
  failed = [];
  page.on("pageerror", e => failed.push(e.message));
  page.on("console", m => { if (m.type() === "error") failed.push(m.text()); });
});
test.afterEach(() => expect(failed).toEqual([]));

const as = (page: Page, person: string) => page.addInitScript(([key, who]) => { if (!localStorage.getItem(key)) localStorage.setItem(key, who); }, [`person-${COMPANY}`, person]);
const open = async (page: Page, path: string) => { await page.goto(path); await ready(page); };
const ready = async (page: Page) => { await expect(page.locator("#f-main:not([aria-busy]) h1")).toBeVisible(); };
/** Answers written here, so that nothing of what is loaded changes */
const stub = async (page: Page, answers: Record<string, unknown>) => { for (const [name, json] of Object.entries(answers)) await page.route(`**/api/desk/${name}`, r => r.fulfill({ json })); };
/** A draft that has not been tested, and that nobody has sent to be signed */
const UNTESTED = { rehearsal_get: { state: "closed" }, draft_test_get: { can: true, changed: false, stopped: false, busy: false, engine: { model: "x", ready: false, key: "KEY" }, problems: [], versions: [], try: [] }, draft_risk: { state: "open", pieces: 1, risk: "low", why: [], raise: [], signers: [], reason: "", left: [], again: [], originals: [], ask: true } };
const ask = async (request: APIRequestContext, name: string, person?: string) => (await request.post(`/api/desk/${name}`, { data: { company: COMPANY }, headers: person ? { "X-Person": person } : {} })).json();

const SCREENS = ["access", "autonomy", "backends", "bench", "cases", "complaints", "content", "conversations", "drafts", "experiments", "finding", "flows", "history", "inbox", "markets", "policies", "processes", "quality", "reviews", "settings", "shift", "signatures", "sources", "tests", "topics", "versions", "words"];
for (const screen of SCREENS) test(`/${screen} opens`, async ({ page, request }) => {
  let who = "alba";
  for (const p of (await ask(request, "sign_in")).people) if ((await ask(request, "me", p.id)).menu.some((g: any) => g.pages.some((x: any) => x.id === screen))) { who = p.id; break; }
  await as(page, who); await open(page, `/${screen}?${AT}`);
  await expect(page.locator("#f-main h1")).not.toHaveText(/did not open|Who are you|no such/);
  expect((await page.locator("#f-main").innerText()).length).toBeGreaterThan(40);
});

test("the home page explains the two products, and leads to each one", async ({ page }) => {
  await open(page, `/?${AT}`);
  await expect(page).toHaveTitle("OntAll, Banco Alisio");
  await expect(page.locator("#f-l-company, #f-person")).toHaveCount(0);      // it asks neither for the company nor for who you are
  const rule = page.locator(".the-rule"), chat = page.locator(".ring .shown"), flow = page.locator(".dot .shown");
  const country = (name: string) => page.getByRole("group", { name: "Country" }).getByRole("button", { name }).click();
  await country("Spain"); await expect(rule).toHaveText("A charge can be disputed within 120 days");
  await expect(chat).toContainText("More than 120 days have passed"); await expect(flow).toContainText("Give the money back for now: not allowed");
  await country("Germany"); await expect(rule).toHaveText("A charge can be disputed within 180 days");      // one rule changes, and with it what both products do
  await expect(chat).toContainText("You are in time"); await expect(flow.getByRole("listitem")).toHaveCount(10); await expect(flow).not.toContainText("not allowed");
  const moving = () => page.evaluate(() => document.getAnimations().filter(a => a.effect?.getTiming().iterations === Infinity).length);
  await page.emulateMedia({ reducedMotion: "no-preference" }); expect(await moving()).toBeGreaterThan(0);
  await page.emulateMedia({ reducedMotion: "reduce" }); expect(await moving()).toBe(0);      // whoever asks for less movement has none
  await page.getByRole("link", { name: "See the backend services" }).click();
  await expect(page).toHaveURL(/\/backends\?company=banco-alisio/); await page.goBack(); await ready(page);
  await page.getByRole("link", { name: "Open OntAll Assistant" }).click();
  await expect(page.locator("#f-switch")).toHaveText("OntAll Assistant"); await expect(page.locator("#f-person")).toHaveCount(1);
  const menu = page.getByRole("navigation", { name: "Main" });
  await expect(menu.getByRole("link", { name: "Content" })).toBeVisible(); await expect(menu.getByRole("link", { name: "Processes" })).toHaveCount(0);
  await page.locator("#f-switch").click();
  await page.getByRole("navigation", { name: "Products" }).getByRole("link", { name: /OntAll Flows/ }).click();
  await expect(page).toHaveURL(/\/flows\?/); await expect(page.locator("#f-switch")).toHaveText("OntAll Flows");
  await expect(menu.getByRole("link", { name: "Processes" })).toBeVisible(); await expect(menu.getByRole("link", { name: "Content" })).toHaveCount(0);
  await menu.getByRole("link", { name: "How it works" }).click();
  await expect(page).toHaveURL(/how-it-works/); await expect(page.locator("#f-switch")).toHaveText("OntAll Flows");      // a page of both: you stay where you were
  await page.locator("#f-switch").click(); await page.keyboard.press("Escape");
  await expect(page.locator("#f-products")).toBeHidden(); await expect(page.locator("#f-switch")).toBeFocused();
});

test("an email asks for something, and the flow checks who wrote it", async ({ page }) => {      // it leaves a finished case of an invented customer
  await page.addInitScript(() => localStorage.setItem("person-banco-alisio", "hugo"));
  await open(page, `/flows?${AT}`);
  await page.getByRole("listitem").filter({ hasText: "New phone for the codes" }).getByRole("button", { name: "Start", exact: true }).click();
  await page.getByRole("radio", { name: "An email arrives" }).check();
  await page.getByLabel("Whose address it comes from").selectOption({ label: "Jonas, Spain" });
  await page.getByRole("button", { name: "A normal one" }).click();
  await page.getByRole("button", { name: "Start the case" }).click();
  await page.getByRole("button", { name: "It was me" }).click();
  await expect(page.getByRole("heading", { name: "Is it really Jonas?" })).toBeVisible();
  await page.getByLabel("The code that the customer says").fill("nothing"); await page.getByRole("button", { name: "Check the code" }).click();
  await expect(page.getByText("2 tries are left")).toBeVisible();
  const code = /Your code is (\d{6})/.exec(await page.locator("aside").innerText())![1];
  await page.getByLabel("The code that the customer says").fill(code); await page.getByRole("button", { name: "Check the code" }).click();
  await expect(page.locator(".head .tag")).toHaveText("Finished");
  await expect(page.locator("aside")).toContainText("Outcomechanged");
});

test("a process as its cards say it in each country", async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("person-banco-alisio", "hugo"));
  await open(page, `/processes?${AT}&flow=charge-case`);
  const pay = page.locator(".steps-of > li").filter({ has: page.getByRole("heading", { name: "Give the money back for now" }) });
  await expect(pay).toContainText("If the amount of the card payment is more than 100"); await expect(pay).toContainText("Also in the Assistant");
  await expect(page.getByRole("heading", { name: "Questions for operations" })).toBeVisible();
});

test("a backend service: what comes out of its artifacts, and what each product sees", async ({ page }) => {      // it only looks: other tests use the same company
  await page.addInitScript(() => localStorage.setItem("person-banco-alisio", "teresa"));
  await open(page, `/backends?${AT}`);
  await expect(page.locator(".pieces")).toContainText("Can I make one payment above my daily limit?");
  const sees = page.locator("#sees");
  await sees.getByRole("button", { name: "The SDLC" }).click(); await expect(sees).toContainText("openExtraLimit");
  await sees.getByRole("button", { name: "OntAll Assistant" }).click(); await expect(sees).not.toContainText("openExtraLimit");
});

test("the front of the assistant, and what each country answers", async ({ page }) => {
  await open(page, "/assistant");
  await expect(page).toHaveURL(/company=banco-alisio/);
  const answer = page.locator(".answer"), before = await answer.innerText(), countries = page.getByRole("group", { name: "Country" });
  await countries.getByRole("button", { pressed: false }).first().click();
  await expect(answer).not.toHaveText(before);
  await page.getByRole("button", { name: "Google Gemini" }).click();
  await expect(page.getByText("export GEMINI_API_KEY=...", { exact: true })).toBeVisible();
});

test("a page that needs a person asks who you are, and then opens", async ({ page }) => {
  await open(page, `/content?${AT}`);
  await expect(page.locator("#f-main h1")).toHaveText("Who are you?");
  await expect(page).toHaveTitle("Content, Banco Alisio");
  await page.getByRole("button", { name: "Choose", exact: true }).click();
  await page.getByLabel("Department").selectOption("*all");
  await page.locator("#f-picker").getByRole("button", { name: "Alba Rey" }).click();
  await expect(page.locator("#f-main h1")).toHaveText("Content");
  await page.getByRole("link", { name: "Profile" }).click();
  await expect(page.locator("#f-main h1")).toHaveText("Alba Rey");
  await page.reload();
  await expect(page.locator("#f-main h1")).toHaveText("Alba Rey");      // it is remembered
});

test("who you are, by department and then the person", async ({ page }) => {
  await open(page, `/assistant?${AT}`);
  const button = page.locator("#f-person"), list = page.locator("#f-picker");
  await button.click();
  await expect(page.getByLabel("Department")).toBeFocused();
  await page.getByLabel("Department").selectOption("cards");
  await expect(list.getByRole("heading")).toHaveText(["Person"]);
  const one = list.locator("section").first().getByRole("button").first(), name = await one.locator("b").innerText();
  await one.click();
  await expect(list).toBeHidden(); await expect(button).toBeFocused(); await expect(button).toContainText(name);
  await button.click();
  await expect(list.locator("select option:checked")).toHaveText(/^Cards/);      // it opens where they were found
  await expect(list.locator("[aria-current]")).toContainText(name);
  await page.keyboard.press("Escape"); await expect(list).toBeHidden();
  await button.click(); await page.locator("#f-main h1").click(); await expect(list).toBeHidden();
  await button.click(); await list.getByRole("button", { name: "Sign out" }).click();
  await expect(button).toContainText("Nobody yet");
  await button.click(); await expect(list.getByRole("heading").first()).toHaveText("Recent");
  await list.getByRole("button", { name }).first().click(); await expect(button).toContainText(name);
});

test("from page to page without loading the web again, and back to where one was", async ({ page }) => {
  await as(page, "alba"); await open(page, `/policies?${AT}`);
  await page.evaluate(() => { (window as any).same = true; });
  const link = page.locator("#f-main a[href^='/policies/']").last(), name = await link.innerText();
  await link.scrollIntoViewIfNeeded();
  const y = await page.evaluate(() => scrollY);
  expect(y).toBeGreaterThan(0);
  await link.click();
  await expect(page).not.toHaveURL(/\/policies\?/); await ready(page);
  await expect(page.locator("#f-main h1")).not.toHaveText("Policies");
  expect(await page.evaluate(() => scrollY), name).toBe(0);
  await page.goBack();
  await expect(page.locator("#f-main h1")).toHaveText("Policies");
  await expect.poll(() => page.evaluate(() => scrollY)).toBe(y);
  await page.locator(".nav").getByRole("link", { name: "Quality" }).click();
  await expect(page).toHaveURL(/\/quality\?/); await ready(page);
  expect(await page.evaluate(() => (window as any).same)).toBe(true);
});

test("a link pressed while the company is being read is not lost", async ({ page }) => {
  let go = () => {}; const wait = new Promise<void>(r => { go = r; });
  await page.route("**/api/desk/sign_in", async r => { await wait; await r.continue(); });
  await page.route(/\/how-it-works\/screens\/inbox/, async r => { go(); await new Promise(r => setTimeout(r, 600)); await r.continue(); });      // the company arrives while the page is on its way
  await page.goto("/how-it-works");
  await page.getByLabel("Search the documentation").fill("inbox");
  await page.locator("#f-side").getByRole("link", { name: /^Inbox/ }).first().click();
  await expect(page.locator("#f-main h1")).toHaveText("Inbox");
  await expect(page).toHaveURL(`/how-it-works/screens/inbox?${AT}`);
});

test("what is chosen in the settings is not sent until it is asked for", async ({ page, request }) => {
  let who = "";
  for (const p of (await ask(request, "sign_in")).people) if ((await ask(request, "settings_get", p.id)).can) { who = p.id; break; }
  await as(page, who); await open(page, `/settings?${AT}`);
  await page.locator("li.setting").first().locator("button[aria-pressed=false]:enabled").first().click();
  await expect(page.getByText("1 change not sent yet")).toBeVisible();
  await expect(page.locator("#your-changes")).toContainText(/From «.+» to «.+»/);
  await page.getByRole("button", { name: /^Ask for the signature of/ }).click();
  await expect(page.getByRole("alert").filter({ hasText: "Say why" })).toBeVisible();
  await page.getByRole("button", { name: "Discard" }).click();
  await expect(page.getByText("You have not changed anything.")).toBeVisible();
});

test("a second signature: the opinion comes after the answer", async ({ page, request }) => {      // with answers written here, so that nothing is signed
  let who = "";
  for (const p of (await ask(request, "sign_in")).people) if ((await ask(request, "me", p.id)).menu.some((g: any) => g.pages.some((x: any) => x.id === "signatures"))) { who = p.id; break; }
  let one: any = { name: "Close the alert", customer: "Bruno", country: "Spain", by: "Nerea Etxeberria", number: "AB12", team: "Cards", state: "asked", expires: "x", seconds: 1200, changes: [], values: [], facts: [], against: [], options: [{ id: "identity", text: "Who they are" }, { id: "nothing", text: "None is sufficient" }], asked: [] };
  await page.route("**/api/desk/second_get", r => r.fulfill({ json: one }));
  await page.route("**/api/desk/second_answer", r => { one = { ...one, answer: r.request().postDataJSON().answer, opinion: { reason: "They are all his", proof: [], wrote: [], answers: [] } }; return r.fulfill({ json: one }); });
  await as(page, who); await open(page, `/signatures/7?${AT}`);
  const sign = page.getByRole("button", { name: "Sign it" });
  await expect(sign).toBeDisabled(); await expect(page.getByText("They are all his")).toBeHidden();
  await page.getByLabel("None is sufficient").click();
  await expect(page.getByText("They are all his")).toBeVisible(); await expect(sign).toBeDisabled();
  await page.getByLabel("Who they are").click();
  await expect(sign).toBeEnabled();
});

test("the conversations are filtered, and the filters stay in the address", async ({ page, request }) => {
  let who = "";
  for (const p of (await ask(request, "sign_in")).people) if (!(await ask(request, "trace_list", p.id)).error) { who = p.id; break; }
  await as(page, who); await open(page, `/conversations?${AT}`);
  await page.getByLabel("Piece used").fill("nothing-like-this");
  await page.getByLabel("Piece used").press("Enter");
  await expect(page).toHaveURL(/piece=nothing-like-this/);
  await page.getByRole("button", { name: "Remove the filters" }).click();
  await expect(page).not.toHaveURL(/piece=/);
  await expect(page.getByLabel("Piece used")).toHaveValue("");
});

test("what is wrong in a request for access is said beside it, and nothing is lost", async ({ page, request }) => {      // with answers written here, so that nothing is asked for
  let who = "", other = "";
  for (const p of (await ask(request, "sign_in")).people) { const l = await ask(request, "access_list", p.id); if (l.give) { who = p.id; other = l.people.find((x: any) => x.id !== who && x.permissions.length).id; break; } }
  await page.route("**/api/desk/access_preview", r => r.fulfill({ json: { says: ["It lets them read."], decides: "Somebody else", here: true } }));
  await page.route("**/api/desk/access_give", r => r.fulfill({ status: 400, json: { error: "Say why." } }));
  await as(page, who); await open(page, `/access/${other}?${AT}`);
  await page.getByRole("button", { name: "Give a permission", exact: true }).click();
  const until = page.getByLabel("Until, a year at most");
  await page.locator(".boxed:visible label", { hasText: "What" }).locator("select").first().selectOption({ index: 1 });
  await until.fill("2099-01-01");
  await page.locator(".boxed:visible textarea").first().fill("They need it");
  await page.getByRole("button", { name: "Ask for it", exact: true }).first().click();
  await expect(page.locator(".boxed:visible [role=alert]").first()).toHaveText("Say why.");
  await expect(until).toHaveValue("2099-01-01");
  expect(failed.splice(0)).toHaveLength(1);      // the browser notes the refused call, and nothing else has failed
});

test("the content is searched, and read as in another country", async ({ page }) => {
  await as(page, "alba"); await open(page, `/content/topic/card-limits?${AT}`);
  await page.getByLabel("Read it as in").selectOption("IT");
  await expect(page).toHaveURL(/market=IT/);
  await expect(page.locator("#f-main")).toContainText("What it gets when it opens it in Italy");
  await page.getByLabel("Search the content").fill("card limit");
  await page.getByRole("search").getByRole("button", { name: "Search" }).click();
  await expect(page.locator("#f-main h1")).toHaveText("Results for “card limit”");
  await expect(page.locator("#f-main mark").first()).toBeVisible();
});

test("a notice of the inbox is answered, and leaves the list", async ({ page, request }) => {      // with answers written here, so that nothing is noted
  const real = await ask(request, "inbox_list", "alba"), at = "2026-12-20T10:00:00Z";
  let look: any[] = [{ what: "finding", finding: 3, title: "The limit", text: "It is not clear", by: "Eva", at, kinds: ["article"], markets: ["ES"], can_draft: true, because: { role: "Head of a department", review: "lost-proofs", rule: "The head looks at it" } }];
  await page.route("**/api/desk/inbox_list", r => r.fulfill({ json: { ...real, look, totals: { ...real.totals, look: look.length } } }));
  await page.route("**/api/desk/inbox_nothing", r => { expect(r.request().postDataJSON()).toMatchObject({ what: "finding", finding: 3, reason: "It is written better" }); look = []; return r.fulfill({ json: {} }); });
  await as(page, "alba"); await open(page, `/inbox?tab=look&${AT}`);
  await expect(page.getByText("You get it as Head of a department. The head looks at it.")).toBeVisible();
  await expect(page.getByRole("link", { name: "The head looks at it" })).toHaveAttribute("href", /\/content\/review\/lost-proofs/);
  await page.getByRole("button", { name: "Answer it" }).click();
  await page.getByLabel("What follows from it").fill("It is written better");
  await page.getByRole("button", { name: "Send the answer" }).click();
  await expect(page.getByText("Nothing new to look at.")).toBeVisible();
  await expect(page.getByRole("button", { name: "To look at (0)" })).toBeFocused();
});

test("a rule is changed on the page, and nothing is lost by picking a country", async ({ page }) => {
  await as(page, "diego"); await open(page, `/policies/product-maximum?${AT}`);
  const lines = page.locator(".condition"), had = await lines.count(), country = page.locator(".head").getByLabel("Country");
  await expect(page.getByRole("button", { name: "Save in the draft" })).toBeDisabled();
  await page.getByRole("button", { name: "Add a condition" }).click();
  await expect(lines).toHaveCount(had + 1); await expect(lines.last().getByLabel("Datum")).toBeFocused();
  await country.selectOption("ES");
  await expect(page.locator(".policy .wrong").last()).toContainText("is not saved"); await expect(country).toHaveValue("");
  await page.getByRole("button", { name: "Undo what is not saved" }).click();
  await expect(lines).toHaveCount(had);
  await country.selectOption("ES");
  await expect(page).toHaveURL(/market=ES/);
});

test("a review waits for what has to be said first, and a change meanwhile does not lose the reason", async ({ page }) => {      // with answers written here, so that nothing is signed in the database
  const review = (revision: number, text: string) => ({
    draft: { title: "The fee of the account", state: "in_review", revision, authors: ["Marta Ruiz"] }, request: { by: "Marta Ruiz", at: "2026-01-02T10:00:00Z", reason: "The fee has changed" }, risk: "high", why: [{ level: "high", text: "it changes a price" }], raise: [], can: true, look: false, author: false, edit: true, unreviewed: false,
    pieces: [{ kind: "article", id: "fee", name: "The fee", department: "Cards", state: "changed", asked: [], changes: [{ field: "answer", name: "Answer", before: [{ parts: ["It costs 2 euros."], changed: false }], after: [{ parts: ["", text, ""], changed: true }] }], proof: [{ field: "answer", name: "Answer", sentences: [{ n: 1, text, new: true, proof: "none", sources: [] }] }], countries: [{ id: "ES", name: "Spain", state: "changes" }] }],
    stops: [], again: [], steps: [], broken: [], test: { state: "none", says: "It was not tested." }, question: { kind: "article", card: "fee", field: "answer", where: "sentence 1", text, sources: [{ where: "Tariffs" }] }, if_edited: ["Teresa Mota"], signers: [{ who: ["Teresa Mota"], keys: ["owner"] }], will_tell: [], told: [], versions: [], decided: [],
    review: { topics: {}, most: 5, first: "2026-01-02", stops: true, pieces: [{ kind: "article", card: "fee", title: "The fee", level: "high", places: [{ market: "", needed: true }] }] } });
  let now = review(1, "It costs 3 euros."); const sent: any[] = [];
  await page.route("**/api/desk/review_get", r => r.fulfill({ json: now }));
  await page.route("**/api/desk/review_decide", r => { sent.push(r.request().postDataJSON()); now = review(2, "It costs 4 euros."); return r.fulfill({ status: 409, json: { error: "It has changed." } }); });
  await as(page, "teresa"); await open(page, `/reviews/1?${AT}`);
  const button = (name: string) => page.getByRole("button", { name, exact: true });
  for (const name of ["Approve", "Send back", "Reject"]) await expect(button(name)).toBeDisabled();
  await page.getByLabel("Tariffs").check();
  await expect(button("Approve")).toBeDisabled();      // the date is missing
  await page.getByLabel(/“The fee”/).fill("2027-01-02");
  await expect(button("Approve")).toBeEnabled();
  await button("Send back").click();
  await page.getByLabel("What has to be put right").fill("Say since when");
  await button("Send it back").click();
  await expect(page.locator("#f-main").getByText("It has changed.")).toBeVisible();
  expect(sent[0]).toMatchObject({ draft: 1, revision: 1, decision: "send_back", reason: "Say since when", evidence: 0 });
  await expect(page.getByText("New since you opened it")).toBeVisible();
  await expect(page.getByLabel("What has to be put right")).toHaveValue("Say since when");
  await expect(button("Approve")).toBeDisabled(); await expect(page.getByLabel("Tariffs")).not.toBeChecked();      // it was said of another sentence
  expect(failed.splice(0)).toHaveLength(1);      // the browser notes the answer 409
});

test("what is typed in a draft is saved by itself, and nothing is lost when two people write the same", async ({ page }) => {      // with answers written here, so that no draft is made
  let answer = "It costs 2 euros.", revision = 1; const sent: any[] = [];
  const field = (name: string, label: string) => ({ name, label, wanted: name === "questions" ? "list" : "text" });
  const draft = () => ({ draft: { id: 1, title: "The fee", state: "open", revision, updated: "2026-01-02T10:00:00Z", authors: ["Teresa Mota"], mine: true, write: false, waits: false }, pieces: [{ kind: "article", id: "fee", name: "The fee", state: "changed" }], markets: { ES: "Spain" }, choices: {}, problems: [], left: ["It has no source."], steps: [], variants: [],
    piece: { kind: "article", id: "fee", name: "The fee", department: "Cards", state: "changed", body: { questions: ["What does it cost?"], answer }, fields: [field("questions", "Questions"), field("answer", "Answer")], changes: [], gaps: [], notices: [], can: { common: true, markets: ["ES"] }, undo: true, written_here: true, maps: [], others: [] } });
  const answers: Record<string, unknown> = { expiry_get: { places: [], topics: {}, most: 5, first: "2026-01-02" }, extract_passages: { passages: [] }, propose_get: { can: false, requests: [], proposals: [], used: [], engine: { model: "x", ready: false, key: "KEY" } }, ...UNTESTED };
  await stub(page, answers);
  await page.route("**/api/desk/draft_get", r => r.fulfill({ json: draft() }));
  await page.route("**/api/desk/draft_put", r => {
    const given = r.request().postDataJSON(); sent.push(given);
    if (given.revision !== revision) return r.fulfill({ status: 409, json: { error: "It has changed.", now: { by: "diego", name: "Diego Lara", at: "2026-01-02T10:05:00Z", revision, body: draft().piece.body, differences: [{ field: "answer", name: "Answer", theirs: [answer], yours: [given.body.answer] }] } } });
    answer = given.body.answer; revision++; return r.fulfill({ json: draft() });
  });
  await as(page, "teresa"); await open(page, `/drafts/1?kind=article&card=fee&${AT}`);
  const text = page.locator("#article-answer textarea");
  await text.fill("It costs 3 euros."); await expect(page.getByText("Not saved yet")).toBeVisible();
  await expect(page.locator(".foot")).toContainText("Saved"); expect(sent).toHaveLength(1);
  await expect(text).toBeFocused(); await expect(page.locator("#signature")).toContainText("Low risk");
  answer = "It costs 4 euros."; revision++;      // somebody else saves the same text
  await text.fill("It costs 5 euros.");
  await expect(page.getByRole("heading", { name: /^Diego Lara changed this draft/ })).toBeVisible();
  await expect(text).toHaveValue("It costs 5 euros."); await expect(page.getByLabel("Yours")).toBeChecked();
  await page.getByLabel("Diego Lara's").check();
  await page.getByRole("button", { name: "Save what I have chosen" }).click();
  await expect(text).toHaveValue("It costs 4 euros.");
  await expect(page.locator(".foot")).toContainText("Saved");
  await text.fill("It costs 6 euros."); await page.getByRole("link", { name: "Content" }).first().click();      // leaving before it is saved
  await expect.poll(() => answer).toBe("It costs 6 euros.");
  expect(failed.splice(0)).toHaveLength(1);      // the browser notes the answer 409
});

test("another company opens the same page of that company", async ({ page }) => {      // there is only one, so the other is written here
  await open(page, `/content?${AT}`);
  await expect(page.locator("#f-l-company")).toBeHidden();
  await page.route("**/api/**", r => r.continue({ postData: r.request().postData()?.replace("another-one", COMPANY) }));      // it answers as the bank
  await page.route("**/api/desk/companies", r => r.fulfill({ json: { companies: { "banco-alisio": "Banco Alisio", "another-one": "Another one" } } }));
  await open(page, `/content?${AT}`);
  await page.locator("#f-l-company select").selectOption("another-one");
  await expect(page).toHaveURL(/\/content\?company=another-one/);
  await expect(page).toHaveTitle("Content, Another one");
  await page.goBack();
  await expect(page).toHaveTitle("Content, Banco Alisio");
  await open(page, "/content?company=nobody");
  await expect(page.locator("#f-main h1")).toHaveText("There is no such company");
});

test("a fixed text keeps its blanks, and a button puts the one that is missing", async ({ page }) => {
  await as(page, "teresa"); await open(page, `/words/texts?${AT}`);
  await page.getByLabel("Search").fill("Please confirm");
  await page.locator("table.fixed a, .fixed table a").first().click();
  await page.getByRole("button", { name: "Change the original" }).click();
  const box = page.getByRole("textbox", { name: /, in English$/ });
  await box.press("ControlOrMeta+a"); await page.keyboard.type("Is this right? ");
  await page.getByRole("button", { name: "Put “action” where it goes" }).click();
  await expect(box.locator(".blank")).toHaveText("action");
  await page.route("**/api/desk/words_put", r => r.fulfill({ json: { draft: 1, value: r.request().postDataJSON().value } }));      // so that no draft is made
  await page.getByRole("button", { name: "Save in a draft" }).click();
  await expect(page.getByText("Saved in your draft. Customers get it when somebody signs it.")).toBeVisible();
});

test("a country writes its own text in a draft, and nothing is sent to be tested without saving it", async ({ page, request }) => {
  await as(page, "birgit"); await open(page, `/markets?${AT}`);
  await page.locator("summary", { hasText: "Article" }).click();
  await page.locator("#f-main details[open] a").first().click();
  const box = page.locator("#market-0"), save = page.locator("#market-save");
  await expect(save).toBeDisabled(); await stub(page, UNTESTED);
  await page.route("**/api/desk/market_save", async r => {      // as it would be with the draft
    const { do: _, texts, version: __, revision: ___, ...piece } = r.request().postDataJSON(), now = await (await request.post("/api/desk/market_get", { data: piece, headers: { "X-Person": "birgit" } })).json();
    return r.fulfill({ json: { ...now, draft: { id: 1, written: true, revision: 1, state: "open" }, texts: now.texts.map((t: { field: string }) => ({ ...t, value: texts.find((x: { field: string }) => x.field === t.field)?.text })) } });
  });
  await box.fill("What this country says now."); await save.click();
  await expect(page.getByText("It is in a draft, and customers do not get it yet.")).toBeVisible();
  await expect(page.getByRole("heading", { name: /^What the chat would answer in / })).toBeVisible();
  await box.fill("Something that is not saved."); await expect(save).toHaveText("Save the changes"); await expect(save).toBeEnabled();
});

test("a document is read, a customer's data is hidden, and it is sent as a source", async ({ page }) => {
  await as(page, "marta"); await open(page, `/sources/new?${AT}`);
  await page.locator("textarea").first().fill(`Faro costs 40 € a month.\n\nCall us at 612 345 678. Written ${Date.now()}.`);
  await page.getByRole("button", { name: "Read it" }).click();
  await expect(page.getByRole("heading", { name: /^We have read 2 passages/ })).toBeFocused();
  await expect(page.getByLabel("Hide “612 345 678”")).toBeChecked();
  await expect(page.getByRole("radio", { name: /^Rules/ })).toHaveCount(0);      // first, its department and where it applies
  const form = page.locator("form.boxed").last();
  await form.locator("input").first().fill("Fees by phone"); await form.locator("select").nth(0).selectOption("cards"); await form.locator("select").nth(1).selectOption("en");
  await page.getByLabel("All countries").check(); await page.getByRole("radio", { name: "No", exact: true }).check();
  await expect(page.getByRole("radio", { name: /^Rules/ })).toBeDisabled(); await page.getByRole("radio", { name: /^Signal only/ }).check();
  await page.getByLabel(/^I have looked at the passages/).check();
  let sent: any; await page.route("**/api/desk/source_add", r => { sent = r.request().postDataJSON(); return r.fulfill({ status: 400, json: { error: "Not now." } }); });      // so that no source is saved
  await page.getByRole("button", { name: "Save the source" }).click();
  await expect(page.locator("#f-main .wrong", { hasText: "Not now." })).toBeVisible(); expect(failed.splice(0)).toHaveLength(1);
  expect(sent).toMatchObject({ name: "Fees by phone", department: "cards", language: "en", looked: true, weight: "signal", kept: [] });
});

test("a phrase is added, corrected, removed and brought back", async ({ page, request }) => {      // with answers written here: nothing is saved
  const real = await (await request.post("/api/desk/finding_topic", { data: { company: COMPANY, topic: "card-fees" }, headers: { "X-Person": "marta" } })).json(), one = { id: 1, text: "Fees of Faro", state: "kept", origin: "person", language: "English", market: "Ireland", change: true };
  let phrases: object[] = [];
  await page.route("**/api/desk/finding_topic", route => route.fulfill({ json: { ...real, phrases } }));
  await page.route("**/api/desk/phrase_add", route => { phrases = [one]; return route.fulfill({ json: { added: 1, already: 1 } }); });
  await page.route("**/api/desk/phrase_set", route => { const { state, text } = route.request().postDataJSON(); phrases = state === "removed" ? [] : [{ ...one, text: text ?? one.text }]; return route.fulfill({ json: {} }); });
  await as(page, "marta"); await open(page, `/finding/card-fees?${AT}`);
  await page.getByLabel("Phrases, one on each line").fill("Fees of Faro\nWhat it costs"); await page.getByRole("button", { name: "Add", exact: true }).click();
  await expect(page.locator("form .wrong")).toContainText("1 phrase already there"); await expect(page.getByLabel("Phrases, one on each line")).toHaveValue("");
  await page.getByRole("button", { name: "Correct: Fees of Faro" }).click(); await expect(page.locator("#phrase")).toBeFocused();
  await page.keyboard.press("Escape"); await expect(page.locator("#phrase")).toHaveCount(0);
  await page.getByRole("button", { name: "Remove: Fees of Faro" }).click();
  await expect(page.getByText("Removed: “Fees of Faro”")).toBeVisible(); await expect(page.locator(".phrases")).toHaveCount(0);
  await page.getByRole("button", { name: "Undo" }).click(); await expect(page.locator(".phrases")).toContainText("Fees of Faro");
});

test("a new question is not saved until its test accepts the good reply and refuses the bad ones", async ({ page }) => {
  await as(page, "birgit"); await open(page, `/tests/new?${AT}`);
  const save = page.getByRole("button", { name: "Save and ask somebody to accept it" }), reply = page.locator(".example textarea");
  await page.getByRole("button", { name: "Add a condition" }).click(); await expect(page.locator(".condition select").first()).toBeFocused();
  await expect(page.locator("#f-main")).toContainText("Write the figure"); expect(failed.splice(0)).toHaveLength(1);      // it is tried while it is written, and it is not finished
  await page.getByLabel("Figure", { exact: true }).fill("5");
  await page.getByRole("button", { name: "Add a good reply" }).click(); await expect(reply).toBeFocused(); await reply.fill("It costs 5");
  await expect(page.locator(".example .tag")).toHaveText("Passes"); await expect(save).toBeDisabled();
  for (const [n, text] of ["It costs 7", "It is free"].entries()) { await page.getByRole("button", { name: "Add a bad one" }).click(); await reply.nth(n + 1).fill(text); }
  await expect(page.locator(".example .tag")).toHaveText(["Passes", "Fails", "Fails"]); await expect(save).toBeEnabled();
  await page.getByRole("button", { name: "Remove example 3" }).click(); await expect(save).toBeDisabled();
});

test("an experiment that is not there, and the address of a failure that is not one", async ({ page }) => {
  await as(page, "birgit"); await open(page, `/experiments/abc?${AT}`);
  await expect(page.locator("#f-main")).toContainText("There is no such experiment");
  await open(page, `/experiments/abc/something?${AT}`); await expect(page.locator("#f-main")).toContainText("There is no such experiment");
});

test("the documentation is painted by the server, and is searched at the side", async ({ page, request }) => {
  expect(await (await request.get("/how-it-works/screens/inbox")).text()).toContain('<h2 id="in-short">In short</h2>');
  await open(page, `/how-it-works?${AT}`);
  await page.getByLabel("Search the documentation").fill("inbox");
  await expect(page).toHaveURL(/q=inbox/);
  await page.locator("#f-side").getByRole("link", { name: /^Inbox/ }).first().click();
  await expect(page.locator("#f-main h1")).toHaveText("Inbox");
  await expect(page).toHaveTitle(/^Inbox, /);
  await page.getByRole("navigation", { name: "On this page" }).getByRole("link", { name: "What you can do" }).click();
  await expect(page).toHaveURL(/#what-you-can-do$/);
  await expect(page.getByRole("link", { name: "Open this page" })).toHaveAttribute("href", `/inbox?${AT}`);
});

test("the interactive tour runs inside the web", async ({ page }) => {
  await open(page, `/how-it-works?${AT}#gate`);
  await expect(page).toHaveURL(/\/how-it-works\/tour\?.*#gate$/);
  await expect(page.locator("#stories button").first()).toBeVisible();
  await page.getByRole("button", { name: "Next step" }).click();
});

test("the customer's page", async ({ page }) => {
  await page.goto(`/chat/lucia?${AT}`);
  await expect(page.locator("#said .msg").first()).toBeVisible();
  await expect(page.locator(".nav")).toHaveCount(0);
});

test("a customer confirms a change, picks another language and loses nothing when an answer fails", async ({ page }) => {      // with answers written here, because no test calls a model
  const said: any[] = [], reply = { message: 1, language: "es", first: [], results: [], checking: false, attended: false, requests: [], options: false, notices: [], sources: [], looked: [] }, text = page.locator("#text");
  const answers: any[] = [{ ...reply, question: { kind: "confirm", text: "¿Lo subo?", card: { title: "Subir el límite", rows: [["Límite", "de 500 € a 700 €"]], go: "Subir a 700 €" } } }, { ...reply, results: [{ state: "done", text: "Tu límite es de 700 €." }], reply: "Ya está." }];
  await page.route("**/api/chat/start", r => r.fulfill({ json: { id: "abc" } }));
  await page.route(/\/api\/chat\/(message|answer)$/, r => { said.push(r.request().postDataJSON()); const json = answers.shift(); return json ? r.fulfill({ json }) : r.fulfill({ status: 500, json: { error: "x" } }); });
  await page.goto(`/chat/lucia?${AT}`);
  await text.fill("Súbeme el límite"); await text.press("Enter");
  await page.getByRole("button", { name: "Subir a 700 €" }).click();
  await expect(page.getByText("Tu límite es de 700 €.", { exact: true })).toBeVisible(); await expect(page.getByRole("button", { name: "Subir a 700 €" })).toHaveCount(0); await expect(text).toBeFocused();
  const send = page.locator("#send"), before = await send.innerText();
  await page.locator("#language").click(); await page.getByRole("dialog").getByRole("button", { name: "English" }).click();
  await expect(send).not.toHaveText(before); await expect(page.locator("html")).toHaveAttribute("lang", "en"); await expect(page.locator("#language")).toBeFocused(); await expect(page.getByText("Ya está.", { exact: true })).toBeVisible();
  await text.fill("And now?"); await text.press("Enter");
  await expect(text).toHaveValue("And now?"); expect(failed.splice(0)).toHaveLength(1);
  expect(said).toMatchObject([{ id: "abc", language: null, text: "Súbeme el límite" }, { yes: true }, { language: "en", text: "And now?" }]);
});

test("a complaint is sent as the customer reads it", async ({ page }) => {      // with answers written here, so that nothing is sent
  let sent: any; const dates = { due: "2027-01-19", next: "Banco de España", until: "2027-12-24" };
  await page.route("**/api/chat/start", r => r.fulfill({ json: { id: "abc" } }));
  await page.route("**/api/chat/message", r => r.fulfill({ json: { message: 1, language: "es", first: [], results: [], checking: false, attended: false, requests: [], options: true, notices: [], sources: [], looked: [], reply: "No puedo." } }));
  await page.route("**/api/chat/complaint", r => r.fulfill({ json: { text: "Me cobraron", language: "es", languages: null, ...dates } }));
  await page.route("**/api/chat/complain", r => { sent = r.request().postDataJSON(); return r.fulfill({ json: { number: "Q-77", text: sent.text, at: "2026-12-24T10:00:00Z", ...dates } }); });
  await page.route("**/api/chat/news", r => r.fulfill({ json: { checking: false, attended: false, complaints: [], news: [] } }));
  await page.goto(`/chat/lucia?${AT}`); await page.locator("#text").fill("Me cobraron"); await page.locator("#text").press("Enter");
  await page.locator(".ways button").last().click();
  const box = page.locator(".change textarea"); await expect(box).toBeFocused(); await expect(box).toHaveValue("Me cobraron");
  await box.fill("Me cobraron 30 €\ndos veces"); await page.locator(".change button.main").click();
  await expect(page.locator(".change").last()).toContainText("Q-77"); expect(sent.text).toBe("Me cobraron 30 €\ndos veces"); await expect(page.locator(".change [tabindex]").first()).toBeFocused();
});

test("on a phone, the menu opens and nothing is wider than the screen", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await as(page, "alba");
  for (const path of ["/", "/inbox", "/content", "/how-it-works/screens/inbox"]) {
    await open(page, `${path}?${AT}`);
    expect(await page.evaluate(() => document.documentElement.scrollWidth), path).toBeLessThanOrEqual(390);
  }
  await page.getByRole("button", { name: "Menu" }).click();
  await page.locator(".nav").getByRole("link", { name: "Knowledge" }).click();
  await expect(page).toHaveURL(/\/policies/);
});

test("the menu of the header is read whole, or folds under its button", async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("person-banco-alisio", "andres")); await open(page, `/policies?${AT}`);      // a superadmin has all the groups of the assistant
  await page.evaluate(() => document.documentElement.style.setProperty("--font", "DejaVu Sans, Verdana, sans-serif"));      // the letter is the one of each computer, and these are the widest
  for (const width of [1041, 1279, 1280, 1360, 1400, 1401, 1560, 1561]) {
    await page.setViewportSize({ width, height: 800 });
    if (await page.getByRole("button", { name: "Menu" }).isVisible()) { expect(width).toBeLessThanOrEqual(1279); continue; }
    expect(await page.locator(".nav").evaluate(n => n.scrollWidth - n.clientWidth), `${width}`).toBeLessThanOrEqual(0);
  }
});

test("addresses", async ({ request }) => {
  for (const [old, now] of [["/agent", "/cases"], ["/console", "/profile"], ["/console?company=x", "/profile?company=x"], ["/console/content/topic/a.b?company=x&market=ES", "/content/topic/a.b?company=x&market=ES"], ["/how-it-works.html", "/how-it-works"], ["/reviews?company=x", "/inbox?company=x"]]) {
    const r = await request.get(old, { maxRedirects: 0 });
    expect([r.status(), r.headers().location], old).toEqual([307, now]);
  }
  expect(new URL((await request.get("/console//example.com")).url()).hostname).toBe("localhost");      // never to another site
  for (const path of ["/nothing", "/server.py", "/how-it-works/nothing", "/docs/..%2fserver.py", "/docs/pending.yaml"]) expect((await request.get(path)).status(), path).toBe(404);
});

test("only this computer can use it", async ({ request }) => {
  const data = {}, other = await request.post("/api/desk/companies", { data, headers: { Host: "example.com" } });
  expect(other.status()).toBe(404);
  expect((await request.post("/api/desk/companies", { data: "{}", headers: { "Content-Type": "text/plain" } })).status()).toBe(403);      // what a form of another web can send
  expect((await request.post("/api/desk/companies", { data })).status()).toBe(200);
  const big = await request.post("/api/desk/companies", { data: Buffer.alloc(30_000_001, " "), headers: { "Content-Type": "application/json" } });
  expect([big.status(), (await big.json()).error]).toEqual([413, "This is too big: 20 MB at most."]);
});

/** A case that this person has, with an action, and nothing else */
const CASE = { number: "AB12CD", title: "Lucía, card", kind: "request", team: "Cards", read: 1, read_at: "10:00", assigned: "Alba", mine: true, acts: true, can_take: false, labels: [], overdue: false, state: "open", state_says: "Open", secret: [], changed: [], checked: [{ kind: "card", id: "c", name: "Card", rows: [{ field: "state", name: "State", value: "active" }] }], known: true,
  asks: { text: "Block the card", by_model: false }, said: [], tried: [], told: [], talk: 1, messages: [{ id: 1, who: "customer", name: "The customer", at: "2026-12-20T10:00:00Z", text: "Hola", language: "es" }], last: 1, names: { en: "English", es: "Spanish" }, language: { mine: "en", mine_name: "English", to: "es", name: "Spanish", says: "They write in Spanish" },
  help: { engine: { model: "x", ready: true, key: "KEY" }, prices: {} }, basis: [], can: [{ action: "limit", target: "c", name: "Change the limit", thing: "Card", about: true, result: "allowed", says: "Allowed. It can be done", chat: true, phone: true, fields: [{ name: "amount", label: "Amount", number: true, money: true }], proofs: [] }], services: [], prepared: [], lacks: {}, exceptions: [], seconds: [], reports: [], wrong: { old: "It is old" }, teams: [] };

test("a case: what blocks a change offers to ask for it, and a reply is seen before it is sent", async ({ page }) => {      // with answers written here, so that nothing reaches a customer
  const sent: any[] = [];
  await stub(page, { case_get: CASE, case_keep: {}, case_translate: { id: 7, text: "We are on it", translated: "Estamos en ello", to: "es", back: "We are on it", breaks: [], differs: false, internal: [] } });
  await page.route("**/api/desk/case_prepare", r => r.fulfill({ status: 409, json: { error: "The limit is 30 €", now: { may_ask: true } } }));
  await page.route("**/api/desk/exception_ask", r => { sent.push(r.request().postDataJSON()); return r.fulfill({ json: { ...CASE, exceptions: [{ id: 1, action: "limit", target: "c", name: "Change the limit", state: "asked", state_says: "Waiting", values: "Amount: 50 €", says: "It is asked for", chat: false, phone: false, fields: [], parameters: {} }] } }); });
  await page.route("**/api/desk/case_send", r => { sent.push(r.request().postDataJSON()); return r.fulfill({ json: { ...CASE, messages: [...CASE.messages, { id: 2, who: "person", name: "Alba", at: "2026-12-20T10:05:00Z", text: "Estamos en ello", language: "es" }] } }); });
  await as(page, "carmen"); await open(page, `/cases/x?${AT}`);
  await page.getByRole("button", { name: "Prepare the change" }).click();
  await expect(page.getByLabel("Amount, in euros")).toBeFocused();
  await page.getByLabel("Amount, in euros").fill("50"); await page.getByRole("button", { name: "Prepare the change" }).click();
  await expect(page.getByText("The limit is 30 €")).toBeVisible(); expect(failed.splice(0)).toHaveLength(1);
  await expect(page.getByLabel("Amount, in euros")).toHaveValue("50");
  await page.getByLabel("Why it should be done").fill("Two days without a card"); await page.getByRole("button", { name: "Ask for authorisation" }).click();
  await expect(page.getByText("What you have asked a supervisor")).toBeVisible();
  const send = page.getByRole("button", { name: "Send in Spanish" }), text = page.getByLabel("Message to the customer");
  await text.fill("We are on it"); await expect(send).toBeDisabled();
  await page.getByRole("button", { name: /^See in Spanish/ }).click(); await expect(page.getByText("Estamos en ello")).toBeVisible();
  await send.click();
  await expect(page.getByRole("log")).toContainText("Estamos en ello"); await expect(text).toHaveValue(""); await expect(text).toBeFocused();
  expect(sent).toMatchObject([{ action: "limit", parameters: { amount: 50 }, reason: "Two days without a card" }, { text: "We are on it", translation: 7, last: 1 }]);
});

test("a complaint: the whole answer is read before it is sent", async ({ page }) => {      // with answers written here, so that nothing is answered
  const one = { number: "Q-1", title: "Complaint of Lucía", subject: "A fee", country: "Spain", speaks: "Spanish", language: "es", state: "looking", state_says: "Being looked into", due: { says: "20 January" }, case: { ...CASE, id: "x", complaint: { number: "Q-1" } }, at: "2026-12-20T10:00:00Z", text: "Me cobraron 30 €", price: null, apart: false, next: "You can go to the ombudsman.", readers: [], readings: [], decision: { outcome: "right", why: "It was not told", done: "explain", by: "Alba" }, outcomes: { right: "The customer is right", wrong: "The customer is not right" }, ways: { explain: "Explain it", correct: "Correct it" }, notes: [], others: [] };
  let answers = 0;
  await stub(page, { complaint_get: one, case_keep: {}, case_translate: { id: 7, text: "We give it back", translated: "Lo devolvemos", to: "es", back: "We give it back", breaks: [], differs: false, internal: [] }, complaint_see: { can_send: true, language: "es", language_name: "Spanish", text: "Lo devolvemos", original: "We give it back", next: one.next, readers: [], outcome: "The customer is right" } });
  await page.route("**/api/desk/complaint_answer", r => { answers++; return r.fulfill({ json: { ...one, state: "answered", state_says: "Answered", answered_at: one.at, answer: { text: "Lo devolvemos", language: "es" } } }); });
  await as(page, "carmen"); await open(page, `/complaints/Q-1?${AT}`);
  await page.getByLabel("Correct it").click(); await expect(page.getByText("Prepare it below, in “What you can do”")).toBeVisible();
  await page.getByLabel("Message to the customer").fill("We give it back"); await page.getByRole("button", { name: /^See in Spanish/ }).click();
  const send = page.getByRole("button", { name: "Send the answer", exact: true }), dialog = page.getByRole("dialog");
  await send.click(); await expect(dialog).toContainText("It cannot be changed afterwards");
  await dialog.getByRole("button", { name: "Go back" }).click(); await expect(dialog).toBeHidden(); expect(answers).toBe(0);
  await expect(page.getByLabel("Message to the customer")).toHaveValue("We give it back");
  await send.click(); await dialog.getByRole("button", { name: "Send the answer in Spanish" }).click();
  await expect(page.getByRole("heading", { name: "The answer", exact: true })).toBeVisible(); await expect(page.getByLabel("Correct it")).toHaveCount(0); expect(answers).toBe(1);
});

test("the test bench keeps a conversation while another page is open", async ({ page }) => {      // with answers written here, because no test calls a model
  const said: any[] = [], reply = { first: [], results: [], notices: [], requests: [], trace: [{ kind: "said", text: "x" }], verification: "basic", checking: false };
  await page.route("**/api/info", async r => { const json = await (await r.fetch()).json(); json.model = { ...json.model, ready: true, model: "a model" }; return r.fulfill({ json }); });
  await page.route("**/api/start", r => r.fulfill({ json: { id: "abc" } }));
  await page.route("**/api/message", r => { said.push(r.request().postDataJSON()); return r.fulfill({ json: { ...reply, question: { kind: "confirm", action: "change-limit", target: "c", parameters: { limit: 700 }, card: { title: "Raise the limit", rows: [["Limit", "from 500 € to 700 €"]], go: "Raise it", change: { label: "Another amount", value: 700, number: true } } } } }); });
  await page.route("**/api/answer", r => { said.push(r.request().postDataJSON()); return r.fulfill({ json: { ...reply, reply: "It is 650 € now" } }); });
  await open(page, `/bench/lucia?${AT}`);
  const text = page.getByLabel("Message", { exact: true });
  await text.fill("Raise my limit"); await text.press("Enter"); await expect(page.getByRole("heading", { name: "Raise the limit" })).toBeVisible(); await expect(text).toBeFocused();
  await page.getByRole("link", { name: /^Bruno/ }).click(); await expect(page.locator("#f-main h1")).toHaveText("Chat as Bruno"); await expect(page.getByText("Raise my limit")).toHaveCount(0);
  await page.getByRole("link", { name: /^Lucía/ }).click();
  await page.getByRole("button", { name: "Another amount" }).click(); await page.getByLabel("Another amount").fill("650"); await page.locator(".change").getByRole("button", { name: "Send" }).click();
  await expect(page.getByText("It is 650 € now")).toBeVisible(); await expect(page.getByText("Answer: Another amount: 650")).toBeVisible();
  expect(said).toMatchObject([{ id: "abc", text: "Raise my limit" }, { id: "abc", yes: false, change: 650 }]);
  await page.getByRole("button", { name: "New conversation" }).click(); await expect(page.getByText("Raise my limit")).toHaveCount(0);
});
