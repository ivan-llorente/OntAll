// The full check of a draft before it is signed: /drafts/<id>/check. All the tests, several times, with the draft and with what customers use.
// Here is what stops the signature, the reasons of whoever writes and, for Quality, the hints about the reserved questions.
import { and, button, link, many, noModel, table, when } from "./parts.js";

const WAIT = 1500;
const READS = { worse: ["Gets worse", "tag bad"], better: ["Improves", "tag good"], unclear: ["Not clear", "tag wait"], none: ["No result", "tag"] };
const about = n => n < 0.01 ? "less than $0.01" : `about $${n.toFixed(2)}`;

/** What came out on one side */
export const passes = x => !x.there ? "Not checked: its card is not there" : `${x.of ? `${x.pass} of ${x.of}` : "No answer"}${x.lost ? `, ${x.lost} without an answer` : ""}`;
/** A question and its marks. Of a reserved one, only that it is reserved */
export function question(make, r) {
  return [make("p", "", r.asked ?? "A reserved question"), make("div", "row", ...(r.where ? [make("span", "note", r.where)] : []), ...(r.critical !== null ? [make("span", "tag wait", r.critical ? `Critical: ${r.critical.toLowerCase()}` : "Critical")] : []), ...(r.reserved ? [make("span", "tag other", "Reserved")] : []))];
}
export const reads = (make, r) => make("span", READS[r.reads][1], READS[r.reads][0]);

