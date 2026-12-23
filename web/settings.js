// The settings: the rules that the system works with, /settings. Choosing a value saves nothing: it goes to "Your changes", and from there to
// whoever signs it. What each change does, and whether it can be, is written by the server.
import { and, button, facts, fold, many, when } from "./parts.js";

const FIXED = ["Whoever edited a change never signs it.", "The AI never signs or recommends approving.", "One person is enough to stop something.", "The gate always checks an action before it runs.", "Every change of settings stays in the history."];
const OPEN = 5;      // changes of the history that are seen without opening the rest

export async function show(box, { call, make, say, alive }) {
  let data = await call("settings_get"), turn = 0;
  const chosen = new Map();     // key: the choice that is not sent yet
  const left = make("div", "stack wide"), waiting = make("section", "panel"), past = make("section", "panel"), foot = make("div", "foot");
  const mine = make("section", "panel"), list = make("div", "stack"), why = make("textarea"), wrong = make("p", "wrong"), send = button("", ask, "main"), drop = button("Discard", discard);
  const form = make("div", "stack", make("label", "field", "Reason", why), wrong, make("div", "row", send, drop)), none = make("p", "note", "You have not changed anything."), mineTitle = make("h2", "", "Your changes");
  why.rows = 3; why.maxLength = 2000; wrong.setAttribute("role", "alert"); list.setAttribute("aria-live", "polite"); mineTitle.tabIndex = -1; mine.id = "your-changes";
  const setting = key => data.groups.flatMap(g => g.settings).find(s => s.key === key), same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
  const error = () => { const p = make("p", "wrong"); p.setAttribute("role", "alert"); return p; };

  // ---- Each setting with its choices
  const marks = [];     // what has to be painted again when something is chosen
  function row(s) {
    const id = `s-${s.key.replaceAll(".", "-")}`, name = make("h3", "", s.name), group = make("div", "tabs choices"), unsent = make("p", "note");
    name.id = id; group.setAttribute("role", "group"); group.setAttribute("aria-labelledby", id);
    const buttons = s.choices.map(c => {
      const b = button(c.label, () => choose(s.key, c)); b.setAttribute("aria-pressed", c.now); b.disabled = !data.can || !!s.waits; return b;
    });
    group.append(...buttons);
    marks.push(() => {
      const c = chosen.get(s.key); buttons.forEach((b, n) => b.classList.toggle("next", s.choices[n] === c));
      unsent.textContent = c ? `You have chosen «${c.label}». It is not sent yet.` : ""; unsent.hidden = !c;
    });
    const link = make("a", "", "It waits for a signature"); link.href = `#request-${s.waits}`; link.target = "_self";     // inside this page
    return make("li", "setting", make("div", "stack tight", make("div", "row", name, ...(s.used ? [] : [make("span", "tag", "Not used yet")])), ...(s.says ? [make("p", "note", s.says)] : [])),
      make("div", "stack tight", group, ...(s.starts === null ? [] : [make("p", "note", `Starts at ${s.starts}`)]), ...(s.waits ? [make("p", "small", link)] : []), unsent));
  }

  // ---- What this person has chosen
  function choose(key, choice) {
    choice.now ? chosen.delete(key) : chosen.set(key, choice);
    wrong.textContent = ""; return changed();
  }
  function discard() { chosen.clear(); why.value = ""; wrong.textContent = ""; changed(); say("Discarded."); mineTitle.focus(); }

  async function changed() {
    const now = ++turn, n = chosen.size;
    for (const paint of marks) paint();
    none.hidden = n > 0; form.hidden = list.hidden = foot.hidden = !n; send.disabled = true;
    foot.replaceChildren(make("span", "", `${many(n, "change")} not sent yet`), button("See your changes", () => { mine.scrollIntoView(); why.focus({ preventScroll: true }); }));
    if (!n) return list.replaceChildren();
    try {
      const got = await call("setting_preview", { changes: changes() });
      if (now !== turn || !alive()) return;
      const problems = got.problems.map(text => make("div", "notice bad", make("p", "", text)));
      list.replaceChildren(...got.changes.map(c => make("div", "stack tight", make("p", "", make("b", "", `${c.name}. `), `From «${c.from}» to «${c.to}»`), make("p", "note", c.says))), ...problems,
        ...(got.careful ? [make("div", "notice", make("p", "", got.careful))] : []), make("p", "note", "It applies to what is asked for from now on. What is already waiting for a signature keeps the earlier rule."),
        ...(got.signers.why && got.signers.of ? [make("p", "note", got.signers.why)] : []), ...(got.signers.of ? [] : [make("div", "notice bad", make("p", "", "Nobody else can sign it. Ask the access administrator for another person."))]));
      send.textContent = got.signers.of ? `Ask for the signature of ${got.signers.of}` : "Ask for a signature"; send.disabled = !!got.problems.length || !got.signers.of;
    } catch (e) {
      if (now !== turn) return;
      list.replaceChildren(make("p", "wrong", e.message), button("Try again", changed));
    }
  }
  const changes = () => Object.fromEntries([...chosen].map(([key, c]) => [key, c.value]));

  async function ask() {
    if (!why.value.trim()) { wrong.textContent = "Say why. Whoever signs will read it, and it stays in the history."; why.focus(); return; }
    send.disabled = true; wrong.textContent = "";
    try {
      const got = await call("setting_ask", { changes: changes(), reason: why.value });
      if (!alive()) return;
      chosen.clear(); why.value = ""; data = got; paint(); say("Asked for. It waits for a signature."); waiting.querySelector("h2").focus();
    } catch (e) { send.disabled = false; wrong.textContent = e.message; if (e.status === 409) wrong.append(" ", button("See how it is now", again)); }
  }
  function keep() {     // over new data, what was chosen stays, unless it is already so or it waits
    for (const [key, c] of [...chosen]) { const s = setting(key), now = s.choices.find(x => same(x.value, c.value)); now.now || s.waits ? chosen.delete(key) : chosen.set(key, now); }
  }
  async function again() {
    try {
      const got = await call("settings_get"); if (!alive()) return;
      data = got; wrong.textContent = "";
      keep(); paint(); say("This is how it is now."); (chosen.size ? mineTitle : waiting.querySelector("h2")).focus();
    } catch (e) { wrong.textContent = e.message; }
  }

  // ---- What waits for a signature
  function request(r) {
    const said = error(), reason = make("textarea"), more = make("div", "stack boxed"), sure = make("div", "stack boxed"), sureText = make("p"), all = [];
    const act = async (name, body, done) => {
      for (const b of all) b.disabled = true; said.textContent = "";
      try {
        const got = await call(name, { id: r.id, ...body }); if (!alive()) return;
        if (got.sure) { for (const b of all) b.disabled = false; sureText.textContent = got.sure; sure.hidden = false; more.hidden = true; yes.focus(); return; }
        data = got; keep(); paint(); say(done); waiting.querySelector("h2").focus();
      } catch (e) { for (const b of all) b.disabled = false; said.textContent = e.message; if (e.status === 409) said.append(" ", button("See how it is now", again)); }
    };
    const approve = button("Approve", () => act("setting_decide", { decision: "approve" }, "Approved. It counts from now on.")), reject = button("Reject", () => { more.hidden = false; sure.hidden = true; reason.focus(); });
    const no = button("Reject it", () => act("setting_decide", { decision: "reject", reason: reason.value }, "Rejected. Nothing has changed.")), yes = button("Approve and delete", () => act("setting_decide", { decision: "approve", sure: true }, "Approved. It counts from now on."), "danger");
    const back = button("Withdraw it", () => act("setting_withdraw", {}, "Withdrawn. Nothing has changed."));
    all.push(approve, reject, no, yes, back); reason.rows = 2; reason.maxLength = 2000; more.hidden = sure.hidden = true;
    more.append(make("label", "field", "Why you reject it", reason), make("div", "row", no, button("Cancel", () => { more.hidden = true; reject.focus(); }, "plain")));
    sure.append(sureText, make("div", "row", yes, button("Cancel", () => { sure.hidden = true; approve.focus(); }, "plain")));
    const li = make("li", "stack tight decide", make("h3", "", r.title), make("p", "note", `Proposed by ${r.by}, ${when(r.at)}. ${r.signers.names.length ? `${and(r.signers.names)} can sign.` : "Nobody can sign it now."}`),
      ...r.changes.map(c => make("div", "stack tight", ...(r.changes.length > 1 ? [make("p", "", make("b", "", c.name))] : []), facts([["Now", c.from], ["After", c.to]]), make("p", "note", c.says))), make("p", "quote", r.reason), ...(r.signers.why && r.signers.names.length ? [make("p", "note", r.signers.why)] : []),
      ...(r.can ? [make("div", "row ways", approve, reject), more, sure] : r.mine ? [make("div", "row", back)] : []), said);
    li.id = `request-${r.id}`; return li;
  }

  // ---- What was changed
  function entry(r) {
    return make("li", "stack tight", ...r.changes.map(c => {
      const s = setting(c.key), back = c.back && data.can && button(`Go back to «${c.from}»`, () => { choose(c.key, s.choices.find(x => same(x.value, c.before))); mine.scrollIntoView(); mineTitle.focus({ preventScroll: true }); });
      if (back) back.disabled = !!s.waits;
      return make("div", "row", make("p", "", make("b", "", `${c.name}. `), `From «${c.from}» to «${c.to}»`), ...(back ? [back] : []));
    }), make("p", "quote", r.reason), make("p", "note", `Proposed by ${r.by} and signed by ${r.signed_by}, ${when(r.at)}`));
  }

  function paint() {
    const heading = text => { const h = make("h2", "", text); h.tabIndex = -1; return h; };
    marks.length = 0;
    left.replaceChildren(...data.groups.map(g => make("section", "panel", make("h2", "", g.name), ...(g.says ? [make("p", "note", g.says)] : []), make("ul", "rows", ...g.settings.map(row)))));
    waiting.replaceChildren(heading("Pending"), data.pending.length ? make("ul", "rows", ...data.pending.map(request)) : make("p", "note", "Nothing waits for a signature."));
    const [first, rest] = [data.history.slice(0, OPEN), data.history.slice(OPEN)];
    past.replaceChildren(heading("History"), first.length ? make("ul", "rows", ...first.map(entry)) : make("p", "note", "Nobody has changed a setting yet."), ...(rest.length ? [fold(`${rest.length} earlier`, make("ul", "rows", ...rest.map(entry)))] : []));
    changed();
  }

  mine.append(mineTitle, none, list, form);
  const fixed = make("section", "panel", make("div", "stack boxed", make("h2", "", "What cannot be changed"), make("ul", "", ...FIXED.map(text => make("li", "", text)))));
  const signs = data.pending.some(r => r.can);     // whoever comes to sign finds it first
  paint();
  box.append(make("div", "head", make("div", "", make("h1", "", "Settings"), make("p", "note", "The rules that the system works with. You can change them without touching the code."))),
    ...(data.can ? [] : [make("div", "notice", make("p", "", "You can read the settings. Risk and compliance changes them."))]),
    make("div", "columns settings", left, make("aside", "stack wide", ...(signs ? [waiting] : []), ...(data.can ? [mine] : []), ...(signs ? [] : [waiting]), fixed, past)), foot);
}
