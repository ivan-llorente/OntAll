// The frame of every page: the header, the side and the page of the address. Each page is a module, <page>.js, that exports
// show(box, desk, ...rest): `rest` is what the address says after the page. If it also exports `fill`, the page is as tall as the window
// and its panes scroll by themselves. The server checks every permission: here nothing is decided.
import { make } from "./dom.js";
export { make };

const $ = id => document.getElementById(`f-${id}`);
export const options = (select, all, value) => { select.replaceChildren(...all.map(([v, text]) => { const o = make("option", "", text); o.value = v; return o; })); select.value = value; };

const stored = key => { try { return localStorage.getItem(key); } catch { return null; } };     // a browser may forbid it: then nothing is remembered
const store = (key, value) => { try { value ? localStorage.setItem(key, value) : localStorage.removeItem(key); } catch { /* not remembered */ } };
const asked = () => new URLSearchParams(location.search).get("company");
const address = (path, more = {}) => {
  const all = new URLSearchParams({ ...Object.fromEntries(Object.entries(more).filter(([, v]) => v)), ...(company ? { company } : {}) });
  return all.size ? `${path}?${all}` : path;
};     // `more`: what else the page needs to open the same again
const narrow = matchMedia("(max-width: 900px)");

let company, companies = {}, person = null, everything = [], turn = 0, seen = "", about = null, last = "";

async function post(path, body, as) {
  let r;
  try {
    r = await fetch(`/api/${path}`, { method: "POST", headers: { "Content-Type": "application/json", ...(as ? { "X-Person": as } : {}) }, body: JSON.stringify(body) });
  } catch { throw new Error("The server does not answer. Is server.py running?"); }
  const data = await r.json().catch(() => ({ error: "The server gave an answer that this page does not understand." }));
  if (!r.ok) throw Object.assign(new Error(data.error), { status: r.status, field: data.field, now: data.now });
  return data;
}

function tell(title, text, name, work) {     // a page that cannot be shown says why, and what to do if there is something
  const rest = [];
  if (name) { const b = make("button", "main", name); b.onclick = work; rest.push(b); }
  $("side").hidden = true; $("main").className = "page"; $("main").removeAttribute("aria-busy");
  $("main").replaceChildren(make("div", "head", make("h1", "", title)), make("div", "notice", make("p", "", text), ...rest)); $("said").textContent = text;
}
const loading = () => { $("main").setAttribute("aria-busy", "true"); if (!$("main").childNodes.length) $("main").replaceChildren(make("div", "loading", make("span", "only-read", "Loading…"))); };

async function begin() {     // the company, and who there is in it
  const now = ++turn;
  company = asked() || stored("company"); seen = location.pathname + location.search; loading();
  try {
    ({ companies } = await post("desk/companies", {}));
    if (now !== turn) return;
    if (!companies[company]) {
      if (asked() && Object.keys(companies).length) { nobody(); $("nav").replaceChildren(); paintCompany(); return tell("There is no such company", "The address names a company that is not loaded. Pick another one in the header."); }
      company = Object.keys(companies)[0];
      if (!company) return await welcome(now);
    }
    store("company", company); paintCompany();
    const { people, menu } = await post("desk/sign_in", { company });
    if (now !== turn) return;
    everything = menu;
    const before = stored(`person-${company}`);
    person = people.some(p => p.id === before) ? before : null;
    options($("person"), [["", "Nobody yet"], ...people.map(p => [p.id, `${p.name}, ${p.role[0].toLowerCase()}${p.role.slice(1)}`])], person || "");
    $("l-person").hidden = !people.length;
    await show();
  } catch (e) { if (now === turn) { nobody(); tell("The page did not open", e.message, "Try again", begin); } }
}

