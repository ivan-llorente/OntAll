// "Does it improve?", in a draft: the same questions with the draft and with what customers get now, side by side.
// Nothing here calls the model until somebody presses a button that says how much it costs.
import { button, fold, link, noModel } from "./parts.js";
import { make } from "./frame.js";

const WAIT = 1500;
const many = (n, word) => `${n.toLocaleString("en-GB")} ${word}${n === 1 ? "" : "s"}`;
const dollars = n => n < 0.01 ? "less than $0.01" : `about $${n.toFixed(2)}`;
const when = at => new Date(at).toLocaleString("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
const and = names => new Intl.ListFormat("en-GB").format(names);
const WHY = { concepts: "shares concepts with it", words: "uses similar words", mistake: "has opened by mistake", added: "added by you" };
const VERDICTS = [["better", "Better"], ["same", "Same"], ["worse", "Worse"]];

/** `page`: what the draft does for it. ready() saves what is being typed and says whether it could; act(name, args, focus) changes the draft; painted() knows that the result may be another */
export function improve(desk, id, page) {
  const { call, address, options, say, alive } = desk;
  const box = make("div", "stack wide"), error = make("p", "wrong"), node = make("section", "panel improve", make("h2", "", "Does it improve?"), box, error);
  const typed = new Map(), open = new Set();
  let data = null, seen = "", extra = null, heeds = false, timer = null, turn = 0, was = false;
  node.id = "improve"; node.tabIndex = -1; error.setAttribute("role", "alert");

  async function load() {
    clearTimeout(timer); const now = ++turn;
    try {
      const got = await call("draft_test_get", { id, ...(extra ? { extra_topics: extra } : {}), ...(heeds ? { stops: true } : {}) });
      if (now === turn && alive()) paint(got);
    } catch (e) { if (now === turn) { error.textContent = e.message; if (was) timer = setTimeout(load, WAIT * 3); } }
  }
  function changed() { clearTimeout(timer); timer = setTimeout(load, data ? 700 : 0); }
  /** Something that a person presses. What comes back is what the panel shows */
  async function send(b, name, args, done) {
    b.disabled = true; error.textContent = "";
    try { const got = await call(name, args); got.versions ? paint(got) : await load(); if (done) say(done); }
    catch (e) { b.disabled = false; error.textContent = e.message; if (e.status === 409) load(); }
  }
  async function change(b, args, focus) {
    b.disabled = true; error.textContent = "";
    await page.act("alternative", args, focus); await load(); b.disabled = false;
  }
  /** A part that opens and stays open when the rest is painted again */
  function part(key, title, ...inside) {
    const d = fold(title, ...inside); d.open = open.has(key); d.ontoggle = () => { d.open ? open.add(key) : open.delete(key); };
    return d;
  }
  const field = (key, label, value, rows, help) => {     // what somebody is typing is not lost when the rest is painted again
    const input = make(rows ? "textarea" : "input"); if (rows) input.rows = rows;
    input.id = `improve-${key}`; input.maxLength = 2000; input.value = typed.get(key) ?? value; input.oninput = () => typed.set(key, input.value);
    return [make("label", "field", label, input, ...(help ? [make("small", "", help)] : [])), input];
  };

  // ---- What came out
  const count = x => x ? `${x.right} of ${x.n}` : "Not asked";
  function phrases(all) {
    const heads = ["Phrase", "Published", "With the draft"], cell = (n, x) => {
      const td = make("td", "", make("div", "", ...(x ? [make("b", "", `${count(x)} right`), make("div", "", x.opened.length ? and(x.opened.map(t => t.name)) : "Opens none")] : [make("span", "note", "Not asked, or no result")]))); td.dataset.of = heads[n]; return td;
    };
    return make("div", "table improved", make("table", "", make("thead", "", make("tr", "", ...heads.map(x => { const th = make("th", "", x); th.scope = "col"; return th; }))), make("tbody", "", ...all.map(p => {
      const th = make("th", "title", make("div", "", p.text), make("div", "note small", [p.language, p.market, p.expected && `should open ${p.expected.name}`].filter(Boolean).join(" · "))); th.scope = "row";
      return make("tr", "", th, cell(1, p.before), cell(2, p.after));
    }))));
  }
  const group = (title, all) => all.length ? [make("h4", "", `${title} (${all.length})`), phrases(all)] : [];
  const by = (all, reads) => all.phrases.filter(p => p.reads === reads);
  function row(title, tags, ...inside) { return make("div", "answer stack", make("div", "row", make("h3", "", title), ...tags), ...inside); }
  const tag = (cls, text) => make("span", `tag ${cls}`, text);
  function tags(x) {
    return [...(x.better ? [tag("good", `${x.better} better`)] : []), ...(x.worse ? [tag("bad", `${x.worse} worse`)] : []), ...(x.unclear ? [tag("wait", `${x.unclear} not clear`)] : [])];
  }

  function found(r, key) {
    const f = r.found, inside = [];
    if (!f.phrases.length) inside.push(make("p", "", r.targets.length ? "There are no phrases to ask in the countries where it changes." : "Same as before: the description has not changed."));
    else {
      inside.push(make("p", "counted", `Before ${count(f.before)} phrases, now ${count(f.after)}.`),
        part(`${key}-found`, "Which ones", ...group("Now they open well", by(f, "better")), ...group("They no longer open well", by(f, "worse")), ...group("Not clear", by(f, "unclear")), ...group("The same as before", f.phrases.filter(p => p.reads === "same" || !p.reads))));
    }
    return row("Found", tags(f), ...inside);
  }
  function neighbours(r, key) {
    const o = r.others;
    if (!r.near.length) return null;
    const names = part(`${key}-near`, `Which ones: ${many(r.near.length, "topic")}`, make("ul", "", ...r.near.map(t => make("li", "", `${t.name}: ${WHY[t.why]}`))), ...group("Not clear", by(o, "unclear")), ...group("Better", by(o, "better")), ...group("The same as before", o.phrases.filter(p => p.reads === "same" || !p.reads)));
    return row("Neighbouring pieces", tags(o), make("p", "counted", !o.phrases.length ? "Their topics have no phrases, so nobody knows whether they lose." : `${many(o.phrases.length, "phrase")}, ${o.worse ? `${o.worse} ${o.worse === 1 ? "gets" : "get"} worse` : "none gets worse"}.`), ...group("They get worse", by(o, "worse")), names);
  }
  function said(x) {     // an answer, or why there is none
    if (!x) return make("p", "note", "Not asked yet.");
    if (x.error) return make("p", "note", `No result: ${x.error}`);
    return make("p", "said-text", x.text || "It says nothing.");
  }
  function answers(r, key, live) {
    if (!r.answers.length) return null;
    const waiting = r.answers.filter(a => !a.verdict).length;
    return row("Answered well", waiting ? [make("span", "note", `${waiting} without your opinion`)] : [], make("p", "note", "Code points out facts. Whether the new answer is better is for you to say."), ...r.answers.map(a => {
      const at = `${r.id}/${a.article}/${a.market}`, args = { test: r.id, article: a.article, market: a.market }, can = live && a.mark && a.before && a.after && !a.before.error && !a.after.error;
      const [note, input] = field(at, "Note, if you want", a.note);
      const pick = VERDICTS.map(([value, name]) => {
        const b = button(name, () => send(b, "draft_verdict", { ...args, verdict: value, note: input.value }, `${name}. Saved.`));
        b.id = `improve-${at}-${value}`; b.setAttribute("aria-pressed", a.verdict === value); return b;
      });
      const keep = button("Save the note", () => send(keep, "draft_verdict", { ...args, verdict: a.verdict, note: input.value }, "Saved."));
      const group = make("div", "tabs", ...pick); group.setAttribute("role", "group"); group.setAttribute("aria-label", `The new answer in ${a.country}`);
      return make("div", "boxed stack", make("div", "", make("h4", "", `${a.name} · ${a.country}`), make("p", "", `“${a.asked}”`, make("span", "note", ` ${a.language}`))),
        make("div", "versus", make("div", "", make("h4", "", "Published"), said(a.before)), make("div", "", make("h4", "", "With the draft"), said(a.after))),
        ...(a.facts.length ? [make("ul", "facts-seen", ...a.facts.map(f => make("li", "", f)))] : a.before?.text && a.after?.text ? [make("p", "note", "Code sees no figure lost, no other language and nobody else taking the case.")] : []),
        ...(can ? [group, make("div", "row gap", note, ...(a.verdict ? [keep] : []))] : a.verdict ? [make("p", "", `${VERDICTS.find(v => v[0] === a.verdict)[1]}, says ${a.by}.${a.note ? ` “${a.note}”` : ""}`)] : []));
    }));
  }
  function loss(r, live) {
    if (!r.losses) return null;
    const [text, input] = field(`loss-${r.id}`, "Why you accept it", r.accepted_loss ?? "", 2), b = button(r.accepted_loss ? "Change the explanation" : "Save the explanation", () => send(b, "draft_accept_loss", { test: r.id, text: input.value }, "Saved. Whoever signs will see it."));
    return make("div", "boxed stack lost", make("h3", "", `${many(r.losses, "thing")} ${r.losses === 1 ? "gets" : "get"} worse`), make("p", "", "Try another wording, or explain why you accept the loss. Whoever signs will see it."),
      ...(r.accepted_loss ? [make("p", "", `“${r.accepted_loss}” ${r.accepted_by}.`)] : []), ...(live && data.can ? [text, make("div", "row", b)] : []));
  }
  function result(r, name, live = true) {
    const key = name || "one", repeated = [...r.found.phrases, ...r.others.phrases].some(p => p.before?.n > 1 || p.after?.n > 1), all = r.found.phrases.length + r.others.phrases.length;
    const parts = [found(r, key), answers(r, key, live), neighbours(r, key), loss(r, live)].filter(Boolean);
    return make("div", `stack${live ? "" : " old"}`, ...(name ? [make("h3", "", `Version ${name}`)] : []), ...parts,
      make("p", "note small", [repeated && `What changed was asked up to ${r.wanted} times on each side. Repetitions guide, they do not prove.`, `${many(all, "phrase")} and ${many(r.answers.length, "answer")}, with ${r.model}, ${when(r.at)}.`,
        `${r.base_label}, against ${r.release_label}.`, r.stops ? "It counted what is stopped now." : "It ignored what is stopped now.", r.published_at && `Published: tested ${when(r.published_at)}.`, r.cost ? `The test cost ${dollars(r.cost)}.` : null].filter(Boolean).join(" ")));
  }

  // ---- Two wordings of a topic
  function wordings() {
    const t = data.two, results = Object.fromEntries(data.versions.map(v => [v.name, v.result]));
    if (!t.written) results.A = results.B;     // the same text
    const one = (name, text) => {
      const r = results[name], use = button("Use this one", () => change(use, { do: "use", keep: name })); use.setAttribute("aria-label", `Use version ${name}`);
      return make("div", "boxed stack", make("h4", "", name === "A" ? "Version A, kept" : "Version B, the one you are writing"), make("p", "", text ?? "It is removed."),
        make("p", "note", !r ? "Not tested yet." : `Found: ${count(r.found.after)}. Neighbours that get worse: ${r.others.worse}. ${r.answers.length ? `Answers worse: ${r.answers.filter(a => a.verdict === "worse").length}.` : ""}`), ...(t.can ? [make("div", "row", use)] : []));
    };
    const before = data.versions.find(v => v.result)?.result.found.before;
    return make("div", "stack", make("h3", "", `Two wordings of “${t.name}”`), ...(t.written ? [] : [make("p", "", "Version B is still the same as A. Change the name or the description of the topic above, and test both.")]),
      ...(before ? [make("p", "", `Published: ${count(before)} phrases open well.`)] : []), make("div", "versus", one("A", t.a), one("B", t.b)), ...(t.written ? [] : [link("Write version B", address(`/drafts/${id}`, { kind: "topic", card: t.card }))]));
  }

  // ---- What to do now
  function running(run) {
    const all = run.planned + run.repeats, bar = make("progress"), stop = button(run.stopping ? "Stopping…" : "Stop", () => { stop.textContent = "Stopping…"; send(stop, "draft_test_stop", { id }); });
    bar.max = all || 1; bar.value = run.done; bar.setAttribute("aria-label", "Conversations done"); stop.disabled = run.stopping; stop.id = "improve-stop";
    return make("div", "boxed stack", make("div", "row", make("p", "", `Asked ${run.done} of ${all}.${run.repeats ? ` ${many(run.repeats, "conversation")} to repeat what changed.` : ""}`), make("div", "push", stop)), bar);
  }
  function what(p) {     // what the test will ask, before paying for it
    const more = make("select"), add = p.extra.filter(t => p.near.some(n => n.id === t && n.why === "added"));
    options(more, [["", "Choose a topic…"], ...p.more.map(t => [t.id, t.name])], ""); more.id = "improve-more";
    more.onchange = () => { if (more.value) { extra = [...p.extra, more.value]; load().then(() => say("Added.")); } };
    const near = p.near.map(t => {
      const li = make("li", "", `${t.name}: ${WHY[t.why]} `);
      if (add.includes(t.id)) { const out = button("Take out", () => { extra = p.extra.filter(x => x !== t.id); load().then(() => document.getElementById("improve-more")?.focus()); }, "plain"); out.setAttribute("aria-label", `Take out ${t.name}`); li.append(out); }
      return li;
    });
    return part("what", "What it asks", make("ul", "", ...(p.targets.length ? [make("li", "", `${many(p.phrases, "phrase")} of ${and(p.targets.map(t => t.name))}`), make("li", "", `${many(p.others, "phrase")} of the neighbouring topics, to see that they lose nothing`)] : []),
      ...(p.answers ? [make("li", "", `${many(p.answers, "question")} in a whole conversation, one for each article and country where the text changes`)] : [])),
    make("p", "note", "Each one is asked with the draft and with what is published, unless the answer is already known."),
    ...(p.targets.length ? [make("h4", "", "Neighbouring topics"), near.length ? make("ul", "", ...near) : make("p", "note", "None looks like it."), ...(data.can ? [make("label", "field narrow", "Add another topic", more)] : [])] : []));
  }
  function action() {
    const p = data.plan, r = data.versions.at(-1)?.result, inside = [];
    if (!p) return inside;
    const nothing = !p.n && !p.repeat && !p.again, half = r && r.missing && !r.outdated;
    if (nothing && !data.versions.length) return [make("p", "", "There is nothing to test: what you have changed does not move which topic opens or what an article says.")];
    for (const t of p.few) inside.push(make("div", "notice", make("p", "", t.n ? `${t.name}: only ${many(t.n, "phrase")}. This says little.` : `${t.name} has no phrases, so nobody can know whether it is found.`), link("Write more phrases", address(`/finding/${encodeURIComponent(t.id)}`, { draft: id }), "button")));
    if (data.can && (data.stopped || heeds)) {     // a draft is often the correction of something stopped, so the test does not count it
      const x = make("input"); x.type = "checkbox"; x.id = "improve-stops"; x.checked = heeds; x.onchange = () => { heeds = x.checked; load(); };
      inside.push(make("div", "", make("label", "check", x, "Count what is stopped now, as the chat does"), make("p", "note", "Without it, the test answers as if nothing were stopped. A test that counts the stops cannot be sent to sign.")));
    }
    if (!nothing && data.can) {
      const name = !p.n && !p.repeat ? "Use the results without the stops" : !p.n ? `Finish repeating ${many(p.repeat, "phrase")}` : half && p.n === data.versions.reduce((n, v) => n + v.result.missing, 0) ? `Repeat the ${p.n} without a result` : r ? "Test again" : "Test the draft";
      const go = button(`${name}${p.n ? ` · ${many(p.n, "conversation")} · ${p.cost == null ? "price not known yet" : `${dollars(p.cost)}, more if something changes`}` : ""}`, async () => {
        go.disabled = true; error.textContent = "";
        if (!await page.ready()) { go.disabled = false; error.textContent = "First settle what is above: the last change is not saved."; return; }
        await send(go, "draft_test", { id, revision: page.revision(), ...(extra ? { extra_topics: extra } : {}), ...(heeds ? { stops: true } : {}) }, "Testing…");
      }, "main");
      go.id = "improve-go"; go.disabled = !data.engine.ready || data.busy;
      inside.push(make("div", "row", go), ...(!data.engine.ready ? [noModel(data.engine)] : [make("p", "note", data.busy ? "Another test is running now: wait until it finishes." : `It calls ${data.engine.model} with your key and costs money.${p.cost == null ? "" : " The price is an estimate from the last test."}`)]));
    } else if (!nothing) inside.push(make("p", "note", "You can read the result. To run a test you need permission to propose changes."));
    if (!nothing || p.targets.length && data.can) inside.push(what(p));
    return inside;
  }

  function paint(got) {
    const run = got.run; data = got;
    clearTimeout(timer); if (run) timer = setTimeout(load, WAIT);
    if (was && !run) { say("The test has finished."); typed.clear(); }
    was = !!run;
    const next = JSON.stringify([got, extra]); if (next === seen) return; seen = next; page.painted();
    const focus = node.contains(document.activeElement) ? document.activeElement.id : null, inside = [], tried = data.versions.length, r = data.versions.at(-1)?.result, live = data.versions.at(-1);
    const tested = live && (!data.two?.written || live.name === "B");
    if (run) inside.push(make("p", "note", "Neither the test nor the draft reaches customers. You can go on writing: the test uses the text as it was when it began."), running(run));
    else if (!data.changed && !data.two) inside.push(make("p", "", "Change something and test it here against what is published. Neither the test nor the draft reaches customers."));
    else {
      if (data.earlier) inside.push(make("p", "notice", "You have changed the text. The previous result no longer counts."));
      if (data.problems.length) inside.push(make("div", "notice bad", make("div", "stack", make("p", "", "It cannot be tested until this is put right:"), make("ul", "", ...data.problems.slice(0, 8).map(x => make("li", "", x)), ...(data.problems.length > 8 ? [make("li", "", `And ${data.problems.length - 8} more`)] : [])))));
      else if (r?.outdated) inside.push(make("p", "notice", "Compared with an earlier version. Test again."));
      else if (tested && (r.missing || r.repeat)) inside.push(make("p", "notice", r.missing ? `${many(r.missing, "conversation")} without a result: the model failed, or the test was stopped. What was done is kept.` : "The test was stopped before it repeated what changes. What was done is kept."));
      else if (!data.earlier && !tested && data.plan && (data.plan.n || data.plan.repeat)) inside.push(make("p", "", tried ? "You have not tested version B yet." : "You have changed the piece and have not tested it yet."));
      inside.push(...action());
      if (data.two) inside.push(wordings());
      inside.push(...data.versions.map(v => v.name === "A" && tried > 1 ? part("version-a", "Everything about version A", result(v.result, "A")) : result(v.result, data.two && !data.two.written ? "A" : v.name)));
      if (data.earlier) inside.push(result(data.earlier, "", false));
      if (data.try.length && (tried || data.earlier)) inside.push(make("div", "stack", make("div", "row", ...data.try.map(t => { const b = button(`Try another wording of “${t.name}”`, () => change(b, { do: "try", card: t.id }, "topic-covers")); return b; })), make("p", "note", "It keeps this wording as version A and you write B. Both are tested, and you choose one.")));
    }
    box.replaceChildren(...inside);
    if (focus) (document.getElementById(focus) ?? node).focus({ preventScroll: true });
  }
  return { node, changed, jump() { node.focus({ preventScroll: true }); node.scrollIntoView({ block: "start" }); } };
}
