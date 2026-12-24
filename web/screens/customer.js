// The customer's page: /chat/<customer>. Its fixed texts come from the company's cards, in every language, and never from the model.
// Here nothing is decided: the server says what there is to show, and only what a customer may read.
import { people } from "./customer-person.js";
import { card, correct, make } from "./dom.js";

const $ = id => document.getElementById(id), said = $("said"), text = $("text"), choose = $("choose");
const query = new URLSearchParams(location.search), asked = query.get("company"),  customer = (() => { try { return decodeURIComponent(location.pathname.split("/")[2] || ""); } catch { return ""; } })();
let who = "customer", market = null;     // `who`: customer, visitor or representative. `market`: the country that somebody who has not signed in chose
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
  begun ??= post("start", page.as ? { company: page.company, as: page.as, speaks: language, language: fixed } : { company: page.company, customer, language: fixed });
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
let answered = null;     // how to leave the question that is waiting, with what was chosen
const clear = () => { answered?.(null); said.querySelectorAll(".choice").forEach(x => x.remove()); };
const back = () => { if (document.activeElement === document.body || !document.activeElement) text.focus({ preventScroll: true }); };      // whoever was on a button that is gone

function question(q) {     // the card stays in the conversation, without its buttons and with what was chosen
  const verify = q.kind === "verify", c = q.card, row = make("div", "row"), place = make("div", "stack", row);
  const press = (body, name, words, cls) => { const b = button(() => { answered(words ?? t(name)); send("answer", body); }, cls); if (words) { b.textContent = words; b.lang = lang; } else named(b, name); return b; };
  const lang = language;
  if (q.kind === "country") return which(q, lang);
  answered = close(place);
  if (verify) row.append(press({ yes: true }, "verify_yes", null, "main"), press({ yes: false, failed: true }, "verify_fail"), press({ yes: false, silent: true }, "verify_silent"), press({ yes: false }, "cancel"));
  else row.append(press({ yes: true }, "confirm_yes", c?.go, "main"), ...(c?.change ? [other()] : []), press({ yes: false }, "confirm_no"));
  function other() {
    const b = button(() => {
      const [form, input] = correct(c, { send: t("send"), cancel: t("cancel") }, (value, shown) => { answered(`${c.change.label}: ${shown}`); send("answer", { yes: false, change: value }); }, () => { place.replaceChildren(row); b.focus(); });
      place.replaceChildren(form); input.focus(); input.select?.(); down();
    });
    b.textContent = c.change.label; b.lang = lang; return b;
  }
  const inside = c ? card(c, place) : make("div", "change", make("p", "", q.text), place);
  inside.lang = lang; add("fixed wide", "assistant", inside);
}

const close = place => chosen => { answered = null; place.replaceChildren(chosen === null ? named(make("p", "note"), "not_confirmed") : named(make("p", "note"), "your_answer", () => ({ answer: chosen }))); };

function which(q, lang) {     // the answer depends on the country, and the code asks for it: never the model, and never supposed from the language
  const place = make("div", "stack"), names = Object.entries(page.markets), row = make("div", "row", ...names.map(([m, called]) => live(button(() => { answered(called[language]); send("country", { market: m }); }), e => { e.textContent = called[language]; })));
  answered = chosen => { answered = null; place.replaceChildren(chosen === null ? named(make("p", "note"), "not_confirmed") : named(make("p", "note"), "your_answer", () => ({ answer: chosen }))); };
  place.append(row);
  const inside = make("div", "change", make("p", "", q.text), place);
  inside.lang = lang; add("fixed wide", "assistant", inside);
}

function ended(r, lang) {     // how a change ended, in the words of the code. The time is the one of the customer's country
  const text = from(r.text, lang), at = r.at ? [named(make("small"), "read_at", () => ({ time: r.at }))] : [];
  if (r.card) { const c = card(r.card, make("p", "", r.text)); c.lang = lang; return add("fixed wide", "assistant", c); }
  return add(`fixed ended ${r.state}`, "assistant", text, ...at);
}

