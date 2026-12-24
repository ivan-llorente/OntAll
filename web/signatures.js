// The second signature of what nobody may do alone: /signatures is what waits for this person, and /signatures/<id> one of them.
// What code has checked and what nobody has are apart, and the opinion of whoever asks only arrives after saying what proves it. The server decides everything.
import { make } from "./frame.js";
import { alarm } from "./cases-reply.js";
import { button, facts, link, table } from "./parts.js";

const EVERY = 10000;      // ms between two looks

const left = seconds => seconds <= 0 ? "Its time has passed" : seconds < 60 ? "Less than a minute" : `${Math.ceil(seconds / 60)} minute${Math.ceil(seconds / 60) === 1 ? "" : "s"}`;
const until = end => (end - Date.now()) / 1000;

export async function show(box, desk, id) { return id ? one(box, desk, Number(id)) : list(box, desk); }

// ---- Those that wait
async function list(box, desk) {
  const { call, address, alive, say } = desk, rows = make("div", "stack wide"), lost = alarm(); let was = "";
  function paint(got) {
    const text = JSON.stringify(got.signatures.map(({ seconds, ...x }) => [x, left(seconds)]).concat(got.quick)); if (text === was) return; if (was) say("The list has changed."); was = text;
    const at = rows.contains(document.activeElement) ? document.activeElement.getAttribute("href") : null;
    rows.replaceChildren(got.signatures.length ? table(["What it is", "Country", "Who asks for it", "Time left"], got.signatures.map(s => [
      [link(s.customer ? `${s.name}, ${s.customer}` : s.name, address(`/signatures/${s.id}`)), make("span", "note", `${s.number}, ${s.team}`)], s.country, s.by, make("span", s.seconds < 300 ? "tag bad" : "", left(s.seconds))]), "attended")
      : make("div", "empty", make("h2", "", "Nothing waits for your signature"), make("p", "", "An action that nobody may do alone appears here when somebody asks for its second signature. You do not see those of a case in which you have taken part.")),
      ...got.quick.map(q => make("p", "notice", q.says)));
    if (at) rows.querySelector(`a[href="${CSS.escape(at)}"]`)?.focus({ preventScroll: true });
  }
  async function look() {
    if (!alive()) return;
    if (!document.hidden) try { const got = await call("second_list"); if (alive()) { paint(got); lost.textContent = ""; } } catch (e) { if (alive()) lost.textContent = `This is not up to date. ${e.message}`; }
    setTimeout(look, EVERY);
  }
  paint(await call("second_list")); setTimeout(look, EVERY);
  box.append(make("div", "head", make("div", "", make("h1", "", "Second signatures"), make("p", "note", "What one person may not do alone on a customer's data. Nothing runs until somebody else signs."))), lost, rows);
}

