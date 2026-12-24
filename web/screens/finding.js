// Whether the assistant opens the right topic: /finding (every topic, from worst to best) and /finding/<topic> (its phrases). With ?draft= they are about a draft.
// Nothing here calls the model until somebody presses a button that says how much it costs.
import { button, link, noModel } from "./parts.js";

const HOME = "/finding", WAIT = 1500;
const dollars = n => n < 0.01 ? "less than $0.01" : `about $${n.toFixed(2)}`;
const price = (each, n) => each == null ? "price not known yet" : dollars(each * n);
const many = (n, word) => `${n.toLocaleString("en-GB")} ${word}${n === 1 ? "" : "s"}`;
const when = at => new Date(at).toLocaleString("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
const alert = make => { const p = make("p", "wrong"); p.setAttribute("role", "alert"); return p; };

export async function show(box, desk, id) {
  return id ? one(box, desk, id) : all(box, desk);
}

function where() {     // which content the address asks about
  const draft = new URLSearchParams(location.search).get("draft");
  return { more: draft ? { draft } : {}, body: draft ? { draft: Number(draft) } : {}, draft };
}
function heading({ make, address }, title, note, crumbs, ...rest) {
  const trail = make("nav", "crumbs", link("Content", address("/content")), ...crumbs); trail.setAttribute("aria-label", "Where you are");
  return make("div", "", trail, make("div", "head", make("div", "", make("h1", "", title), make("p", "note", note)), ...rest));
}

// ---- What both pages do: run, follow the run, and open a draft
function running(desk, run, again) {     // the run that is going on, or how the last one ended
  const { make, call, say } = desk, of = run.of ? ` of ${run.of}` : "", text = `Tested ${run.done} of ${run.planned} phrases${of}`;
  if (!run.running) return run.done < run.planned ? make("p", "notice", `${text}. The last test did not get to the end. What was done is kept.`) : null;
  const bar = make("progress"), stop = button(run.stopping ? "Stopping…" : "Stop", async () => {
    stop.disabled = true; stop.textContent = "Stopping…";
    try { await call("finding_stop"); } catch (e) { stop.disabled = false; stop.textContent = "Stop"; say(e.message); }
  });
  stop.disabled = run.stopping; bar.max = run.planned; bar.value = run.done; bar.setAttribute("aria-label", "Phrases tested");
  return make("div", "stack boxed", make("div", "row", make("p", "", `${text}${run.here ? "" : `, ${run.label}`}`), make("div", "push", stop)), bar);
}
function follow(desk, load) {     // asks how it goes until it ends
  let timer = null, was = false;
  async function ask() {
    timer = null;
    if (desk.alive()) try { await load(); } catch { timer = setTimeout(ask, WAIT * 3); }
  }
  return ({ run }) => {
    if (run?.running) { was = true; timer ??= setTimeout(ask, WAIT); }
    else if (was) { was = false; desk.say(`Finished. Tested ${run?.done ?? 0} of ${run?.planned ?? 0}.`); }
  };
}
function tester(desk, name, n, data, scope, error, load, cls) {
  const b = button(`Test ${name} · ${many(n, "phrase")} · ${price(data.each, n)}`, async () => {
    b.disabled = true; error.textContent = "";
    try { await desk.call("finding_run", { scope, ...where().body }); desk.say("Testing…"); await load(); } catch (e) { b.disabled = false; error.textContent = e.message; }
  }, cls);
  b.disabled = !n || !data.engine.ready || data.busy;
  return b;
}
function fix(desk, row, error) {     // what can be done with a topic. Without permission it is only said
  const { make, call, visit } = desk, name = { apart: "Tell them apart", improve: "Improve the description" }[row.do];
  if (!name) return make("span", "note", "Nothing");
  if (!row.change) return make("span", "", name);
  const b = button(name, async () => {
    b.disabled = true; error.textContent = "";
    const { more, draft } = where(), { kind, card } = row.change, other = row.do === "apart" ? { with: row.instead.id } : {};
    try { visit(`/drafts/${draft ?? (await call("draft_open", { kind, card })).id}`, { kind, card, ...other }); } catch (e) { b.disabled = false; error.textContent = e.message; }
  });
  b.setAttribute("aria-label", `${name}: ${row.name}${row.do === "apart" ? ` and ${row.instead.name}` : ""}`);
  return b;
}
const whose = data => data.model ? `Results with ${data.model}. ${data.model === data.engine.model ? "" : `The next test will be with ${data.engine.model}, the model of the chat now, and its results are not mixed with these. `}` : "";

// ---- Every topic
async function all(box, desk) {
  const { make, call, address, visit, options, say, alive } = desk;
  let data, problem = "", team = null;
  const top = make("div", "stack"), figures = make("div", "stack"), rows = make("div", "stack wide"), pick = make("select"), dep = make("select"), buttons = make("div", "row"), cost = make("div"), error = alert(make), watch = follow(desk, load);
  async function load() {
    const got = await call("finding_table", problem ? {} : where().body);
    if (!alive()) return;
    data = got; paint();
  }
  try { await load(); } catch (e) {     // a draft with problems cannot be tested: another content can still be chosen
    if (!where().draft || e.status !== 400) throw e;
    problem = e.message; await load();
  }

  function paint() {
    const at = document.activeElement, focus = rows.contains(at) ? at.getAttribute("href") || at.getAttribute("aria-label") : null, asked = where().draft;
    const drafts = data.drafts.map(d => [String(d.id), `Draft: ${d.title}`]);
    if (asked && !drafts.some(([v]) => v === asked)) drafts.push([asked, `Draft ${asked}`]);
    if (document.activeElement !== pick) options(pick, [["", "Published: what customers get"], ...drafts], asked ?? "");
    team ??= data.department;
    if (document.activeElement !== dep) options(dep, data.departments.map(d => [d.id, d.name]), team);
    const mine = data.departments.find(d => d.id === team), run = data.run && running(desk, data.run);
    top.replaceChildren(...(problem ? [make("div", "notice bad", make("p", "", problem), link("Open the draft", address(`/drafts/${asked}`), "button"))] : []), ...(run ? [run] : []));
    buttons.replaceChildren(...(data.can && !problem ? [tester(desk, mine.name, mine.phrases, data, { department: team }, error, load, "main"), tester(desk, data.topics === 1 ? "the only topic" : `the ${data.topics} topics`, data.phrases, data, {}, error, load)] : []));
    cost.replaceChildren(!data.can ? make("p", "note", "You can read the results. To run a test you need permission to propose changes.") : !data.engine.ready ? noModel(data.engine)
      : make("p", "note", `It calls ${data.engine.model} with your key and costs money. ${data.each == null ? "After the first test, this page estimates the price from it." : "The price is an estimate from the last test with this model."}${data.busy && !data.run?.running ? " Another test is running now: wait until it finishes." : ""}`));
    if (problem) { figures.replaceChildren(); rows.replaceChildren(); return; }
    const metric = (value, text, cls = "") => make("div", cls, make("dt", "", text), make("dd", "", value));
    figures.replaceChildren(...(data.model ? [make("dl", "metrics", metric(`${data.right} of ${data.tested}`, "phrases open the right topic", "first"), metric(`${data.tested + data.errors} of ${data.phrases}`, "phrases tested"),
      ...(data.errors ? [metric(String(data.errors), "no result: the model failed")] : [])), make("p", "note", whose(data))] : [make("div", "empty", make("h2", "", "Nothing has been tested yet"), make("p", "", "Not tested does not mean wrong: it means that nobody knows yet. Begin with one department."))]));
    const heads = ["Asked about", "Opens well", "Sometimes opens", "Suspicious word", "What you can do"];
    const line = r => {
      const waiting = r.phrases - r.tested - r.errors, small = text => make("div", "note small", text), cell = (n, ...inside) => { const td = make("td", "", ...(inside.length ? [make("div", "", ...inside)] : [])); td.dataset.of = heads[n]; return td; };
      const th = make("th", "title", link(r.name, address(`${HOME}/${encodeURIComponent(r.id)}`, where().more)), small(r.department)); th.scope = "row";
      const why = r.not_run.map(x => small(`${many(x.n, "phrase")} not tested. ${x.why}`));
      const instead = [...(r.instead ? [make("div", "", r.instead.name, make("span", "note", `, ${many(r.instead.n, "time")}`))] : []), ...(r.many ? [small(`Opens too many: ${many(r.many, "time")}`)] : []), ...(r.none ? [small(`Opens none: ${many(r.none, "time")}`)] : [])];
      return make("tr", "", th, cell(1, ...(r.tested ? [make("b", "", `${r.right} of ${r.tested}`)] : r.errors ? [] : [make("span", "tag", r.phrases || why.length ? "Not tested" : "No phrases")]),
        ...(r.errors ? [small(`No result: ${r.errors}`)] : []), ...(waiting && (r.tested || r.errors) ? [small(`${waiting} not tested yet`)] : []), ...why),
      cell(2, ...instead), cell(3, ...(r.word ? [`“${r.word}”`] : [])), cell(4, ...(r.tested ? [fix(desk, r, error)] : [])));
    };
    const head = make("tr", "", ...heads.map(x => { const th = make("th", "", x); th.scope = "col"; return th; }));
    rows.replaceChildren(make("div", "table finding", make("table", "", make("thead", "", head), make("tbody", "", ...data.rows.map(line)))),
      ...(data.more ? [make("p", "note", `And ${many(data.more, "more topic")}, not tested or better than these.`)] : []),
      make("p", "note", "Suspicious means that this word could confuse them. It is confirmed by removing it in a draft and testing again."));
    if (focus) [...rows.querySelectorAll("a,button")].find(x => (x.getAttribute("href") || x.getAttribute("aria-label")) === focus)?.focus({ preventScroll: true });
    watch(data);
  }
  pick.onchange = () => visit(HOME, { draft: pick.value });
  dep.onchange = () => { team = dep.value; paint(); say(buttons.firstChild?.textContent ?? ""); };
  box.append(heading(desk, "How is each topic found?", "The system asks the same thing in many ways, in the customers' languages, and looks only at which topic the assistant opens.", []),
    make("section", "panel boxed", make("div", "pair", make("label", "field", "Content to test", pick), make("label", "field", "Department", dep)), buttons, error, cost), top, figures, rows);
}

// ---- One topic, with its phrases
async function one(box, desk, id) {
  const { make, call, address, say, alive, options } = desk;
  let data = await call("finding_topic", { topic: id, ...where().body }), editing = null;
  const top = make("div", "stack"), heads = make("div"), main = make("div", "stack wide"), side = make("aside", "stack wide"), error = alert(make), form = data.can ? adder() : null;
  async function load() {
    const got = await call("finding_topic", { topic: id, ...where().body });
    if (alive()) { data = got; paint(); }
  }
  const watch = follow(desk, load);
  const link_ = t => link(t.name, address(`${HOME}/${encodeURIComponent(t.id)}`, where().more));

  function opened({ result: r, reason }) {     // what came out, always with a word
    if (reason) return [make("span", "tag", "Not tested"), make("div", "note small", reason)];
    if (!r) return [make("span", "tag", "Not tested")];
    const names = r.opened.flatMap((t, n) => [...(n ? [", "] : []), t.id === id ? t.name : link_(t)]);
    const [cls, text] = { right: ["good", "Right"], wrong: ["bad", "Wrong"], many: ["bad", "Opens too many"], none: ["bad", "Opens none"], error: ["wait", "No result"] }[r.verdict];
    return [make("span", `tag ${cls}`, text), make("div", "", ...names), ...(r.error ? [make("div", "note small", `The model failed: ${r.error}`)] : [])];
  }
  async function set(p, change, done) {
    error.textContent = "";
    try { await call("phrase_set", { id: p.id, was: { text: p.text, state: p.state }, ...change }); editing = null; await load(); say(done); }
    catch (e) { error.textContent = e.message; if (e.status === 409) { editing = null; await load().catch(() => {}); } else error.scrollIntoView({ block: "center" }); return; }
    if (change.state === "removed") {      // it is easy to press by mistake
      const back = button("Undo", async () => { note.remove(); await set({ ...p, state: "removed" }, { state: p.state }, "It is back."); }), note = make("div", "notice", make("p", "", `Removed: “${p.text}”`), back);
      top.prepend(note);
    }
  }
  function row(p, suggested) {
    const heads = ["Phrase", "Language and country", "Topic opened", "Tested", ""], cell = (n, ...inside) => { const td = make("td", "", ...(inside.length ? [make("div", "", ...inside)] : [])); td.dataset.of = heads[n]; return td; };
    const act = make("div", "row"), th = make("th", "title"); th.scope = "row";
    if (editing?.id === p.id) {
      const input = make("input"), save = () => set(p, { text: input.value, state: "kept" }, "Saved."), out = button("Cancel", () => { editing = null; paint(); }, "plain");
      input.value = editing.text; input.maxLength = 300; input.oninput = () => { editing.text = input.value; }; input.setAttribute("aria-label", "The phrase, corrected"); input.id = "phrase";
      input.onkeydown = e => { if (e.key === "Enter") save(); if (e.key === "Escape") out.click(); };
      th.append(input); act.append(button(suggested ? "Save and keep" : "Save", save, "main"), out);
    } else {
      th.append(make("div", "", p.text), make("div", "note small", [p.article?.name, { person: "From a person", ai: "Written by the AI", question: "A test question" }[p.origin]].filter(Boolean).join(" · ")));
      const named = (text, work, cls) => { const b = button(text, work, cls); b.setAttribute("aria-label", `${text}: ${p.text}`); return b; };
      if (p.change) act.append(...(suggested ? [named("Keep", () => set(p, { state: "kept" }, "Kept."))] : []),
        ...(p.origin === "question" ? [] : [named("Correct", () => { editing = { id: p.id, text: p.text }; paint(); document.getElementById("phrase").focus(); }, "plain")]), named("Remove", () => set(p, { state: "removed" }, "Removed."), "plain"));
    }
    return make("tr", "", th, cell(1, `${p.language}, ${p.market}`), ...(suggested ? [] : [cell(2, ...opened(p)), cell(3, ...(p.result && !p.reason ? [when(p.result.at)] : []))]), cell(4, act));
  }
  function table(phrases, suggested) {
    const names = suggested ? ["Phrase", "Language and country", "What to do"] : ["Phrase", "Language and country", "Topic opened", "Tested", "What to do"];
    return make("div", "table phrases", make("table", "", make("thead", "", make("tr", "", ...names.map(x => { const th = make("th", "", x); th.scope = "col"; return th; }))), make("tbody", "", ...phrases.map(p => row(p, suggested)))));
  }

  function paint() {
    if (editing && document.activeElement?.id === "phrase" && data.run?.running) return watch(data);      // not under the hands of whoever is writing
    const t = data.topic, run = data.run && running(desk, data.run), draft = data.draft ? ` ${data.label}.` : "";
    heads.replaceChildren(heading(desk, `Is “${t.name}” found?`, `${t.department}.${draft} All these phrases should open this topic.`, [link("How topics are found", address(HOME, where().more))],
      make("div", "row", ...(data.do ? [fix(desk, { ...t, ...data }, error)] : []), link("See the topic", address(`/content/topic/${encodeURIComponent(id)}`), "button"))));
    top.replaceChildren(...(run ? [run] : []));
    const write = button(`Write phrases for this topic · ${data.write.n} · ${data.write.cost == null ? "price not known yet" : dollars(data.write.cost)}`, async () => {
      write.disabled = true; write.textContent = "The model is writing…"; error.textContent = ""; say("The model is writing…");
      try { const got = await call("phrase_suggest", { topic: id, ...where().body }); await load(); say(`${many(got.added, "phrase")} suggested. Keep, correct or remove each one.`); }
      catch (e) { error.textContent = e.message; paint(); }
    });
    write.disabled = !data.engine.ready || !data.write.n;
    const found = !data.tested ? [] : [make("dl", "metrics", make("div", "first", make("dt", "", "phrases open it"), make("dd", "", `${data.right} of ${data.tested}`)), ...(data.errors ? [make("div", "", make("dt", "", "no result: the model failed"), make("dd", "", String(data.errors)))] : [])), make("p", "note", whose(data))];
    main.replaceChildren(...found, ...(data.suggested.length ? [make("section", "panel", make("h2", "", `Suggested by the AI (${data.suggested.length})`), make("p", "note", "They do not count until somebody keeps them. Would a customer say it like this?"), table(data.suggested, true))] : []),
      make("section", "panel", make("header", "", make("h2", "", `Phrases (${data.phrases.length})`), ...(data.can ? [tester(desk, "this topic", data.ready, data, { topic: id }, error, load, "main"), write] : [])),
        ...(data.can && !data.engine.ready ? [noModel(data.engine)] : []), data.phrases.length ? table(data.phrases) : make("p", "", "This topic has no phrases, so nobody knows whether it is found. Not tested does not mean wrong.")), ...(form ? [form] : []));
    const s = data.sees;
    side.replaceChildren(make("section", "panel", make("h2", "", "What the assistant sees when choosing"), ...(!s ? [make("p", "", "Nothing: the topic does not exist in any country.")] : [
      make("p", "note", s.listed ? `Only these lines, in ${s.market}, among those of the other topics. It has not read any article yet.` : `There are too many topics to list, so it finds them by these words and by the questions of their articles. In ${s.market}.`),
      ...s.lines.map(l => make("div", "stack tight", make("h3", "", l.name), make("pre", "", l.line))),
      ...(data.word ? [make("p", "notice", `Suspicious word: “${data.word}”. It could confuse them. It is confirmed by removing it in a draft and testing again.`)] : [])])));
    watch(data);
  }

  function adder() {     // it is made once, so that nothing typed is lost when the rest is painted again
    const words = make("textarea"), language = make("select"), market = make("select"), article = make("select"), said = alert(make), go = make("button", "", "Add");
    words.rows = 4; words.required = true;
    options(language, Object.entries(data.languages), data.main[data.place]); options(market, data.allowed.map(m => [m, data.markets[m]]), data.place);
    options(article, [["", "Any of this topic"], ...data.articles.map(a => [a.id, a.name])], "");
    market.onchange = () => { language.value = data.main[market.value]; };
    const f = make("form", "panel boxed", make("h2", "", "Add your own phrases"), make("p", "note", "The ones you hear from customers are worth more than the ones the system invents."),
      make("label", "field", "Phrases, one on each line", words, make("small", "", "As they said it, without names, emails or numbers of accounts, cards or telephones.")),
      make("div", "pair", make("label", "field", "Country", market), make("label", "field", "Language", language)), make("label", "field", "Article that should answer, if you know it", article), said, make("div", "row", go));
    f.onsubmit = async e => {
      e.preventDefault(); go.disabled = true; said.textContent = "";
      try {
        const got = await call("phrase_add", { topic: id, text: words.value, market: market.value, language: language.value, ...(article.value ? { article: article.value } : {}), ...where().body });
        words.value = ""; await load(); say(`${many(got.added, "phrase")} added.${got.already ? ` ${got.already} were already there.` : ""}`);
        if (got.already) said.textContent = `${many(got.already, "phrase")} already there, for the same country and language.`;
      } catch (x) { said.textContent = x.message; } finally { go.disabled = false; }
    };
    return f;
  }

  paint();
  box.append(heads, top, error, make("div", "columns finding-one", main, side));
}
