// Who may do what, and for how long: /access has everybody, what waits for an answer and the record; /access/<person>, their permissions and what can be done with them.
// Whoever gives access asks, and whoever is responsible for that person decides. What each thing would let somebody do, and what is not allowed, is said by the server.
import { make } from "./frame.js";
import { exporter } from "./conversations.js";
import { and, button, capital, facts, fold, link, many, table, when } from "./parts.js";

const STATE = { fine: ["tag good", "Up to date"], pending: ["tag wait", "Pending"], alone: ["tag bad", "A deputy is missing"], suspended: ["tag bad", "Suspended"] };
const SCOPE = { departments: ["In which departments", "All the departments"], markets: ["In which countries", "All the countries"], languages: ["Which languages", "All the languages"], kinds: ["Which kinds of piece", "All the kinds"] };
const alarm = () => { const p = make("p", "wrong"); p.setAttribute("role", "alert"); return p; };
const heading = (text, tag = "h2") => { const h = make(tag, "", text); h.tabIndex = -1; return h; };
const day = d => d ? new Date(`${d}T12:00:00`).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" }) : "";
const used = p => p.used === null ? "Its use is not counted" : p.used ? `${many(p.used, "signature")} in 6 months, the last one on ${day(p.last.slice(0, 10))}` : "No signature in 6 months";
const area = label => { const x = make("textarea"); x.rows = 2; x.maxLength = 2000; return [x, make("label", "field", label, x)]; };
const date = (label, min, max) => { const x = make("input"); x.type = "date"; if (min) x.min = min; if (max) x.max = max; return [x, make("label", "field", label, x)]; };

export async function show(box, desk, id) { return id ? one(box, desk, id) : all(box, desk); }

/** Sends something, and then shows what there is after it. If the server says that something has to be known first, it is asked again with that in view */
function sender(desk, again) {
  return (name, given, wrong, buttons) => async function go(event, sure) {
    for (const b of buttons) b.disabled = true; wrong.replaceChildren();
    const free = () => { for (const b of buttons) b.disabled = false; };
    try {
      const got = await desk.call(name, { ...given(), ...(sure === true ? { sure: true } : {}) });
      if (!desk.alive()) return;
      if (got.sure) {
        free();
        const yes = button("Save it anyway", () => go(null, true), "danger");
        wrong.replaceChildren(make("span", "", got.sure.join(" ")), " ", yes, " ", button("Cancel", () => wrong.replaceChildren(), "plain")); yes.focus(); return;
      }
      await again(got);
    } catch (e) { free(); wrong.textContent = e.message; if (e.status === 409) wrong.append(" ", button("See how it is now", () => again().catch(x => { wrong.textContent = x.message; }))); }
  };
}

/** What was done, and what is asked of others because of it. It stays on the page */
function telling(desk) {
  const node = make("div", "stack tight"); node.setAttribute("role", "status");
  return { node, tell: got => { node.replaceChildren(...(got ? [make("div", "notice good", make("div", "stack tight", make("p", "", got.done), ...(got.moved?.length ? [make("ul", "", ...got.moved.map(x => make("li", "", x)))] : [])))] : [])); if (!got) desk.say("This is how it is now."); } };
}

/** Where a permission counts: for each limit, all of them or only some. Nothing is chosen beforehand for a new one. `now`: what there is, when it is to have less */
function places(names, limits, now, changed = () => {}) {
  const parts = limits.map(scope => {
    const had = now?.[scope] || [], ids = Object.keys(names[scope]).filter(k => !had.length || had.includes(k)), quiet = scope === "kinds";
    const boxes = ids.map(k => { const x = make("input"); x.type = "checkbox"; x.value = k; x.checked = !!had.length; x.onchange = () => { if (x.checked && every) every.checked = false; changed(); }; return x; });
    const every = had.length ? null : make("input");
    if (every) { every.type = "checkbox"; every.checked = !!now || quiet; every.onchange = () => { if (every.checked) for (const b of boxes) b.checked = false; changed(); }; }
    const group = make("fieldset", "", make("legend", quiet ? "only-read" : "", SCOPE[scope][0]), make("div", "row", ...(every ? [make("label", "check", every, SCOPE[scope][1])] : []), ...boxes.map(b => make("label", "check", b, capital(names[scope][b.value])))));
    return { scope, node: quiet ? fold(SCOPE[scope][0], group) : group, value: () => every?.checked ? [] : boxes.some(b => b.checked) ? boxes.filter(b => b.checked).map(b => b.value) : undefined };
  });
  return { nodes: parts.map(p => p.node), value: () => Object.fromEntries(parts.map(p => [p.scope, p.value()])) };
}

