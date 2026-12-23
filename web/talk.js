// A conversation with one of the assistants: the messages, the box to write and what happened inside. The test bench and Cases show it.
import { make } from "./frame.js";
import { button, event, noModel, words } from "./parts.js";

const kept = new Map();     // each conversation, while the page is not reloaded: it is still there when you come back

export const forget = company => { for (const key of [...kept.keys()]) if (key.startsWith(`${company}/`)) kept.delete(key); };
export const busy = company => [...kept].some(([key, t]) => key.startsWith(`${company}/`) && t.busy);

/** `begin`: what the server needs to start it. `after`: called when the assistant has answered. `inside`: more panels under the trace. */
export function talk(key, desk, given) {
  const full = `${desk.company}/${key}`;
  if (!kept.has(full)) kept.set(full, open(desk, given));
  return kept.get(full);
}
export const again = (key, desk) => kept.delete(`${desk.company}/${key}`);

function open({ api, address, say: tell }, { begin, model, hello, ideas, human, after, inside }) {
  const said = make("div", "said"), examples = make("div", "ideas"), text = make("textarea"), send = make("button", "main", "Send"), form = make("form", "", text, send);
  const trace = make("ol", "trace"), identity = make("p", "note small"), none = make("p", "note", "The topics it opens, the decisions of the code and the actions will appear here.");
  const talking = make("section", "talk", said, make("div", "write", ...(model.ready ? [examples] : [noModel(model)]), form)), within = make("section", "inside stack", make("h2", "", "What happened inside"), identity, none, trace, ...inside);
  said.tabIndex = within.tabIndex = 0; said.setAttribute("aria-live", "polite"); said.setAttribute("aria-label", "Messages"); talking.setAttribute("aria-label", "Conversation"); within.setAttribute("aria-label", "What happened inside");
  examples.setAttribute("role", "group"); examples.setAttribute("aria-label", "Examples"); text.setAttribute("aria-label", "Message"); text.placeholder = "Write a message";
  said.append(make("p", "event", hello));
  const t = { node: make("div", "split", talking, within), busy: false };
  let id = null;

  const down = () => { said.scrollTop = said.scrollHeight; };
  const add = (cls, words, ...rest) => { const m = make("div", `msg ${cls}`, make("span", "", words), ...rest); said.append(m); down(); return m; };
  const approved = x => add("fixed", x, make("small", "", "Approved text, added by code"));
  const turn = title => { none.remove(); trace.append(make("li", "turn", title)); };
  function paint() {
    send.disabled = text.disabled = t.busy || !model.ready;
    for (const b of [...examples.children, ...said.querySelectorAll("button")]) b.disabled = t.busy;
  }
  function question(q) {
    const verify = q.kind === "verify", row = make("div", "row");
    const small = make("small", "", `${words(q.action)} on ${q.target}${Object.entries(q.parameters).map(([k, v]) => `, ${words(k)}: ${v}`).join("")}`);
    const press = (name, body, cls) => button(name, () => { row.remove(); turn(name); go("answer", body); }, cls);
    row.append(press(human ? (verify ? "Customer verified" : "Customer confirms") : verify ? "Verify in the app (simulated)" : "Confirm", { yes: true }, "main"),
      ...(verify ? [press(human ? "Verification failed" : "Fail the check (simulated)", { yes: false, failed: true })] : []),
      press(human ? "Not yet" : verify ? "Not now" : "Cancel", { yes: false }));
    add("fixed", q.text || (verify ? "Identity check needed." : "Please confirm."), small, row);
  }
  async function go(name, body) {
    const before = document.activeElement; t.busy = true; paint();
    const wait = add("", "…"); wait.setAttribute("aria-label", "The assistant is writing");
    try {
      id ??= (await api("start", begin())).id;
      const r = await api(name, { id, ...body });
      wait.remove(); r.first.forEach(approved); if (r.reply) add("", r.reply); r.notices.forEach(approved); if (r.question) question(r.question);
      trace.append(...r.trace.map(e => event(e, human ? null : address))); identity.textContent = `Identity check: ${r.verification}`;
    } catch (e) { wait.remove(); add("error", e.message); tell(e.message); }
    t.busy = false; paint(); await after?.();
    if (t.node.isConnected && (document.activeElement === document.body || document.activeElement === before)) text.focus();
  }
  function say(words) {
    words = words.trim(); if (!words || t.busy || !model.ready) return;
    said.querySelectorAll(".row").forEach(r => r.remove()); add("me", words); turn(`“${words.length > 60 ? `${words.slice(0, 60)}…` : words}”`); text.value = ""; go("message", { text: words });
  }
  examples.append(...ideas.map(x => button(x, () => say(x))));
  form.onsubmit = e => { e.preventDefault(); say(text.value); };
  text.onkeydown = e => { if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); form.requestSubmit(); } };
  t.shown = down; paint();
  return t;
}
