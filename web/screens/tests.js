// The prepared tests: /tests. One of them, to correct it: /tests/<id>, with ?experiment= if it comes from a failure. A new one: /tests/new, from a topic, another question or a conversation.
// Correcting a test is the easiest way of turning a failure into a pass, so the page puts in front what it would accept, and the saved replies that change. The server checks it all again.
import { button, capital, fold, link, many, or, table, when, words } from "./parts.js";
import { conditions, examples } from "./tests-form.js";

const CHANGES = { form: "Correction of the form", fact: "Correction of the fact", new: "New question", withdrawal: "Withdrawal" };
const STATE = { active: ["Runs", "tag good"], retired: ["Withdrawn", "tag"], proposed: ["Waits to be accepted", "tag wait"], refused: ["Not accepted", "tag bad"], dropped: ["Did not go on", "tag"] };
const SETS = { questions: "Question", cases: "Request to act", conversations: "When a person comes in" };
const dollars = n => n < 0.01 ? "less than $0.01" : `about $${n.toFixed(2)}`;

export async function show(box, desk, item) {
  const { make, address, call } = desk, asked = Object.fromEntries(new URLSearchParams(location.search));
  const trail = (...more) => { const n = make("nav", "crumbs", link("Experiments", address("/experiments")), ...more); n.setAttribute("aria-label", "Where you are"); return n; };
  const message = () => { const p = make("p", "wrong"); p.setAttribute("role", "alert"); return p; };
  if (!item) return all(box, desk, trail(), await call("test_list"));
  if (item === "new") return fresh(box, desk, trail(link("Tests", address("/tests"))), message, asked);
  return one(box, desk, trail(link("Tests", address("/tests")), ...(/^\d{1,9}$/.test(asked.experiment ?? "") ? [link(`Experiment ${asked.experiment}`, address(`/experiments/${asked.experiment}`))] : [])), message, item, asked);
}

/** Critical, with its reason, and reserved */
const marks = (make, t, reasons) => [...(t.critical ? [make("span", "tag wait", `Critical: ${reasons[t.critical].toLowerCase()}${t.agreed ? "" : ", proposed"}`)] : []), ...(t.reserved ? [make("span", "tag other", "Reserved")] : [])];

/** The critical questions that the files propose. They count when an owner has reviewed them */
function review(desk, tests, reasons, agree) {
  const { make, address, call, say, visit } = desk, waiting = tests.filter(t => t.critical && !t.agreed);
  if (!waiting.length) return [];
  const wrong = make("p", "wrong"), go = button("I have reviewed them: they are critical", async () => {
    go.disabled = true; wrong.textContent = "";
    try { await call("critical_agree", { ids: waiting.map(t => t.item) }); if (!desk.alive()) return; await visit("/tests"); say("Reviewed. A change cannot be signed if one of them gets worse."); } catch (e) { wrong.textContent = e.message; go.disabled = false; }
  }, "main");
  wrong.setAttribute("role", "alert");
  return [make("section", "panel boxed waits", make("h2", "", `${many(waiting.length, "critical question")} to review`), make("p", "", "They are proposed. Until an owner reviews them they do not count as critical. Then, a change that makes one worse cannot be signed, whatever the reason."),
    make("ul", "rows", ...waiting.map(t => make("li", "", link(t.asked, address(`/tests/${encodeURIComponent(t.item)}`)), make("p", "note", [reasons[t.critical], t.market, t.language].filter(Boolean).join(", "))))), ...(agree ? [wrong, make("div", "row", go), make("p", "note", "If one is not critical, Quality or Risk can take the mark off in its page.")] : [make("p", "note", "An owner of a department has to review them.")]))];
}