/** The answer of a management that does not use the console: the day, and how it was received */
function received(today) {
  const [on, first] = date("When they answered", null, today), how = make("input"); how.maxLength = 300; how.placeholder = "An email, a meeting...";
  return { node: make("div", "row", first, make("label", "field grow", "How you received it", how)), value: () => ({ on: on.value, how: how.value }) };
}

// ---- What waits for an answer
function request(r, desk, send, today, person) {
  const wrong = alarm(), [why, field] = area("Why it is refused"), more = make("div", "stack boxed", field), noted = !r.here && r.can ? received(today) : null, buttons = [];
  const work = decision => send("access_answer", () => ({ request: r.id, decision, ...(decision === "refuse" ? { reason: why.value } : {}), ...noted?.value() }), wrong, buttons);
  const yes = button("Accept", work("accept")), no = button("Refuse", () => { more.hidden = false; why.focus(); }), really = button("Refuse it", work("refuse")), back = button("Withdraw it", send("access_withdraw", () => ({ request: r.id }), wrong, buttons), "plain");
  buttons.push(yes, no, really, back); more.hidden = true; more.append(make("div", "row", really, button("Cancel", () => { more.hidden = true; no.focus(); }, "plain")));
  return make("li", "stack tight", ...(person ? [] : [make("h3", "", link(r.name, desk.address(`/access/${encodeURIComponent(r.person)}`)))]), ...r.says.map(x => make("p", "", x)), make("p", "quote", r.reason),
    make("p", "note", `${r.by} asked for it, ${when(r.at)}. ${r.can && r.here ? "You decide." : r.here ? `${r.decides} decides.` : `${r.decides ?? "Nobody"} decides, and does not use this page${r.can ? ": note here what they answered." : "."}`}`),
    ...(noted ? [noted.node] : []), make("div", "row", ...(r.can ? [yes, no] : []), ...(r.withdraw ? [back] : [])), ...(r.can ? [more] : []), wrong);
}

/** One permission in the review. Neither keeping, reducing nor removing it comes chosen */
function item(x, desk, send, names, noted, person) {
  const wrong = alarm(), more = make("div", "stack boxed"), choices = make("div", "tabs choices"), buttons = []; let chosen = null;
  more.hidden = true; choices.setAttribute("role", "group"); choices.setAttribute("aria-label", `${x.of}: ${x.name}`);
  const options = [["keep", "Keep"], ["reduce", "Reduce"], ["remove", "Remove"]].map(([id, name]) => {
    const b = button(name, () => {
      chosen = id; for (const o of options) o.setAttribute("aria-pressed", o === b); wrong.replaceChildren();
      const [why, field] = area(id === "keep" ? "Why, if you want to say it" : "Why"), where = id === "reduce" ? places(names, x.limits, x) : null, [until, last] = date("Until, if it ends before", null, x.until);
      const save = button({ keep: "Save: keep it", reduce: "Save: reduce it", remove: "Save: remove it" }[id], (...a) => send("access_review", () => ({ permission: x.id, decision: chosen, reason: why.value, ...(where ? { ...where.value(), until: until.value } : {}), ...noted?.value() }), wrong, [save, ...options])(...a), "main");
      more.replaceChildren(...(where ? [...where.nodes, last] : []), field, make("div", "row", save)); more.hidden = false;
    });
    b.setAttribute("aria-pressed", "false"); return b;
  });
  choices.append(...options);
  return make("li", "stack tight", make("div", "row", ...(person ? [] : [make("h3", "", link(x.of, desk.address(`/access/${encodeURIComponent(x.person)}`)))]), make("b", "", x.name), ...(x.deputy_of ? [make("span", "tag", `Deputy of ${x.deputy_of}`)] : [])),
    make("p", "", `${capital(x.says)}${x.until ? `, until ${day(x.until)}` : ""}.`), make("p", "note", `${used(x)}.`), ...(x.can ? [choices, more, wrong] : [make("p", "note", x.here ? `${x.decides} answers.` : `${x.decides ?? "Nobody"} answers, and somebody else has to note it.`)]));
}

