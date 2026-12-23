// What can be done in a case: what the answer is based on, every action with what the gate says of it now, the faults and how the case ends.
import { make } from "./frame.js";
import { alarm } from "./cases-reply.js";
import { button, fold, link, sort } from "./parts.js";

const TAG = { denied: ["bad", "Blocked"], to_a_person: ["wait", "Another team"], needs_data: ["", "Needs a datum"] };

export function doing({ ask, update, address, reports, visit, say }) {
  /** A button that opens a form in its place, and gives the focus back when it is left */
  function opener(name, form, cls = "") {
    const place = make("div", "stack"), b = button(name, () => { place.replaceChildren(form(() => { place.replaceChildren(b); b.focus(); })); place.querySelector("input,select,textarea,button")?.focus(); }, cls);
    place.append(b); return place;
  }
  /** What sends a form: one press at a time, with its error below */
  function sender(name, work, wrong, node) {
    const b = button(name, async () => { b.disabled = true; wrong.textContent = ""; try { await work(); } catch (e) { b.disabled = false; wrong.textContent = e.message; node().querySelector(`[name="${e.field}"]`)?.focus(); } }, "main"); return b;
  }
  const box = (input, name) => { const c = make("input"); c.type = "checkbox"; if (input) c.name = input; return [c, make("label", "check", c, name)]; };

  function based(b) {
    const own = b.kind === "data", title = [b.name, b.version ? `version ${b.version}` : "", b.country].filter(Boolean).join(", ");
    const node = fold("", ...(b.stopped ? [make("p", "", make("span", "tag bad", "Stopped: do not use it with customers"))] : []), ...(b.internal ? [make("p", "", make("span", "tag secret", "Do not tell the customer"))] : []), ...(b.steps ? [make("ol", "", ...b.steps.map(x => make("li", "", x)))] : [make("p", "", b.text)]), ...(b.never ? [make("p", "", `Never promise: ${[b.never].flat().join("; ")}`)] : []), ...(own ? [] : [link(`Open the ${sort(b.kind).toLowerCase()}`, address(`/content/${b.kind}/${encodeURIComponent(b.card)}`))]));
    node.querySelector("summary").append(make("span", "", `[${b.n}] ${own ? "" : `${sort(b.kind)} `}${own ? title : `«${b.name}»${title.slice(b.name.length)}`}${b.stopped ? " (stopped)" : ""}`)); node.dataset.n = b.n; if (b.internal) node.classList.add("internal"); return node;
  }

  function option(x) {
    const [tag, name] = x.rule === "stopped" ? ["bad", "Stopped"] : TAG[x.result] || ["good", "Allowed"], wrong = alarm();
    const head = [make("div", "row", make("b", "", x.name), make("span", `tag ${tag}`, name)), ...(x.rule === "stopped" ? [] : [make("p", "", x.says.replace(/^(Allowed|Blocked)\. (?=.)/, ""))]), ...(x.why ? [make("p", "note", x.why)] : []), ...(x.policy ? [link("See the policy", address(`/content/policy/${encodeURIComponent(x.policy.card)}`))] : [])];
    if (!x.chat && !x.phone) return make("li", "stack tight", ...head);
    const form = leave => {
      const [phone, label] = box("phone", "The customer has confirmed by phone"), inputs = x.fields.map(f => { const i = make("input"); i.name = f.name; if (f.number) { i.type = "number"; i.min = 0; i.step = "any"; } else i.maxLength = 1000; return [f, i]; });
      if (!x.chat) phone.checked = phone.disabled = true;
      const go = sender("", async () => {
        const parameters = Object.fromEntries(inputs.map(([f, i]) => [f.name, f.number ? (i.value === "" ? null : Number(i.value)) : i.value]));
        update(await ask("case_prepare", { action: x.action, target: x.target, parameters, phone: phone.checked }), phone.checked ? "It is written down that they confirmed it by telephone." : "The customer has the card to confirm it.");
      }, wrong, () => node), words = make("p", "note");
      const say_ = () => { go.textContent = phone.checked ? "Do it now" : "Prepare the change"; words.textContent = phone.checked ? "It is done as soon as you press. It is noted that you say that they confirmed it." : "The customer gets a card in the chat. Nothing changes until they confirm it."; };
      phone.onchange = say_; say_();
      const node = make("div", "boxed stack", ...inputs.map(([f, i]) => make("label", "field", f.label + (f.money ? ", in euros" : ""), i)), ...(x.phone ? [label] : []), words, make("div", "row", go, button("Cancel", leave, "plain")), wrong); return node;
    };
    return make("li", "stack tight", ...head, opener("Prepare the change", form));
  }

  function fault(data) {
    const pieces = new Map([...data.basis.filter(b => b.kind !== "data"), ...data.can.filter(x => x.policy).map(x => x.policy), ...data.services.map(s => ({ ...s, kind: "service" }))].map(x => [`${x.kind}/${x.card}`, x]));
    return opener("Report a fault", leave => {
      const wrong = alarm(), which = make("select"), note = make("textarea"), [harm, label] = box("harm", "It can do harm now"); which.name = "card"; note.name = "note"; note.rows = 3; note.maxLength = 1000;
      which.append(...[...pieces].map(([k, x]) => { const o = make("option", "", `${sort(x.kind)} «${x.name}»${x.country ? `, ${x.country}` : ""}`); o.value = k; return o; }));
      const kinds = Object.entries(data.wrong).map(([k, name]) => { const r = make("input"); r.type = "radio"; r.name = "fault"; r.value = k; return make("label", "check", r, name); });
      const go = sender("Report it", async () => {
        const x = pieces.get(which.value), got = await ask("case_report", { kind: x.kind, card: x.card, fault: node.querySelector("[name=fault]:checked")?.value, note: note.value, harm: harm.checked });
        told = got.says; update(await ask("case_get"), got.says);
      }, wrong, () => node);
      const node = make("div", "boxed stack", make("label", "field", "About", which), make("fieldset", "", make("legend", "", "What is wrong"), ...kinds), make("label", "field", "Note", note), label, make("p", "note", "It also tells whoever is on call. It changes nothing for customers."), make("div", "row", go, button("Cancel", leave, "plain")), wrong); return node;
    });
  }

  function ending(data) {
    const HOW = [["solved", "Solved", "What was agreed with the customer", "The chat will know it if they come back."], ["passed", "Passed to another team", "What was done", "The other team reads it. Its case begins with everything that there is here."], ["for_customer", "Waiting for the customer", "What was agreed with the customer", "The case is still yours, and it opens again when they write."]];
    return opener("Close or leave the case", leave => {
      const wrong = alarm(), sentence = make("textarea"), to = make("select"), words = make("span"), note = make("p", "note"); sentence.name = "sentence"; sentence.rows = 3; sentence.maxLength = 500; to.name = "to";
      to.append(make("option", "", ""), ...data.teams.map(t => { const o = make("option", "", t.name); o.value = t.id; return o; }));
      const team = make("label", "field", "Which team", to), radios = HOW.map(([k, name]) => { const r = make("input"); r.type = "radio"; r.name = "how"; r.value = k; r.checked = k === "solved"; r.onchange = change; return make("label", "check", r, name); });
      const how = () => node.querySelector("[name=how]:checked").value;
      const go = sender("Save it", async () => {
        const got = await ask("case_close", { how: how(), sentence: sentence.value, ...(how() === "passed" ? { to: to.value } : {}) });
        if (got.closed) { await visit("/cases"); say(got.number ? `Passed. The new case is ${got.number}.` : "The case is closed."); } else update(await ask("case_get"), "The case waits for the customer.");
      }, wrong, () => node), node = make("div", "boxed stack", make("fieldset", "", make("legend", "", "How it is"), ...radios), team, make("label", "field", words, sentence), note, make("div", "row", go, button("Cancel", leave, "plain")), wrong);
      function change() { const [, , asked, says] = HOW.find(([k]) => k === how()); words.textContent = asked; note.textContent = says; team.hidden = how() !== "passed"; }
      change(); return node;
    });
  }

  let told = "";
  return { paint(data) {
    const own = data.can.filter(x => x.about), rest = data.can.filter(x => !x.about), first = own.length ? own : rest, things = [...new Set(rest.map(x => x.thing))], done = make("p", "note", told); done.setAttribute("role", "status");
    const none = data.known ? data.acts || data.can.length ? "There is no action on what they have." : data.stop : "It is not known who writes, so nothing can be done in anybody's name.";
    return [
      make("section", "panel", make("h2", "", "What it is based on"), ...(data.basis.length ? data.basis.map(based) : [make("p", "note", "The chat used no piece in this conversation.")])),
      make("section", "panel", make("h2", "", "What you can do"), ...(data.prepared.length ? [make("ul", "rows", ...data.prepared.map(a => make("li", "", `${a.says} ${a.state_says}`)))] : []),
        ...(first.length && data.acts ? [...(own.length ? [make("ul", "rows", ...own.map(option))] : []), ...things.map(t => fold(t, make("ul", "rows", ...rest.filter(x => x.thing === t).map(option))))] : [make("p", "note", none)]),
        ...(data.services.length ? [fold("What else the team has", make("ul", "rows", ...data.services.map(s => make("li", "stack tight", make("b", "", s.name), make("p", "", s.text), ...(s.hours ? [make("p", "note", s.hours)] : []), ...(s.phone ? [make("p", "note", s.phone)] : [])))))] : [])),
      make("section", "panel", make("h2", "", "Something is wrong here"), fault(data), done, ...(data.reports.length ? [reports(data.reports)] : [])),
      ...(data.acts ? [make("section", "panel", make("h2", "", "How it ends"), ending(data))] : [])];
  } };
}
