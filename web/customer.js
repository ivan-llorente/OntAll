// The customer's page: /chat/<customer>. Its fixed texts come from the company's cards, in every language, and never from the model.
// Here nothing is decided: the server says what there is to show, and only what a customer may read.
import { make } from "./dom.js";

const $ = id => document.getElementById(id), said = $("said"), text = $("text"), choose = $("choose");
const asked = new URLSearchParams(location.search).get("company"), customer = (() => { try { return decodeURIComponent(location.pathname.split("/")[2] || ""); } catch { return ""; } })();
let page, id = null, busy = false, fixed = null, language = "en", latest = null;     // `fixed`: the language that the customer chose. null: the one they write in
const painted = [];     // what changes when the language does: [element, how to write it again]

const button = (work, cls = "") => { const b = make("button", cls); b.type = "button"; b.onclick = work; return b; };
const t = (name, blanks = {}) => Object.entries(blanks).reduce((all, [k, v]) => all.replace(`{${k}}`, v), page.texts[name][language] ?? page.texts[name].en);
function live(element, write) { painted.push([element, write]); write(element); return element; }     // written now, and again in each new language
const named = (element, name, blanks) => live(element, e => { e.textContent = t(name, blanks?.()); });
const day = iso => new Intl.DateTimeFormat(language, { dateStyle: "long", timeZone: "UTC" }).format(new Date(iso));