function review(r, desk, send, names, today, person) {
  const groups = Map.groupBy(r.items, x => x.decides ?? "Nobody"), out = [];
  for (const [name, items] of groups) {
    const noted = items.some(x => x.can && !x.here) ? received(today) : null, list = make("ul", "rows", ...items.map(x => item(x, desk, send, names, noted, person)));
    const inside = [...(noted ? [make("p", "note", `${name} does not use this page. Write once when and how they answered, and then their answer about each permission.`), noted.node] : []), list];
    out.push(groups.size > 1 ? fold(`${name}: ${many(items.length, "permission")}`, ...inside) : make("div", "stack", ...(person ? [] : [make("h3", "", name)]), ...inside));
  }
  return make("section", "panel", heading(person ? "In the review" : `The review of ${day(r.begun)}`), make("p", "note", `No option is marked beforehand. If nobody answers, it is suspended on ${day(r.due)}.`), ...out);
}

function rows(record, about) {
  return make("ul", "rows", ...record.map(r => make("li", "stack tight", make("p", "", make("b", "", r.by), ` ${r.what}${about && r.about ? ` ${r.about}` : ""}.`), ...(r.says ? [make("p", "", r.says)] : []), ...(r.why ? [make("p", "quote", r.why)] : []),
    make("p", "note", [when(r.at), r.decided && `${r.decided} decided it on ${day(r.answered)}. Received: ${r.how}`].filter(Boolean).join(". ")))));
}