// ---- The person who has the case. They write in the same conversation, and what they prepare is confirmed like anything else
const by = (names, name) => live(make("b"), e => { e.textContent = t(name, { department: names[language] ?? names.en }); });
function colleague({ names, message: m }) {     // with a translation, what they wrote is always there too
  const own = m.original ? [live(make("small"), e => { e.textContent = t("auto_translated"); }), make("details", "fold", named(make("summary"), "see_original"), from(m.original, m.written_in))] : [];
  add("person", "person", by(names, "from_person"), from(m.text, m.language), ...own);
  tell(`${t("from_person", { department: names[language] ?? names.en })}: ${m.text}`, m.language);
}
function prepared({ prepared: id, names, question: q, language: lang }) {     // it waits apart from what the assistant asks, so writing something else does not answer it
  const verify = q.kind === "verify", place = make("div", "stack"), error = make("p", "wrong"), end = close(place), waits = answered;
  const press = (body, name, words, cls) => {
    const b = button(async () => {
      if (place.dataset.sent) return;
      place.dataset.sent = "1"; error.textContent = "";
      let r;
      try { r = await call("prepared", { prepared: id, kind: q.kind, ...body }); } catch { delete place.dataset.sent; error.textContent = t("failed"); return; }
      const mine = answered; end(words ?? t(name)); answered = mine;
      r.results.forEach(x => ended(x, r.language)); if (r.question) prepared({ prepared: id, names, question: r.question, language: r.language });
      tell([...r.results.map(x => x.text), r.question?.text].filter(Boolean).join(" "), r.language); if (r.checking) watch(); back();
    }, cls);
    if (words) { b.textContent = words; b.lang = lang; } else named(b, name); return b;
  };
  error.setAttribute("role", "alert");
  place.append(make("div", "row", ...(verify ? [press({ yes: true }, "verify_yes", null, "main"), press({ failed: true }, "verify_fail"), press({ silent: true }, "verify_silent"), press({}, "cancel")] : [press({ yes: true }, "confirm_yes", q.card?.go, "main"), press({}, "confirm_no")])), error);
  const inside = q.card ? card(q.card, place) : make("div", "change", make("p", "", q.text), place);
  inside.lang = lang; add("fixed wide", "person", by(names, "prepared"), inside); answered = waits;
  tell([t("prepared", { department: names[language] ?? names.en }), q.text, q.card?.warning].filter(Boolean).join(" "), lang);
}

let watching = false, last = 0;     // while something is not confirmed, the page asks how it went
async function watch() {
  if (watching) return;
  watching = true;
  for (let on = true, misses = 0, wait = 3000; on && misses < 200;) {
    await new Promise(go => setTimeout(go, wait));
    try {
      const r = await call("news", { after: last });
      on = r.checking || r.attended; misses = 0; take.status(r.complaints); wait = r.checking ? 3000 : 5000;
      for (const n of r.news) {
        last = n.id;
        if (n.message) { colleague(n); continue; }
        if (n.question) { prepared(n); continue; }
        if (n.result) { ended(n.result, n.language); tell(n.result.text, n.language); continue; }
        ended(n, n.language); n.notices.forEach(x => add("fixed", "assistant", from(x, n.language)));
        tell([n.text, ...n.notices].join(" "), n.language);
      }
    } catch { misses++; }
  }
  watching = false;
}

function piece(p) {     // as it was written, in English
  const original = make("div", "stack", make("h3", "", p.name), make("p", "", p.text));
  original.lang = "en";
  if (Object.keys(p.terms).length) original.append(make("dl", "facts", ...Object.entries(p.terms).flatMap(([k, v]) => [make("dt", "", k.replaceAll("_", " ")), make("dd", "", String(v))])));
  const about = live(make("p", "note small"), e => { e.textContent = [...(country() ? [country()] : []), t("original"), ...(p.reviewed ? [t("reviewed", { date: day(p.reviewed) })] : [])].join(" · "); });
  const links = p.links.map(where => { const a = named(make("a"), "public_source"); a.href = where; a.target = "_blank"; a.rel = "noopener noreferrer"; return a; });
  return make("div", "stack boxed", original, about, ...links);
}
const country = () => { const names = page.markets ? page.markets[market] : page.countries; return names ? names[language] ?? names.en : ""; };