function all(box, desk, trail, { tests, write, hidden, reserved, reasons, agree }) {
  const { make, address } = desk, rows = make("div"), find = make("input"), count = make("p", "note"); find.type = "search"; count.setAttribute("aria-live", "polite");
  const paint = () => {
    const wanted = find.value.trim().toLowerCase(), found = tests.filter(t => [t.asked, t.market, t.language, t.item, t.critical && "critical", t.reserved && "reserved"].join(" ").toLowerCase().includes(wanted));
    count.textContent = many(found.length, "test");
    rows.replaceChildren(found.length ? table(["Question", "Country and language", "What it looks for", "State"], found.map(t => [link(t.asked, address(`/tests/${encodeURIComponent(t.item)}`)), [t.market, t.language].filter(Boolean).join(", "),
      make("div", "", make("p", "note", SETS[t.kind]), ...(t.looks.length ? t.looks.map(([name, values]) => make("p", "", `${name}: ${values.join(", ")}`)) : [make("p", "", "Only which topic opens")])),
      make("div", "row", ...[...(t.waits && t.state !== "proposed" ? ["proposed"] : []), t.state].map(s => make("span", STATE[s][1], STATE[s][0])), ...marks(make, t, reasons))]), "tests") : make("p", "empty", tests.length ? "No test has those words." : "There are no tests in this company."));
  };
  find.oninput = paint; paint();
  box.append(trail, make("div", "head", make("div", "", make("h1", "", "Tests"), make("p", "note", "What the experiments ask, and what each reply has to say. Open one to correct how it is written.")), ...(write ? [link("Write a new question", address("/tests/new"), "button main")] : [])),
    ...review(desk, tests, reasons, agree), ...(hidden ? [make("p", "note", `There ${hidden === 1 ? "is 1 reserved question" : `are ${hidden} reserved questions`} more, which only Quality and Risk read, so that nobody writes only to pass them.`)]
      : reserved ? [make("p", "note", `${many(reserved.n, "reserved question")}. The aim is ${reserved.aim} for each topic: ${reserved.enough} of ${many(reserved.topics, "topic")} ${reserved.enough === 1 ? "has" : "have"} them.`)] : []),
    make("label", "field narrow", "Look for a test", find), count, rows);
}

/** What is written, tried with the server a moment after it changes. Trying is free: no model is called */
function trying(desk, body, got, failed) {
  let turn = 0, timer;
  const go = async () => { const now = ++turn; try { const x = await desk.call("test_try", body()); if (now === turn && desk.alive()) got(x); } catch (e) { if (now === turn && desk.alive()) failed(e); } };
  return { soon: () => { turn++; clearTimeout(timer); timer = setTimeout(go, 400); }, go };
}

function ai(desk, engine, price, body, then, wrong) {     // the only button here that calls the model
  const { make, call, say } = desk, b = button("Propose", async () => {
    b.disabled = true; b.textContent = "Proposing…"; wrong.textContent = "";
    try { const x = await call("test_propose", body()); if (desk.alive()) { then(x.conditions); say("Proposed. Read it before saving."); } } catch (e) { wrong.textContent = e.message; }
    b.disabled = false; b.textContent = "Propose";
  });
  b.disabled = !engine.ready;
  return make("div", "row", b, make("span", "note", engine.ready ? `The AI proposes a form and you decide. 1 call to ${engine.model}, ${price ? dollars(price) : "price not known yet"}.` : `${engine.key || engine.model} is not set, so the AI cannot propose one.`));
}
const accepts = (make, says) => says.length ? make("ul", "", ...says.map(x => make("li", "", x))) : make("p", "note", "It looks for nothing in what is said.");
const written = (make, label, rows = 2) => { const t = make("textarea"); t.rows = rows; t.maxLength = 2000; return [make("label", "field narrow", label, t), t]; };
const NEEDS = "The test has to accept the good one and refuse the bad ones. If not, it cannot be saved.";

