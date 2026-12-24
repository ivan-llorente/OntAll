// The tests with the real model and their history: /experiments. One of them, alone or compared with another: /experiments/<n>?against=<n>.
// One question that failed in it, to find where it broke, is in failure.js: /experiments/<n>/<question>.
import { show as failure } from "./failure.js";
import { button, capital, event, facts, fold, happened, link, noModel, table, words } from "./parts.js";

const SETS = { questions: "Questions", cases: "Requests to act", conversations: "When a person comes in" };
const dollars = n => n < 0.01 ? "less than $0.01" : `$${n.toFixed(2)}`;
const exact = n => n < 0.01 ? `$${Number(n.toPrecision(2))}` : `$${n.toFixed(3)}`;       // of one conversation, where every tenth of a cent counts
const seconds = n => `${n < 10 ? n.toFixed(1) : Math.round(n)} s`;
const when = at => new Date(at).toLocaleString("en-GB", { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" });
const ran = r => r.purpose === "check" ? "Full check" : r.chosen.again ? `What did not pass in ${r.chosen.again}` : r.source ? "From a file" : r.chosen.waiting ? "New tests, not accepted yet" : [SETS[r.chosen.only] || (r.chosen.limit ? "" : "Everything"), r.chosen.limit ? `${r.chosen.only ? "some" : "Short test"}` : ""].filter(Boolean).join(", ");
const cards = r => r.release ? `Release ${r.release}${r.unpublished ? ", not published" : ""}${r.release_note ? `, ${r.release_note}` : ""}` : "Not known";
const wrong = x => x.outcome === "fail", checked = x => wrong(x) || x.outcome === "pass";      // the others gave no result: no answer came, or their card is not there
const good = r => `${r.good} of ${r.done}`, apart = r => r.tried - r.done;
const some = (n, one, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;
let chosen = {};     // by company, the release picked to run with. While it is the published one, it follows what is published
let picked = null;   // the model to run with. The chat has its own
let repeating = true;     // whether what fails is asked again

const LAYER = { signals: "Noticing signals", escalation: "Passing to a person", country: "What the country has", links: "The ontology", topic: "Choosing the topic", content: "The content", answer: "Writing the answer", action: "Choosing the action", policy: "The rules of the action", language: "The language", test: "The test" };      // as in diagnosis.py
const CAUSE = { missing: "The answer is missing", topic: "Another topic opened", card: "The card is not clear", country: "The country is not theirs", links: "The ontology", rule: "A policy or a rule", assistant: "The assistant", unknown: "Not known yet" };

export async function show(box, desk, id, item) {
  if (item) return failure(box, desk, id, item);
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
  const priced = (model, n) => {      // what a button is going to cost
    const { each } = models.find(m => m.model === model), more = repeating && n ? `, up to ${n * found.repeat} more if there are failures` : "";
    return (each && n ? `, ${each * n < 0.01 ? "" : "about "}${dollars(each * n)}` : "") + more;
  };
  function pickRepeat(change) {
    const input = make("input"); input.type = "checkbox"; input.checked = repeating;
    input.onchange = () => { repeating = input.checked; change(); };
    return make("label", "check", input, `Repeat failures ${found.repeat} times`);
  }
  const begin = async (body, error, buttons, against) => {
    buttons.forEach(b => { b.disabled = true; }); error.textContent = "";
    try { const { id } = await api("test_run", { repeat: repeating, ...body }); await visit(`/experiments/${id}`, against ? { against } : {}); }
    catch (e) { error.textContent = e.message; say(e.message); buttons.forEach(b => { b.disabled = false; }); }
  };
  const stop = () => { const b = button("Stop", async () => { b.disabled = true; b.textContent = "Stopping…"; try { await api("test_stop"); } catch (e) { b.disabled = false; b.textContent = "Stop"; say(e.message); } }); return b; };
  const message = () => { const p = make("p", "wrong"); p.setAttribute("role", "alert"); return p; };

  return id ? one() : all();

  // ---- The history, and what to run
  function all() {
    const total = Object.values(tests).reduce((a, b) => a + b, 0), select = pickCards(), engine = pickModel(offer), note = make("input"), error = message(), sets = make("div", "row"), cost = make("p", "note");
    note.maxLength = 200; note.placeholder = "For example: shorter answers";
    const run = (text, n, body, cls) => { const b = button(`${text} (${n}${priced(engine.value, n)})`, () => begin({ release: +select.value || null, model: engine.value, note: note.value.trim(), ...body }, error, [...sets.children]), cls); b.disabled = !!running || !ready || !total; return b; };
    function offer() {      // again when the model changes, because the price does
      const m = models.find(m => m.model === engine.value);
      sets.replaceChildren(run("Short test", Math.min(8, total), { limit: 8 }, "main"), ...Object.entries(tests).map(([k, n]) => run(SETS[k], n, { only: k })), run("Everything", total, {}));
      cost.textContent = `They call ${m.model} with your key and cost money${m.each ? `: about ${dollars(m.each * total)} for all of them, going by ${m.guess ? "what another model read and wrote and the price of this one, so it can be quite different" : "the last run with this model"}` : ". Begin with the short one: afterwards this page estimates the price of the others if it knows the model's rates"}. To compare models, run the same tests with each one. The chat goes on with its own, and your chats stay as they are.`;
    }
    offer();
    const form = make("section", "panel boxed", make("h2", "", "Run the tests"), make("div", "pair", make("label", "field", "Model", engine), make("label", "field", "Cards", select), make("label", "field", "What are you trying?", note)), make("div", "", pickRepeat(offer), make("p", "note", "The same question can pass once and fail the next time. Repeating what fails tells whether it always does.")),
      ...(ready ? [cost] : [noModel(models[0])]), sets, error);

    const heads = ["No.", "When", "What ran", "Model", "Cards", "Program", "As expected", "Cost", "Time each", "Note"], figures = ["As expected", "Cost", "Time each"], extra = ["Program", "Model"];
    const listed = some_ => { const body = make("tbody", "", ...some_.map(r => {
      const values = [link(String(r.id), address(`/experiments/${r.id}`), "open"), when(r.started), ran(r), r.model, cards(r), r.code || "Not known", good(r) + (apart(r) ? `, ${apart(r)} without a result` : ""), r.cost === null ? "" : dollars(r.cost), r.seconds === null ? "" : seconds(r.seconds), r.note];
      values[0].setAttribute("aria-label", `Open experiment ${r.id}`);
      const tr = make("tr", "", ...values.map((x, n) => { const td = make("td", figures.includes(heads[n]) ? "num" : extra.includes(heads[n]) ? "extra" : "", x); td.dataset.of = heads[n]; return td; }));
      tr.onclick = e => { if (!e.target.closest("a")) values[0].click(); };
      return tr;
    }));
    return make("div", "table opens", make("table", "", make("thead", "", make("tr", "", ...heads.map(x => { const th = make("th", figures.includes(x) ? "num" : "", x); th.scope = "col"; return th; }))), body)); };
    const own = runs.filter(r => r.purpose !== "check"), checks = runs.filter(r => r.purpose === "check");
    const history = make("section", "panel", make("h2", "", "History"), own.length ? listed(own) : make("p", "note", "Nothing yet. Each run is kept here with its model, its cards and its version of the program."));
    const now = make("div", "notice", make("p", "", `Experiment ${running} is running.`), make("div", "row push", link("See how it goes", address(`/experiments/${running}`), "button"), stop()));
    box.append(make("div", "head", make("div", "", make("h1", "", "Experiments"), make("p", "note", "Prepared questions, requests and conversations, run with the real model and checked with fixed rules: the right topic, the figure for that market, the action that should come out, and the language. They do not judge whether the text sounds natural, so read the replies.")), link("See the tests", address("/tests"), "button")),
      ...(running ? [now] : []), form, history, ...(checks.length ? [make("section", "panel", make("h2", "", "Full checks"), make("p", "note", "Before a draft is signed, all the tests run with it and with what customers use. Each check has two, one for each side."), listed(checks))] : []));
    if (running) setTimeout(async function look() {     // when it ends, the page can run others
      if (!alive()) return;
      try { if (!(await api("test_report", { id: running })).running) return alive() && visitSame(); } catch { /* it asks again */ }
      setTimeout(look, 3000);
    }, 3000);
  }
  function visitSame() { if (!document.activeElement?.matches("input, select")) desk.begin(); }      // not under the hands of whoever is writing

  // ---- One experiment. What counts is the first attempt of each test; the others say whether it always fails
  async function one() {
    if (!/^\d+$/.test(id)) throw Object.assign(new Error("There is no such experiment. Go back to Experiments."), { status: 400 });
    const asked = new URLSearchParams(location.search).get("against"), key = +id;
    let report = await api("test_report", { id: key }), other = null, filter = null, sample = [], last = null;
    if (report.company !== desk.company) { move(`/experiments/${key}`); return void elsewhere(report.company); }
    if (runs.some(r => String(r.id) === asked && r.id !== key)) other = await api("test_report", { id: +asked });
    const crumbs = make("nav", "crumbs", link("Experiments", address("/experiments"))); crumbs.setAttribute("aria-label", "Where you are");
    const title = make("h1"), top = make("div", "row"), fault = message(), body = make("div", "stack wide"), rows = make("div", "rows"), tabs = make("div", "tabs"); tabs.setAttribute("role", "group"); tabs.setAttribute("aria-label", "Show");
    box.append(make("div", "", crumbs, make("div", "head", make("div", "", title,
      make("p", "note", `Experiment ${key}${report.note ? `: ${report.note}` : ""}. ${ran(report)}, ${when(report.started)}`),
      make("p", "note", `${desk.companyName}. Cards: ${cards(report).toLowerCase()}. Model ${report.model}. Program: ${report.code || "not known"}.`)), top)), fault, body);
    paint(); if (report.running) later();

    function later() {
      setTimeout(async () => {
        if (!alive()) return;
        try { report = await api("test_report", { id: key }); } catch { return later(); }
        if (!alive()) return;
        if (!report.running) running = null;
        paint();
        if (report.running) return later();
        document.title = `${title.textContent}, ${desk.companyName}`; say(`Finished. ${title.textContent}.`);
      }, 1500);
    }

    function paint() {
      const r = report, first = r.results.filter(x => x.attempt === 1), others = new Map(first.map(x => [x.position, []]));
      for (const x of r.results) if (x.attempt > 1) others.get(x.position)?.push(x);
      const again = x => { const all = others.get(x.position), pass = all.filter(y => y.outcome === "pass").length, fail = all.filter(wrong).length; return { all, pass, of: pass + fail, lost: all.length - pass - fail }; };
      const always = x => { const { pass, of } = again(x); return of > 0 && !pass; };
      const weight = x => { const { pass, of } = again(x); return !of ? 2 : !pass ? 0 : pass < of ? 1 : 3; };      // those that always fail first, and last those that did not fail again
      const failed = first.filter(wrong).sort((a, b) => weight(a) - weight(b) || a.position - b.position), none = first.filter(x => !checked(x)), n = first.length, bad = failed.length;
      const before = other && !r.running ? pairs(first, other.results.filter(x => x.attempt === 1)) : new Map();
      const change = x => { const y = before.get(x); return !y || !checked(y) || !checked(x) ? "" : wrong(y) === wrong(x) ? "same" : wrong(x) ? "broken" : "fixed"; };
      const count = k => first.filter(x => change(x) === k).length, changed = count("fixed") + count("broken");
      const moved = [...before].filter(([x, y]) => x.item_version && y.item_version && x.item_version !== y.item_version).map(([x]) => x);
      const named = { topic: id => r.topics?.names[id] || words(id), language: id => r.names.languages[id] || id, market: id => r.names.markets[id] || id };
      const where = x => x.reserved ? "Not shown" : [x.market ? named.market(x.market) : x.about, named.language(x.language)].filter(Boolean).join(", ");
      const next = () => { const at = failed.findIndex(x => x.position === last); read(failed[(at + 1) % bad]); say(`Failure ${(at + 1) % bad + 1} of ${bad}`); };
      const parts = [];
      title.textContent = r.running ? `Experiment ${key} is running` : heading(r, failed, always);

      // what to do with it: read, run again, compare, take away
      const against = make("select"), rest = runs.filter(x => x.id !== key);
      options(against, [["", "Nothing"], ...rest.map(x => [String(x.id), `${x.id}, ${when(x.started)}, ${good(x)}, ${x.model}`])], other ? String(other.id) : "");
      against.onchange = () => visit(`/experiments/${key}`, { against: against.value });
      const save = button("Download results", () => { const a = make("a"); a.href = URL.createObjectURL(new Blob([JSON.stringify(report, null, 1)], { type: "application/json" })); a.download = `experiment-${key}.json`; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000); });
      const same = r.source || r.purpose === "check" || r.chosen.waiting ? null : r.chosen.again ? { again: r.chosen.again } : { only: r.chosen.only, limit: r.chosen.limit };
      const paintTop = () => {
        const can = same && r.planned && models.some(m => m.model === r.model && m.ready) && releases.some(x => x.id === r.release);
        const repeat = can && button(`Run it again (${r.planned}${priced(r.model, r.planned)})`, () => begin({ ...same, release: r.release, model: r.model }, fault, [repeat], key));
        if (repeat) repeat.disabled = !!running;
        top.replaceChildren(...(bad ? [button("Read the next failure", next, "main")] : []), ...(repeat ? [repeat] : []), ...(rest.length ? [make("label", "row compare", "Compare with ", against)] : []), ...(n ? [save] : []));
      };
      if (r.running) { if (!top.childNodes.length) top.append(stop()); } else paintTop();

      // the figures
      const metric = (value, text, cls = "") => make("div", cls, make("dt", "", text), make("dd", "", value));
      const calls = r.used?.calls ? some(r.used.calls, "call to the model", "calls to the model") : "";
      if (n) parts.push(make("dl", "metrics", metric(String(r.good), r.good === 1 ? "passes" : "pass", "first"), metric(String(bad), bad === 1 ? "does not pass" : "do not pass", "first"),
        ...(r.errors ? [metric(String(r.errors), "no result: the provider did not answer")] : []), ...(r.not_checked ? [metric(String(r.not_checked), "not checked: the card is not in this release")] : []),
        ...(before.size ? [metric(String(count("fixed")), `fixed since ${other.id}`), metric(String(count("broken")), `broken since ${other.id}`), metric(String(count("same")), "with the same result")] : []),
        ...(r.topics ? [metric(`${r.topics.without.length} of ${Object.keys(r.topics.names).length}`, "topics without any question")] : []),
        ...(r.seconds !== null ? [metric(seconds(r.seconds), "each conversation, the median")] : []),
        ...(r.cost ? [metric(dollars(r.cost), calls ? `about, for ${calls}` : "about")] : calls ? [metric(String(r.used.calls), "calls to the model")] : [])));
      const due = bad * r.repeat, repeated = r.results.length - n;
      if (r.running) {
        const bar = make("progress"), asking = n === r.planned && due > 0; bar.max = asking ? due : r.planned; bar.value = asking ? repeated : n; bar.setAttribute("aria-label", asking ? "Repetitions done" : "Tests done");
        parts.push(make("p", "", asking ? `Repeating what does not pass: ${repeated} of ${due}` : n ? `${n} of ${r.planned} done` : "Starting…"), bar);
      } else if (n < r.planned) parts.push(make("p", "notice", `Stopped after ${n} of ${r.planned}.`));
      else if (repeated < due) parts.push(make("p", "notice", `Stopped while it repeated what does not pass, after ${repeated} of ${due}.`));
      if (before.size) {
        const only = n + other.tried - 2 * before.size;
        const differs = [["model", other.model, r.model], ["cards", cards(other).toLowerCase(), cards(r).toLowerCase()], ["program", other.code || "not known", r.code || "not known"]].filter(([, a, b]) => a !== b).map(([k, a, b]) => `${k}, from ${a} to ${b}`);
        parts.push(make("p", "", `${differs.length ? `What changed since ${other.id}: ${differs.join("; ")}.` : moved.length ? "The same model, cards and program." : "The same model, cards and program, so any difference is the model answering differently."}${only ? ` ${some(only, "test is", "tests are")} only in one of them.` : ""} Only first attempts are compared.`));
        if (moved.length) parts.push(make("p", "notice", `${some(moved.length, "question", "questions")} changed between the two, so ${moved.length === 1 ? "its results" : "their results"} may not be comparable. ${moved.length === 1 ? "It says" : "They say"} so below.`));
        parts.push(sideBySide(r, other, new Map([...before].filter(([x, y]) => checked(x) && checked(y))), only));
      } else if (other && !r.running) parts.push(make("p", "note", `No test is in both this one and ${other.id}, so there is nothing to compare.`));

      if (bad && r.broke) parts.push(broke());
      if (bad) parts.push(failures());
      if (n) parts.push(cells(first, change, before.size > 0));
      if (n && !r.running) parts.push(doubt());

      // again: the same with another model, or only what did not pass
      if (n && !r.running) {
        const select = pickCards(), engine = pickModel(() => paintAgain()), error = message(), buttons = make("div", "row"), left = bad + r.errors;
        const go = (text, total, what) => { const b = button(`${text} (${total}${priced(engine.value, total)})`, () => begin({ release: +select.value || null, model: engine.value, ...what }, error, [...buttons.children], key)); b.disabled = !ready || !!running; return b; };
        const paintAgain = () => buttons.replaceChildren(...(same ? [go("Run the same tests", r.planned, same)] : []), ...(left ? [go("Run only what did not pass", left, { again: key })] : []));
        paintAgain();
        if (buttons.childNodes.length) parts.push(make("section", "panel boxed", make("h2", "", "Run it again and compare"), make("div", "pair", make("label", "field", "Model", engine), make("label", "field", "Cards", select)), pickRepeat(() => { paintAgain(); paintTop(); }), ...(ready ? [] : [noModel(models[0])]), buttons, error));
      }

      // each test
      const kinds = [...(before.size ? [["changed", "Changed", changed]] : []), ...(bad ? [["wrong", bad === 1 ? "Does not pass" : "Do not pass", bad]] : []), ...(none.length ? [["none", "Without a result", none.length]] : []),
        ...(sample.length ? [["sample", "That pass, at random", sample.length]] : []), ["all", "All", n]];
      if (!kinds.some(([k]) => k === filter)) filter = kinds.find(([, , total]) => total)?.[0] ?? "all";
      tabs.replaceChildren(...kinds.map(([k, name, total]) => { const b = button(`${name} (${total})`, () => { filter = k; paint(); tabs.querySelector("[aria-pressed=true]").focus(); }); b.setAttribute("aria-pressed", k === filter); return b; }));
      const open = new Set([...body.querySelectorAll("details[open]")].map(d => d.dataset.key));
      const kept = (key, d) => { d.dataset.key = key; d.open = open.has(key); return d; };
      const shown = { wrong: failed, none, sample: first.filter(x => sample.includes(x.position)), changed: first.filter(x => ["fixed", "broken"].includes(change(x))), all: first }[filter];
      rows.replaceChildren(...shown.map(test), ...(n && !shown.length ? [make("p", "note", "Nothing changed between the two.")] : []));
      if (n) parts.push(make("section", "panel", make("h2", "", "The replies"), tabs, rows));
      body.replaceChildren(...parts);
      body.querySelectorAll("details[data-of]").forEach(d => kept(d.dataset.of, d));

      function read(x) {      // takes the reader to one of them
        last = x.position; if (!(filter === "wrong" && wrong(x))) { filter = wrong(x) ? "wrong" : "all"; }
        paint();
        const to = document.getElementById(`test-${x.position}`); to.scrollIntoView(); to.querySelector("h3").focus({ preventScroll: true });
      }

      function test(x) {
        if (x.reserved) return reservedOne(x);
        const y = before.get(x), c = change(x), rep = again(x), inside = [], tag = !checked(x) ? x.outcome === "error" ? "No answer" : "Not checked" : c === "fixed" || c === "broken" ? capital(c) : wrong(x) ? "Wrong" : "Right";
        const passes = wrong(x) && rep.all.find(z => z.outcome === "pass"), side = (name, z) => make("div", "", make("b", "small", name), ...said(z));
        if (y) inside.push(make("div", "versus", side(`Now, ${key}`, x), side(`Before, ${other.id}`, y)));
        else if (passes) inside.push(make("div", "versus", side("The first time: it does not pass", x), side("Another time: it passes", passes)));      // two answers to compare
        else inside.push(make("div", "stack", ...said(x)));
        if (moved.includes(x)) inside.push(make("p", "notice", `The question or what it looks for changed since then: this is version ${x.item_version}, and that was version ${y.item_version}.`));
        if (x.only_topic) inside.push(make("p", "note", "It checks only which topic opened, not what was said."));
        if (rep.all.length) inside.push(kept(`again-${x.position}`, fold(`The other ${some(rep.all.length, "time", "times")}: ${tally(rep)}`, make("ol", "attempts", ...rep.all.map(z => make("li", "", make("span", `tag ${wrong(z) ? "bad" : checked(z) ? "good" : ""}`, wrong(z) ? "Wrong" : checked(z) ? "Right" : "No answer"), make("div", "stack", ...said(z), ...trace(z))))))));
        inside.push(...trace(x));
        const h3 = make("h3", "", x.asked); h3.tabIndex = -1;
        const box = make("article", "result", make("div", "stack", make("span", `tag ${wrong(x) ? "bad" : checked(x) ? "good" : ""}`, tag), make("span", "note small", where(x)), ...(wrong(x) ? [make("span", "note small", meaning(x))] : [])), h3, make("div", "stack", ...inside));
        box.id = `test-${x.position}`; return box;
      }
      function reservedOne(x) {      // what it asks and what was said are only for Quality, Risk and whoever audits
        const rep = again(x), box = make("article", "result", make("div", "stack", make("span", `tag ${wrong(x) ? "bad" : checked(x) ? "good" : ""}`, wrong(x) ? "Wrong" : checked(x) ? "Right" : "No result")), make("h3", "", x.asked), make("p", "note", `It is reserved, so only how it ended is shown.${rep.all.length ? ` The other ${some(rep.all.length, "time", "times")}: ${tally(rep)}.` : ""}`));
        box.querySelector("h3").tabIndex = -1; box.id = `test-${x.position}`; return box;
      }
      function trace(x) { return x.trace.length ? [kept(`inside-${x.position}-${x.attempt}`, fold("What happened inside", make("ol", "trace", ...x.trace.map(e => event(e)))))] : []; }
      function said(x) { return [...(x.outcome === "not_checked" ? [] : [make("p", "said-text", x.reply || "(no text)")]), ...(x.problems.length ? [make("p", wrong(x) ? "wrong" : "note", happened(x, named))] : [])]; }
      function tally(rep) { return `${rep.pass} of ${rep.of} pass${rep.lost ? `, ${rep.lost} without an answer` : ""}`; }
      function meaning(x) { const { pass, of } = again(x); return !of ? "Not repeated" : !pass ? "Always fails" : pass < of ? "Sometimes it passes" : "It did not happen again"; }

      /** In which part of the system each failure broke, as code sees it, and the same tests with other models */
      function broke() {
        const { layers, models, every, unknown, kept } = r.broke, asks = new Map(first.map(x => [x.item, x.asked])), one = id => link(asks.get(id), address(`/experiments/${key}/${encodeURIComponent(id)}`));
        const list = x => x.items.length > 3 ? make("div", "", make("ul", "links", ...x.items.slice(0, 3).map(id => make("li", "", one(id)))), kept_(x, fold(`${x.items.length - 3} more`, make("ul", "links", ...x.items.slice(3).map(id => make("li", "", one(id))))))) : make("ul", "links", ...x.items.map(id => make("li", "", one(id))));
        const kept_ = (x, d) => { d.dataset.of = `broke-${x.id}`; return d; };
        return make("section", "panel", make("h2", "", "Where it broke"), make("p", "note", "Code follows each reply through the parts of the system, and says the first one that was not right. Open a question to see what shows it."),
          table(["Part", "Failures", "What to change", "Questions"], layers.map(x => [[make("span", "", x.name), make("p", "note small", x.does)], String(x.items.length), `${x.fix}.`, list(x)]), "broke"),
          ...(unknown ? [make("p", "note", `${some(unknown, "failure", "failures")} cannot be placed: ${unknown === 1 ? "its test is" : "their tests are"} not kept, or not shown to you.`)] : []),
          ...(models.length ? [make("h3", "", "The same tests with other models"), make("p", "note", "With the same content, in the last experiment of each model."),
            table(["Model", "Do not pass", "Where they broke"], models.map(m => [[make("span", "", m.model), make("p", "note small", link(`Experiment ${m.experiment}`, address(`/experiments/${m.experiment}`)))], `${m.failed} of ${m.tried}`, Object.entries(m.layers).map(([k, n]) => `${LAYER[k]}: ${n}`).join(", ") || "Nowhere"])),
            make("p", "", every.length ? `${some(every.length, "question fails", "questions fail")} with every model. Look there at the content, the rules or the test before the model: ` : "No question fails with every model, so what is left points to each model.", ...every.flatMap((id, n) => [...(n ? [", "] : []), one(id)]), every.length ? "." : "")] : []),
          ...(kept ? [] : [make("p", "note", "The content that ran is no longer there, so this compares the replies with what customers get now.")]));
      }

      function failures() {
        const heads = ["Question", "What happened", "When repeated", "Cause", "Who has it"];
        const body = make("tbody", "", ...failed.map(x => {
          const { pass, of, lost } = again(x), open = button(x.asked, () => read(x), "ask");
          const tr = make("tr", "", ...[make("div", "", open, make("p", "note small", where(x))), happened(x, named), make("div", "", make("b", "", of ? `${pass} of ${of}` : "Not repeated"), ...(of ? [make("p", "note small", meaning(x) + (lost ? `. ${lost} without an answer` : ""))] : [])), ...looked(x)]
            .map((v, n) => { const td = make("td", "", v); td.dataset.of = heads[n]; return td; }));
          tr.onclick = e => { if (!e.target.closest("button, a")) read(x); };
          return tr;
        }));
        const table = make("table", "", make("thead", "", make("tr", "", ...heads.map(x => { const th = make("th", "", x); th.scope = "col"; return th; }))), body);
        const means = fold("What \u201cwhen repeated\u201d means", facts([[`0 of ${r.repeat || found.repeat}`, "It always fails. Start here."], [`1 to ${(r.repeat || found.repeat) - 1}`, "Sometimes it passes. Compare two of its answers."], [`${r.repeat || found.repeat} of ${r.repeat || found.repeat}`, "It did not happen again. It is not solved."]]),
          make("p", "note", "Repeating until it passes fixes nothing, so the whole count is always shown."));
        means.dataset.of = "means";
        return make("section", "panel", make("h2", "", "What does not pass"), make("div", "table opens failures", table), means);
      }

      function looked(x) {      // the cause and who has it, as somebody said them in the page of the failure
        const f = r.failures?.[x.item], none = text => make("span", "note", text);
        if (!x.item || r.running) return [none("Not looked at"), none("Not looked at")];
        const go = link("Find where it broke", address(`/experiments/${key}/${encodeURIComponent(x.item)}`), "go"); go.setAttribute("aria-label", `Find where it broke: ${x.asked}`);
        const seen = r.broke?.tests[x.item], said = !f || f.state === "new" || f.state === "watching" ? seen ? make("div", "", make("span", "", seen.name), make("p", "note small", "Seen by code")) : none("Not looked at") : f.state === "solved" ? "Solved" : f.state === "accepted" ? "Closed by hand" : f.correct === "yes" ? "The test" : f.cause ? CAUSE[f.cause] : f.correct === "unknown" ? "Nobody knows yet if the reply is correct" : none("Not said yet");
        return [make("div", "", said, go), f && ["looking", "assigned"].includes(f.state) ? f.who || "Quality" : none(f && ["solved", "accepted"].includes(f.state) ? "Nobody: it is closed" : "Not looked at")];
      }

      function doubt() {
        const passed = first.filter(x => x.outcome === "pass"), topic = first.filter(x => x.only_topic).length, some_ = Math.min(10, passed.length);
        const pick = button(passed.length > 10 ? "Read 10 that pass" : `Read ${passed.length === 1 ? "the one" : `the ${passed.length}`} that pass${passed.length === 1 ? "es" : ""}`, () => {
          const left = [...passed]; sample = Array.from({ length: some_ }, () => left.splice(Math.floor(Math.random() * left.length), 1)[0].position); filter = "sample"; paint(); tabs.scrollIntoView(); tabs.querySelector("[aria-pressed=true]").focus({ preventScroll: true });
        });
        const box = make("div", "pair", ...(passed.length ? [make("section", "panel", make("h2", "", "Doubt what passes too"), make("p", "", topic ? `${some(topic, "question checks", "questions check")} only which topic opened, not what was said.` : "The checks look for a few words and figures. They do not judge the rest of the reply."), make("div", "", pick))] : []));
        if (r.topics?.without.length) {
          const writes = t => { const a = link("Write a question", address("/tests/new", { topic: t }), "small"); a.setAttribute("aria-label", `Write a question about ${named.topic(t)}`); return a; };
          const list = make("ul", "links", ...r.topics.without.map(t => make("li", "", link(named.topic(t), address(`/content/topic/${encodeURIComponent(t)}`)), " ", writes(t)))), all = fold(`See the ${some(r.topics.without.length, "topic", "topics")} without questions`, list);
          all.dataset.of = "topics";
          box.append(make("section", "panel", make("h2", "", "Not tested does not mean wrong"), make("p", "", `No question asks about ${r.topics.without.length} of the ${Object.keys(r.topics.names).length} topics, so nothing here says how they are answered.`), all));
        }
        return box;
      }
    }
  }
  // ---- The two in figures. Only over the tests that are in both, so that they can be compared
  function sideBySide(now, then, before, apart) {
    const sides = [[then, [...before.values()]], [now, [...before.keys()]]];
    const middle = all => { const x = all.map(y => y.seconds).filter(y => y !== null).sort((a, b) => a - b), half = x.length >> 1; return !x.length ? "Not known" : seconds(x.length % 2 ? x[half] : (x[half - 1] + x[half]) / 2); };
    const each = r => r.cost === null || apart || !r.talks ? null : (r.cost - (r.used.judge?.cost || 0)) / r.talks;
    const lines = [["As expected", ...sides.map(([, all]) => `${all.filter(x => !wrong(x)).length} of ${all.length}`)], ["Time of each conversation, the median", ...sides.map(([, all]) => middle(all))],
      ["Cost of each conversation, about, repetitions included", ...sides.map(([r]) => each(r) === null ? apart ? "Only with the same tests" : "Not known" : exact(each(r)))]];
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
      const bad = mine.filter(wrong).length, line = make("div", "", ...mine.map(x => { const c = change(x), i = make("i", !checked(x) ? "none" : c === "fixed" || c === "broken" ? c : wrong(x) ? "wrong" : ""); i.title = x.asked; return i; }));
      line.setAttribute("role", "img"); line.setAttribute("aria-label", `${mine.filter(checked).length - bad} of ${mine.filter(checked).length} pass`);
      grid.append(make("span", "", SETS[kind] || kind), line);
    }
    const mark = (cls, text) => make("span", "", make("i", cls), text);
    return make("div", "stack boxed", grid, make("div", "key", ...(compared ? [mark("", "Right in both"), mark("fixed", "Fixed"), mark("broken", "Broken"), mark("wrong", "Wrong in both")] : [mark("", "Right"), mark("wrong", "Wrong")]), ...(results.every(checked) ? [] : [mark("none", "Without a result")])));
  }
}

// The title: it counts questions, not attempts. What did not fail again still counts as a failure
function heading(r, failed, always) {
  const bad = failed.length, never = failed.filter(always).length, tail = r.not_checked ? `. ${r.not_checked} ${r.not_checked === 1 ? "was" : "were"} not checked` : "";
  if (!r.done) return `No question gave a result${tail}`;
  if (!bad) return (r.done === 1 ? "The question passes" : `All ${r.done} questions pass`) + tail;
  const known = r.repeat && r.results.filter(x => x.attempt > 1 && checked(x)).length;
  const rest = !known ? "" : bad === 1 ? never ? ", and it always fails" : ", but it does not always fail" : !never ? ", but none always fails" : never === bad ? ", and all of them always fail" : `, and only ${never} always ${never === 1 ? "fails" : "fail"}`;
  return `${bad} of ${some(r.done, "question")} ${bad === 1 ? "does" : "do"} not pass${rest}${tail}`;
}

const test = x => JSON.stringify([x.kind, x.language, x.asked]);
function pairs(now, then) {      // each result with that of the same test in the other one: by its id or, in the earliest runs, by its words. Old files do not say which customer it was, so there the order decides
  const known = new Map(then.filter(y => y.item).map(y => [y.item, y])), found = new Map();
  for (const x of now) if (x.item && known.has(x.item)) found.set(x, known.get(x.item));
  const used = new Set(found.values()), left = new Map(); for (const y of then) if (!used.has(y)) left.set(test(y), [...left.get(test(y)) || [], y]);
  for (const x of now) { if (found.has(x)) continue; const all = (left.get(test(x)) || []).filter(y => !x.item || !y.item), y = all.find(y => y.about === x.about) || (all[0] && (!all[0].about || !x.about) ? all[0] : null); if (y) { found.set(x, y); left.set(test(x), left.get(test(x)).filter(z => z !== y)); } }
  return found;
}