// ---- Everybody
async function all(box, desk) {
  const { call, address, alive, say } = desk, body = make("div", "stack wide"), { node, tell } = telling(desk), wrong = alarm(), head = make("div", "head");
  let data = await call("access_list"); if (!alive()) return;
  const again = async got => { const now = await call("access_list"); if (!alive()) return; data = now; paint(); tell(got); const h = head.querySelector("h1"); h.focus({ preventScroll: true }); if (past) await past.look(); };
  const send = sender(desk, again), past = data.all ? search() : null;

  const what = p => p.permissions.length ? p.permissions.map(x => make("div", "", `${x.name}${x.deputy_of ? `, for ${x.deputy_of}` : ""}${x.state === "suspended" ? " (suspended)" : x.state === "not begun" ? ` (from ${day(x.from)})` : ""}`)) : "Nothing";
  const where = p => p.permissions.length ? p.permissions.map(x => make("div", "", x.where.join("; "))) : "";
  function paint() {
    const begin = button("Begin a review", (...a) => send("access_begin_review", () => ({}), wrong, [begin])(...a));
    head.replaceChildren(make("div", "", heading(`Review of permissions: ${data.pending ? `${many(data.pending, "decision")} pending` : "nothing pending"}`, "h1"),
      make("p", "note", data.all ? "Each permission has a department, country, kind of piece and end date. The person responsible for each one decides; whoever gives access applies the change." : "You are responsible for these people, so you decide on their permissions.")), ...(data.give && !data.review ? [make("div", "row", begin)] : []));
    body.replaceChildren(...(data.solve.length ? [make("div", "notice bad", make("div", "stack tight", make("b", "", "To solve"), make("ul", "", ...data.solve.map(x => make("li", "", x.says, ...(x.person ? [" ", link("See their permissions", address(`/access/${encodeURIComponent(x.person)}`))] : []))))))] : []),
      ...(data.review?.notice ? [make("div", "notice", make("p", "", data.review.notice))] : []),
      ...(data.requests.length ? [make("section", "panel", heading("Asked for, without an answer"), make("ul", "rows", ...data.requests.map(r => request(r, desk, send, data.today))))] : []),
      ...(data.review ? [review(data.review, desk, send, data.names, data.today)] : []),
      make("section", "panel", heading(data.all ? "People" : "Your people"), data.people.length ? table(["Person", "What they can sign or do", "Where", "Use in 6 months", "Who decides", "State"], data.people.map(p => [
        [link(p.name, address(`/access/${encodeURIComponent(p.id)}`)), make("span", "note", p.deputies.length ? `Deputy: ${and(p.deputies)}` : "Deputy: not assigned")], what(p), where(p), p.signs ? many(p.used, "signature") : make("span", "note", "Not counted"), p.decides ?? "Nobody", make("span", ...STATE[p.state])]), "access")
        : make("div", "empty", make("p", "", "There is nobody.")), make("p", "note", "The use counts the signatures of changes to the content and the second signatures. Signing a setting or a plan of autonomy, saying that something is still correct, stopping something and attending a case are not in it.")),
      ...(past ? [past.node] : []));
  }

  function search() {
    const words = make("input"), list = make("div", "stack"), failed = alarm(), form = make("form", "row", make("label", "field grow", "Look for a person, an action or a reason", words), make("button", "", "Search")); let shown = [];
    words.type = "search"; words.maxLength = 200;
    async function look(start = 0) {
      failed.textContent = "";
      try {
        const got = await call("access_record", { words: words.value, start }); if (!alive()) return;
        shown = start ? [...shown, ...got.rows] : got.rows;
        list.replaceChildren(shown.length ? rows(shown, true) : make("p", "note", words.value ? "Nothing with those words." : "Nobody has changed a permission yet."), ...(got.more ? [make("div", "row", button("See more", () => look(shown.length)))] : []));
      } catch (e) { failed.textContent = e.message; }
    }
    form.onsubmit = async e => { e.preventDefault(); await look(); say(`${many(shown.length, "row")}.`); };
    return { node: make("section", "panel", heading("Record"), make("p", "note", "Who gave what to whom, when and why. It is not edited."), form, failed, list), look };
  }
  paint(); box.append(head, node, wrong, body); if (past) await past.look();
}