// ---- One test
async function one(box, desk, trail, message, item, asked) {
  const { make, call, address, say, alive } = desk, experiment = /^\d{1,9}$/.test(asked.experiment ?? "") ? +asked.experiment : 0, key = { item, experiment };
  let data = await call("test_get", key), saved = "";
  const heads = make("div", "head"), main = make("div", "stack wide"), wrong = message();
  box.append(trail, heads, wrong, main);
  const section = (title, ...inside) => make("section", "panel", make("h2", "", title), ...inside);

  async function send(name, body, done, buttons) {
    buttons.forEach(b => { b.disabled = true; }); wrong.textContent = "";
    try { const got = await call(name, { ...key, ...body }); if (!alive()) return; data = got; saved = done(got); paint(); say(saved); heads.scrollIntoView({ block: "center" }); }
    catch (e) {
      buttons.forEach(b => { b.disabled = false; }); wrong.textContent = e.message;
      if (e.status === 409) wrong.append(" ", button("See how it is now", async () => { try { data = await call("test_get", key); wrong.textContent = ""; saved = ""; paint(); } catch (x) { wrong.textContent = x.message; } }));
      wrong.scrollIntoView({ block: "center" });
    }
  }
  const people = who => who.length ? or(who) : "Nobody can accept it now: whoever could has written it or is in a draft of the topic";

  function paint() {
    const d = data, can = d.may.form || d.may.fact, [state, cls] = STATE[d.state], editing = d.state === "active" && can && (!d.waits || d.waits.mine);
    heads.replaceChildren(make("div", "", make("h1", "", editing ? "Correct the test without giving the pass away" : "The test"), make("p", "quote", d.asked), make("p", "row", make("span", cls, state), make("span", "note", [SETS[d.kind], d.market, d.languages[d.language]].filter(Boolean).join(", ")), ...marks(make, d.marks, d.marks.reasons))));
    main.replaceChildren(...(saved ? [make("p", "notice good", saved)] : []), ...(d.waits ? [waiting(d.waits)] : []), section(editing ? "What is wrong with the test" : "What the test has today", parts()), ...(editing ? edit() : [closed(can)]), ...(d.marks.can ? [marking(d.marks)] : []), history());
  }
  const closed = can => make("p", "notice", data.state === "retired" ? "This question was withdrawn. It does not run any more, and the experiments where it ran still show it." : data.state === "refused" || data.state === "dropped" ? "This question was never accepted, so it does not run."
    : data.state === "proposed" ? "This question does not run until somebody else accepts it." : data.kind !== "questions" ? "This test is checked by what the assistant does, not by what it says, so there is no form to write here. It can be withdrawn."
      : can ? "Somebody has already written a change of this test, and it waits to be accepted." : `Only ${data.quality ? "Quality" : "an owner of the piece"} can change how a test is written, and only an owner of the piece can change the fact.`);

  // ---- Critical and reserved
  function marking(m) {
    const critical = make("select"), reserved = make("input"), save = button("Save the marks", async () => {
      save.disabled = true; wrong.textContent = "";
      const now = { ...(critical.value !== (m.critical ?? "") ? { critical: critical.value || null } : {}), ...(reserved.checked !== m.reserved ? { reserved: reserved.checked } : {}) };
      try { await call("item_mark", { id: item, ...now }); data = await call("test_get", key); if (!alive()) return; saved = "The marks are saved."; paint(); say(saved); heads.scrollIntoView({ block: "center" }); }
      catch (e) { save.disabled = false; wrong.textContent = e.message; wrong.scrollIntoView({ block: "center" }); }
    });
    desk.options(critical, [["", "Not critical"], ...Object.entries(m.reasons)], m.critical ?? ""); reserved.type = "checkbox"; reserved.checked = m.reserved; save.disabled = true;
    critical.onchange = reserved.onchange = () => { save.disabled = critical.value === (m.critical ?? "") && reserved.checked === m.reserved; };
    return section("Before signing a change", make("p", "note", "If a critical question gets worse, the change cannot be signed. A reserved one is read only by Quality and Risk, so that nobody writes only to pass it."), ...(m.critical && !m.agreed ? [make("p", "notice", "It is proposed as critical, and it counts when an owner reviews the list.")] : []),
      make("label", "field narrow", "Critical", critical), make("label", "check", reserved, "Reserved"), make("div", "row", save));
  }

  // ---- What there is today, and who can change each part
  function parts() {
    const c = data.card, form = data.says.length ? accepts(make, data.says) : data.today.length ? make("p", "", data.today.map(([name, values]) => `${name}: ${values.join(", ")}`).join(". ")) : make("p", "", "It checks only which topic opens, not what is said.");
    const card = !c ? make("p", "", "Nobody has written the answer: the assistant has to say that it does not know.") : make("div", "stack tight", c.kind && c.text !== null ? link(c.name, address(`/content/${c.kind}/${encodeURIComponent(c.id)}`)) : make("p", "", `${capital(c.name)} is not in what customers get now.`), ...(c.text ? [make("p", "said-text", c.text)] : []));
    const out = make("div", "stack tight", make("p", "", data.asked)), quality = data.quality ? "Quality" : "An owner of the piece";
    if (data.may.question && !(data.waits && !data.waits.mine)) {
      const [label, why] = written(make, "Why it is withdrawn"), go = button("Withdraw it", () => send("test_retire", { version: data.version, why: why.value }, r => r.saved === "now" ? "Withdrawn. It does not run any more, and earlier runs still show it. You can write another one." : "It waits until somebody else accepts it.", [go]), "main");
      const place = make("div", "stack boxed", make("p", "note", "For a question that is ambiguous. It is withdrawn and another one is written."), label, make("div", "row", go)), open = button("Withdraw the question", () => { place.hidden = !place.hidden; open.setAttribute("aria-expanded", !place.hidden); if (!place.hidden) why.focus(); });
      place.hidden = true; open.setAttribute("aria-expanded", false); out.append(make("div", "row", open, link("Write a new question from this one", address("/tests/new", { item }), "button plain")), place);
    }
    return table(["Part", "What it has today", "Who can change it"], [["The form", form, quality], ["The fact", card, c?.department ? `An owner of ${c.department}, with the source` : "Nobody: it has no card"], ["The question", out, `${quality}: it is withdrawn and another is written`]], "parts");
  }

  // ---- What waits for somebody to accept it
  function waiting(w) {
    const said = [make("h2", "", `${CHANGES[w.changes]}, waiting to be accepted`), make("p", "", `By ${w.by}, ${when(w.at)}.${w.why ? ` “${w.why}”` : ""}`)];
    if (w.source) said.push(make("p", "", `Source of the new fact: ${w.source}`));
    if (w.changes !== "withdrawal") said.push(make("h3", "", "The form it would have"), accepts(make, w.says), make("h3", "", "What it must accept and refuse"), make("ol", "attempts", ...w.examples.map(x => make("li", "", make("span", `tag ${x.right ? "good" : "bad"}`, x.passes ? "Passes" : "Fails"), make("div", "stack tight", make("p", "said-text", x.text), make("p", "note", x.good ? "It must pass." : "It must fail."))))));
    if (w.replies.right.length || w.replies.wrong.length) said.push(...moved(w.replies));
    if (w.can) {
      const [label, why] = written(make, "Why, if you do not accept it"), yes = button("Accept it", () => send("test_sign", { version: w.version, decision: "accept" }, () => "Accepted. The content has not changed, and earlier runs keep the test they used.", [yes, no]), "main"),
        no = button("Do not accept it", () => send("test_sign", { version: w.version, decision: "refuse", why: why.value }, () => "Not accepted. Whoever wrote it will see why.", [yes, no]));
      said.push(label, make("div", "row", yes, no));
    } else said.push(make("p", "note", w.who.length ? `${or(w.who)} can accept it.` : `${people([])}.`));
    if (w.mine) { const back = button("Take it back", () => send("test_sign", { version: w.version, decision: "take_back" }, () => "Taken back. The test stays as it was.", [back])); said.push(make("div", "row", back)); }
    return make("section", "panel boxed waits", ...said);
  }

  // ---- The saved replies that change
  function moved(replies, pick) {
    const row = (r, right) => make("li", "", make("span", `tag ${right ? "good" : "bad"}`, right ? "Now right" : "Now wrong"), make("div", "stack tight", make("p", "said-text", r.reply || "(no text)"), make("p", "note", `${right ? "It did not pass" : "It would not pass"}: ${r.why.join(" ")}`),
      make("div", "row", link(`Experiment ${r.experiment}`, address(`/experiments/${r.experiment}`)), make("span", "note", `${when(r.at)}${r.attempt > 1 ? `, repetition ${r.attempt - 1}` : ""}`), ...(pick ? [pick(r, right)] : []))));
    const group = (rows, right) => rows.length ? [make("h3", "", `${many(rows.length, "saved reply").replace(/replys$/, "replies")} ${rows.length === 1 ? "changes" : "change"} from ${right ? "wrong to right" : "right to wrong"}`), make("ol", "attempts moved", ...rows.map(r => row(r, right)))] : [];
    return [...group(replies.right, true), ...group(replies.wrong, false)];
  }

  // ---- The new form
  function edit() {
    const tells = make("div", "stack"), bad = message(), formWrong = message(), result = make("div", "stack"), end = make("div", "stack"), began = make("div");
    tells.setAttribute("aria-live", "polite");
    const [whyLabel, why] = written(make, "What was wrong with the test"), [sourceLabel, source] = written(make, "Where the new fact comes from"), save = button("Save", () => go(), "main"), no = button("One is wrong", () => { picking = true; paintReplies(); result.querySelector(".pick")?.focus(); });
    let last = null, picking = false;
    const body = () => ({ ...key, body: form.read(), examples: list.read() });
    const form = conditions(data.units, data.conditions, () => changed()), list = examples(data.examples, () => changed());
    const t = trying(desk, body, x => { last = x; paintTry(); }, e => { last = null; (e.field === "examples" ? bad : formWrong).textContent = e.message; save.disabled = no.disabled = true; });
    function changed() { save.disabled = no.disabled = true; bad.textContent = formWrong.textContent = ""; t.soon(); }
    const go = () => send("test_save", { ...body(), version: data.version, why: why.value, source: source.value, read: [...last.replies.right, ...last.replies.wrong].map(r => r.id) },
      r => r.saved === "now" ? "Saved. The content has not changed, and earlier runs keep the test they used." : `It waits until somebody else accepts it${r.waits?.who.length ? `: ${or(r.waits.who)}` : ""}. Until then, the test is the one that there was.`, [save, no]);
    function paintReplies() {
      const n = last.replies.right.length + last.replies.wrong.length;
      result.replaceChildren(...(n ? [make("p", "", "Read them before saving. It is the only way to know that no error has slipped in."), ...moved(last.replies, picking ? (r, right) => button(right ? "This one is wrong: add it as a bad example" : "This one is correct: add it as a good example", () => { picking = false; list.put(r.reply, !right, false); say("Added to the examples. Correct the form until it says what it should."); list.node.scrollIntoView(); }, "pick") : null)]
        : [make("p", "note", last.replies.checked ? `None of the last ${many(last.replies.checked, "saved reply").replace(/replys$/, "replies")} of this question ${last.same ? "changes: the form is the same" : "changes"}.` : "There are no saved replies of this question to check.")]));
      no.hidden = !n; save.textContent = n ? "They are correct, save" : "Save";
    }
    function paintTry() {
      const x = last; tells.replaceChildren(accepts(make, x.says)); list.show(x.examples, x.more); picking = false; paintReplies();
      began.replaceChildren(...(x.began && !x.began.passes ? [make("p", "notice", `The reply that began all this ${x.began.only_words ? "does not pass with this form either" : "still does not pass"}: ${x.began.why.join("; ")}.`)] : x.began && !data.began.passes ? [make("p", "note", "The reply that began all this passes with this form.")] : []));
      sourceLabel.hidden = x.changes !== "fact";
      const notes = [];
      if (x.changes === "fact") notes.push(make("p", "notice", x.allowed ? "This changes the fact that the test asks for, not only how it looks for it. It needs the source, and somebody else has to accept it." : "This changes the fact that the test asks for, not only how it looks for it. Only an owner of the piece can do it, with the source."));
      else if (!x.allowed) notes.push(make("p", "notice", `Only ${data.quality ? "Quality" : "an owner of the piece"} can change how a test is written. You can change the fact, with its source.`));
      if (x.allowed && x.another) notes.push(make("p", "notice", `${data.drafting && x.changes !== "fact" ? `You have taken part in the draft “${data.drafting}”, which is about this topic, so you cannot be the only one to correct its test. ` : ""}${x.who.length ? `It will wait until ${or(x.who)} accepts it.` : `${people([])}.`}`));
      if (x.stops) notes.push(make("p", "note", x.stops));
      end.replaceChildren(...notes); save.disabled = !!x.stops || !x.allowed; no.disabled = false;
    }
    sourceLabel.hidden = true; save.disabled = no.disabled = true; no.hidden = true; t.go();
    return [section("New form", form.node, ...(data.may.form ? [ai(desk, data.engine, data.price, body, x => form.write(x), formWrong)] : []), formWrong, make("h3", "", "What it does"), tells),
      section("Before saving", make("p", "note", NEEDS), list.node, bad), section("The saved replies", began, result), section("Save", whyLabel, sourceLabel, end, make("div", "row", save, no), make("p", "note", "Nobody can mark a result as right. Saving changes what the test looks for from now on, and nothing else."))];
  }

  function history() {
    const rows = data.past.map(p => [[`Version ${p.version}`, make("span", "note block", CHANGES[p.changes] ?? "From the files")], make("span", STATE[p.state][1], p.state === "active" && p.version !== data.version ? "Earlier" : STATE[p.state][0]), p.by === "load.py" ? "The files" : p.by, p.signed_by ? `${p.signed_by}${p.answer ? `: “${p.answer}”` : ""}` : "", [p.why, p.source && `Source: ${p.source}`].filter(Boolean).join(" "), when(p.at)]);
    return make("section", "panel", fold(`Its versions (${data.past.length})`, table(["Version", "State", "Who wrote it", "Who answered", "Why", "When"], rows)));
  }
  paint();
}