async function welcome(now) {     // what opens when there is no company yet: the home page, which says how to begin, and the documentation
  const [, screen, ...rest] = location.pathname.replace(/\/+$/, "").split("/"), name = screen ? "how-it-works" : "home", box = make("div");
  if (screen && screen !== name) return tell("Nothing is loaded", "Run: uv run python load.py", "Try again", begin);
  const page = await import(`/static/${name}.js`);
  let side = null; paintHelp(screen);
  await page.show(box, { make, begin, address, move, say: text => { $("said").textContent = text; }, side: (title, nodes, open) => { side = { title, nodes, open }; } }, ...rest);
  if (now !== turn) return;
  paintSide(null, name, side); $("main").className = page.front ? "page front" : "page"; $("main").removeAttribute("aria-busy"); $("main").replaceChildren(...box.childNodes);
  document.title = "OntAll"; page.shown?.();
  document.getElementById(location.hash.slice(1))?.scrollIntoView();
}
const move = (path, more) => { history.replaceState(history.state, "", address(path, more)); seen = location.pathname + location.search; };
function paintHelp(screen) { $("help").hidden = screen === "how-it-works"; $("help").href = address(`/how-it-works/screens/${screen || "home"}`); }

function paintCompany() {
  $("brand").href = companies[company] ? address("/") : "/";
  options($("company"), Object.entries(companies), companies[company] ? company : "");
  $("l-company").hidden = Object.keys(companies).length < 2 && !!companies[company];
}

function nobody() { person = null; $("profile").hidden = true; if (!companies[company]) $("l-person").hidden = true; }

function paintMenu(menu, screen, rest) {
  $("nav").replaceChildren(...menu.map(({ name, pages }) => {
    const a = make("a", "", name); a.href = address(`/${pages[0].id}`);
    if (pages.some(p => p.id === screen)) a.setAttribute("aria-current", pages[0].id === screen && !rest.length ? "page" : "true");
    return a;
  }));
  screen ? $("brand").removeAttribute("aria-current") : $("brand").setAttribute("aria-current", "page");
  $("profile").hidden = !person; $("profile").href = address("/profile");
  screen === "profile" ? $("profile").setAttribute("aria-current", "page") : $("profile").removeAttribute("aria-current");
}

function paintSide(group, screen, side) {     // the pages of the group, if there are more than one, and below what the page brings
  const own = side?.nodes || [], shared = group?.pages.length > 1, kept = last === screen ? $("side").scrollTop : 0;
  $("side").hidden = !own.length && !shared; last = screen;
  const list = make("ul", "list"), nav = make("nav", own.length ? "group" : "", list); nav.setAttribute("aria-label", group?.name || "");
  if (shared) list.append(...group.pages.map(p => { const a = make("a", "", make("span", "", p.name)); a.href = address(`/${p.id}`); if (p.id === screen) a.setAttribute("aria-current", "page"); return make("li", "", a); }));
  $("side-in").replaceChildren(...(shared ? [nav] : []), ...own); $("side-title").textContent = side?.title || group?.name || "";
  $("side").open = !narrow.matches || !!side?.open; $("side").scrollTop = kept;
}