// ---- One person
async function one(box, desk, id) {
  const { call, address, alive, options } = desk, body = make("div", "stack wide"), { node, tell } = telling(desk);
  let d = await call("access_get", { person: id }); if (!alive()) return;
  const again = async got => { const now = await call("access_get", { person: id }); if (!alive()) return; d = now; paint(); tell(got); body.querySelector("h1").focus({ preventScroll: true }); node.scrollIntoView({ block: "nearest" }); };
  const send = sender(desk, again), decides = () => d.here ? `${d.decides} decides on their permissions.` : d.decides ? `${d.decides} decides on their permissions, outside this page.` : "Nobody is responsible for them.";

  /** A button that opens what it needs below it: [the button, what it opens] */
  function opening(name, text, inside, cls = "") {
    const panel = make("div", "stack boxed"), b = button(name, () => { panel.hidden = !panel.hidden; b.setAttribute("aria-expanded", !panel.hidden); if (!panel.hidden) panel.querySelector("input, select, textarea")?.focus(); }, cls);
    panel.hidden = true; b.setAttribute("aria-expanded", "false"); panel.append(...(text ? [make("p", "note", text)] : []), ...inside); return [b, panel];
  }
  function simple(name, text, action, given, does, cls = "") {      // only with a reason
    const wrong = alarm(), [why, field] = area("Reason"), go = button(does, (...a) => send(action, () => ({ ...given, reason: why.value }), wrong, [go])(...a), cls || "main");
    return opening(name, text, [field, make("div", "row", go), wrong], cls);
  }

  function permission(p) {
    const waits = `It is asked for, and ${d.decides ?? "nobody"} decides.`, parts = [];
    if (d.give) {
      if (p.state === "suspended") parts.push(simple("Use it again", waits, "access_resume", { permission: p.id }, "Ask for it"));
      else {
        const wrong = alarm(), where = places(d.names, p.limits, p), [until, last] = date("Until", d.today, p.until || d.last_day), [why, field] = area("Reason"); until.value = p.until || "";
        const go = button("Ask to reduce it", (...a) => send("access_reduce", () => ({ permission: p.id, ...where.value(), until: until.value, reason: why.value }), wrong, [go])(...a), "main");
        parts.push(opening("Reduce", waits, [...where.nodes, last, field, make("div", "row", go), wrong]));
      }
      parts.push(simple("Remove", waits, "access_remove", { permission: p.id }, "Ask to remove it"));
      for (const [b] of parts) b.setAttribute("aria-label", `${b.textContent}: ${p.name}, ${p.where.join("; ")}`);
    }
    const from = p.given_by === "Loaded with the company" ? p.given_by : `Asked for by ${p.given_by}${p.accepted_by ? `, accepted by ${p.accepted_by}` : ""}`;
    return make("li", "stack tight", make("div", "row", make("h3", "", p.name), ...(p.deputy_of ? [make("span", "tag", `Deputy of ${p.deputy_of}`)] : []), ...(p.state === "suspended" ? [make("span", "tag bad", "Suspended")] : p.state === "not begun" ? [make("span", "tag wait", "Not begun")] : [])),
      facts([["Lets them", `${capital(p.says)}.`], ["Dates", `From ${day(p.from)}${p.until ? ` until ${day(p.until)}, that day included` : ", without an end"}`], ["Origin", from], ...(p.reason ? [["Why", p.reason]] : []), ["Use", used(p)]]), ...(parts.length ? [make("div", "row", ...parts.map(([b]) => b)), ...parts.map(([, x]) => x)] : []));
  }

  /** What saving it would do, asked to the server each time that something changes */
  function trying(given, go) {
    const says = make("div", "stack tight"); let turn = 0; says.setAttribute("aria-live", "polite"); go.disabled = true;
    return { says, look: async () => {
      const now = ++turn; go.disabled = true;
      try {
        const got = await call("access_preview", given()); if (now !== turn || !alive()) return;
        go.disabled = !!got.problem; says.replaceChildren(...(got.problem ? [make("p", /not allow/.test(got.problem) ? "notice bad" : "note", got.problem)] : [...got.says.map(x => make("p", "said-text", x)), make("p", "note", got.decides ? `It waits until ${got.decides} accepts it${got.here ? "" : ", outside this page"}.` : "Nobody is responsible for them, so nobody can accept it.")]));
      } catch (e) { if (now === turn) says.replaceChildren(make("p", "wrong", e.message)); }
    } };
  }

  function give() {
    const key = make("select"), where = make("div", "stack"), [from, first] = date("From", d.today), [until, last] = date("Until, a year at most", d.today, d.last_day), [why, field] = area("Reason"), wrong = alarm(); let limits = null;
    options(key, [["", "Choose one"], ...d.keys.map(k => [k.id, k.name])], ""); from.value = d.today;
    const given = () => ({ person: id, key: key.value, ...limits?.value(), from: from.value, until: until.value, reason: why.value });
    const go = button("Ask for it", (...a) => send("access_give", given, wrong, [go])(...a), "main"), { says, look } = trying(() => ({ ...given(), key: key.value || undefined }), go);
    key.onchange = () => { limits = key.value ? places(d.names, d.keys.find(k => k.id === key.value).limits, null, look) : null; where.replaceChildren(...(limits?.nodes || [])); look(); };
    from.onchange = until.onchange = look;
    return opening("Give a permission", "", [make("label", "field", "What", key), where, make("div", "row", first, last), field, says, make("div", "row", go), wrong], "main");
  }

  function deputy() {
    const who = make("select"), [from, first] = date("From", d.today), [until, last] = date("Until, that day included", d.today, d.last_day), [why, field] = area("Reason"), wrong = alarm(), theirs = d.permissions.filter(p => p.state !== "suspended" && !p.deputy_of);
    options(who, [["", "Choose one"], ...d.others.map(p => [p.id, p.name])], ""); from.value = d.today;
    const boxes = theirs.map(p => { const x = make("input"); x.type = "checkbox"; x.value = p.id; x.checked = true; x.onchange = () => look(); return [x, make("label", "check", x, `${p.name}: ${p.where.join("; ")}`)]; });
    const given = () => ({ person: id, deputy: who.value, permissions: boxes.filter(([x]) => x.checked).map(([x]) => Number(x.value)), from: from.value, until: until.value, reason: why.value });
    const go = button("Ask for it", (...a) => send("access_cover", given, wrong, [go])(...a), "main"), { says, look } = trying(given, go);
    who.onchange = from.onchange = until.onchange = look;
    return opening("Name a deputy", `While ${d.name} is away, somebody else signs, with the same permissions or fewer. ${d.name} keeps theirs. When it ends, it ends by itself.`, [make("label", "field", "Who signs meanwhile", who), make("fieldset", "", make("legend", "", "With which permissions"), ...boxes.map(([, l]) => l)), make("div", "row", first, last), field, says, make("div", "row", go), wrong]);
  }

  function paint() {
    const crumbs = make("nav", "crumbs", link("Access", address("/access"))), wrong = alarm(); crumbs.setAttribute("aria-label", "Where you are");
    const doing = [...(d.give && d.active ? [give()] : []), ...(d.others.length && d.permissions.some(p => p.state !== "suspended" && !p.deputy_of) ? [deputy()] : []),
      ...(d.give ? [d.active ? simple("Suspend now", "It is immediate, and nobody has to accept it. What they could sign is asked of others, and what they signed and is not published yet does not count any more.", "access_suspend", { person: id }, "Suspend now", "danger")
        : simple("Let them in again", `It is asked for, and ${d.decides ?? "nobody"} decides.`, "access_resume", { person: id }, "Ask for it")] : [])];
    body.replaceChildren(crumbs, make("div", "head", make("div", "", heading(d.name, "h1"), make("p", "note", `${d.deputies.length ? `Deputy: ${and(d.deputies)}` : "Deputy: not assigned"}. ${decides()}`)), ...(d.active ? [] : [make("span", "tag bad", "Suspended")])),
      ...(d.own ? [make("p", "notice", "These are your own permissions. Somebody else who gives access has to change them.")] : []), node,
      ...(doing.length ? [make("div", "stack", make("div", "row", ...doing.map(([b]) => b)), ...doing.map(([, p]) => p))] : []),
      ...(d.requests.length ? [make("section", "panel", heading("Asked for, without an answer"), make("ul", "rows", ...d.requests.map(r => request(r, desk, send, d.today, true))))] : []),
      ...(d.review ? [review(d.review, desk, send, d.names, d.today, true)] : []),
      make("section", "panel", heading("Their permissions"), d.permissions.length ? make("ul", "rows", ...d.permissions.map(permission)) : make("p", "note", "They have none now.")),
      ...(d.ended.length ? [fold(`${many(d.ended.length, "permission")} that ended or ${d.ended.length === 1 ? "was" : "were"} not accepted`, make("ul", "rows", ...d.ended.map(p => make("li", "", `${p.name}: ${p.says}. From ${day(p.from)}${p.until ? ` until ${day(p.until)}` : ""}.`))))] : []),
      make("section", "panel", heading("Their record"), d.record.length ? rows(d.record, true) : make("p", "note", "Nobody has changed their permissions yet.")), ...(d.audit ? [make("div", "stack tight", exporter(desk, wrong, () => ({ what: "person", person: id }), "Export their permissions"), wrong)] : []));
  }
  paint(); box.append(body);
}