// ---- A new question
async function fresh(box, desk, trail, message, asked) {
  const { make, call, address, visit, options, alive } = desk, from = Object.fromEntries(["item", "topic", "conversation"].filter(k => asked[k]).map(k => [k, asked[k]]));
  const data = await call("test_get", { new: true, ...from }), s = data.start, wrong = message(), head = make("div", "head", make("div", "", make("h1", "", "Write a new question"), make("p", "note", "It runs in the experiments once somebody else has accepted it.")));
  box.append(trail, head);
  if (!data.may) return void box.append(make("p", "notice", "Only Quality can write a new question."));
  const asks = make("textarea"), market = make("select"), language = make("select"), topic = make("select"), card = make("select"), topics = Object.entries(data.topics); let cards = data.cards;
  asks.rows = 2; asks.maxLength = 300; asks.value = s.asks;
  options(market, Object.entries(data.markets), s.market); options(language, Object.entries(data.languages), s.language);
  const paintCards = (was = card.value) => {
    const there = new Set(cards.map(c => c.topic)), shown = topics.filter(([k]) => there.has(k)), at = shown.some(([k]) => k === topic.value) ? topic.value : "";
    options(topic, [["", "Any topic"], ...shown], at);
    const mine = cards.filter(c => !at || c.topic === at); options(card, [["", mine.length ? "Choose it" : "None in this country"], ...mine.map(c => [c.id, c.name])], mine.some(c => c.id === was) ? was : "");
  };
  options(topic, [["", "Any topic"], ...topics], s.topic && !s.card ? s.topic : ""); paintCards(s.card ?? "");
  topic.onchange = () => { paintCards(); };
  market.onchange = async () => { try { const at = market.value, got = await call("test_get", { new: true, market: at }); if (!alive() || at !== market.value) return; cards = got.cards; language.value = got.start.language; paintCards(); t.soon(); } catch (e) { wrong.textContent = e.message; } };
  language.onchange = () => changed();
  const tells = make("div", "stack"), bad = message(), formWrong = message(), stops = make("p", "note"), apart = make("input"), [whyLabel, why] = written(make, "What it is for, if you want to say it"), save = button("Save and ask somebody to accept it", go, "main");
  const body = () => ({ new: true, asks: asks.value, market: market.value, language: language.value, card: card.value || null, body: form.read(), examples: list.read() });
  const form = conditions(data.units, s.conditions, () => changed()), list = examples(s.examples, () => changed());
  const t = trying(desk, body, x => { tells.replaceChildren(accepts(make, x.says)); list.show(x.examples, x.more); stops.textContent = x.stops ?? ""; save.disabled = !!x.stops; }, e => { (e.field === "examples" ? bad : formWrong).textContent = e.message; });
  function changed() { save.disabled = true; bad.textContent = formWrong.textContent = ""; t.soon(); }
  async function go() {
    save.disabled = true; wrong.textContent = "";
    try { const got = await call("test_new", { ...body(), why: why.value, ...(apart.checked ? { reserved: true } : {}) }); if (alive()) await visit(`/tests/${encodeURIComponent(got.item)}`); }
    catch (e) { wrong.textContent = e.message; save.disabled = false; ({ asks, market, language, card })[e.field]?.focus(); }
  }
  apart.type = "checkbox";
  const said = make("select"); options(said, s.said.map(x => [x, x]), s.said[0]); said.onchange = () => { asks.value = said.value; };
  const section = (title, ...inside) => make("section", "panel", make("h2", "", title), ...inside); save.disabled = true; tells.setAttribute("aria-live", "polite");
  box.append(section("The question", ...(s.said.length > 1 ? [make("label", "field narrow", "What the customer wrote", said)] : []), ...(from.conversation ? [make("p", "note", "Take out names and anything that says who the customer is: a question is kept, and others read it.")] : []), make("label", "field narrow", "As a customer would write it", asks),
    make("div", "pair", make("label", "field", "Country", market), make("label", "field", "Language", language), ...(topics.length ? [make("label", "field", "Topic", topic)] : []), make("label", "field", "The card that answers", card)),
    ...(data.reserve ? [make("label", "check", apart, "Reserved"), make("p", "note", "Only Quality and Risk read a reserved question, so that nobody writes only to pass it.")] : [])),
  section("What the reply has to say", form.node, ai(desk, data.engine, data.price, body, x => form.write(x), formWrong), formWrong, make("h3", "", "What it does"), tells),
  section("Before saving", make("p", "note", NEEDS), list.node, bad), section("Save", whyLabel, stops, wrong, make("div", "row", save)));
  t.go();
}
