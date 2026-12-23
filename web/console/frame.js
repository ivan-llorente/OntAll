// The frame of the console: who you are, the menu, and the page of the address. Each page is a module, <screen>.js, that exports
// show(box, desk, ...rest): `rest` is what the address says after the screen. The server checks every permission: here nothing is decided.
const $ = id => document.getElementById(id);
export const make = (tag, cls, ...inside) => { const e = document.createElement(tag); if (cls) e.className = cls; e.append(...inside); return e; };

const stored = key => { try { return localStorage.getItem(key); } catch { return null; } };     // a browser may forbid it: then nothing is remembered
const store = (key, value) => { try { value ? localStorage.setItem(key, value) : localStorage.removeItem(key); } catch { /* not remembered */ } };
const asked = () => new URLSearchParams(location.search).get("company");
const address = (path, more = {}) => `${path}?${new URLSearchParams({ ...Object.fromEntries(Object.entries(more).filter(([, v]) => v)), company })}`;     // `more`: what else the page needs to open the same again

let company, companies = {}, person = null, turn = 0;

async function call(name, body = {}, as = person) {
  let r;
  try {
    r = await fetch(`/api/desk/${name}`, { method: "POST", headers: { "Content-Type": "application/json", ...(as ? { "X-Person": as } : {}) }, body: JSON.stringify({ company, ...body }) });
  } catch { throw new Error("The server does not answer. Is server.py running?"); }
  const data = await r.json().catch(() => ({ error: "The server gave an answer that this page does not understand." }));
  if (!r.ok) throw Object.assign(new Error(data.error), { status: r.status, field: data.field });
  return data;
}

function tell(title, text, again) {     // a page that cannot be shown says why, and lets you try again if it makes sense
  const box = make("p", "notice", text), rest = [];
  if (again) { const b = make("button", "", "Try again"); b.onclick = again; rest.push(make("div", "", b)); }
  $("main").replaceChildren(make("h1", "", title), box, ...rest); $("said").textContent = text;
}

const options = (select, all, value) => { select.replaceChildren(...all.map(([v, text]) => { const o = make("option", "", text); o.value = v; return o; })); select.value = value; };

async function begin() {     // the company, and who there is in it
  const now = ++turn;
  company = asked() || stored("console-company");
  $("main").replaceChildren(make("p", "note", "Loading…"));
  try {
    companies = await list();
    if (now !== turn) return;
    if (!companies[company]) {
      if (asked()) { nobody(); paintCompany(); return tell("There is no such company", "The address names a company that is not loaded. Pick another one above."); }
      company = Object.keys(companies)[0];
      if (!company) return tell("Nothing is loaded", "Run: python load.py", begin);
    }
    store("console-company", company);
    if (!asked()) history.replaceState(null, "", address(location.pathname));
    paintCompany();
    const { people } = await call("sign_in", {}, null);
    if (now !== turn) return;
    const last = stored(`console-person-${company}`);
    person = people.some(p => p.id === last) ? last : null;
    options($("person"), [["", "Nobody yet"], ...people.map(p => [p.id, `${p.name} · ${p.role}`])], person || "");
    $("l-person").hidden = !people.length;
    if (!people.length) { nobody(); return tell("Nobody uses this console yet", "This company has no people. Add them in people.yaml, in its folder, and run: python load.py"); }
    await show();
  } catch (e) { if (now === turn) { nobody(); tell("The console did not open", e.message, begin); } }
}

const list = async () => (await call("companies", {}, null)).companies;

function paintCompany() {
  $("company-name").textContent = companies[company] || ""; $("brand").href = companies[company] ? address("/console") : "/console";
  options($("company"), Object.entries(companies), companies[company] ? company : "");
  $("l-company").hidden = Object.keys(companies).length < 2 && !!companies[company];
}

function nobody() { person = null; $("who").textContent = ""; $("sections").replaceChildren(); if (!companies[company]) $("l-person").hidden = true; }

async function show() {     // the page of the address, for the person chosen
  const now = ++turn, [, , screen, ...rest] = location.pathname.replace(/\/+$/, "").split("/").map(x => { try { return decodeURIComponent(x); } catch { return x; } });
  document.title = `Console · ${companies[company]}`;
  if (!person) { nobody(); return tell("Who are you?", "Pick who you are first."); }
  $("main").replaceChildren(make("p", "note", "Loading…"));
  let title = "This page did not open";
  try {
    const me = await call("me");
    if (now !== turn) return;
    $("who").textContent = `${me.name} · ${me.role}`;
    $("sections").replaceChildren(...me.sections.map(s => { const a = make("a", "", s.name); a.href = address(`/console/${s.id}`); if (s.id === screen) a.setAttribute("aria-current", "page"); return a; }));
    if (screen) {
      const found = await call("screen", { screen });
      if (now !== turn) return;
      title = found.name;
      if (!found.ready) return tell(title, "This section is not built yet.");
      document.title = `${title} · ${companies[company]}`;
    }
    const page = await import(`/console/${screen || "home"}.js`), box = make("div");
    await page.show(box, { call, make, address, visit, me, options, say: text => { $("said").textContent = text; } }, ...rest);
    if (now !== turn) return;
    $("main").replaceChildren(...box.childNodes);
    $("said").textContent = `${$("main").querySelector("h1")?.textContent || title}. You are ${me.name}.`;
  } catch (e) { if (now === turn) tell(title, e.message, [400, 403].includes(e.status) ? null : show); }
}

export function visit(path, more) { history.pushState(null, "", address(path, more)); $("main").focus(); return show(); }

$("person").onchange = () => { person = $("person").value || null; store(`console-person-${company}`, person); show(); };
$("company").onchange = () => { history.pushState(null, "", `/console?company=${encodeURIComponent($("company").value)}`); begin(); };
document.addEventListener("click", e => {     // links to pages of the console do not reload it
  const a = e.target.closest?.("a[href^='/console']");
  if (!a || e.defaultPrevented || e.button || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
  const to = new URL(a.href);
  e.preventDefault(); visit(to.pathname, Object.fromEntries(to.searchParams));
});
addEventListener("popstate", () => asked() === company ? show() : begin());
begin();
