// A conversation with one of the assistants: the messages, the box to write and what happened inside. The test bench shows it.
import { card, correct } from "./dom.js";
import { make } from "./frame.js";
import { button, event, noModel, words } from "./parts.js";

const SYSTEM = [["answers", "answers"], ["refuses", "refuses the change"], ["silent_done", "does not answer, but does it"], ["silent_not_done", "does not answer and does not do it"]];     // what the simulated system can be told
const kept = new Map();     // each conversation, while the page is not reloaded: it is still there when you come back

export const forget = company => { for (const key of [...kept.keys()]) if (key.startsWith(`${company}/`)) kept.delete(key); };
export const busy = company => [...kept].some(([key, t]) => key.startsWith(`${company}/`) && t.busy);

/** `begin`: what the server needs to start it. `after`: called when the assistant has answered. `inside`: more panels under the trace. */
export function talk(key, desk, given) {
  const full = `${desk.company}/${key}`;
  if (!kept.has(full)) kept.set(full, open(desk, full, given));
  return kept.get(full);
}
export const again = (key, desk) => kept.delete(`${desk.company}/${key}`);

function open({ api, address, options, say: tell }, full, { begin, model, hello, ideas, after, inside }) {
  const said = make("div", "said"), examples = make("div", "ideas"), text = make("textarea"), send = make("button", "main", "Send"), form = make("form", "", text, send);
  const trace = make("ol", "trace"), identity = make("p", "note small"), none = make("p", "note", "The topics it opens, the decisions of the code and the actions will appear here.");
  const talking = make("section", "talk", said, make("div", "write", ...(model.ready ? [examples] : [noModel(model)]), form)), within = make("section", "inside stack", make("h2", "", "What happened inside"), identity, none, trace, ...inside);
  said.tabIndex = within.tabIndex = 0; said.setAttribute("aria-live", "polite"); said.setAttribute("aria-label", "Messages"); talking.setAttribute("aria-label", "Conversation"); within.setAttribute("aria-label", "What happened inside");
  examples.setAttribute("role", "group"); examples.setAttribute("aria-label", "Examples"); text.setAttribute("aria-label", "Message"); text.placeholder = "Write a message";
  said.append(make("p", "event", hello));
  const t = { node: make("div", "split", talking, within), busy: false };
  let id = null, system = "answers", watching = false, last = 0;

  const down = () => { said.scrollTop = said.scrollHeight; };
  const add = (cls, words, ...rest) => { const m = make("div", `msg ${cls}`, make("span", "", words), ...rest); said.append(m); down(); return m; };
  const approved = x => add("fixed", x, make("small", "", "Approved text, added by code"));
  const turn = title => { none.remove(); trace.append(make("li", "turn", title)); };
  function paint() {
    send.disabled = text.disabled = t.busy || !model.ready;
    for (const b of [...examples.children, ...said.querySelectorAll("button, input, select")]) b.disabled = t.busy;
  }
  function question(q) {
    const verify = q.kind === "verify", c = q.card, row = make("div", "row"), place = make("div", "stack", row);
    const small = make("small", "", `${words(q.action)} on ${q.target}${Object.entries(q.parameters).map(([k, v]) => `, ${words(k)}: ${v}`).join("")}`);
    const leave = title => { place.className = ""; place.replaceChildren(make("p", "note", `Answer: ${title}`)); turn(title); };
    const press = (name, body, cls) => button(name, () => { leave(name); go("answer", verify ? body : { ...body, system }); }, cls);
    row.append(press(verify ? "Verify in the app (simulated)" : c?.go || "Confirm", { yes: true }, "main"),
      ...(verify ? [press("Fail the check (simulated)", { yes: false, failed: true }), press("The service does not answer (simulated)", { yes: false, silent: true })] : []));
    if (!verify && c?.change) {
      const other = button(c.change.label, () => {
        const [form, input] = correct(c, { send: "Send", cancel: "Cancel" }, (value, shown) => { leave(`${c.change.label}: ${shown}`); go("answer", { yes: false, change: value }); }, () => { place.replaceChildren(row, behaves); other.focus(); });
        place.replaceChildren(form); input.focus(); input.select?.(); down();
      });
      row.append(other);
    }
    row.append(press(verify ? "Cancel" : "Do nothing", { yes: false }));
    const select = make("select"), behaves = make("label", "field small", make("span", "", "Simulation: when asked, the company's system"), select);
    options(select, SYSTEM, system); select.onchange = () => { system = select.value; };
    if (!verify) place.append(behaves);
    const text = q.text || (verify ? "Identity check needed." : "Please confirm.");
    said.append(make("div", "msg fixed wide", c ? card(c, small, place) : make("div", "change", make("p", "", text), small, place))); down();
  }
  function request(r) {     // the customer sends it, not the assistant
    const select = make("select"), place = make("div", "stack keep"), sent = `Sent. Number ${r.number}`;
    if (r.languages) { options(select, r.languages.map(x => [x, x === "translation" ? "Their language, with automatic translation" : new Intl.DisplayNames("en", { type: "language" }).of(x)]), r.languages[0]); place.append(make("label", "field small", make("span", "", "The team does not speak their language. They want to write in"), select)); }
    if (!r.sent || r.languages) place.append(make("div", "row", button(r.sent ? "Choose the language" : "Send request", async e => {
      e.target.disabled = true;
      try { const done = await api("chat/send", { id, request: r.id, answers: r.languages ? select.value : null }); place.replaceChildren(make("p", "note", r.sent ? "Noted" : done.number ? `Sent. Number ${done.number}` : "Somebody already has it")); turn("The customer sent the request"); await after?.(); }
      catch (x) { tell(x.message); e.target.disabled = false; }
    }, "main")));
    said.append(make("div", "msg fixed wide", make("div", "change", make("p", "", r.sent ? sent : `A request for ${r.names.en}. Nobody has it until the customer sends it.`), place))); down();
  }
  const ended = r => {
    const note = make("small", "", `${r.at ? `Read again at ${r.at}. ` : ""}Written by code`);
    said.append(make("div", `msg fixed ended ${r.state}`, r.card ? card(r.card, make("p", "", r.text), note) : make("span", "", r.text), ...(r.card ? [] : [note]))); down();
  };
  async function watch() {     // while a change is not confirmed: the server looks again by itself, and here it is asked how it went
    if (watching) return;
    watching = true;
    for (let on = true, misses = 0; on && misses < 200 && kept.has(full);) {
      await new Promise(done => setTimeout(done, 3000));
      try {
        const r = await api("news", { id, after: last });
        on = r.checking; misses = 0;
        for (const n of r.news) { last = n.id; ended(n); n.notices.forEach(approved); turn("Later, without anybody writing"); trace.append(event({ kind: "news", state: n.state }, address)); }
        if (r.news.length) await after?.();
      } catch { misses++; }
    }
    watching = false;
  }
  async function go(name, body) {
    const before = document.activeElement; t.busy = true; paint();
    const wait = add("", "…"); wait.setAttribute("aria-label", "The assistant is writing");
    try {
      id ??= (await api("start", begin())).id;
      const r = await api(name, { id, ...body });
      wait.remove(); r.first.forEach(approved); r.results.forEach(ended); if (r.stopped) { said.append(make("p", "notice bad", `${r.stopped.says}. `, ...(address ? [make("a", "", "See what is stopped")] : []))); if (address) said.lastChild.querySelector("a").href = address(`/content/${r.stopped.kind}/${encodeURIComponent(r.stopped.id)}`); } if (r.reply) add("", r.reply); r.notices.forEach(approved); if (r.question) question(r.question); (r.requests ?? []).forEach(request);
      trace.append(...r.trace.map(e => event(e, address))); identity.textContent = `Identity check: ${r.verification}`; if (r.checking) watch();
    } catch (e) { wait.remove(); add("error", e.message); tell(e.message); }
    t.busy = false; paint(); await after?.();
    if (t.node.isConnected && (document.activeElement === document.body || document.activeElement === before)) text.focus();
  }
  function say(words) {
    words = words.trim(); if (!words || t.busy || !model.ready) return;
    said.querySelectorAll(".msg .stack:not(.keep)").forEach(r => r.replaceChildren(make("p", "note", "Not confirmed"))); add("me", words); turn(`“${words.length > 60 ? `${words.slice(0, 60)}…` : words}”`); text.value = ""; go("message", { text: words });
  }
  examples.append(...ideas.map(x => button(x, () => say(x))));
  form.onsubmit = e => { e.preventDefault(); say(text.value); };
  text.onkeydown = e => { if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); form.requestSubmit(); } };
  t.shown = down; t.id = () => id; paint();
  return t;
}
