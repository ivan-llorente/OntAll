// "Ask for a change", in a draft: somebody says what they want and the AI proposes a text. Nothing changes until they press "Use this one".
// The model is only called by a button that says how much it costs.
import { and, button, marked, noModel } from "./parts.js";
import { make } from "./frame.js";

const WAIT = 700;
const price = n => n == null ? "price not known yet" : n < 0.01 ? "less than $0.01" : `about $${n.toFixed(2)}`;
const quoted = x => x.charAt(0).toLowerCase() + x.slice(1);

/** `page`: what the draft does for it. `asked`: the request that the address asks for. ready() saves what is being typed and says whether it could; act(name, args, focus) changes the draft; revision() is the one on the screen */
export function wish(desk, id, piece, page) {
  const { call, options, say, alive } = desk;
  const what = make("textarea"), country = make("select"), where = make("label", "field narrow", "Country", country), chips = make("div", "tabs"), hint = make("small"), go = button("Propose", ask, "main");
  const error = make("p", "wrong"), cost = make("p", "note"), came = make("div", "stack"), used = make("div"), form = make("div", "stack", make("div", "stack tight", make("h3", "", "Suggested requests"), chips), where, make("label", "field", "In your own words", what, hint), make("div", "row", go), cost);
  const node = make("section", "panel wish", make("h2", "", "Ask for a change"), make("p", "note", "In your own words. You will see it before it touches anything."), form, error, came, used);
  let data = null, chosen = null, busy = false, timer = null, turn = 0, seen = "";
  node.id = "wish"; node.tabIndex = -1; node.hidden = true; error.setAttribute("role", "alert"); what.rows = 2; what.maxLength = 2000; what.id = "wish-what"; go.id = "wish-go"; chips.setAttribute("role", "group"); chips.setAttribute("aria-label", "Suggested requests");
  what.oninput = allow;

  async function load() {
    clearTimeout(timer); const now = ++turn;
    try { const got = await call("propose_get", { draft: id, ...piece }); if (now === turn && alive()) paint(got); } catch (e) { if (now === turn) { node.hidden = false; error.textContent = e.message; } }
  }
  function changed() { clearTimeout(timer); timer = setTimeout(load, data ? WAIT : 0); }

  // ---- What they ask for
  function allow() { go.disabled = busy || !data?.engine.ready || !chosen && !what.value.trim(); }
  function choose(r) {
    chosen = chosen?.id === r.id ? null : r;
    if (chosen?.countries) options(country, chosen.countries.map(m => [m.id, m.name]), chosen.countries[0].id);
    ways();
  }
  function ways() {
    where.hidden = !chosen?.countries;
    chips.replaceChildren(...data.requests.map(r => { const b = button(r.countries ? "It is different in…" : r.text, () => { choose(r); document.getElementById(`wish-${r.id}`).focus(); }); b.id = `wish-${r.id}`; b.setAttribute("aria-pressed", chosen?.id === r.id); return b; }));
    hint.textContent = !chosen ? "Say what is wrong or what is missing. You can also choose one of the suggested ones." : chosen.countries ? "What is different there? If you do not know, leave it empty: a gap is left, and nothing is invented."
      : chosen.topic ? "It acts on the description of its topic, which is what the assistant reads to find it. Add something if you want." : "Add something if you want.";
    allow();
  }
  async function ask() {
    const said = what.value; busy = true; allow(); error.textContent = ""; go.textContent = "Writing a proposal…"; say("Writing a proposal…");
    try {
      if (!await page.ready()) throw new Error("First settle what is above: the last change is not saved.");
      const got = await call("propose", { draft: id, revision: page.revision(), ...piece, request: said, ...(chosen ? { what: chosen.id } : {}), ...(chosen?.countries ? { market: country.value } : {}) });
      if (!alive()) return;
      ++turn; if (what.value === said) what.value = ""; chosen = null; paint(got);
      const first = came.querySelector("h3"); if (first) { first.tabIndex = -1; first.focus(); say(first.textContent); }
    } catch (e) { error.textContent = e.message; if (e.status === 409) load(); }
    finally { busy = false; go.textContent = "Propose"; allow(); }
  }

  // ---- What comes back
  function code(o) {      // what code has seen in the text
    const says = [];
    if (o.gaps.length) says.push(make("p", "notice", `I had written ${and(o.gaps)} without a source and have replaced ${o.gaps.length === 1 ? "it with a gap" : "them with gaps"}.`));
    if (o.lost.length) says.push(make("p", "notice", `This version no longer says ${and(o.lost)}.`));
    if (o.facts.length) says.push(make("div", "stack tight", make("h4", "", "Where each fact comes from"), make("ul", "", ...o.facts.map(f => make("li", "", make("b", "", f.says), `: ${f.text}.`)))));
    return says;
  }
  const change = c => make("div", "stack tight", make("h4", "part", c.name), make("div", "versus", make("div", "", make("h4", "", "Before"), marked(c.before, "del")), make("div", "", make("h4", "", "After"), marked(c.after, "ins"))));
  function option(p, o, n, ...more) {
    const send = (adjust, focus) => page.act("propose_use", { id: p.id, option: n, ...(adjust ? { adjust } : {}) }, focus);
    const use = button("Use this one", () => send(false, "wish"), "main"), adjust = button("Adjust it", () => send(true, o.focus));
    const several = p.options.length > 1, name = o.name || `option ${n + 1}`;
    if (several) { use.setAttribute("aria-label", `Use this one: ${name}`); adjust.setAttribute("aria-label", `Adjust it: ${name}`); }
    return make("div", several ? "boxed stack" : "stack", ...(several ? [make("h4", "part", name)] : []), ...(o.expected ? [make("p", "", o.expected)] : []), ...o.changes.map(change), ...(o.why ? [make("p", "", o.why)] : []),
      ...(o.worse ? [make("p", "note", `What could get worse: ${quoted(o.worse)}`)] : []), ...code(o), ...(p.stale ? more : [make("div", "row", use, adjust, ...more)]));
  }
  function proposal(p) {
    const one = p.options.length === 1 && p.options[0].name, out = button(p.kind === "no_change" ? "Close" : p.options.length > 1 ? "Discard both" : "Discard", async () => {
      out.disabled = true; error.textContent = "";
      try { await call("propose_discard", { id: p.id }); say("Discarded. Nothing has changed."); await load(); what.focus(); } catch (e) { out.disabled = false; error.textContent = e.message; }
    }, "plain");
    const title = p.apart ? "They are two things. This one you did not ask for" : { proposal: `Proposal${one ? `: ${quoted(one)}` : ""}`, options: "Two options", gap: "A fact is missing", no_change: "I would not change it" }[p.kind];
    return make("div", "boxed stack", make("h3", "", title), make("p", "note", `${p.by} asked: “${p.request}”.${p.topic ? " It changes the topic of this article, which all its articles share." : ""}`), ...(p.why ? [make("p", "", p.why)] : []),
      ...(p.kind === "options" ? [make("p", "note", "The AI does not know which works until you test them.")] : []), ...(p.stale ? [make("p", "notice", "This piece has changed since you asked, so the proposal is no longer about this text. Ask again.")] : []),
      ...p.options.map((o, n) => option(p, o, n, ...(p.options.length === 1 ? [out] : []))), ...(p.kind === "no_change" ? [make("p", "note", "You can change it by hand anyway.")] : []), ...(p.options.length === 1 ? [] : [make("div", "row", out)]));
  }

  function paint(got) {
    const first = !data;
    data = got; node.hidden = !got.can && !got.used.length; form.hidden = !got.can;
    if (chosen && !got.requests.some(r => r.id === chosen.id)) chosen = null;
    const next = JSON.stringify(got); if (next === seen) return allow(); seen = next;
    const held = node.contains(document.activeElement) ? document.activeElement.id : null;
    const wanted = first && page.asked && got.requests.find(r => r.id === page.asked);     // whoever came from a suggestion finds the request already chosen
    wanted ? choose(wanted) : ways();
    if (wanted) setTimeout(() => { node.scrollIntoView({ block: "start" }); what.focus({ preventScroll: true }); });
    cost.replaceChildren(...(got.engine.ready ? [`One call to ${got.engine.model} with your key: ${price(got.cost)}.`] : [noModel(got.engine)]));
    came.replaceChildren(...got.proposals.map(proposal));
    used.replaceChildren(...got.used.map(x => make("p", "note", `${x}.`)));
    if (held) document.getElementById(held)?.focus({ preventScroll: true });
  }
  return { node, changed };
}