async function show(y = 0) {     // the page of the address, for the person chosen. `y`: how far down it was, when coming back to it
  if (!companies[company]) return begin();
  const now = ++turn, [, screen = "", ...rest] = location.pathname.replace(/\/+$/, "").split("/").map(x => { try { return decodeURIComponent(x); } catch { return x; } });
  if (!asked()) history.replaceState(history.state, "", address(location.pathname, Object.fromEntries(new URLSearchParams(location.search))) + location.hash);
  seen = location.pathname + location.search; openMenu(false); loading(); paintHelp(screen);
  const at = company, as = person;     // what the page asks for later is still for the company and the person it was opened with
  let title = "This page did not open", side = null;
  try {
    const me = as ? await post("desk/me", { company }, as) : null, menu = me?.menu || everything;
    if (now !== turn) return;
    paintMenu(menu, screen, rest);
    const found = screen === "profile" ? { name: "Profile", ready: true, person: true } : await post("desk/screen", { company, screen }, as);
    if (now !== turn) return;
    const group = found.inside || screen;     // a page inside another one is marked in the menu as that one
    if (found.inside) paintMenu(menu, group, [screen]);
    title = found.name; document.title = `${title}, ${companies[company]}`;
    if (!found.ready) return tell(title, "This page is not built yet.");
    if (found.person && !me) {
      if ($("l-person").hidden) return tell("Nobody works here yet", "This company has no staff. Add them in people.yaml, in its folder, and run: uv run python load.py");
      return tell("Who are you?", `${title} depends on what each person may do. Pick somebody of the staff in the header: the sign-in is simulated.`, "Choose", () => { openMenu(true); $("person").focus(); try { $("person").showPicker(); } catch { /* it has the focus */ } });
    }
    const page = await import(`/static/${screen || "home"}.js`), box = make("div");
    const desk = {
      call: (name, body = {}) => post(`desk/${name}`, { company: at, ...body }, as), api: (name, body = {}) => post(name, { company: at, ...body }, as),
      info: async () => { about ??= await post("info", {}); return { model: about.model, ...about.companies[at] }; },
      company: at, companyName: companies[at], me, menu, make, options, address, visit, begin,
      move: (path, more) => { if (now === turn) move(path, more); },
      alive: () => now === turn,     // false once another page has been opened
      side: (title, nodes, open) => { side = { title, nodes, open }; },     // `open`: on a narrow screen, whether it begins open
      say: text => { $("said").textContent = text; } };
    await page.show(box, desk, ...rest);
    if (now !== turn) return;
    paintSide(menu.find(g => g.pages.some(p => p.id === group)), group, side);
    $("main").className = page.fill ? "page fill" : page.front ? "page front" : "page"; $("main").removeAttribute("aria-busy"); $("main").replaceChildren(...box.childNodes);
    const name = $("main").querySelector("h1")?.textContent || title;
    document.title = `${page.front ? "OntAll" : name}, ${companies[company]}`; $("said").textContent = name;
    page.shown?.();     // what can only be done once it is in the document
    const to = location.hash && document.getElementById(location.hash.slice(1));
    to ? to.scrollIntoView() : scrollTo(0, y);
  } catch (e) { if (now === turn) tell(title, e.message, ...([400, 403].includes(e.status) ? [] : ["Try again", () => show()])); }
}

function visit(path, more, hash = "") {
  history.replaceState({ y: scrollY }, ""); history.pushState(null, "", address(path, more) + hash); $("main").focus({ preventScroll: true }); return show();
}

function openMenu(open) { $("top").classList.toggle("open", open); $("open").setAttribute("aria-expanded", open); }
$("open").onclick = () => openMenu($("open").getAttribute("aria-expanded") !== "true");
$("top").onkeydown = e => { if (e.key === "Escape" && $("open").getAttribute("aria-expanded") === "true") { openMenu(false); $("open").focus(); } };
narrow.onchange = () => { $("side").open = !narrow.matches; };
$("person").onchange = () => { person = $("person").value || null; store(`person-${company}`, person); show(); };
$("company").onchange = () => {     // the same page of the other company: the rest of the address was about this one
  company = $("company").value; const [, first] = location.pathname.split("/");
  history.pushState(null, "", address(`/${first}`)); begin();
};
document.addEventListener("click", e => {     // links between pages do not reload. The customer's page, /chat, is not one of these
  const a = e.target.closest?.("a[href^='/']");
  if (!a || a.target || e.defaultPrevented || e.button || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey || /^\/(static|api|chat)\b/.test(a.getAttribute("href"))) return;
  const to = new URL(a.href);
  e.preventDefault(); visit(to.pathname, Object.fromEntries(to.searchParams), to.hash);
});
addEventListener("popstate", e => {
  if (seen === location.pathname + location.search) return;      // only the part of the page, after #
  asked() === company ? show(e.state?.y) : begin();
});
begin();