export async function show(box, desk, id) {
  const { call, make, address, say, alive } = desk, one = Number(id);
  const trail = make("nav", "crumbs", link("Content", address("/content")), link("Drafts", address("/drafts")), link("The draft", address(`/drafts/${id}`))); trail.setAttribute("aria-label", "Where you are");
  const head = make("div", "head"), wrong = make("p", "wrong"), page = make("div", "stack wide"), typed = new Map();
  let data = await call("check_get", { id: one }), shown = false, timer = null, was = !!data.run;
  wrong.setAttribute("role", "alert");

  async function load() {
    clearTimeout(timer);
    try { const got = await call("check_get", { id: one, show: shown }); if (alive()) take(got); } catch (e) { wrong.textContent = e.message; if (alive() && was) timer = setTimeout(load, WAIT * 3); }
  }
  function take(got) {
    data = got; paint();
    if (was && !got.run) say(`The check has finished. ${got.heading}.`);
    was = !!got.run;
  }
  async function send(b, name, args, done) {
    b.disabled = true; wrong.textContent = "";
    try { const got = await call(name, { id: one, ...args }); if (!alive()) return; done?.(got); return got; }
    catch (e) { b.disabled = false; wrong.textContent = e.message; wrong.scrollIntoView({ block: "center" }); if (e.status === 409) load(); }
  }
  const field = (key, label, value, help) => {      // what somebody is typing is not lost when the page is painted again
    const input = make("textarea"); input.rows = 2; input.maxLength = 2000; input.id = `check-${key}`; input.value = typed.get(key) ?? value; input.oninput = () => typed.set(key, input.value);
    return [make("label", "field", label, input, ...(help ? [make("small", "", help)] : [])), input];
  };

  // ---- What to do now
  function running(run) {
    const bar = make("progress"), stop = button(run.stopping ? "Stopping…" : "Stop", () => { stop.textContent = "Stopping…"; send(stop, "check_stop", {}); });
    bar.max = run.planned || 1; bar.value = run.done; bar.setAttribute("aria-label", "Conversations done"); stop.disabled = run.stopping || !data.can; stop.id = "check-stop";
    return make("section", "panel boxed", make("div", "row", make("p", "", `${run.done} of ${many(run.planned, "conversation")} done.`), ...(data.can ? [make("div", "push", stop)] : [])), bar, make("p", "note", "A question that comes out different is asked more times on both sides, so the total can grow. You can leave this page: it goes on."));
  }
  function action() {
    const p = data.plan;
    if (data.problems.length) return [make("div", "notice bad", make("div", "stack", make("p", "", "It cannot be checked until this is put right:"), make("ul", "", ...data.problems.slice(0, 8).map(x => make("li", "", x)))))];
    if (!p) return [];
    if (!data.can) return [make("p", "note", "Only somebody who has written this draft can check it.")];
    const cost = !p.least ? "Everything is known already." : `Between ${p.least.toLocaleString("en-GB")} and ${many(p.most, "conversation")}, ${p.costs ? `${about(p.costs[0])} to ${about(p.costs[1])}` : "price not known yet"}.`;
    const go = button(data.experiments ? "Check it again" : "Check the draft", async () => { if (await send(go, "check_start", { revision: data.revision })) { was = true; say("Checking…"); load(); } }, "main");
    go.disabled = !data.engine.ready || data.busy; go.id = "check-go";
    return [make("section", "panel boxed", make("p", "", cost), make("p", "note", `It ignores what is stopped now. It asks ${many(data.questions, "question")}, ${data.repeat} ${data.repeat === 1 ? "time" : "times"} each version, and up to ${data.most} when one comes out different.${p.known ? ` ${many(p.known, "answer")} ${p.known === 1 ? "is" : "are"} known already.` : ""}`), make("div", "row", go),
      data.engine.ready ? make("p", "note", data.busy ? "Other tests are running now: wait until they finish." : `It calls ${data.engine.model} with your key and costs money. It reaches no customer.`) : noModel(data.engine))];
  }

  // ---- What came out
  function figures(f) {
    const metric = (n, text, cls = "") => make("div", cls, make("dt", "", text), make("dd", "", String(n)));
    return make("dl", "metrics", metric(f.better, f.better === 1 ? "improves" : "improve", "first"), metric(f.same, "same", "first"), metric(f.unclear, "not clear", "first"), metric(f.worse, f.worse === 1 ? "gets worse" : "get worse", "first"), ...(f.none ? [metric(f.none, "with nothing to compare")] : []), ...(f.lost ? [metric(`${f.lost} of ${f.asked}`, "answers without a result")] : []));
  }
  function accept(r) {
    if (r.does !== "reason") return [];
    if (!data.can) return r.reason ? [make("p", "", `${r.reason.by} accepts it: “${r.reason.text}”`)] : [];
    const [label, input] = field(`reason-${r.item}`, "Why you accept it", r.reason?.text ?? "", "Whoever signs reads it."), save = button(r.reason ? "Change the reason" : "Save the reason", () => send(save, "check_reason", { item: r.item, reason: input.value, show: shown }, got => { typed.delete(`reason-${r.item}`); take(got); say("Saved. Whoever signs will read it."); }));
    return [label, make("div", "row", save)];
  }
  function hint(r) {
    if (!data.hints || !r.reserved || !r.does || r.hidden) return [];
    const who = data.authors.length ? and(data.authors) : "whoever writes", warn = make("div"), [label, input] = field(`hint-${r.item}`, `Your hint for ${who}`, r.hint?.text ?? "", "Describe the problem without copying the question. If it has to be shown, it stops being reserved and another has to be added.");
    const go = button(`Send back to ${who} with a hint`, () => save(go));
    const save = (b, sure) => send(b, "hint_save", { item: r.item, text: input.value, ...(sure ? { sure } : {}) }, got => {
      if (!got.copies) { typed.delete(`hint-${r.item}`); take(got); return say(`Sent back to ${who}.`); }
      const yes = button("Send it, and stop reserving the question", () => save(yes, true)), no = button("Write it in another way", () => { warn.replaceChildren(); go.disabled = false; input.focus(); });
      warn.replaceChildren(make("div", "notice bad", make("div", "stack", make("p", "", `Your hint copies the question: “${got.copies}”.`), make("div", "row", no, yes)))); say("Your hint copies the question."); no.focus();
    });
    return [label, make("div", "row", go), warn];
  }
  function stops(title, note, rows) {
    return rows.length ? [make("section", "panel", make("h2", "", title), make("p", "note", note), make("ul", "rows", ...rows.map(r => make("li", "stack tight", ...question(make, r), make("p", "", `${passes(r.before)} with what customers use, ${passes(r.after)} with the draft.`), ...(r.hint ? [make("p", "", `Hint from ${r.hint.by}: “${r.hint.text}”`)] : []), ...accept(r), ...hint(r)))))] : [];
  }
  function reserved() {
    const { own, shown: seen, hidden } = data.reserved;
    if (own && !seen && data.experiments) { const b = button("Show reserved ones", () => { shown = true; load().then(() => say("The reserved questions are shown.")); }); b.id = "check-show"; return [make("div", "notice", make("p", "", "You write this draft and you may also read the reserved questions. If you look at them, you can write for them without wanting to. It is noted that you did."), b)]; }
    if (seen) return [make("p", "notice", "The reserved questions are shown, and it has been noted.")];
    return hidden ? [make("p", "note", "Some questions are reserved: you see how they come out, but not what they ask, so that nobody writes only to pass them.")] : [];
  }

  function paint() {
    const d = data, current = ["ok", "blocked", "reason"].includes(d.state), rows = d.rows, focus = page.contains(document.activeElement) ? document.activeElement.id : null;
    clearTimeout(timer); if (d.run) timer = setTimeout(load, WAIT);
    head.replaceChildren(make("div", "", make("h1", "", d.heading), make("p", "", d.title), make("p", "note", `${d.release ? `Release ${d.release}, not published, against ${d.against}, which customers ${d.state === "outdated" ? "used" : "use"}` : `Against release ${d.against}, which customers use`}. ${d.authors.length ? `Written by ${and(d.authors)}.` : "Written by the AI."}`)), link(d.ok && d.can ? "Go on to ask for a signature" : "Back to the draft", address(`/drafts/${id}`), "button"));
    const inside = [];
    if (d.run) inside.push(running(d.run));
    else {
      if (d.reason && !["blocked", "reason", "untested"].includes(d.state)) inside.push(make("p", d.state === "invalid" ? "notice bad" : "notice", d.reason));
      if (d.state === "not_needed") inside.push(make("p", "", "It is of low risk and it does not touch how things are found. It can be checked all the same."));
      if (d.state === "nothing") inside.push(make("p", "", "This company has no tests yet. ", link("Write a question", address("/tests/new"))));
      if (d.state === "unchanged") inside.push(make("p", "", "Change something in the draft, and check it here against what customers use."));
      if (d.state === "untested") inside.push(make("p", "", "Before a change is signed, all the tests are asked with it and with what customers use, to know that nothing gets worse anywhere."));
      inside.push(...action());
      if (d.figures) {
        inside.push(make("section", `panel${current ? "" : " old"}`, make("h2", "", current ? "How it comes out" : "How it came out"), figures(d.figures), make("p", "note", `${many(d.questions, "question")}, ${d.repeat} ${d.repeat === 1 ? "time" : "times"} each version, and up to ${d.most} when one comes out different. With ${d.model}, ${when(d.at)}${d.cost ? `, ${about(d.cost)}` : ""}.`)), ...reserved());
        if (current) inside.push(...stops("What blocks it", "Critical questions that get worse or are not clear. No reason is enough: try another wording.", rows.filter(r => r.does === "block")),
          ...stops("What needs a reason", "Try another wording, or say why you accept it. Whoever signs reads it.", rows.filter(r => r.does === "reason")));
        inside.push(make("section", `panel${current ? "" : " old"}`, make("h2", "", "What changes"), rows.length ? table(["Question", "Before", "After", "Result"], rows.map(r => [question(make, r), passes(r.before), passes(r.after), reads(make, r)]), "tests") : make("p", "", "Every question comes out the same on both sides."),
          ...(d.experiments?.every(Boolean) ? [make("p", "", link("Read all the replies, side by side", address(`/experiments/${d.experiments[1]}`, { against: d.experiments[0] })))] : [])));
      }
    }
    page.replaceChildren(...inside);
    if (focus) (document.getElementById(focus) ?? head.querySelector("a"))?.focus({ preventScroll: true });
  }
  paint(); box.append(trail, head, wrong, page);
}

