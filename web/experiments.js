// The tests with the real model and their history: /experiments. One of them, alone or compared with another: /experiments/<n>?against=<n>.
import { button, event, fold, link, noModel } from "./parts.js";

const SETS = { questions: "Questions", cases: "Requests to act", conversations: "When a person comes in" };
const dollars = n => n < 0.01 ? "less than $0.01" : `$${n.toFixed(2)}`;
const exact = n => n < 0.01 ? `$${Number(n.toPrecision(2))}` : `$${n.toFixed(3)}`;       // of one conversation, where every tenth of a cent counts
const seconds = n => `${n < 10 ? n.toFixed(1) : Math.round(n)} s`;
const when = at => new Date(at).toLocaleString("en-GB", { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" });
const ran = r => r.chosen.again ? `What failed in ${r.chosen.again}` : r.source ? "From a file" : [SETS[r.chosen.only] || (r.chosen.limit ? "" : "Everything"), r.chosen.limit ? `${r.chosen.only ? "some" : "Short test"}` : ""].filter(Boolean).join(", ");
const cards = r => r.release ? `Release ${r.release}${r.unpublished ? ", not published" : ""}${r.release_note ? `, ${r.release_note}` : ""}` : "Not known";
const wrong = x => x.problems.length > 0;
let chosen = {};     // by company, the release picked to run with. While it is the published one, it follows what is published
let picked = null;   // the model to run with. The chat has its own

export async function show(box, desk, id) {
  const { make, address, visit, move, options, api, alive, say } = desk;
  const [{ tests }, found] = await Promise.all([desk.info(), api("tests")]), { runs, releases, models } = found, ready = models.some(m => m.ready);
  let running = found.running;

  function pickCards() {
    const select = make("select"), published = releases.find(r => r.active), was = releases.find(r => r.id === chosen[desk.company]);
    options(select, releases.map(r => [String(r.id), r.active ? `Published, release ${r.id}` : [`Release ${r.id}`, r.activated ? "" : "not published", when(r.loaded), r.note].filter(Boolean).join(", ")]), String((was || published || releases[0])?.id ?? ""));
    select.onchange = () => { chosen[desk.company] = +select.value === published?.id ? null : +select.value; };
    return select;
  }
  function pickModel(change = () => {}, first = picked) {
    const select = make("select"), fit = models.find(m => m.model === first && m.ready) || models.find(m => m.ready) || models[0];
    options(select, models.map((m, n) => [m.model, `${m.model}${n ? "" : ", the one of the chat"}${m.ready ? "" : ` (${m.key} is not set)`}`]), fit.model);
    [...select.options].forEach((o, n) => { o.disabled = !models[n].ready; });
    select.onchange = () => { picked = select.value; change(); };
    return select;
  }
  const priced = (select, n) => { const { each } = models.find(m => m.model === select.value); return each && n ? `, ${each * n < 0.01 ? "" : "about "}${dollars(each * n)}` : ""; };
  const begin = async (body, select, engine, note, error, buttons, against) => {
    buttons.forEach(b => { b.disabled = true; }); error.textContent = "";
    try { const { id } = await api("test_run", { release: +select.value || null, model: engine.value, note: note.trim(), ...body }); await visit(`/experiments/${id}`, against ? { against } : {}); }
    catch (e) { error.textContent = e.message; say(e.message); buttons.forEach(b => { b.disabled = false; }); }
  };
  const stop = () => { const b = button("Stop", async () => { b.disabled = true; b.textContent = "Stopping…"; try { await api("test_stop"); } catch (e) { b.disabled = false; b.textContent = "Stop"; say(e.message); } }); return b; };
  const message = () => { const p = make("p", "wrong"); p.setAttribute("role", "alert"); return p; };

  return id ? one() : all();

  // ---- The history, and what to run
  function all() {
    const total = Object.values(tests).reduce((a, b) => a + b, 0), select = pickCards(), engine = pickModel(offer), note = make("input"), error = message(), sets = make("div", "row"), cost = make("p", "note");
    note.maxLength = 200; note.placeholder = "For example: shorter answers";
    const run = (text, n, body, cls) => { const b = button(`${text} (${n}${priced(engine, n)})`, () => begin(body, select, engine, note.value, error, [...sets.children]), cls); b.disabled = !!running || !ready || !total; return b; };
    function offer() {      // again when the model changes, because the price does
      const m = models.find(m => m.model === engine.value);
      sets.replaceChildren(run("Short test", Math.min(8, total), { limit: 8 }, "main"), ...Object.entries(tests).map(([k, n]) => run(SETS[k], n, { only: k })), run("Everything", total, {}));
      cost.textContent = `They call ${m.model} with your key and cost money${m.each ? `: about ${dollars(m.each * total)} for all of them, going by ${m.guess ? "what another model read and wrote and the price of this one, so it can be quite different" : "the last run with this model"}` : ". Begin with the short one: afterwards this page estimates the price of the others if it knows the model's rates"}. To compare models, run the same tests with each one. The chat goes on with its own, and your chats stay as they are.`;
    }
    offer();
    const form = make("section", "panel boxed", make("h2", "", "Run the tests"), make("div", "pair", make("label", "field", "Model", engine), make("label", "field", "Cards", select), make("label", "field", "What are you trying?", note)),
      ...(ready ? [cost] : [noModel(models[0])]), sets, error);

    const heads = ["No.", "When", "What ran", "Model", "Cards", "Program", "As expected", "Cost", "Time each", "Note"], figures = ["As expected", "Cost", "Time each"], extra = ["Program", "Model"];
    const body = make("tbody", "", ...runs.map(r => {
      const values = [link(String(r.id), address(`/experiments/${r.id}`), "open"), when(r.started), ran(r), r.model, cards(r), r.code || "Not known", `${r.good} of ${r.done}`, r.cost === null ? "" : dollars(r.cost), r.seconds === null ? "" : seconds(r.seconds), r.note];
      values[0].setAttribute("aria-label", `Open experiment ${r.id}`);
      const tr = make("tr", "", ...values.map((x, n) => { const td = make("td", figures.includes(heads[n]) ? "num" : extra.includes(heads[n]) ? "extra" : "", x); td.dataset.of = heads[n]; return td; }));
      tr.onclick = e => { if (!e.target.closest("a")) values[0].click(); };
      return tr;
    }));
    const table = make("table", "", make("thead", "", make("tr", "", ...heads.map(x => { const th = make("th", figures.includes(x) ? "num" : "", x); th.scope = "col"; return th; }))), body);
    const history = make("section", "panel", make("h2", "", "History"), runs.length ? make("div", "table opens", table) : make("p", "note", "Nothing yet. Each run is kept here with its model, its cards and its version of the program."));
    const now = make("div", "notice", make("p", "", `Experiment ${running} is running.`), make("div", "row push", link("See how it goes", address(`/experiments/${running}`), "button"), stop()));
    box.append(make("div", "head", make("div", "", make("h1", "", "Experiments"), make("p", "note", "Prepared questions, requests and conversations, run with the real model and checked with fixed rules: the right topic, the figure for that market, the action that should come out, and the language. They do not judge whether the text sounds natural, so read the replies."))),
      ...(running ? [now] : []), form, history);
    if (running) setTimeout(async function look() {     // when it ends, the page can run others
      if (!alive()) return;
      try { if (!(await api("test_report", { id: running })).running) return alive() && visitSame(); } catch { /* it asks again */ }
      setTimeout(look, 3000);
    }, 3000);
  }
  function visitSame() { if (!document.activeElement?.matches("input, select")) desk.begin(); }      // not under the hands of whoever is writing

  // ---- One experiment
  async function one() {
    if (!/^\d+$/.test(id)) throw Object.assign(new Error("There is no such experiment. Go back to Experiments."), { status: 400 });
    const asked = new URLSearchParams(location.search).get("against"), key = +id;
    let report = await api("test_report", { id: key }), other = null, filter = null;
    if (report.company !== desk.company) { move(`/experiments/${key}`); return void elsewhere(report.company); }
    if (runs.some(r => String(r.id) === asked && r.id !== key)) other = await api("test_report", { id: +asked });
    const crumbs = make("nav", "crumbs", link("Experiments", address("/experiments"))); crumbs.setAttribute("aria-label", "Where you are");
    const top = make("div", "row"), body = make("div", "stack wide"), rows = make("div", "rows"), tabs = make("div", "tabs"); tabs.setAttribute("role", "group"); tabs.setAttribute("aria-label", "Show");
    box.append(make("div", "", crumbs, make("div", "head", make("div", "", make("h1", "", `Experiment ${key}${report.note ? `: ${report.note}` : ""}`), make("p", "note", `${ran(report)}, ${when(report.started)}`)), top)), body);
    paint(); if (report.running) later();

    function later() {
      setTimeout(async () => {
        if (!alive()) return;
        try { report = await api("test_report", { id: key }); } catch { return later(); }
        if (!alive()) return;
        if (!report.running) running = null;
        paint(); report.running ? later() : say(`Finished: ${report.results.filter(x => !wrong(x)).length} of ${report.results.length} as expected.`);
      }, 1500);
    }

    function paint() {
      const r = report, n = r.results.length, bad = r.results.filter(wrong).length, before = other && !r.running ? pairs(r.results, other.results) : new Map();
      const change = x => { const y = before.get(x); return !y ? "" : wrong(y) === wrong(x) ? "same" : wrong(x) ? "broken" : "fixed"; };
      const count = k => r.results.filter(x => change(x) === k).length, changed = count("fixed") + count("broken");
      const parts = [];

      // what to compare with, and the file
      const against = make("select"), rest = runs.filter(x => x.id !== key);
      options(against, [["", "Nothing"], ...rest.map(x => [String(x.id), `${x.id}, ${when(x.started)}, ${x.good} of ${x.done}, ${x.model}`])], other ? String(other.id) : "");
      against.onchange = () => visit(`/experiments/${key}`, { against: against.value });
      const save = button("Download results", () => { const a = make("a"); a.href = URL.createObjectURL(new Blob([JSON.stringify(report, null, 1)], { type: "application/json" })); a.download = `experiment-${key}.json`; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000); });
      if (r.running) { if (!top.childNodes.length) top.append(stop()); }
      else top.replaceChildren(...(rest.length ? [make("label", "row compare", "Compare with ", against)] : []), ...(n ? [save] : []));

      // the figures
      const metric = (value, text, cls = "") => make("div", cls, make("dt", "", text), make("dd", "", value));
      const calls = r.used?.calls ? `${r.used.calls} calls to the model` : "";
      if (n) parts.push(make("dl", "metrics", metric(`${n - bad} of ${n}`, "as expected", "first"),
        ...(before.size ? [metric(String(count("fixed")), `fixed since ${other.id}`), metric(String(count("broken")), `broken since ${other.id}`), metric(String(count("same")), "with the same result")] : []),
        ...(r.seconds !== null ? [metric(seconds(r.seconds), "each conversation, the median")] : []),
        ...(r.cost ? [metric(dollars(r.cost), calls ? `about, for ${calls}` : "about")] : calls ? [metric(String(r.used.calls), "calls to the model")] : [])));
      if (r.running) {
        const bar = make("progress"); bar.max = r.planned; bar.value = n; bar.setAttribute("aria-label", "Tests done");
        parts.push(make("p", "", n ? `${n} of ${r.planned} done` : "Starting…"), bar);
      } else if (n < r.planned) parts.push(make("p", "notice", `Stopped after ${n} of ${r.planned}.`));
      parts.push(make("p", "note", `Model ${r.model}. Cards: ${cards(r).toLowerCase()}. Program: ${r.code || "not known"}.`));
      if (before.size) {
        const apart = n + other.results.length - 2 * before.size;
        const differs = [["model", other.model, r.model], ["cards", cards(other).toLowerCase(), cards(r).toLowerCase()], ["program", other.code || "not known", r.code || "not known"]].filter(([, a, b]) => a !== b).map(([k, a, b]) => `${k}, from ${a} to ${b}`);
        parts.push(make("p", "", `${differs.length ? `What changed since ${other.id}: ${differs.join("; ")}.` : "The same model, cards and program, so any difference is the model answering differently."}${apart ? ` ${apart} ${apart === 1 ? "test is" : "tests are"} only in one of them.` : ""}`), sideBySide(r, other, before, apart));
      } else if (other && !r.running) parts.push(make("p", "note", `No test is in both this one and ${other.id}, so there is nothing to compare.`));
      if (n) parts.push(cells(r.results, change, before.size > 0));

      // again: the same with another model, or only what failed
      if (n && !r.running) {
        const select = pickCards(), engine = pickModel(() => paintAgain()), error = message(), same = r.source || r.chosen.again ? null : { only: r.chosen.only, limit: r.chosen.limit }, buttons = make("div", "row");
        const go = (text, count, body) => { const b = button(`${text} (${count}${priced(engine, count)})`, () => begin(body, select, engine, "", error, [...buttons.children], key)); b.disabled = !ready || !!running; return b; };
        const paintAgain = () => buttons.replaceChildren(...(same ? [go("Run the same tests", r.planned, same)] : []), ...(bad ? [go("Run only what failed", bad, { again: key })] : []));
        paintAgain();
        if (buttons.childNodes.length) parts.push(make("section", "panel boxed", make("h2", "", "Run it again and compare"), make("div", "pair", make("label", "field", "Model", engine), make("label", "field", "Cards", select)), ...(ready ? [] : [noModel(models[0])]), buttons, error));
      }

      // each test
      const kinds = [...(before.size ? [["changed", "Changed", changed]] : []), ...(bad ? [["wrong", "Wrong", bad]] : []), ["all", "All", n]];
      if (!kinds.some(([k]) => k === filter)) filter = kinds.find(([, , total]) => total)?.[0] ?? "all";
      tabs.replaceChildren(...kinds.map(([k, name, total]) => { const b = button(`${name} (${total})`, () => { filter = k; paint(); tabs.querySelector("[aria-pressed=true]").focus(); }); b.setAttribute("aria-pressed", k === filter); return b; }));
      const open = new Set([...rows.querySelectorAll("details[open]")].map(d => d.dataset.key));
      const shown = r.results.filter(x => filter === "all" || (filter === "wrong" ? wrong(x) : ["fixed", "broken"].includes(change(x))));
      rows.replaceChildren(...shown.map(x => {
        const y = before.get(x), c = change(x), at = r.results.indexOf(x), text = z => [make("p", "said-text", z.reply || "(no text)"), ...(wrong(z) ? [make("p", "wrong", z.problems.join("; "))] : [])];
        const tag = c === "fixed" || c === "broken" ? c : wrong(x) ? "wrong" : "right", inside = [];
        if (x.trace.length) { const d = fold("What happened inside", make("ol", "trace", ...x.trace.map(e => event(e)))); d.dataset.key = at; d.open = open.has(String(at)); inside.push(d); }
        const now = y ? make("div", "versus", make("div", "", make("b", "small", `Now, ${key}`), ...text(x)), make("div", "", make("b", "small", `Before, ${other.id}`), ...text(y))) : make("div", "stack", ...text(x));
        return make("article", "result", make("div", "stack", make("span", `tag ${wrong(x) ? "bad" : "good"}`, tag[0].toUpperCase() + tag.slice(1)), make("span", "note small", [x.language, x.about].filter(Boolean).join(", "))), make("h3", "", x.asked), make("div", "stack", now, ...inside));
      }), ...(n && !shown.length ? [make("p", "note", "Nothing changed between the two.")] : []));
      if (n) parts.push(tabs, rows);
      body.replaceChildren(...parts);
    }
  }
  // ---- The two in figures. Only over the tests that are in both, so that they can be compared
  function sideBySide(now, then, before, apart) {
    const sides = [[then, [...before.values()]], [now, [...before.keys()]]];
    const middle = all => { const x = all.map(y => y.seconds).filter(y => y !== null).sort((a, b) => a - b), half = x.length >> 1; return !x.length ? "Not known" : seconds(x.length % 2 ? x[half] : (x[half - 1] + x[half]) / 2); };
    const each = r => r.cost === null || apart ? null : (r.cost - (r.used.judge?.cost || 0)) / r.done;
    const lines = [["As expected", ...sides.map(([, all]) => `${all.filter(x => !wrong(x)).length} of ${all.length}`)], ["Time of each conversation, the median", ...sides.map(([, all]) => middle(all))],
      ["Cost of each conversation, about", ...sides.map(([r]) => each(r) === null ? apart ? "Only with the same tests" : "Not known" : exact(each(r)))]];
    const heads = ["", ...sides.map(([r]) => `${r.id}, ${r.model}`)];
    return make("div", "table", make("table", "", make("thead", "", make("tr", "", ...heads.map((x, n) => { const th = make("th", n ? "num" : "", x); th.scope = "col"; return th; }))),
      make("tbody", "", ...lines.map(line => make("tr", "", ...line.map((x, n) => { const td = make("td", n ? "num" : "", x); td.dataset.of = heads[n]; return td; }))))));
  }
  function elsewhere(other) {     // a link to the experiment of another company
    const to = new URLSearchParams({ company: other });
    history.replaceState(null, "", `/experiments/${id}?${to}`); desk.begin();
  }

  // ---- One cell for each test, in the order in which they ran
  function cells(results, change, compared) {
    const grid = make("div", "cells");
    for (const kind of new Set(results.map(x => x.kind))) {
      const mine = results.filter(x => x.kind === kind);
      const bad = mine.filter(wrong).length, line = make("div", "", ...mine.map(x => { const c = change(x), i = make("i", c === "fixed" || c === "broken" ? c : wrong(x) ? "wrong" : ""); i.title = x.asked; return i; }));
      line.setAttribute("role", "img"); line.setAttribute("aria-label", `${mine.length - bad} of ${mine.length} as expected`);
      grid.append(make("span", "", SETS[kind] || kind), line);
    }
    const mark = (cls, text) => make("span", "", make("i", cls), text);
    return make("div", "stack boxed", grid, make("div", "key", ...(compared ? [mark("", "Right in both"), mark("fixed", "Fixed"), mark("broken", "Broken"), mark("wrong", "Wrong in both")] : [mark("", "Right"), mark("wrong", "Wrong")])));
  }
}

const test = x => JSON.stringify([x.kind, x.language, x.asked]);
function pairs(now, then) {      // each result with that of the same test in the other one. Old files do not say which customer it was, so there the order decides
  const left = new Map(), found = new Map(); for (const y of then) left.set(test(y), [...left.get(test(y)) || [], y]);
  for (const x of now) { const all = left.get(test(x)) || [], y = all.find(y => y.about === x.about) || (all[0] && (!all[0].about || !x.about) ? all[0] : null); if (y) { found.set(x, y); all.splice(all.indexOf(y), 1); } }
  return found;
}