function under(r) {     // what goes below a reply: where it comes from, not right, and the same in easier words
  const box = make("div", "under"), row = make("div", "row");
  if (r.sources.length) row.append(make("details", "fold", named(make("summary"), "source"), ...r.sources.map(piece)));
  row.append(wrong(r.message));
  if (r.options) box.append(make("div", "row ways", named(button(() => person({ manager: true })), "manager"), named(button(take.complain), "complain")));     // they do not agree, or something was refused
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
  const answer = who === "customer" ? [make("div", "row", named(make("p", "note small"), "wants_answer"), named(button(take.complain), "complain"))] : [];     // this is not a complaint
  form.append(make("fieldset", "", named(make("legend"), "what_wrong"), ...kinds), make("label", "field", named(make("span"), "note"), note), error, make("div", "row", named(go, "send")), ...answer);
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

async function send(name, body, mine, own) {
  busy = true; $("send").setAttribute("aria-disabled", "true"); latest?.remove(); latest = null;
  const wait = add("", "assistant", "…"); tell(t("writing"), language);
  let r;
  try { r = await call(name, body); } catch {
    if (mine && !text.value) { text.value = mine; grow(); }      // what they wrote is not lost
  }
  wait.remove(); busy = false; $("send").removeAttribute("aria-disabled");
  if (!r) { fixedText("failed"); if (name === "answer") watch(); return back(); }      // what they confirmed may be on its way
  if (r.first.length && choose.open) choose.close();     // nothing covers an emergency
  if (!fixed) speak(r.language);
  if (r.as) { who = r.as; market = r.market; paint(); }
  if (r.said !== undefined && mine) { own.lastChild.textContent = r.said; fixedText("hidden"); }
  const place = [...r.first.map(x => add("fixed", "assistant", from(x, r.language))), ...r.results.map(x => ended(x, r.language)), ...(r.reply ? [add("", "assistant", from(r.reply, r.language))] : [])][0];
  if (r.reply) under(r);
  r.notices.forEach(x => add("fixed", "assistant", from(x, r.language)));
  if (r.question) question(r.question);
  r.requests.forEach(x => take.request(x));
  if (r.contact) whom("contact");
  if (r.checking || r.attended) watch();
  tell([...r.first, ...r.results.map(x => x.text), r.reply, ...r.notices, r.question?.text, r.question?.card?.warning, r.requests.length ? t("send_request") : ""].filter(Boolean).join(" "), r.language);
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
  handed(r);
  if (r.contact) whom("contact"); else back();
}
function handed(r) {     // who has the case, and when there are people
  if (r.already) return fixedText("already", () => ({ department: r.team.names[language] }));
  r.texts.forEach(x => add("fixed", "assistant", from(x, language)));
  if (r.request) take.request(r.request, r.team);
  if (!r.request || r.request.sent) watch();
  tell(r.texts.join(" "), language);
}

let form = null;     // only one at a time
function whom(name, body = {}) {     // where to call somebody who is not identified. It is only for the case
  form?.remove();
  const input = (label, type, auto, most) => { const i = make("input"); i.type = type; i.autocomplete = auto; i.maxLength = most; i.required = true; return [i, make("label", "field", named(make("span"), label), i)]; };
  const [called, one] = input("contact_name", "text", "name", 100), [phone, two] = input("contact_phone", "tel", "tel", 25), error = make("p", "wrong"), go = named(make("button", "main"), "send");
  const mine = form = make("form", "stack boxed", named(make("p"), "contact"), one, two, error, make("div", "row", go));
  error.setAttribute("role", "alert");
  mine.onsubmit = async e => {
    e.preventDefault(); if (go.disabled) return;
    go.disabled = true; error.textContent = "";
    let r;
    try { r = await call(name, { ...body, name: called.value, phone: phone.value }); } catch (x) { error.textContent = t(x.message === "400" ? "contact_wrong" : "failed"); go.disabled = false; go.scrollIntoView({ block: "nearest" }); return; }
    mine.remove(); if (form === mine) form = null;
    if (r.call) { const words = r.call[language]; add("fixed", "assistant", from(words, language)); tell(words, language); }
    else { if (r.team) handed(r); fixedText("contact_saved"); }
    text.focus({ preventScroll: true });
  };
  said.append(mine); down();
  if (name === "urgent") called.focus({ preventScroll: true });
}
const take = people({ t, named, live, call, add, tell, button, down, whom, watch, back, language: () => language, country });
const clearTeams = () => { said.querySelectorAll(".teams").forEach(x => x.remove()); };

const browser = () => {     // a random name for this browser, to count its warnings. It says nothing of who it is
  try { return localStorage.getItem("browser") || (localStorage.setItem("browser", crypto.randomUUID()), localStorage.getItem("browser")); } catch { return null; }
};
const steps = (...buttons) => { const row = options(...buttons); row.classList.add("teams"); row.firstChild.focus({ preventScroll: true }); };
function warn() {     // theft or fraud, with nobody identified: what is happening, what to do now, and where to call
  const own = page.urgent, say = texts => { const words = texts[language]; add("fixed", "assistant", from(words, language)); tell(words, language); };
  const chosen = (row, words) => { row.replaceWith(add("me", "you", words)); };
  const what = now => {
    if (now) say(own.happening);
    fixedText("what_happened");
    steps(...own.options.map(o => live(button(e => {
      chosen(e.target.parentNode, o.label[language]); say(o.advice); whom("urgent", { now, what: o.id, browser: browser() });
    }), e => { e.textContent = o.label[language]; })));
  };
  fixedText("happening_now");
  steps(named(button(e => { chosen(e.target.parentNode, t("yes_now")); what(true); }, "main"), "yes_now"), named(button(e => { chosen(e.target.parentNode, t("no")); what(false); }), "no"));
}

function theft() {
  if (who !== "customer") { clearTeams(); return warn(); }
  clearTeams(); fixedText("theft_ask", () => ({ department: page.urgent.names[language] }));
  const row = options(named(button(() => person({ urgent: true }), "main"), "yes_now"), named(button(() => { clearTeams(); back(); }), "not_now"));
  row.classList.add("teams"); row.firstChild.focus({ preventScroll: true });
}

// ---- The country, for whoever has not signed in
function countries() {
  if (busy) return;
  const title = make("h2", "", t("which_country")), close = button(() => choose.close()); close.textContent = t("close"); title.id = "choose-title";
  choose.replaceChildren(title, make("ul", "list", ...Object.entries(page.markets).map(([m, called]) => {
    const b = button(() => { choose.close(); text.focus({ preventScroll: true }); if (m !== market && !busy) { clear(); send("country", { market: m }); } }, "pick");
    b.textContent = called[language]; b.setAttribute("aria-pressed", m === market); return make("li", "", b);
  })), close);
  choose.showModal(); choose.querySelector("[aria-pressed=true]")?.focus();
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
  clear(); const own = add("me", "you", make("span", "", words)); text.value = ""; grow(); send("message", { text: words }, words, own);
}

// ---- Who is it: the sign-in is simulated, so this part is for whoever tests, and in English
function simulated(...inside) { const p = make("div", "row simulated note small", ...inside); p.lang = "en"; return p; }
const link = (words, href) => { const a = make("a", "", words); a.href = href; return a; };
const where = path => `${path}?${new URLSearchParams({ company: page.company })}`;

function pick() {
  const list = make("ul", "list", ...page.customers.map(c => { const a = link("", where(`/chat/${encodeURIComponent(c.id)}`)); a.append(make("span", "", c.name), make("span", "", c.market)); return make("li", "", a); }));
  const others = make("ul", "list", ...[["visitor", "I am not a customer or have not signed in"], ["representative", "I am writing for another person"]].map(([as, words]) => make("li", "", link(words, `/chat?${new URLSearchParams({ company: page.company, as })}`))));
  said.append(make("div", "stack", make("h1", "", page.name), make("p", "", customer ? "There is no such customer. Pick another one." : "Simulated sign-in: which customer are you?"), page.customers.length ? list : make("p", "", "This company has no customers. Run: uv run python load.py"), others, simulated(link("Test bench", where("/bench")))));
}

async function begin() {
  try { page = await post("open", { company: asked, customer, as: customer ? null : query.get("as") }); } catch { page = { missing: "The page did not open. Is server.py running?" }; }
  if (page.missing) return said.append(make("p", "notice", page.missing));
  document.title = page.name;
  if (!page.customer && !page.as) return pick();
  who = page.as ?? "customer";
  language = page.as ? navigator.languages.map(x => x.slice(0, 2).toLowerCase()).find(x => page.texts.hello[x]) ?? page.main : page.main; document.documentElement.lang = language;
  $("company").textContent = page.name;
  live($("assistant"), e => { e.textContent = t("assistant"); document.title = `${page.name}, ${t("assistant")}`; });
  live($("language"), e => { e.textContent = t("language_name"); e.setAttribute("aria-label", `${t("language")}: ${t("language_name")}`); });
  live($("person"), e => { e.textContent = t("person"); e.setAttribute("aria-label", `${t("person")}: ${t("ask_person")}`); });
  named($("write"), "write"); live(text, e => { e.placeholder = t("write"); }); named($("send"), "send");
  live($("contract"), e => { e.hidden = !!(page.as && market); e.textContent = page.as ? t("not_signed_in") : t("contract", { market: country() }); });
  if (page.as) {
    live($("country"), e => { e.hidden = !market; e.textContent = market ? t("country", { market: country() }) : ""; }); $("country").onclick = countries;
    live($("enter"), e => { e.textContent = t("sign_in"); }); $("enter").href = where("/chat"); $("enter").hidden = false;
  }
  if (page.urgent && (!page.as || page.urgent.options.length)) { live($("theft"), e => { e.textContent = [t("theft"), ...(page.urgent.all_day ? [t("all_day")] : [])].join(", "); }); $("theft").hidden = false; }
  $("top").hidden = $("foot").hidden = false;
  $("language").onclick = languages; $("person").onclick = () => person({}); $("theft").onclick = theft;
  $("form").onsubmit = e => { e.preventDefault(); write(); }; text.oninput = grow;
  text.onkeydown = e => { if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); write(); } };
  said.append(simulated(make("span", "", page.as ? "Simulated sign-in: nobody has signed in." : `Simulated sign-in: you are ${page.customer}.`), link("Change", where("/chat")), link("Test bench", where(page.as ? "/bench" : `/bench/${encodeURIComponent(customer)}`))));
  fixedText("hello");
  take.status(page.complaints ?? [], true);
  if (page.as === "representative") { fixedText("on_behalf"); options(named(button(() => { clear(); person({}); }), "ask_person")); }
}
begin();