/** What whoever signs has to know of it, for the review */
export function forSigner({ make, address }, c) {
  if (!c) return make("section", "panel", make("h2", "", "The full check"), make("p", "", "It was not done: this change does not need it."));
  const f = c.figures, verb = (n, one, several) => `${n} ${n === 1 ? one : several}`;
  return make("section", "panel", make("h2", "", "The full check"), make("p", "", `Of ${many(f.questions, "question")}, ${verb(f.better, "improves", "improve")}, ${verb(f.same, "comes out the same", "come out the same")}, ${verb(f.unclear, "is not clear", "are not clear")} and ${verb(f.worse, "gets worse", "get worse")}.`),
    ...(c.rows.length ? [make("ul", "rows", ...c.rows.map(r => make("li", "stack tight", ...question(make, r), make("p", "", `${passes(r.before)} today, ${passes(r.after)} with the change.`), make("p", r.reason ? "quote" : "note", r.reason ? `${r.reason.by} accepts it: “${r.reason.text}”` : "Nobody has said why it is accepted."))))] : []),
    make("p", "note", `Asked to ${c.model}, ${when(c.at)}, ${c.repeat} ${c.repeat === 1 ? "time" : "times"} each version, against release ${c.against}.`), ...(c.experiments.every(Boolean) ? [make("p", "", link("Read all the replies", address(`/experiments/${c.experiments[1]}`, { against: c.experiments[0] })))] : []));
}
