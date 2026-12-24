// Where a failure broke: /experiments/<n>/<question>. The page shows what happened and what can be checked, and asks one thing at a time.
// First, the part of the system where code sees that it broke, with what shows it and what is changed to correct it (diagnosis.py). A person has the last word:
// the causes come from the server only once somebody has said that the reply is not correct.
import { button, capital, event, facts, fold, happened, link, many, place, table, when, words } from "./parts.js";

const dollars = n => n < 0.01 ? "less than $0.01" : `about $${n.toFixed(2)}`;
const CHECKS = {
  text: ["Check the saved text again", "Whether the failure is in the test. It does not call the assistant"],
  topic: ["Repeat opening the right topic", "If it passes, the problem is how the topic is chosen"],
  card: ["Repeat with this card only", "If it passes, the neighbouring cards get in the way"] };
const NOTES = { missing: "Search first whether it is in another topic.", assistant: "It is the last cause to choose: rule out the test, the topic and the card first.", unknown: "The failure stays open in your name." };
const STATE = { new: ["Nobody has looked at it", "tag"], watching: ["It did not happen again", "tag wait"], looking: ["Being looked at", "tag wait"], assigned: ["Somebody has it", "tag wait"], solved: ["Solved", "tag good"], accepted: ["Closed by hand", "tag"] };
const DRAFT = { open: "open", returned: "sent back", in_review: "waiting for a signature", published: "published", rejected: "rejected", discarded: "discarded" };