async function post(name, body = {}) {
  const r = await fetch(`/api/chat/${name}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  if (!r.ok) throw new Error(r.status);
  return r.json();
}
let begun = null;     // two presses at once are still one conversation
async function call(name, body) {
  begun ??= post("start", { company: page.company, customer, language: fixed });
  try { id = (await begun).id; } catch (e) { begun = null; throw e; }
  return post(name, { id, language: fixed, ...body });
}

function speak(to) {     // the language of the page. What has already been said stays as it was
  if (!page.texts.hello[to] || to === language) return;
  language = to; paint();
}
function paint() {
  document.documentElement.lang = language;
  for (let n = painted.length; n--;) painted[n][0].isConnected ? painted[n][1](painted[n][0]) : painted.splice(n, 1);
}

// ---- The messages
const down = () => { said.scrollTop = said.scrollHeight; scrollTo(0, document.body.scrollHeight); };     // on a very short screen it is the page that moves
function tell(words, lang) { const e = make("span", "", words); if (lang) e.lang = lang; $("told").replaceChildren(e); }     // for whoever listens to the page
function add(cls, who, ...inside) {
  const m = make("div", `msg ${cls}`, live(make("span", "only-read"), e => { e.textContent = `${t(who)}: `; }), ...inside);
  said.append(m); down(); return m;
}
const from = (words, lang) => { const s = make("span", "", words); s.lang = lang; return s; };
const fixedText = (name, blanks) => { const m = add("", "assistant", named(make("span"), name, blanks)); tell(m.lastChild.textContent, language); return m; };
const options = (...buttons) => { const row = make("div", "row choice", ...buttons); said.append(row); down(); return row; };
const clear = () => { said.querySelectorAll(".choice").forEach(x => x.remove()); };
const back = () => { if (document.activeElement === document.body || !document.activeElement) text.focus({ preventScroll: true }); };      // whoever was on a button that is gone

function question(q) {
  const verify = q.kind === "verify", go = body => () => { clear(); send("answer", body); };
  add("fixed", "assistant", q.text ? from(q.text, language) : named(make("span"), "verify"));
  options(...(verify ? [named(button(go({ yes: true }), "main"), "verify_yes"), named(button(go({ yes: false, failed: true })), "verify_fail"), named(button(go({ yes: false })), "not_now")]
    : [named(button(go({ yes: true }), "main"), "confirm_yes"), named(button(go({ yes: false })), "confirm_no")]));
}

function piece(p) {     // as it was written, in English
  const original = make("div", "stack", make("h3", "", p.name), make("p", "", p.text));
  original.lang = "en";
  if (Object.keys(p.terms).length) original.append(make("dl", "facts", ...Object.entries(p.terms).flatMap(([k, v]) => [make("dt", "", k.replaceAll("_", " ")), make("dd", "", String(v))])));
  const about = live(make("p", "note small"), e => { e.textContent = [country(), t("original"), ...(p.reviewed ? [t("reviewed", { date: day(p.reviewed) })] : [])].join(" · "); });
  const links = p.links.map(where => { const a = named(make("a"), "public_source"); a.href = where; a.target = "_blank"; a.rel = "noopener noreferrer"; return a; });
  return make("div", "stack boxed", original, about, ...links);
}
const country = () => page.countries[language] ?? page.countries.en;

function under(r) {     // what goes below a reply: where it comes from, not right, and the same in easier words
  const box = make("div", "under"), row = make("div", "row");
  if (r.sources.length) row.append(make("details", "fold", named(make("summary"), "source"), ...r.sources.map(piece)));
  row.append(wrong(r.message));
  if (!r.question) { latest = named(button(() => { latest?.remove(); latest = null; send("simpler", {}); }, "plain"), "simpler"); row.append(latest); }
  if (!r.sources.length && r.looked.length) box.append(live(make("p", "note small"), e => { e.textContent = t("looked_at", { topics: r.looked.join(", ") }); }));
  box.append(row); said.append(box); down();
}

function wrong(message) {
  const name = `wrong-${message}`, note = make("textarea"), error = make("p", "wrong"), go = make("button", "main"), form = make("form", "stack boxed");
  const kinds = ["not_true", "no_answer", "not_clear"].map((kind, n) => {
    const input = make("input"); input.type = "radio"; input.name = name; input.value = kind; input.required = !n;
    return make("label", "check", input, named(make("span"), kind));
  });
  note.rows = 2; note.maxLength = 1000; error.setAttribute("role", "alert");
  form.append(make("fieldset", "", named(make("legend"), "what_wrong"), ...kinds), make("label", "field", named(make("span"), "note"), note), error, named(go, "send"));
  const all = make("details", "fold", named(make("summary"), "not_right"), form);
  form.onsubmit = async e => {
    e.preventDefault(); go.disabled = true; error.textContent = "";
    try {
      await call("report", { message, kind: form.elements[name].value, note: note.value });
      const thanks = make("div", "stack boxed", named(make("p"), "thanks"), named(button(() => person({})), "ask_person"));
      thanks.tabIndex = -1; all.replaceWith(thanks); thanks.focus();
    } catch { error.textContent = t("failed"); go.disabled = false; }
  };
  return all;
}

async function send(name, body, mine) {
  busy = true; $("send").setAttribute("aria-disabled", "true"); latest?.remove(); latest = null;
  const wait = add("", "assistant", "…"); tell(t("writing"), language);
  let r;
  try { r = await call(name, body); } catch {
    if (mine && !text.value) { text.value = mine; grow(); }      // what they wrote is not lost
  }
  wait.remove(); busy = false; $("send").removeAttribute("aria-disabled");
  if (!r) { fixedText("failed"); return back(); }
  if (r.first.length && choose.open) choose.close();     // nothing covers an emergency
  if (!fixed) speak(r.language);
  const place = [...r.first.map(x => add("fixed", "assistant", from(x, r.language))), ...(r.reply ? [add("", "assistant", from(r.reply, r.language))] : [])][0];
  if (r.reply) under(r);
  r.notices.forEach(x => add("fixed", "assistant", from(x, r.language)));
  if (r.question) question(r.question);
  tell([...r.first, r.reply, ...r.notices, r.question?.text].filter(Boolean).join(" "), r.language);
  back();
  if (place && place.getBoundingClientRect().top < $("top").getBoundingClientRect().bottom) place.scrollIntoView();     // a long reply is read from its beginning
}

// ---- A person. It does not wait for the assistant, nor needs it
async function person(body) {
  clearTeams();
  let r;
  try { r = await call("person", body); } catch { fixedText("failed"); return back(); }
  if (r.teams) {
    fixedText("which_team");
    const row = options(...r.teams.map(x => live(button(() => person({ team: x.id })), e => { e.textContent = x.names[language]; })), ...(r.unsure ? [named(button(() => person({ unsure: true })), "not_sure")] : []));
    row.classList.add("teams"); row.firstChild.focus({ preventScroll: true });
    return;
  }
  const name = () => ({ department: r.team.names[language] });
  if (r.already) { fixedText("already", name); return back(); }
  r.texts.forEach(x => add("fixed", "assistant", from(x, language)));
  const hours = add("", "assistant", live(make("span"), e => {      // the cards only say it in English, except when it is always
    const [before, after] = t("hours").split("{hours}"), h = from(r.team.all_day ? t("all_day") : r.team.hours, r.team.all_day ? language : "en");
    e.replaceChildren(before, h, after);
  }));
  tell([...r.texts, hours.lastChild.textContent].join(" "), language);
  back();
}
const clearTeams = () => { said.querySelectorAll(".teams").forEach(x => x.remove()); };

function theft() {
  clearTeams(); fixedText("theft_ask", () => ({ department: page.urgent.names[language] }));
  const row = options(named(button(() => person({ urgent: true }), "main"), "yes_now"), named(button(() => { clearTeams(); back(); }), "not_now"));
  row.classList.add("teams"); row.firstChild.focus({ preventScroll: true });
}

// ---- The language of the replies and of the page
function languages() {
  const pick = to => () => { fixed = to; choose.close(); speak(to ?? language); $("language").focus(); };
  const one = to => { const b = button(pick(to), "pick"); b.textContent = page.texts.language_name[to]; b.lang = to; b.setAttribute("aria-pressed", fixed === to); return make("li", "", b); };
  const own = named(button(pick(null), "pick"), "my_language"), title = make("h2", "", t("language")); own.setAttribute("aria-pressed", fixed === null); title.id = "choose-title";
  const close = button(() => choose.close()); close.textContent = t("close");
  choose.replaceChildren(title, make("ul", "list", make("li", "", own), ...page.languages.here.map(one)), ...(page.languages.others.length ? [make("ul", "list more", ...page.languages.others.map(one))] : []), close);
  choose.showModal(); choose.querySelector("[aria-pressed=true]").focus();
}

const grow = () => { text.style.height = ""; if (text.value) text.style.height = `${text.scrollHeight + 2}px`; };
function write() {
  const words = text.value.trim();
  if (!words || busy) return;
  clear(); add("me", "you", words); text.value = ""; grow(); send("message", { text: words }, words);
}

// ---- Who is it: the sign-in is simulated, so this part is for whoever tests, and in English
function simulated(...inside) { const p = make("div", "row simulated note small", ...inside); p.lang = "en"; return p; }
const link = (words, href) => { const a = make("a", "", words); a.href = href; return a; };
const where = path => `${path}?${new URLSearchParams({ company: page.company })}`;

function pick() {
  const list = make("ul", "list", ...page.customers.map(c => { const a = link("", where(`/chat/${encodeURIComponent(c.id)}`)); a.append(make("span", "", c.name), make("span", "", c.market)); return make("li", "", a); }));
  said.append(make("div", "stack", make("h1", "", page.name), make("p", "", customer ? "There is no such customer. Pick another one." : "Simulated sign-in: which customer are you?"), page.customers.length ? list : make("p", "", "This company has no customers. Run: python load.py"), simulated(link("Test bench", where("/bench")))));
}

async function begin() {
  try { page = await post("open", { company: asked, customer }); } catch { page = { missing: "The page did not open. Is server.py running?" }; }
  if (page.missing) return said.append(make("p", "notice", page.missing));
  document.title = page.name;
  if (!page.customer) return pick();
  language = page.main; document.documentElement.lang = language;
  $("company").textContent = page.name;
  live($("assistant"), e => { e.textContent = t("assistant"); document.title = `${page.name}, ${t("assistant")}`; });
  live($("language"), e => { e.textContent = t("language_name"); e.setAttribute("aria-label", `${t("language")}: ${t("language_name")}`); });
  live($("person"), e => { e.textContent = t("person"); e.setAttribute("aria-label", `${t("person")}: ${t("ask_person")}`); });
  named($("write"), "write"); live(text, e => { e.placeholder = t("write"); }); named($("send"), "send");
  live($("contract"), e => { e.textContent = t("contract", { market: country() }); });
  if (page.urgent) { live($("theft"), e => { e.textContent = [t("theft"), ...(page.urgent.all_day ? [t("all_day")] : [])].join(", "); }); $("theft").hidden = false; }
  $("top").hidden = $("foot").hidden = false;
  $("language").onclick = languages; $("person").onclick = () => person({}); $("theft").onclick = theft;
  $("form").onsubmit = e => { e.preventDefault(); write(); }; text.oninput = grow;
  text.onkeydown = e => { if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); write(); } };
  said.append(simulated(make("span", "", `Simulated sign-in: you are ${page.customer}.`), link("Change", where("/chat")), link("Test bench", where(`/bench/${encodeURIComponent(customer)}`))));
  fixedText("hello");
}
begin();
