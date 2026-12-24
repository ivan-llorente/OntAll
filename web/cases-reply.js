// The conversation of a case, with the original and its translation, and the reply. The AI writes a draft or a translation only when
// somebody presses its button, and nothing goes to the customer until they press the one that sends it.
import { make } from "./frame.js";
import { button, fold, link, noModel, when } from "./parts.js";

export const alarm = () => { const p = make("p", "wrong"); p.setAttribute("role", "alert"); return p; };
const flat = text => text.toLowerCase().match(/[\p{L}\p{N}]+/gu)?.join(" ") ?? "";
const KEEP = 1200;        // ms without writing until it is kept
const written = new Map();      // what is being written in each case, for whoever goes to another page and comes back

/** `own`: what a complaint does in another way: `title`, `before` (what goes above the message), `name(language)` (of the button that sends it) and `send(given)`, which returns nothing if the person thinks better of it. */
export function conversation({ id, ask, update, lit, address, call, data: first, own: other = null }) {
  let data = first, seen = null, busy = false;
  const now = written.get(id) || { text: "", draft: null, translation: null, before: null }; written.set(id, now);
  const said = make("div", "said"), tools = make("div", "row"), box = make("section", "panel reply"), node = make("div", "stack wide talk", make("h2", "", "The conversation"), tools, said, box);
  const text = make("textarea"), wrong = alarm(), under = make("div", "stack"), check = make("div", "stack"), reason = make("textarea"), send = make("div", "row"), own = make("select"), status = make("p", "note");
  text.rows = 6; text.maxLength = 4000; text.value = now.text; reason.rows = 2; reason.maxLength = 500; status.setAttribute("role", "status"); said.tabIndex = 0; said.setAttribute("role", "log"); said.setAttribute("aria-label", "Messages");
  const price = kind => { const n = data.help.prices[kind]; return n == null ? "price not known yet" : n < 0.01 ? "less than $0.01" : `about $${n.toFixed(2)}`; };

  /** One thing at a time, and its button waits */
  async function work(words, doing) {
    if (busy) return; busy = true; wrong.textContent = ""; status.textContent = words; node.querySelectorAll("button").forEach(b => { b.disabled = true; });
    try { await doing(); status.textContent = ""; } catch (e) { status.textContent = ""; wrong.textContent = e.message; if (e.field === "reason") reason.focus(); } finally { busy = false; paintReply(); paintTools(); }
  }

  // ---- What was said
  function message(m) {
    const mine = m.who === "customer", small = `${m.name}, ${when(m.at)}`;
    const body = make("p", "", m.text); if (m.language) body.lang = m.language;
    const kept = m.translated && make("div", "translated", make("small", "", m.wrote ? `What was written, in ${data.names[m.wrote]}` : "Automatic translation"), make("p", "", m.translated));
    return make("div", `msg${mine ? " me" : m.who === "model" ? "" : m.who === "person" ? " fixed person" : " fixed"}`, make("small", "", small), body, ...(kept ? [kept] : []));
  }
  function paintSaid() {
    const last = data.messages.at(-1)?.id, down = seen === null || last !== seen; seen = last;
    said.replaceChildren(...(data.messages.length ? data.messages.map(message) : [make("p", "note", "Nothing was said in the chat: it was sent with a form.")]));
    if (down) requestAnimationFrame(() => { said.scrollTop = said.scrollHeight; });
    return down;
  }
  function paintTools() {
    const foreign = data.messages.filter(m => m.language && m.language !== data.language.mine && !m.translated).length;
    tools.replaceChildren(link("See what happened inside", address(`/conversations/${data.talk}`)), ...(foreign && data.acts && data.help.engine.ready ? [button(`Translate it into ${data.language.mine_name} (${price("conversation")})`, () => work("Translating the conversation…", async () => update(await ask("case_translate_talk"), "The conversation is translated.")))] : []));
  }

  // ---- The reply
  const direct = () => data.language.to === data.language.mine, language = () => data.language.name, checked = () => now.translation?.text === text.value.trim();
  const breaks = () => [...new Set([...(now.draft?.breaks ?? []), ...(checked() ? now.translation.breaks : [])])].filter(s => flat(text.value).includes(flat(s)));
  text.oninput = () => { now.text = text.value; paintUnder(); clearTimeout(clock); clock = setTimeout(keep, KEEP); };
  /** What is being written is kept with the case, so whoever gets it next goes on from there. It is not sent */
  let clock = null, keeping = null, loaded = false;
  function keep() { clearTimeout(clock); clock = null; keeping = call("case_keep", { case: id, text: text.value }).catch(() => {}); return keeping; }
  function load() {
    if (loaded || !data.acts) return; loaded = true;
    if (data.kept && (!text.value.trim() || data.kept.by)) { now.text = text.value = data.kept.text; if (data.kept.by) status.textContent = `${data.kept.by} had written this. It has not been sent.`; }
  }

  async function go(given) {
    clearTimeout(clock); await keeping;
    const message = { text: text.value, last: data.last, ...(now.draft ? { draft: now.draft.id } : {}), ...(reason.value.trim() ? { reason: reason.value } : {}), ...given };
    const got = await (other ? other.send(message) : ask("case_send", message)); if (!got) return;
    Object.assign(now, { text: "", draft: null, translation: null, before: null }); text.value = ""; reason.value = ""; update(got, "Sent."); text.focus();
  }
  const draft = () => work("The AI is writing a draft…", async () => {
    const got = await ask("case_draft"); now.before = text.value.trim() ? text.value : null; now.draft = got; now.translation = null; now.text = text.value = got.text; data.help.draft = got; text.focus();
  });
  const translate = () => work(`Translating into ${language()}…`, async () => { now.translation = await ask("case_translate", { text: text.value }); });

  function sentence(s) {
    const refs = s.refs.map(n => { const b = button(String(n), () => lit(n), "ref"); b.setAttribute("aria-label", `See what it is based on, ${n}`); return b; });
    return make("li", "", make("span", "", s.text), ...refs, ...(s.sourced ? [] : [make("span", "tag wait", "Without a source")]), ...(s.lost.length ? [make("span", "note", `Its source does not say ${s.lost.join(", ")}.`)] : []));
  }
  function paintUnder() {
    const left = now.draft?.sentences.filter(s => flat(text.value).includes(flat(s.text))) ?? [], risky = breaks(), empty = !text.value.trim(), ready = data.help.engine.ready;
    under.replaceChildren(...(now.draft ? [make("div", "stack tight", make("h3", "", "What the draft is based on"), left.length ? make("ol", "sentences", ...left.map(sentence)) : make("p", "note", "Nothing is left of the draft."), make("p", "note", "What you write yourself is not checked against anything."), ...(now.before ? [button("Put back what I had written", () => { now.text = text.value = now.before; Object.assign(now, { draft: null, before: null, translation: null }); paintUnder(); text.focus(); }, "plain")] : []))] : []),
      ...(risky.length ? [make("div", "notice bad stack", make("p", "", make("b", "", "This may promise what must never be promised")), ...risky.map(x => make("p", "quote small", x)), make("p", "", "Change it, or say why it can be sent. Your reason is kept."), why)] : []));
    const t = now.translation;
    check.replaceChildren(...(t ? [make("div", `boxed stack${checked() ? "" : " old"}`, make("h3", "", checked() ? `How it will be read, in ${language()}` : "You have changed the text since this translation"), Object.assign(make("p", "", t.translated), { lang: t.to }), make("p", "note", "Translated back, to check it:"), make("p", "", t.back),
      ...(t.differs ? [make("p", "wrong", "The figures of the translation are not those of your text. Look at them before sending it.")] : []), ...(t.internal.length ? [make("p", "wrong", `It cannot be sent, because it has an internal sentence: “${t.internal[0]}”`)] : []))] : []));
    const press = (name, given, off, cls = "main") => { const b = button(name, () => work("Sending…", () => go(given)), cls); b.disabled = busy || empty || off; return b; };
    const see = button(`See in ${language()} (${price("translation")})`, translate, checked() ? "" : "main"); see.disabled = busy || empty || !ready;
    const sends = other ? other.name(language()) : `Send in ${language()}`;
    send.replaceChildren(...(direct() ? [press(sends, {})] : [see, press(sends, { translation: now.translation?.id }, !checked(), checked() ? "main" : "")]));
    asIs.disabled = busy || empty;
  }
  const why = make("label", "field", "Why it can be sent", reason), asIs = button("Send it as it is written", () => work("Sending…", () => go({ written_in: own.value })));
  function paintReply() {
    if (!data.acts) { box.replaceChildren(make("h2", "", other?.title ?? "The reply"), make("p", "note", data.stop)); return; }
    const l = data.language, e = data.help.engine, chosen = own.value || l.to;
    own.replaceChildren(...Object.entries(data.names).map(([k, name]) => { const o = make("option", "", name); o.value = k; return o; })); own.value = chosen;
    const write = button(`Write a draft (${price("draft")})`, draft); write.disabled = busy || !e.ready;
    const recover = data.help.draft && !now.draft && !text.value.trim() ? [button("Use the last draft", () => { now.draft = data.help.draft; now.text = text.value = now.draft.text; paintReply(); text.focus(); }, "plain")] : [];
    box.replaceChildren(make("header", "", make("h2", "", other?.title ?? "The reply"), ...recover, write), ...(other?.before ?? []), ...(e.ready ? [] : [noModel({ key: e.key })]), make("p", "note", `${l.says}. ${direct() ? "They will read it as you write it." : `Write in ${l.mine_name}. It will be sent in ${l.name}, and they will be able to see the original.`}`),
      make("label", "field", "Message to the customer", text), under, check, send, ...(direct() ? [] : [fold(`I have written it in another language`, make("div", "row gap", make("label", "field", "It is written in", own), asIs), make("p", "note", "It is sent without translating it."))]), status, wrong);
    paintUnder();
  }
  return { node, again: () => paintUnder(), paint: got => { data = got; load(); paintTools(); paintSaid(); paintReply(); }, news: got => { data = got; if (data.messages.at(-1)?.id === seen) return false; paintTools(); return paintSaid(); } };
}
