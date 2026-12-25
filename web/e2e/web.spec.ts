import { type APIRequestContext, expect, type Page, test } from "@playwright/test";

const COMPANY = "banco-alisio", AT = `company=${COMPANY}`;
let failed: string[];

test.beforeEach(({ page }) => {      // no page may fail in silence
  failed = [];
  page.on("pageerror", e => failed.push(e.message));
  page.on("console", m => { if (m.type() === "error") failed.push(m.text()); });
});
test.afterEach(() => expect(failed).toEqual([]));

/** The sign-on already knows who is in this browser, so it does not ask */
const as = (page: Page, person: string) => page.context().addCookies([{ name: "who", value: person, domain: "localhost", path: "/" }]);
const open = async (page: Page, path: string) => { await page.goto(path); await ready(page); };
const ready = async (page: Page) => { await expect(page.locator("#f-main:not([aria-busy]) h1")).toBeVisible(); };
/** Answers written here, so that nothing of what is loaded changes */
const stub = async (page: Page, answers: Record<string, unknown>) => { for (const [name, json] of Object.entries(answers)) await page.route(`**/api/desk/${name}`, r => r.fulfill({ json })); };
/** A draft that has not been tested, and that nobody has sent to be signed */
const UNTESTED = { draft_test_get: { can: true, changed: false, stopped: false, busy: false, engine: { model: "x", ready: false, key: "KEY" }, problems: [], versions: [], try: [] }, draft_risk: { state: "open", pieces: 1, risk: "low", why: [], raise: [], signers: [], reason: "", left: [], again: [], originals: [], ask: true } };
/** What the web would send of somebody who has signed in, to ask without a browser */
const signed = async (request: APIRequestContext, person: string) => ({ Cookie: `ontall-who=${await (await request.get(`http://localhost:8012/as/${person}`)).text()}` });
const ask = async (request: APIRequestContext, name: string, person: string) => (await request.post(`/api/desk/${name}`, { data: { company: COMPANY }, headers: await signed(request, person) })).json();
/** Everybody to whom somebody has given a permission */
const staff = async (request: APIRequestContext): Promise<{ id: string }[]> => (await ask(request, "access_list", "claire")).people;

const SCREENS = ["access", "autonomy", "bench", "cases", "complaints", "content", "conversations", "demands", "drafts", "experiments", "finding", "history", "inbox", "markets", "policies", "quality", "reviews", "settings", "shift", "signatures", "sources", "tests", "topics", "versions", "words"];
for (const screen of SCREENS) test(`/${screen} opens`, async ({ page, request }) => {
  let who = "alba";
  for (const p of await staff(request)) if ((await ask(request, "me", p.id)).menu.some((g: any) => g.pages.some((x: any) => x.id === screen))) { who = p.id; break; }
  await as(page, who); await open(page, `/${screen}?${AT}`);
  await expect(page.locator("#f-main h1")).not.toHaveText(/did not open|no such/);
  expect((await page.locator("#f-main").innerText()).length).toBeGreaterThan(40);
});

test("the home page, and what each country answers", async ({ page }) => {
  await as(page, "alba");
  await open(page, "/overview");
  await expect(page).toHaveURL(/company=banco-alisio/);
  await expect(page).toHaveTitle("Overview, Banco Alisio");
  const answer = page.locator(".answer"), before = await answer.innerText(), countries = page.getByRole("group", { name: "Country" });
  await countries.getByRole("button", { pressed: false }).first().click();
  await expect(answer).not.toHaveText(before);
  await page.getByRole("button", { name: "Google Gemini" }).click();
  await expect(page.getByText("export GEMINI_API_KEY=...", { exact: true })).toBeVisible();
});

test("somebody who has not come in signs in with the company, and gets to the page that they wanted", async ({ page }) => {
  await page.goto(`/content?${AT}`);
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();      // the company did not know them, so it was not asked twice
  await expect(page.locator("body")).not.toContainText("Marta");      // nobody to pick
  await expect(page.locator("body")).toContainText("Sign in to open the page you were sent."); await expect(page.getByRole("link", { name: "Sign in" })).toBeFocused();
  await page.getByRole("link", { name: "Sign in" }).click();
  await page.getByLabel("Name").fill("alba"); await page.getByRole("button", { name: "Go on" }).click();
  await ready(page);
  await expect(page).toHaveURL(`/content?${AT}`); await expect(page.locator("#f-main h1")).toHaveText("Content");
  await page.locator("#f-person").click(); await page.getByRole("link", { name: "Profile" }).click();
  await expect(page.locator("#f-main h1")).toHaveText("Alba Rey"); await expect(page.locator("#f-account")).toBeHidden();
  await page.reload(); await expect(page.locator("#f-main h1")).toHaveText("Alba Rey");
});

test("whoever has signed in to another product is not asked again", async ({ page }) => {
  await as(page, "marta");
  const seen: string[] = []; page.on("framenavigated", f => seen.push(new URL(f.url()).pathname));
  await open(page, `/content/topic/card-limits?${AT}`);
  await expect(page.locator("#f-person")).toContainText("Marta"); expect(new Set(seen)).toEqual(new Set(["/content/topic/card-limits"]));
});

test("whoever has no permission reads what is published, and sees nothing of how it is made", async ({ page, request }) => {
  await as(page, "jon"); await open(page, "/overview");
  await expect(page.locator(".nav a")).toHaveText(["Demands", "Overview", "Content", "How it works"]); await expect(page.locator("#f-person")).toContainText("Jon Arana");
  await expect(page.locator("#f-main")).not.toContainText(/draft waiting|drafts? to sign/);
  await page.getByRole("link", { name: "Read what is published" }).click(); await ready(page);
  for (const name of ["Drafts", "Without a review date", "See how it is found", "Write a new one"]) await expect(page.getByRole("link", { name })).toHaveCount(0);
  await page.getByLabel("Search the content").fill("card limit"); await page.getByRole("search").getByRole("button", { name: "Search" }).click();
  await page.locator(".found a").first().click(); await expect(page).toHaveURL(/\/content\/topic\//); await ready(page);
  await page.locator(".questions a").first().click(); await expect(page).toHaveURL(/\/content\/article\//); await ready(page);
  await expect(page.locator("#f-main")).toContainText("By country");
  await expect(page.locator("#f-main")).not.toContainText(/do not have permission|could not be read/);
  for (const name of ["Change", "Stop now"]) await expect(page.getByRole("button", { name })).toHaveCount(0);
  await expect(page.locator("#f-main").getByRole("link", { name: "Versions" })).toHaveCount(0);
  await open(page, `/profile?${AT}`); await expect(page.locator("#f-main")).toContainText("a permission. Ask Iker Sola for it.");
  for (const path of ["/drafts", "/inbox", "/bench/lucia", "/experiments"]) {
    await open(page, `${path}?${AT}`); await expect(page.locator("#f-main")).toContainText("You do not have permission to see this. Ask Iker Sola.");
    expect(failed.splice(0), path).toHaveLength(1);      // the browser notes the refused call
  }
  expect((await ask(request, "draft_list", "jon")).error).toContain("You do not have permission");
});

test("signing out is out of everything in this browser, and going back shows nothing", async ({ page }) => {
  await as(page, "alba"); await open(page, `/content?${AT}`); await page.goto(`/inbox?${AT}`); await ready(page);
  const button = page.locator("#f-person"), menu = page.locator("#f-account");
  await button.click(); await expect(menu).toBeVisible(); await page.keyboard.press("Escape"); await expect(menu).toBeHidden(); await expect(button).toBeFocused();
  await button.click(); await page.locator("#f-main h1").click(); await expect(menu).toBeHidden();
  await button.click(); await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page).toHaveURL("/signed-out"); await expect(page.getByRole("status")).toHaveText("You are out of Work, Team knowledge and Company knowledge in this browser.");
  const left = (await page.context().cookies()).map(c => c.name); expect(left).toContain("work"); expect(left).not.toContain("who"); expect(left).not.toContain("ontall-who"); expect(left).not.toContain("ontall-bye");
  await page.goBack(); await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible(); await expect(page.locator("#f-main")).toHaveCount(0);
  await page.goto(`/content?${AT}`); await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
});

test("a page left open does not stay for the next one: it asks to sign in, or opens again as theirs", async ({ page }) => {
  await as(page, "alba"); await open(page, `/profile?${AT}`); await expect(page.locator("#f-main h1")).toHaveText("Alba Rey");
  const other = await page.context().newPage(); await as(page, "marta"); await other.goto("/sign-in/start?to=/profile"); await ready(other);      // somebody else comes in, in another tab
  await page.evaluate(() => dispatchEvent(new Event("focus"))); await expect(page.locator("#f-main h1")).not.toHaveText("Alba Rey"); await ready(page);
  await other.locator("#f-person").click(); await other.getByRole("button", { name: "Sign out" }).click(); await expect(other).toHaveURL("/signed-out");
  await page.evaluate(() => dispatchEvent(new Event("focus"))); await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
  expect(failed.splice(0).length).toBeGreaterThan(0);      // the browser notes the answer 401
  await page.goto("/sign-in/callback?code=x&state=used"); await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible(); await expect(page.locator("[role=alert]:not(#__next-route-announcer__)")).toHaveCount(0);      // going back to it after signing out is no fault
});

test("signing out in the other web forgets them here, and goes back to it", async ({ page, request }) => {
  await as(page, "alba"); await open(page, `/content?${AT}`);
  const r = await page.request.get("/sign-out/next", { maxRedirects: 0 });
  expect([r.status(), r.headers().location]).toEqual([303, "http://localhost:8012/sign-out/end"]);
  expect((await page.context().cookies()).map(c => c.name)).not.toContain("ontall-who");
  expect((await request.post("/sign-out", { headers: { Origin: "http://example.com" }, maxRedirects: 0 })).status()).toBe(403);      // no other page can sign somebody out
});

test("what could not be done when signing out is said, and nobody comes in with the name of the last one", async ({ page }) => {
  await as(page, "alba"); await page.context().addCookies([{ name: "ontall-out", value: "work,sign-on", domain: "localhost", path: "/" }]);      // as they would be left if neither answered
  await page.goto("/signed-out");
  await expect(page.getByRole("status")).toHaveText("You are out of Company knowledge in this browser.");
  await expect(page.locator("[role=alert]")).toContainText([/^Work and Team knowledge did not answer/, /^The company's sign-in did not answer/]);
  await page.goto(`/content?${AT}`); await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();      // although the sign-on would say that it is Alba
});

test("somebody whom the company does not let in is told", async ({ page }) => {
  await as(page, "nobody"); await page.goto(`/content?${AT}`);
  await expect(page.getByRole("alert").filter({ hasText: "Your company account can't open this portal. Ask Nora Vidal." })).toBeVisible();
  await expect(page.locator("a.button, button")).toHaveCount(0);      // to try again would give the same
});

test("a link to a part of a page leads to that part, also through signing in", async ({ page }) => {
  const link = `/demands/no-offers-after-a-no?${AT}#examples`;
  await page.goto(link); await expect(page.locator("body")).not.toContainText("no-offers-after-a-no");      // the page is not named
  await page.getByRole("link", { name: "Sign in" }).click();
  await page.getByLabel("Name").fill("jon"); await page.getByRole("button", { name: "Go on" }).click();
  await ready(page); await expect(page).toHaveURL(link);
});

test("whoever takes too long to sign in is told, and goes on to the same page", async ({ page }) => {
  await page.goto(`/content?${AT}`); await page.getByRole("link", { name: "Sign in" }).click(); await expect(page.getByLabel("Name")).toBeVisible();
  for (const c of (await page.context().cookies("http://localhost:3010/sign-in")).filter(c => c.name.startsWith("ontall-going-"))) {      // eleven minutes go by
    const kept = JSON.parse(decodeURIComponent(c.value)); await page.context().addCookies([{ ...c, value: encodeURIComponent(JSON.stringify({ ...kept, at: kept.at - 11 * 60_000 })) }]);
  }
  await page.getByLabel("Name").fill("alba"); await page.getByRole("button", { name: "Go on" }).click();
  await expect(page.getByRole("alert").filter({ hasText: "Your sign-in expired before you finished. Sign in again." })).toBeVisible();
  await page.getByRole("link", { name: "Sign in again" }).click(); await ready(page); await expect(page).toHaveURL(`/content?${AT}`);
});

test("a sign-on that does not answer is said at once, and is not taken for a permission", async ({ page }) => {
  await page.goto(`http://localhost:3012/content?${AT}`);
  await expect(page.getByRole("alert").filter({ hasText: "The company sign-in isn't responding. This isn't about your permissions. Try again later." })).toBeVisible();
  const again = page.getByRole("link", { name: "Try again" }); await expect(again).toBeFocused();
  await again.click(); await expect(page.getByRole("alert").filter({ hasText: "isn't responding" })).toBeVisible(); expect(new URL(page.url()).searchParams.get("to")).toBe(`/content?${AT}`);
});

test("a link to something that is not there says so, and where to look for it", async ({ page }) => {
  await as(page, "alba"); const main = page.locator("#f-main");
  for (const [path, called, look, title = look] of [["/demands/no-such-one", "no-such-one", "Demands", "Company knowledge"], ["/drafts/999999", "999999", "Drafts"], ["/drafts/none", "none", "Drafts"], ["/words/concept/nothing", "nothing", "Words and texts", "Words of customers"]]) {
    await open(page, `${path}?${AT}`); await expect(main.locator("h1"), path).toHaveText(`Nothing here called ${called}`); await expect(main).not.toContainText("permission");
    await expect(main).toContainText(`Check the link, or look for it in ${look}.`); failed.splice(0);      // the browser notes the refused call
    await main.getByRole("link", { name: look }).click(); await ready(page); await expect(main.locator("h1")).toHaveText(title);
  }
  await open(page, `/content/topic/nothing?${AT}`); await expect(main.getByRole("heading", { name: "Nothing here called nothing" })).toBeVisible(); await expect(main).toContainText("Check the link, or search for it in the list."); failed.splice(0);
  await open(page, `/content/banana/x?${AT}`); await expect(main.getByRole("heading", { name: "Nothing here called banana" })).toBeVisible(); failed.splice(0);
  await open(page, `/demands/${"x".repeat(150)}?${AT}`); expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true); failed.splice(0);      // a long one does not push the page
  await open(page, `/no-such-place?${AT}`); await expect(main).toContainText("Check the link"); failed.splice(0);
});

test("when the working day is over, they sign in and come back to the same page", async ({ page }) => {
  await as(page, "alba"); await open(page, `/content?${AT}`);
  await page.context().addCookies([{ name: "ontall-who", value: "too.old.now", domain: "localhost", path: "/" }]);
  await page.locator(".nav").getByRole("link", { name: "Rules" }).click();
  await expect(page.locator("#f-main h1")).toHaveText("Policies"); expect(failed.splice(0).length).toBeGreaterThan(0);      // the browser notes the answer 401
});

test("nothing is read without having come in", async ({ request }) => {
  for (const path of ["/", "/content", "/how-it-works", "/how-it-works/screens/inbox"]) expect((await request.get(path, { maxRedirects: 0 })).headers().location, path).toContain("/sign-in/start?to=");
  for (const name of ["desk/companies", "desk/content_tree", "info", "tests"]) expect((await request.post(`/api/${name}`, { data: { company: COMPANY }, headers: { "X-Person": "marta" } })).status(), name).toBe(401);
  expect((await request.get("/docs/index.json")).status()).toBe(401);
  for (const to of ["//example.com", "/\\example.com", "https://example.com", "/%09/example.com"]) expect(await (await request.get(`/sign-in?to=${to}`)).text(), to).not.toContain("example.com%");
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
  await as(page, "alba");
  let go = () => {}; const wait = new Promise<void>(r => { go = r; });
  await page.route("**/api/desk/companies", async r => { await wait; await r.continue(); });
  await page.route(/\/how-it-works\/screens\/inbox/, async r => { go(); await new Promise(r => setTimeout(r, 600)); await r.continue(); });      // the company arrives while the page is on its way
  await page.goto("/how-it-works");
  await page.getByLabel("Search the documentation").fill("inbox");
  await page.locator("#f-side").getByRole("link", { name: /^Inbox/ }).first().click();
  await expect(page.locator("#f-main h1")).toHaveText("Inbox");
  await expect(page).toHaveURL(`/how-it-works/screens/inbox?${AT}`);
});

test("what is chosen in the settings is not sent until it is asked for", async ({ page, request }) => {
  let who = "";
  for (const p of await staff(request)) if ((await ask(request, "settings_get", p.id)).can) { who = p.id; break; }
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
  for (const p of await staff(request)) if ((await ask(request, "me", p.id)).menu.some((g: any) => g.pages.some((x: any) => x.id === "signatures"))) { who = p.id; break; }
  let one: any = { name: "Close the alert", customer: "Bruno", country: "Spain", by: "Nerea Etxeberria", number: "AB12", team: "Security", state: "asked", expires: "x", seconds: 1200, changes: [], values: [], facts: [], against: [], options: [{ id: "identity", text: "Who they are" }, { id: "nothing", text: "None is sufficient" }], asked: [] };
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
  for (const p of await staff(request)) if (!(await ask(request, "trace_list", p.id)).error) { who = p.id; break; }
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
  for (const p of await staff(request)) { const l = await ask(request, "access_list", p.id); if (l.give) { who = p.id; other = l.people.find((x: any) => x.id !== who && x.permissions.length).id; break; } }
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
  let look: any[] = [{ what: "finding", finding: 3, title: "The limit", text: "It is not clear", by: "Eva", at, kinds: ["article"], markets: ["ES"], can_draft: true }];
  await page.route("**/api/desk/inbox_list", r => r.fulfill({ json: { ...real, look, totals: { ...real.totals, look: look.length } } }));
  await page.route("**/api/desk/inbox_nothing", r => { expect(r.request().postDataJSON()).toMatchObject({ what: "finding", finding: 3, reason: "It is written better" }); look = []; return r.fulfill({ json: {} }); });
  await as(page, "alba"); await open(page, `/inbox?tab=look&${AT}`);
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
    pieces: [{ kind: "article", id: "fee", name: "The fee", department: "Accounts", state: "changed", asked: [], changes: [{ field: "answer", name: "Answer", before: [{ parts: ["It costs 2 euros."], changed: false }], after: [{ parts: ["", text, ""], changed: true }] }], proof: [{ field: "answer", name: "Answer", sentences: [{ n: 1, text, new: true, proof: "none", sources: [] }] }], countries: [{ id: "ES", name: "Spain", state: "changes" }] }],
    stops: [], again: [], steps: [], broken: [], test: { state: "none", says: "It was not tested." }, question: { kind: "article", card: "fee", field: "answer", where: "sentence 1", text, sources: [{ where: "Tariffs" }] }, if_edited: ["Luis Otero"], signers: [{ who: ["Luis Otero"], keys: ["owner"] }], will_tell: [], told: [], versions: [], decided: [],
    review: { topics: {}, most: 5, first: "2026-01-02", stops: true, pieces: [{ kind: "article", card: "fee", title: "The fee", level: "high", places: [{ market: "", needed: true }] }] } });
  let now = review(1, "It costs 3 euros."); const sent: any[] = [];
  await page.route("**/api/desk/review_get", r => r.fulfill({ json: now }));
  await page.route("**/api/desk/review_decide", r => { sent.push(r.request().postDataJSON()); now = review(2, "It costs 4 euros."); return r.fulfill({ status: 409, json: { error: "It has changed." } }); });
  await as(page, "luis"); await open(page, `/reviews/1?${AT}`);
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

test("another company opens the same page of that company", async ({ page }) => {
  await as(page, "alba");
  await open(page, `/content?${AT}`);
  await page.locator("#f-l-company select").selectOption("tienda-marejada");
  await expect(page).toHaveURL(/\/content\?company=tienda-marejada/);
  await expect(page).toHaveTitle("Content, Tienda Marejada");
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
  await as(page, "elena"); await open(page, `/markets?${AT}`);
  await page.locator("summary", { hasText: "Article" }).click();
  await page.locator("#f-main details[open] a").first().click();
  const box = page.locator("#market-0"), save = page.locator("#market-save");
  await expect(save).toBeDisabled(); await stub(page, UNTESTED);
  await page.route("**/api/desk/market_save", async r => {      // as it would be with the draft
    const { do: _, texts, version: __, revision: ___, ...piece } = r.request().postDataJSON(), now = await (await request.post("/api/desk/market_get", { data: piece, headers: await signed(request, "elena") })).json();
    return r.fulfill({ json: { ...now, draft: { id: 1, written: true, revision: 1, state: "open" }, texts: now.texts.map((t: { field: string }) => ({ ...t, value: texts.find((x: { field: string }) => x.field === t.field)?.text })) } });
  });
  await box.fill("What this country says now."); await save.click();
  await expect(page.getByText("It is in a draft, and customers do not get it yet.")).toBeVisible();
  await expect(page.getByRole("heading", { name: /^What the chat would answer in / })).toBeVisible();
  await box.fill("Something that is not saved."); await expect(save).toHaveText("Save the changes"); await expect(save).toBeEnabled();
});

test("a document is read, a customer's data is hidden, and it is sent as a source", async ({ page }) => {
  await as(page, "marta"); await open(page, `/sources/new?${AT}`);
  await page.locator("textarea").first().fill(`Vela costs 6 € a month.\n\nCall us at 612 345 678. Written ${Date.now()}.`);
  await page.getByRole("button", { name: "Read it" }).click();
  await expect(page.getByRole("heading", { name: /^We have read 2 passages/ })).toBeFocused();
  await expect(page.getByLabel("Hide “612 345 678”")).toBeChecked();
  await expect(page.getByRole("radio", { name: /^Rules/ })).toHaveCount(0);      // first, its department and where it applies
  const form = page.locator("form.boxed").last();
  await form.locator("input").first().fill("Fees by phone"); await form.locator("select").nth(0).selectOption("accounts"); await form.locator("select").nth(1).selectOption("en");
  await page.getByLabel("All countries").check(); await page.getByRole("radio", { name: "No", exact: true }).check();
  await expect(page.getByRole("radio", { name: /^Rules/ })).toBeDisabled(); await page.getByRole("radio", { name: /^Signal only/ }).check();
  await page.getByLabel(/^I have looked at the passages/).check();
  let sent: any; await page.route("**/api/desk/source_add", r => { sent = r.request().postDataJSON(); return r.fulfill({ status: 400, json: { error: "Not now." } }); });      // so that no source is saved
  await page.getByRole("button", { name: "Save the source" }).click();
  await expect(page.locator("#f-main .wrong", { hasText: "Not now." })).toBeVisible(); expect(failed.splice(0)).toHaveLength(1);
  expect(sent).toMatchObject({ name: "Fees by phone", department: "accounts", language: "en", looked: true, weight: "signal", kept: [] });
});

test("a phrase is added, corrected, removed and brought back", async ({ page, request }) => {      // with answers written here: nothing is saved
  const real = await (await request.post("/api/desk/finding_topic", { data: { company: COMPANY, topic: "account-fees" }, headers: await signed(request, "marta") })).json(), one = { id: 1, text: "Fees of Vela", state: "kept", origin: "person", language: "English", market: "Ireland", change: true };
  let phrases: object[] = [];
  await page.route("**/api/desk/finding_topic", route => route.fulfill({ json: { ...real, phrases } }));
  await page.route("**/api/desk/phrase_add", route => { phrases = [one]; return route.fulfill({ json: { added: 1, already: 1 } }); });
  await page.route("**/api/desk/phrase_set", route => { const { state, text } = route.request().postDataJSON(); phrases = state === "removed" ? [] : [{ ...one, text: text ?? one.text }]; return route.fulfill({ json: {} }); });
  await as(page, "marta"); await open(page, `/finding/account-fees?${AT}`);
  await page.getByLabel("Phrases, one on each line").fill("Fees of Vela\nWhat it costs"); await page.getByRole("button", { name: "Add", exact: true }).click();
  await expect(page.locator("form .wrong")).toContainText("1 phrase already there"); await expect(page.getByLabel("Phrases, one on each line")).toHaveValue("");
  await page.getByRole("button", { name: "Correct: Fees of Vela" }).click(); await expect(page.locator("#phrase")).toBeFocused();
  await page.keyboard.press("Escape"); await expect(page.locator("#phrase")).toHaveCount(0);
  await page.getByRole("button", { name: "Remove: Fees of Vela" }).click();
  await expect(page.getByText("Removed: “Fees of Vela”")).toBeVisible(); await expect(page.locator(".phrases")).toHaveCount(0);
  await page.getByRole("button", { name: "Undo" }).click(); await expect(page.locator(".phrases")).toContainText("Fees of Vela");
});

test("a new question is not saved until its test accepts the good reply and refuses the bad ones", async ({ page }) => {
  await as(page, "lena"); await open(page, `/tests/new?${AT}`);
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
  await as(page, "lena"); await open(page, `/experiments/abc?${AT}`);
  await expect(page.locator("#f-main")).toContainText("There is no such experiment");
  await open(page, `/experiments/abc/something?${AT}`); await expect(page.locator("#f-main")).toContainText("There is no such experiment");
});

test("the documentation is painted by the server, and is searched at the side", async ({ page }) => {
  await as(page, "alba");
  expect(await (await page.request.get("/how-it-works/screens/inbox")).text()).toContain('<h2 id="in-short">In short</h2>');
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
  await as(page, "alba");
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
  await page.locator(".nav").getByRole("link", { name: "Rules" }).click();
  await expect(page).toHaveURL(/\/policies/);
});

const products = async (page: Page) => { await page.getByRole("button", { name: "switch product" }).click(); return page.getByRole("navigation", { name: "Products" }); };

test("from here to another product of the portal, always in the same order", async ({ page }) => {
  await as(page, "alba"); await open(page, `/content?${AT}`);
  const button = page.getByRole("button", { name: "Company knowledge, switch product" }), list = await products(page);
  await expect(list.locator("b")).toHaveText(["Home", "Work", "Team knowledge", "Company knowledge"]);
  await expect(list.locator("[aria-current]")).toHaveCount(1); await expect(list.getByRole("link", { name: "Company knowledge" })).toHaveAttribute("aria-current", "true");
  await page.keyboard.press("Escape"); await expect(list).toBeHidden(); await expect(button).toBeFocused();
  await products(page); await page.locator("#f-main h1").click(); await expect(list).toBeHidden();
  await products(page); await list.getByRole("link", { name: "Company knowledge" }).click(); await expect(page).toHaveTitle("Company knowledge, Banco Alisio"); await expect(list).toBeHidden();
  await products(page); await list.getByRole("link", { name: /^Work/ }).click();
  await expect(page).toHaveURL("http://localhost:8012/work");
  await page.goBack(); await ready(page); await products(page); await list.getByRole("link", { name: "Home" }).click(); await expect(page).toHaveURL("http://localhost:8012/");
});

test("a product that does not answer is said, and the others are still there", async ({ page }) => {
  await as(page, "alba"); await open(page, `/content?${AT}`);
  await (await products(page)).getByRole("link", { name: "Team knowledge" }).click(); await ready(page);
  await expect(page.locator("#f-main h1")).toHaveText("Team knowledge isn't responding"); await expect(page.getByRole("button", { name: "Team knowledge, switch product" })).toBeVisible();
  await expect(page).toHaveTitle("Team knowledge"); await expect(page.locator(".nav a")).toContainText(["Demands", "Overview", "Content"]); await expect(page.locator("#f-help, #f-l-company")).toHaveCount(0);      // what is of a page of this web would lead nowhere
  const again = page.waitForRequest(r => r.isNavigationRequest() && new URL(r.url()).pathname === "/go/team-knowledge"); await page.getByRole("button", { name: "Try again" }).click(); await again; await ready(page);
  await (await products(page)).getByRole("link", { name: "Company knowledge" }).click(); await expect(page).toHaveTitle("Company knowledge, Banco Alisio");
  expect((await page.request.get("/go/company-knowledge")).status()).toBe(404); expect((await page.request.get("/go/constructor")).status()).toBe(404);      // only the products of the other web
});

test("when it is this one that does not answer, the way to the others is still there", async ({ page }) => {
  await as(page, "alba"); await page.route("**/api/desk/*", r => r.abort());
  await open(page, `/content?${AT}`);
  await expect(page.locator("#f-main h1")).toHaveText("Company knowledge isn't responding"); await expect(page.locator("#f-main")).toContainText("You can still go to Work and Team knowledge.");
  await expect(page.locator("#f-person")).toBeVisible(); await expect((await products(page)).getByRole("link", { name: /^Work/ })).toBeVisible();
  await page.unroute("**/api/desk/*"); await page.keyboard.press("Escape"); await page.getByRole("button", { name: "Try again" }).click();
  await expect(page.locator("#f-main h1")).toHaveText("Content"); expect(failed.splice(0).length).toBeGreaterThan(0);      // the browser notes the calls that did not arrive
});

test("a program in Python that never answers is not waited for without end", async ({ page }) => {
  test.setTimeout(40_000);
  await as(page, "alba"); await page.route("**/api/desk/companies", () => {});
  await page.goto(`/content?${AT}`); await expect(page.locator("#f-main h1")).toHaveText("Company knowledge isn't responding", { timeout: 20_000 });
});

test("the first page is what the company asks, by area, and the ones that nobody has approved say so", async ({ page }) => {
  await as(page, "jon"); await open(page, `/?${AT}`);
  await expect(page).toHaveURL(`/demands?${AT}`); await expect(page).toHaveTitle("Company knowledge, Banco Alisio"); await expect(page.locator(".nav [aria-current]")).toHaveText("Demands");
  const main = page.locator("#f-main"), area = (name: string) => main.locator("section", { has: page.getByRole("heading", { name, exact: true }) });
  await expect(main.locator("h2")).toHaveText(["Legal", "Data Protection", "Security", "Trust & Safety"]);
  await expect(area("Data Protection").getByRole("link")).toHaveCount(2); await expect(area("Data Protection")).toContainText("Ask Samir Haddad"); await expect(area("Trust & Safety")).toContainText("Nobody has been named to ask yet");
  await expect(main).toContainText("Nobody has approved them."); await expect(area("Legal").getByRole("listitem")).toContainText("Loaded, not approved by anyone");
  await expect(main).not.toContainText("Each personal offer says why");      // only a draft
  await expect(main.getByRole("button", { name: /write|change|retire/i })).toHaveCount(0);
  const old = main.getByRole("link", { name: "A notice shows at most the last four figures of a card" }); await expect(old).toBeHidden();
  await main.getByText("Retired, 1 demand").click(); await expect(old).toBeVisible(); await expect(main).toContainText("Retired since 14 October");
});

test("a demand is found by a word, and says what it asks, why, when and who answers", async ({ page }) => {
  await as(page, "jon"); await open(page, `/demands?${AT}`);
  const main = page.locator("#f-main"), box = page.getByLabel("Search the demands"); await expect(box).not.toBeFocused();
  await box.fill("notices"); await box.press("Enter");
  await expect(main.locator("h1")).toHaveText("Results for “notices”"); await expect(page).toHaveURL(/words=notices/); await expect(main.locator("mark").first()).toHaveText("notice");
  await expect(main.getByRole("link", { name: "Team knowledge" })).toHaveAttribute("href", "/go/team-knowledge");
  await main.getByRole("link", { name: "A notice sent outside the app never shows a card number" }).click();
  await expect(main.locator("h1")).toHaveText("A notice sent outside the app never shows a card number");
  for (const text of ["Demand from Security", "also the last four", "Anybody near a locked phone", "without opening the app", "Vera Lindqvist", "not a company decision", "No source. Ask Vera Lindqvist why."]) await expect(main).toContainText(text);
  await page.goBack(); await expect(box).toHaveValue("notices"); await main.getByRole("link", { name: "Clear search" }).click(); await expect(main.locator("h1")).toHaveText("Company knowledge");
  await box.fill("nothinglikethis"); await box.press("Enter"); await expect(main).toContainText("No demands match “nothinglikethis”.");
});

test("a search is cleared also by whoever came in without the company in the address", async ({ page }) => {
  await as(page, "jon"); await open(page, "/"); await expect(page).toHaveURL(`/demands?${AT}`);
  const title = page.locator("#f-main h1"), search = async () => { await page.getByLabel("Search the demands").fill("notices"); await page.getByRole("button", { name: "Search", exact: true }).click(); await expect(title).toHaveText("Results for “notices”"); };
  for (const back of [() => page.getByRole("link", { name: "Clear search" }).click(), () => page.locator(".nav").getByRole("link", { name: "Demands" }).click(), () => page.goBack()]) {
    await search(); await back(); await expect(title).toHaveText("Company knowledge"); await expect(page.locator("#f-main h2")).toHaveCount(4);
  }
});

test("an old link to a retired demand says first that it is, and leads to the new one", async ({ page }) => {
  await as(page, "jon"); await open(page, `/demands/last-four-figures-in-notices?${AT}`);
  const said = page.locator("#f-main .notice").first(); await expect(said).toContainText("Retired on 14 October. This one replaces it:");
  expect((await said.boundingBox())!.y).toBeLessThan((await page.locator("#f-main h1").boundingBox())!.y);
  await said.getByRole("link").click(); await expect(page.locator("#f-main h1")).toHaveText("A notice sent outside the app never shows a card number");
  await open(page, `/demands/offers-say-why?${AT}`); await expect(page.locator("#f-main")).toContainText("There is no such demand."); expect(failed.splice(0)).toHaveLength(1);      // a draft is not even said to exist
  await open(page, "/demands?company=tienda-marejada"); await expect(page.locator("#f-main")).toContainText("No demands yet. Until there are, nothing here applies to your work.");
});

test("whoever came from an epic goes back to it, also after reading three demands", async ({ page }) => {
  await as(page, "jon"); await open(page, `/demands/last-four-figures-in-notices?${AT}&back=${encodeURIComponent("/epics/OFE-2/requirements#file-prd")}`);
  const main = page.locator("#f-main"), back = main.getByRole("link", { name: "Back to OFE-2" }); await expect(back).toBeVisible();
  expect((await back.boundingBox())!.y).toBeLessThan((await main.locator("h1").boundingBox())!.y);
  await main.locator(".notice").first().getByRole("link").click(); await expect(main.locator("h1")).toHaveText("A notice sent outside the app never shows a card number"); await expect(back).toBeVisible();
  await main.getByRole("link", { name: "Demands" }).click(); await expect(main.locator("h1")).toHaveText("Company knowledge"); await expect(back).toBeVisible();
  await page.getByLabel("Search the demands").fill("offers"); await page.getByRole("button", { name: "Search", exact: true }).click(); await expect(main.locator("h1")).toHaveText("Results for “offers”");
  await main.getByRole("link", { name: /personal offers gets none/ }).click(); await expect(main.locator("h1")).toHaveText("A customer who has said no to personal offers gets none");
  await page.keyboard.press("Escape"); await back.click(); await expect(page).toHaveURL("http://localhost:8012/epics/OFE-2/requirements?returned=1#file-prd");
});

test("whoever goes on by the bar has changed the subject, and a made-up way back is not offered", async ({ page }) => {
  await as(page, "jon"); await open(page, `/demands/no-offers-after-a-no?${AT}&back=/epics/OFE-2`); const back = page.getByRole("link", { name: /^Back to/ }); await expect(back).toBeVisible();
  await (await products(page)).getByRole("link", { name: "Company knowledge" }).click(); await expect(page.locator("#f-main h1")).toHaveText("Company knowledge"); await expect(back).toHaveCount(0);
  await open(page, `/demands/no-offers-after-a-no?${AT}`); await expect(back).toHaveCount(0);
  await open(page, `/demands/no-offers-after-a-no?${AT}&back=${encodeURIComponent("//elsewhere.test/epics/OFE-2")}`); await expect(back).toHaveCount(0);
  const { headers } = await page.request.get(`/go/work?to=${encodeURIComponent("https://elsewhere.test/epics/OFE-2")}`, { maxRedirects: 0 }).then(async r => ({ headers: r.headers() })); expect(headers.location).toBe("http://localhost:8012/work");
});

test("the box of the bar takes what is written to the other web, that looks for it in every product", async ({ page }) => {
  await as(page, "jon"); await open(page, `/demands?${AT}`); const box = page.getByRole("textbox", { name: "Find something by name or code" });
  await page.locator("#f-main h1").click(); await page.keyboard.press("/"); await expect(box).toBeFocused(); await box.fill("DEC-040 & more"); await box.press("Enter");
  await expect(page).toHaveURL("http://localhost:8012/find?q=DEC-040+%26+more");
  await open(page, `/demands?${AT}`); await page.getByLabel("Search the demands").fill("a/b"); await expect(page.getByLabel("Search the demands")).toHaveValue("a/b");      // a slash that is written is a slash
  await page.setViewportSize({ width: 390, height: 844 }); await expect(box).toBeHidden(); await page.getByRole("button", { name: "Find something by name or code" }).click(); await expect(box).toBeFocused();
  await box.fill("OFE-2"); await page.keyboard.press("Escape"); await expect(box).toBeHidden(); await page.getByRole("button", { name: "Find something by name or code" }).click(); await expect(box).toHaveValue("OFE-2");
  await page.getByRole("button", { name: "Close" }).click(); await expect(box).toBeHidden(); await expect(page.getByRole("button", { name: "Find something by name or code" })).toBeFocused(); expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
});

test("the other web asks for a demand with its key, and nobody else can", async ({ request }) => {
  expect((await request.post("/portal/demand", { data: { id: "no-offers-after-a-no" } })).status()).toBe(401);
  expect((await request.post("/portal/demand", { data: { id: "no-offers-after-a-no" }, headers: await signed(request, "alba") })).status()).toBe(401);      // to have signed in is not enough
  expect((await request.post("/portal/demands", { data: { called: "offers" }, headers: await signed(request, "alba") })).status()).toBe(401);
  expect((await request.post("/portal/saying", { data: { words: ["offers"] }, headers: await signed(request, "alba") })).status()).toBe(401);
});

test("without the other web, there is no bar of the portal and the header has everything", async ({ page }) => {
  await as(page, "alba"); await open(page, `http://localhost:3011/?${AT}`);
  await expect(page).toHaveTitle("OntAll, Banco Alisio"); await expect(page.locator(".portal")).toHaveCount(0);
  await expect(page.locator(".top .brand")).toHaveText("OntAll"); await expect(page.locator(".top #f-person")).toContainText("Alba"); await expect(page.locator(".nav")).not.toContainText("Overview");
  await page.locator(".nav").getByRole("link", { name: "Demands" }).click(); await expect(page.locator("#f-main h1")).toHaveText("Demands");
  expect((await page.request.get("http://localhost:3011/go/work")).status()).toBe(404);
});

test("addresses", async ({ page: { request }, page }) => {
  await as(page, "alba");
  for (const [old, now] of [["/agent", "/cases"], ["/console", "/profile"], ["/console?company=x", "/profile?company=x"], ["/console/content/topic/a.b?company=x&market=ES", "/content/topic/a.b?company=x&market=ES"], ["/how-it-works.html", "/how-it-works"], ["/reviews?company=x", "/inbox?company=x"]]) {
    const r = await request.get(old, { maxRedirects: 0 });
    expect([r.status(), r.headers().location], old).toEqual([307, now]);
  }
  expect(new URL((await request.get("/console//example.com")).url()).hostname).toBe("localhost");      // never to another site
  for (const path of ["/nothing", "/server.py", "/how-it-works/nothing", "/docs/..%2fserver.py", "/docs/pending.yaml"]) expect((await request.get(path)).status(), path).toBe(404);
});

test("only this computer can use it", async ({ page: { request }, page }) => {
  await as(page, "alba"); await request.get("/");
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
  await as(page, "alba"); await open(page, `/bench/lucia?${AT}`);
  const text = page.getByLabel("Message", { exact: true });
  await text.fill("Raise my limit"); await text.press("Enter"); await expect(page.getByRole("heading", { name: "Raise the limit" })).toBeVisible(); await expect(text).toBeFocused();
  await page.getByRole("link", { name: /^Bruno/ }).click(); await expect(page.locator("#f-main h1")).toHaveText("Chat as Bruno"); await expect(page.getByText("Raise my limit")).toHaveCount(0);
  await page.getByRole("link", { name: /^Lucía/ }).click();
  await page.getByRole("button", { name: "Another amount" }).click(); await page.getByLabel("Another amount").fill("650"); await page.locator(".change").getByRole("button", { name: "Send" }).click();
  await expect(page.getByText("It is 650 € now")).toBeVisible(); await expect(page.getByText("Answer: Another amount: 650")).toBeVisible();
  expect(said).toMatchObject([{ id: "abc", text: "Raise my limit" }, { id: "abc", yes: false, change: 650 }]);
  await page.getByRole("button", { name: "New conversation" }).click(); await expect(page.getByText("Raise my limit")).toHaveCount(0);
});