// ---- One of them
async function one(box, desk, id) {
  const { call, address, alive, say } = desk;
  let data = await call("second_get", { id }), end = 0, typed = "";
  const page = make("div", "stack wide"), time = make("span"), told = make("p", "note told"); told.setAttribute("role", "status");
  const tick = () => { time.textContent = data.expires ? until(end) > 0 ? `It expires in ${left(until(end)).toLowerCase()}.` : "Its time has passed." : ""; };

  function paint(focus) {
    end = Date.now() + (data.seconds ?? 0) * 1000; tick();
    const crumbs = make("nav", "crumbs", link("Second signatures", address("/signatures"))), h1 = make("h1", "", `${data.name}, ${data.customer}`); crumbs.setAttribute("aria-label", "Where you are"); h1.tabIndex = -1;
    const top = [crumbs, make("div", "head", make("div", "", h1, make("p", "note", `${data.country}. ${data.by} asks for it. `, time), make("p", "note", `Case ${data.number}, ${data.team}`)))];
    const block = (name, ...inside) => make("section", "panel", make("h2", "", name), ...inside);
    page.replaceChildren(...top, ...(data.ended ? [make("div", `notice ${data.state === "signed" ? "good" : ""}`, make("p", "", data.ended), link("See the others", address("/signatures")))] : []), told,
      ...(data.changes.length ? [block("What will change", make("ul", "", ...data.changes.map(x => make("li", "", x))), ...(data.values.length ? [make("p", "note", data.values.join(". "))] : []))] : []),
      make("div", "pair",
        block("In favour", make("p", "note", "Only what code has checked."), data.facts.length ? make("ul", "rows", ...data.facts.map(f => make("li", "", f.text, make("p", "note", [f.origin, f.at].filter(Boolean).join(", "))))) : make("p", "", "Nothing has been checked.")),
        block("Against, or not checked", data.against.length ? make("ul", "rows", ...data.against.map(x => make("li", "", `${x.text}${x.quote ? ":" : "."}`, ...(x.quote ? [make("p", "quote small", x.quote)] : [])))) : make("p", "", "Nothing was found against it. That does not mean that everything is right."))),
      ...(data.state === "asked" ? [deciding()] : opinion()));
    if (focus) (page.querySelector(focus) ?? h1).focus();
  }

  const opinion = () => data.opinion ? [make("section", "panel", (() => { const h = make("h2", "", `What ${data.by} says`); h.tabIndex = -1; h.id = "opinion"; return h; })(), facts([["Why", data.opinion.reason], ["What proves it", make("ul", "", ...data.opinion.proof.map(x => make("li", "", x)))], ...data.opinion.wrote.map(x => [x.what, x.text]),
    ...(data.opinion.answers.length ? [["Asked for more proof, they answered", make("div", "stack", ...data.opinion.answers.map(x => make("p", "", x)))]] : [])]))] : [];

  function deciding() {
    const wrong = alarm(), asked = make("div", "stack"), short = data.by.split(" ")[0];
    const radios = data.options.map(o => { const r = make("input"); r.type = "radio"; r.name = "answer"; r.value = o.id; r.checked = data.answer === o.id; r.onchange = () => answer(o.id); return make("label", "check", r, make("span", "", o.text)); });
    const busy = on => node.querySelectorAll("button,input").forEach(x => { x.disabled = on; });
    async function answer(value) {
      busy(true); wrong.textContent = "";
      try { const first = !data.answer; data = await call("second_answer", { id, answer: value }); if (!alive()) return; paint(`[name=answer][value="${CSS.escape(value)}"]`); say(first ? `You can read now what ${short} says.` : "Your answer is noted."); } catch (e) { await failed(e); }
    }
    async function failed(e) {
      if (!alive()) return; busy(false); sign.disabled = !can();
      if (e.status === 409) { try { data = await call("second_get", { id }); paint("h1"); } catch { /* the first reason is the one that matters */ } if (data.ended) say(e.message); else told.textContent = e.message; return; }
      wrong.textContent = e.message; node.querySelector(`[name="${e.field}"]`)?.focus();
    }
    const send = async given => { busy(true); wrong.textContent = ""; try { const done = await call("second_decide", { id, ...given }); if (!alive()) return; data = await call("second_get", { id }); paint("h1"); told.textContent = done.says; } catch (e) { await failed(e); } };
    /** What is written to whoever asks: which proof is missing, or why it is refused */
    const writing = (name, how, label) => {
      const b = button(name, () => {
        const note = make("textarea"); note.name = "note"; note.rows = 3; note.maxLength = 500; note.value = typed; note.oninput = () => { typed = note.value; };
        asked.replaceChildren(make("div", "boxed stack", make("label", "field", label, note), make("div", "row", button(name, () => send({ how, note: note.value })), button("Cancel", () => { asked.replaceChildren(); b.focus(); }, "plain")))); note.focus();
      }); b.disabled = !data.answer; return b;
    };
    const can = () => Boolean(data.answer) && data.answer !== "nothing", sign = button("Sign it", () => send({ how: "sign" })); sign.disabled = !can();
    const why = make("p", "note", !data.answer ? "Answer first what proof supports it." : can() ? "When you sign, the gate checks everything again. If anything of the customer's has changed, the request expires." : "You have said that no proof is sufficient, so you cannot sign it."); why.id = "why"; sign.setAttribute("aria-describedby", "why");
    const node = make("section", "panel decide", make("h2", "", "Your decision"), ...data.asked.map(x => make("p", "note", `More proof was asked for: “${x}”`)), ...(data.replied && !data.answer ? [make("p", "note", `${short} has answered. You will see it after yours.`)] : []),
      make("fieldset", "", make("legend", "", "What proof supports it?"), ...radios), ...(data.opinion ? opinion() : [make("p", "note", `${short}'s opinion will be seen after you answer.`)]), make("div", "row ways", sign, writing("Ask for more proof", "more", "Which proof is missing"), writing("Refuse", "refuse", "Why you refuse it")), why, asked, wrong);
    return node;
  }

  async function look() {      // whether it still waits. It is only painted again if it does not, so nobody loses what they were doing
    if (!alive()) return;
    tick(); if (!document.hidden) try { const got = await call("second_get", { id }); if (alive() && got.state !== data.state) { data = got; paint(); say(data.ended ?? "It waits for a signature again."); } } catch { /* the next time */ }
    setTimeout(look, EVERY);
  }
  paint(); setTimeout(look, EVERY);
  document.title = `${data.name}, ${desk.companyName}`;
  box.append(page);
}