export async function show(box, desk, experiment, item) {
  const { call, make, address, visit, alive, say } = desk;
  if (!/^\d{1,9}$/.test(experiment)) throw Object.assign(new Error("There is no such experiment. Go back to Experiments."), { status: 400 });
  const trail = make("nav", "crumbs", link("Experiments", address("/experiments")), link(`Experiment ${experiment}`, address(`/experiments/${experiment}`))); trail.setAttribute("aria-label", "Where you are");
  if (!desk.me) return void box.append(trail, make("div", "head", make("h1", "", "Who are you?")), make("p", "notice", "Looking for where a failure broke depends on what each person may do. Pick somebody of the staff in the header: the sign-in is simulated."));

  const key = { experiment: +experiment, item }, heads = make("div", "head"), main = make("div", "stack wide"), side = make("aside", "stack wide"), wrong = make("p", "wrong"), typed = {};
  let data = await call("failure_get", key), chosen = null, going = false;
  wrong.setAttribute("role", "alert");
  box.append(trail, heads, wrong, make("div", "columns finding-one", main, side));

  // ---- Asking the server
  async function send(name, body, done, at) {
    if (going) return;
    going = true; wrong.textContent = ""; const busy = [...main.querySelectorAll("button")].filter(b => !b.disabled); busy.forEach(b => { b.disabled = true; });
    try {
      const got = await call(name, { ...key, was: data.updated, ...body });
      if (!alive()) return;
      if (name === "failure_draft") return visit(`/drafts/${got.id}`, { kind: got.kind, card: got.card });
      data = name === "failure_stop" ? await call("failure_get", key) : got; chosen = null; if (!alive()) return;
      for (const k of Object.keys(typed)) delete typed[k];
      paint(); say(done); follow(); document.getElementById(at)?.focus();
    } catch (e) {
      busy.forEach(b => { b.disabled = false; }); wrong.textContent = e.message; say(e.message);
      if (e.status === 409) wrong.append(" ", button("See how it is now", async () => { try { data = await call("failure_get", key); chosen = null; wrong.textContent = ""; paint(); follow(); } catch (x) { wrong.textContent = x.message; } }));
      wrong.scrollIntoView({ block: "center" });
    } finally { going = false; }
  }
  const running = () => Object.entries(data.checks).find(([, c]) => c.last?.running);
  let waits = false;
  function follow() {     // while the model is being asked, the page asks how it goes
    if (waits || !running()) return;
    waits = true;
    setTimeout(async () => {
      waits = false; if (!alive()) return;
      const [kind] = running() || [];
      if (going || !kind) return follow();
      try {
        const got = await call("failure_get", key); if (!alive() || going) return follow();
        data = got; checks(); state(); about();
        if (!running()) { paint(); say(kind === "confirm" && data.state === "solved" ? "It is solved." : `Finished. ${data.checks[kind].last.says || ""}`); }
      } catch { /* it asks again */ }
      follow();
    }, 1500);
  }
  const written = (name, label, saved = "", rows = 2) => {     // what somebody is writing stays when the page is painted again
    const input = make("textarea"); input.rows = rows; input.maxLength = 2000; input.value = typed[name] ?? saved; input.oninput = () => { typed[name] = input.value; };
    return [make("label", "field narrow", label, input), input];
  };
  const section = (id, title, ...inside) => { const h = make("h2", "", title); h.id = id; h.tabIndex = -1; return make("section", "panel", h, ...inside); };

  // ---- The page
  const named = { topic: id => data.names.topics[id] || words(id), language: id => data.names.languages[id] || id, market: id => data.names.markets[id] || id };
  let parts = {};
  function paint() {
    head(); parts = { state: make("div", "stack"), checks: make("div", "stack"), end: make("div", "stack") };
    main.replaceChildren(parts.state, section("broke", "Where it broke", ...broke()), section("answered", "What it answered", ...answered()), section("correct", "The one that does not pass, is it correct for the customer?", ...correct()),
      ...(data.correct === "no" ? [section("cause", "Where do you think it broke?", ...cause())] : []), section("doubt", "To get out of doubt", parts.checks), section("end", "When it ends", parts.end), ...(data.done.length ? [history()] : []));
    state(); checks(); end(); about();
  }
  const passes = () => data.of ? `Passes ${data.pass} of ${data.of}` : "Not repeated";
  function head() {
    const [name, cls] = STATE[data.state];
    heads.replaceChildren(make("div", "", make("h1", "", data.asked), make("p", "row", make("span", cls, name), make("span", "note", [data.market, data.language].filter(Boolean).join(", ")), make("b", "", passes()), ...(data.lost ? [make("span", "note", `${data.lost} without an answer`)] : [])),
      make("p", "note", `Failure ${data.place} of ${data.failed} in experiment ${data.experiment}.`)), ...(data.next ? [link("Read the next one", address(`/experiments/${data.experiment}/${encodeURIComponent(data.next)}`), "button")] : []));
  }
  function state() {
    const all = [], c = data.closed;
    if (c) all.push(make("div", "notice good", make("p", "", c.how === "solved" ? `Solved: it passed the first time in experiment ${c.experiment ?? "that is no longer there"}, and every time when it was repeated on purpose. ${when(c.at)}.` : `Closed by hand, ${when(c.at)}: “${c.why}”`)));
    else if (data.has) all.push(make("p", "", make("b", "", data.has.mine ? "You have it." : `${data.has.name} has it.`), ...(data.cause ? [` Cause: ${data.cause.name.toLowerCase()}.${data.cause.why ? ` “${data.cause.why}”` : ""}`] : [])));
    if (data.reader && !c) all.push(make("p", "notice", data.reads ? "You have been asked to read the reply that does not pass, and to say whether it is correct." : `${data.reader} has been asked to read the reply. The failure stays open.`));
    if (data.cause?.notice) all.push(make("p", "notice", data.cause.notice));
    if (data.runs.length > 1) all.push(make("p", "note", "It has failed in the experiments ", ...data.runs.flatMap((n, i) => [...(i ? [", "] : []), link(String(n), address(`/experiments/${n}/${encodeURIComponent(item)}`))]), ". It is one failure."));
    parts.state.replaceChildren(...all); parts.state.hidden = !all.length;
  }

  // ---- Where it broke, as far as code can tell
  const MARK = { ok: ["Right", "tag good"], broken: ["Broke", "tag bad"], maybe: ["Perhaps", "tag wait"], off: ["Not reached", "tag"], unknown: ["Not known", "tag"] };
  function broke() {
    const b = data.broke;
    if (!b) return [make("p", "note", "There is not enough of this run to say it: the test that ran is not kept, or the run is from before this was saved. Look at what happened inside.")];
    const mark = s => MARK[s.state === "broken" && !s.sure ? "maybe" : s.state], act = [];
    if (b.piece) act.push(...(data.can && b.change ? [button("Change it in a draft", () => send("failure_draft", { seen: true }, "Opening the draft."), "main")] : []), link(`See “${b.piece.name}”`, address(place(b.piece)), "button"));
    if (b.layer === "test" && data.test) act.push(link("See the test", address(`/tests/${encodeURIComponent(data.test.id)}`, { experiment: data.experiment }), "button"));
    const proof = b.check && !data.checks[b.check].why_not && CHECKS[b.check];
    const again = b.again.of ? b.again.same === b.again.of ? `The other ${many(b.again.of, "time")} that it failed, it broke here too.` : `The other ${many(b.again.of, "time")} that it failed: ${b.again.layers.map(x => `${x.n} in ${x.name.toLowerCase()}`).join(", ") || "it cannot be said"}.` : "";
    return [make("div", "stack tight boxed", make("p", "row", make("span", b.sure ? "tag bad" : "tag wait", b.sure ? "Code shows it" : "To be confirmed"), make("b", "", b.name)), make("p", "", b.says), make("p", "", make("b", "", "What to change: "), `${b.fix}.`),
        ...(b.points_to ? [make("p", "", make("b", "", "With other models: "), b.points_to)] : []),
        ...(act.length ? [make("div", "row", ...act)] : []), ...(proof ? [make("p", "note", `To be sure: “${proof[0]}”, below. ${proof[1]}.`)] : [])),
      ...(b.also.length ? [make("ul", "stack tight", ...b.also.map(x => make("li", "", make("b", "", `${x.sure ? "Also" : "Or"}: ${x.name.toLowerCase()}. `), x.says)))] : []),
      make("ol", "path", ...b.steps.map(s => make("li", s.state, make("div", "", make("b", "", s.name), make("p", "note small", s.does)), make("div", "", make("span", mark(s)[1], mark(s)[0]), make("p", "", s.says))))),
      ...(again ? [make("p", "", again)] : []),
      ...(b.points_to ? [make("h3", "", "The same question with other models"), table(["Model", "Experiment", "This question", "Where it broke"], b.models.map(m => [m.model, link(String(m.experiment), address(`/experiments/${m.experiment}`)), make("span", m.passed ? "tag good" : "tag bad", m.passed ? "Passes" : "Does not pass"), m.broke ?? (m.passed ? "" : "Not known")]))] : []),
      ...(b.kept ? [] : [make("p", "note", "The content that ran is no longer there, so this compares the reply with what customers get now.")])];
  }

  // ---- 1. What it answered
  const good = r => r.outcome === "pass" ? ["Passes", "tag good"] : r.outcome === "fail" ? ["Does not pass", "tag bad"] : ["No answer", "tag"];
  const reply = r => [make("p", "said-text", r.reply || "(no text)"), ...(r.problems.length ? [make("p", r.outcome === "fail" ? "wrong" : "note", happened(r, named))] : [])];
  const inside = r => r.trace.length ? [fold("What happened inside", make("ol", "trace", ...r.trace.map(e => event(e))))] : [];
  const tried = rows => make("ol", "attempts", ...rows.map(r => make("li", "", make("span", good(r)[1], good(r)[0]), make("div", "stack", ...reply(r), ...inside(r)))));
  function answered() {
    const first = data.replies[0], other = data.replies.find(r => r.attempt === data.passing), rest = data.replies.filter(r => r !== first && r !== other);
    const one = (name, r) => make("div", "", make("h3", "", name), ...reply(r), ...inside(r));
    return [other ? make("div", "versus", one("It does not pass", first), one("It passes", other)) : make("div", "stack", one("It does not pass", first), make("p", "note", data.of ? "No other time did it pass, so there is no good one to compare." : "It was not repeated, so there is no good one to compare.")),
      ...(rest.length ? [fold(rest.length > 1 ? `The other ${rest.length} replies` : "The other reply", tried(rest))] : [])];
  }

  // ---- 2. Whether it is correct
  function correct() {
    const all = [make("p", "note", "Answer before looking for the cause. Sometimes it is the test that fails.")], may = data.can || data.reads;
    const pick = make("div", "tabs answers", ...[["yes", "Yes"], ["no", "No"], ["unknown", "I do not know"]].map(([value, name]) => {
      const b = button(name, () => send("failure_answer", { correct: value }, `${name}. Saved.`, value === "no" ? "cause" : "correct")); b.setAttribute("aria-pressed", data.correct === value); return b;
    }));
    pick.setAttribute("role", "group"); pick.setAttribute("aria-label", "Is it correct for the customer?");
    if (may) all.push(pick); else all.push(make("p", "", data.correct ? { yes: "Somebody has said that it is.", no: "Somebody has said that it is not.", unknown: "Nobody knows yet." }[data.correct] : "Nobody has said it yet."),
      ...(data.closed ? [] : [make("p", "note", "Only Quality, the owner of the piece and whoever has the failure can answer.")]));
    if (data.correct === "yes") all.push(make("div", "notice", make("p", "", "Then the suspect is the test, not the card. Do not change the content.")), ...(data.test ? [make("div", "row", link("Correct the test", address(`/tests/${encodeURIComponent(data.test.id)}`, { experiment: data.experiment }), "button main"), link("Write a new question", address("/tests/new", { item: data.test.id }), "button"))] : [make("p", "note", "This test is not kept any more.")]));
    if (data.correct === "unknown" && !data.reader) {
      all.push(make("p", "", data.readers.length ? `Ask a person who speaks ${data.language}. ` : `Nobody else here reviews texts in ${data.language}. `, "Meanwhile the failure stays open", data.has?.mine ? " in your name." : data.has ? `, with ${data.has.name}.` : "."));
      if (data.can && data.readers.length) all.push(make("div", "row", button("Ask for a reading", () => send("failure_answer", { correct: "unknown", ask: true }, `${data.readers[0]} has been asked.`, "correct")), make("span", "note", `It goes to ${data.readers[0]}.`)));
    }
    return all;
  }

  // ---- 3. The cause
  function cause() {
    const all = [];
    if (data.can) {
      const now = chosen ?? data.cause?.id ?? data.proposed, set = make("fieldset", "causes", make("legend", "only-read", "Where it broke"));
      for (const c of data.causes) {
        const input = make("input"); input.type = "radio"; input.name = "cause"; input.value = c.id; input.checked = c.id === now;
        input.onchange = () => { chosen = c.id; const box = document.getElementById("cause").parentElement; box.replaceWith(section("cause", "Where do you think it broke?", ...cause())); main.querySelector(`input[value=${c.id}]`).focus(); };
        set.append(make("label", "check", input, c.name));
        if (c.id === now) {
          const [label, why] = written("why", c.against ? "Why you think so all the same" : "What you have seen, if you want to say it", c.id === data.cause?.id ? data.cause.why : ""), save = button("Save the cause", () => send("failure_cause", { cause: c.id, why: why.value }, "Saved.", "cause"), "main");
          const note = c.id === "missing" ? [make("p", "", "Search first whether it is in another topic. ", link("Search the content", address("/content", { words: data.asked })))] : NOTES[c.id] ? [make("p", "", NOTES[c.id])] : [];
          set.append(make("div", "stack from", ...(c.against ? [make("p", "", make("b", "", `${c.against}.`), " You can still choose it, with a reason.")] : []), ...note, label, make("div", "row", save, ...(c.id === "unknown" ? [] : [make("span", "note", c.to === "Quality" ? "It stays with Quality." : `It goes to ${c.to}.`)]))));
        }
      }
      all.push(set);
    } else all.push(make("p", "", data.cause ? `${data.cause.name}.${data.cause.why ? ` “${data.cause.why}”` : ""}` : "Nobody has said it yet."));
    all.push(make("p", "note", "Code proposes the part above and gives no percentage of confidence about the cause: you decide. The cause is only proved if, when it is fixed, the question improves with the same repetitions."));
    if (data.opened_draft) all.push(make("p", "", "To correct it there is a draft: ", link(data.opened_draft.title, address(`/drafts/${data.opened_draft.id}`)), `, ${DRAFT[data.opened_draft.state]}.`));
    const act = [...(data.can && data.draft ? [data.draft.new ? link("Write a new piece", address("/drafts/new"), "button") : button("Create a draft", () => send("failure_draft", {}, "Opening the draft."))] : [])];
    if (data.can && data.has?.mine && data.state === "assigned") {
      const [label, why] = written("return", "Why it is not yours"), form = make("div", "stack boxed", label, make("div", "row", button("Return it to Quality", () => send("failure_return", { why: why.value }, "Returned to Quality.", "cause"), "main"))), open = button("It is not mine", () => { form.hidden = !form.hidden; open.setAttribute("aria-expanded", !form.hidden); if (!form.hidden) why.focus(); });
      form.hidden = !typed.return; open.setAttribute("aria-expanded", !form.hidden); act.push(open);
      all.push(make("div", "row", ...act), form);
    } else if (act.length) all.push(make("div", "row", ...act));
    return all;
  }

  // ---- 4. The checks
  const price = n => `${many(n, "conversation")}, ${data.each ? dollars(data.each * n) : "price not known yet"}`;
  function outcome(kind) {     // the last result of a check, or how it goes
    const p = data.checks[kind].last;
    if (!p) return [];
    const list = p.replies.length ? [keep(`${kind}-replies`, fold("Read the replies", tried(p.replies)))] : [];
    if (p.running) {
      const bar = make("progress"); bar.max = p.times; bar.value = p.replies.length; bar.setAttribute("aria-label", "Conversations done");
      const stop = button("Stop", () => { stop.disabled = true; call("failure_stop", key).then(() => { stop.textContent = "Stopping…"; }, e => { stop.disabled = false; wrong.textContent = e.message; }); });
      if (p.stopping) { stop.disabled = true; stop.textContent = "Stopping…"; }
      return [make("p", "", `${p.replies.length} of ${p.times} done`), bar, ...(data.can ? [make("div", "row", stop)] : []), ...list];
    }
    const lead = kind === "text" ? [] : [make("p", "", make("b", "", `${p.pass} of ${p.of} pass`), p.lost ? `, ${p.lost} without an answer` : "", p.replies.length < p.times ? `. Stopped after ${p.replies.length} of ${p.times}` : "", ".")];
    return [...lead, ...(p.says ? [make("p", "", p.says)] : []), make("p", "note small", [`${p.by}, ${when(p.at)}`, p.model && `with ${p.model}`, p.release && `release ${p.release}`, p.cost && `${dollars(p.cost)}`].filter(Boolean).join(", ") + "."), ...list];
  }
  const keep = (id, d) => { d.dataset.key = id; d.open = !!main.querySelector(`details[data-key="${id}"][open]`); return d; };
  function ask(kind, name, n, cls = "") {
    const why = data.checks[kind].why_not, b = button(name, () => send("failure_probe", { kind }, kind === "text" ? "Checked." : "Asking the assistant.", "doubt"), cls);
    const no = why || (kind !== "text" && !data.engine.ready ? `${data.engine.key || data.engine.model} is not set, so the model cannot be called.` : kind !== "text" && data.busy ? "Some tests are already running." : "");
    b.disabled = !!no;
    return [...(data.can ? [make("div", "row", b, make("span", "note", kind === "text" ? "Free" : price(n)))] : [make("p", "note", kind === "text" ? "Free" : price(n))]), ...(no ? [make("p", "note", no)] : [])];
  }
  function checks() {
    const rows = Object.entries(CHECKS).map(([kind, [name, tells]]) => make("div", "check-one", make("div", "stack tight", make("h3", "", name), make("p", "note", `${tells}.`)), make("div", "stack tight", ...(data.checks[kind].last?.running ? [] : ask(kind, data.checks[kind].last ? "Do it again" : kind === "text" ? "Check it" : "Repeat", data.times)), ...outcome(kind))));
    parts.checks.replaceChildren(make("p", "note", `The same question, with the model that failed, ${data.engine.model}. Each check changes one thing only.`), ...rows);
    if (parts.end.childNodes.length) end();
  }

  // ---- How it ends
  function end() {
    const all = [];
    if (data.closed) return void parts.end.replaceChildren(make("p", "note", "It is closed. If the question fails again, another failure is opened."));
    all.push(make("p", "", data.passed ? `It passed the first time in experiment ${data.passed}, with what customers get. Repeat it on purpose: if it passes ${data.times} of ${data.times}, the failure closes by itself.`
      : `It closes by itself when, in a later experiment on what customers get, it passes the first time, and ${data.times} of ${data.times} when it is repeated on purpose.`));
    if (data.passed && !data.checks.confirm.last?.running) all.push(...ask("confirm", "Confirm that it is solved", data.times, "main"));
    all.push(...outcome("confirm"));
    if (data.can) {
      const [label, why] = written("close", "Why it is closed"), form = make("div", "stack boxed", label, make("div", "row", button("Close it", () => send("failure_close", { why: why.value }, "Closed.", "end"), "main"))), open = button("Close it by hand", () => { form.hidden = !form.hidden; open.setAttribute("aria-expanded", !form.hidden); if (!form.hidden) why.focus(); }, "plain");
      form.hidden = !typed.close && !(parts.end.querySelector(".boxed") && !parts.end.querySelector(".boxed").hidden); open.setAttribute("aria-expanded", !form.hidden); all.push(make("div", "row", open), form);
    }
    const inForm = parts.end.contains(document.activeElement) && document.activeElement.matches("textarea");      // not under the hands of whoever is writing
    if (!inForm) parts.end.replaceChildren(...all);
  }

  // ---- What can be checked, at the side
  function about() {
    const f = data.facts, card = f.card, h = make("h2", "", "What can be checked");
    const opened = f.opened.length ? f.opened.map(t => t.name).join(", ") : "None", yes = (ok, a, b) => make("span", `tag ${ok ? "good" : "bad"}`, ok ? a : b);
    const rows = [["Topic opened", make("p", "", opened), ...(f.right === null ? [make("p", "note", "This test does not say which topic should open.")] : [yes(f.right, "The expected one", "Not the expected one"), ...(f.right ? [] : [make("p", "note", `Expected: ${f.expected.name}`)])])],
      ["Card delivered", ...(f.delivered === null ? [make("p", "note", "This test is not about a card that a topic gives.")] : [yes(f.delivered, "Yes", "No"), make("p", "note", f.delivered ? "It was in what the topic gave." : "It was not in what the topics gave.")])],
      ["Country", data.market || "Not known"], ["Language", data.language],
      ["The test looks for", ...(f.looks?.length ? f.looks.map(([name, values]) => make("p", "", make("span", "note", `${name}: `), values.join(", "))) : [make("p", "note", f.looks ? "Only which topic opens, not what is said." : "It is not known.")]), ...(f.changed ? [make("p", "note", "The test has changed since this run.")] : [])]];
    const text = card ? [make("h3", "", link(card.name, address(`/content/${card.kind}/${encodeURIComponent(card.id)}`, { market: Object.keys(data.names.markets).find(k => data.names.markets[k] === data.market) }))), make("p", "said-text", card.text || "It has no text of its own."),
      make("p", "note", !card.there ? `It does not exist in ${data.market}.` : card.own ? `What ${data.market} has of its own.` : data.market ? "The common text: this country has none of its own." : "")] : [make("p", "note", f.lost ? "The card that it needs is not in this content." : "Nobody has written the answer: the assistant has to say that it does not know.")];
    side.replaceChildren(make("section", "stack boxed", h, facts(rows)), make("section", "stack boxed", make("h2", "", "The card"), ...text, ...(f.published ? [make("p", "note", "The content that ran is no longer there. This is what customers get now.")] : [])));
  }
  function history() {
    return make("section", "panel", fold(`What has been done with it (${data.done.length})`, table(["What", "Who", "When"], data.done.map(d => [[capital(d.what), ...(d.detail || d.why ? [make("span", "note block", [d.detail && `${d.detail}.`, d.why && `“${d.why}”`].filter(Boolean).join(" "))] : [])], d.by, when(d.at)]))));
  }

  paint(); follow();
}
