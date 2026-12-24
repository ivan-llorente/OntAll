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
    const node = fold("", ...(b.stopped ? [make("p", "", make("span", "tag bad", "Stopped: do not use it with customers"))] : []), ...(b.internal ? [make("p", "", make("span", "tag secret", "Do not tell the customer"))] : []), ...(b.steps ? [make("ol", "", ...b.steps.map(x => make("li", "", x)))] : [make("p", "", b.text)]), ...("since" in b ? [make("p", "", make("span", "tag wait", b.since === null ? "It does not exist any more" : "It has changed since"), ...(b.since === null ? [] : [` Now it says: ${b.since}`]))] : []), ...(b.never ? [make("p", "", `Never promise: ${[b.never].flat().join("; ")}`)] : []), ...(own ? [] : [link(`Open the ${sort(b.kind).toLowerCase()}`, address(`/content/${b.kind}/${encodeURIComponent(b.card)}`))]));
    node.querySelector("summary").append(make("span", "", `[${b.n}] ${own ? "" : `${sort(b.kind)} `}${own ? title : `«${b.name}»${title.slice(b.name.length)}`}${b.stopped ? " (stopped)" : ""}${"since" in b ? " (changed since)" : ""}`)); node.dataset.n = b.n; if (b.internal) node.classList.add("internal"); return node;
  }

  function option(x) {
    const [tag, name] = x.rule === "stopped" ? ["bad", "Stopped"] : TAG[x.result] || ["good", "Allowed"];
    const head = [make("div", "row", make("b", "", x.name), make("span", `tag ${tag}`, name)), ...(x.rule === "stopped" ? [] : [make("p", "", x.says.replace(/^(Allowed|Blocked)\. (?=.)/, ""))]), ...(x.why ? [make("p", "note", x.why)] : []), ...(x.policy ? [link("See the policy", address(`/content/policy/${encodeURIComponent(x.policy.card)}`))] : [])];
    if (!x.chat && !x.phone && !x.sign && !x.prove) return make("li", "stack tight", ...head, ...(x.may_ask ? [opener("Ask for authorisation", asking(x))] : []));
    return make("li", "stack tight", ...head, ...(x.prove ? [proving(x)] : []), ...(x.chat || x.phone ? [opener("Prepare the change", preparing(x))] : []), ...(x.sign ? [opener("Ask for the second signature", signing(x))] : []));
  }

  /** The data that an action needs, and how to read them */
  function data_(x, values = {}) {
    const inputs = x.fields.map(f => { const i = make("input"); i.name = f.name; if (f.number) { i.type = "number"; i.min = 0; i.step = "any"; } else i.maxLength = 1000; i.value = values[f.name] ?? ""; return [f, i]; });
    return { inputs, labels: inputs.map(([f, i]) => make("label", "field", f.label + (f.money ? ", in euros" : ""), i)), read: () => Object.fromEntries(inputs.map(([f, i]) => [f.name, f.number ? (i.value === "" ? null : Number(i.value)) : i.value])) };
  }
  /** Why it should be done although the policy says no, and the button that asks for it */
  function reasoned(x, read, wrong, node) {
    const reason = make("textarea"); reason.name = "reason"; reason.rows = 2; reason.maxLength = 500;
    const go = sender("Ask for authorisation", async () => update(await ask("exception_ask", { action: x.action, target: x.target, parameters: read(), reason: reason.value }), "It is asked for. A supervisor has to decide."), wrong, node);
    return { fields: [make("label", "field", "Why it should be done", reason), make("p", "note", "Another person decides. If they authorise it, it counts for an hour, once, and only for exactly this.")], go };
  }
  const asking = (x, values) => leave => {
    const wrong = alarm(), given = data_(x, values), r = reasoned(x, given.read, wrong, () => node), node = make("div", "boxed stack", ...given.labels, ...r.fields, make("div", "row", r.go, button("Cancel", leave, "plain")), wrong); return node;
  };

  // ---- What nobody may do alone
  /** Why, what proves it and the button that asks for the second signature. `given`: what is asked for */
  function second(proofs, given, wrong, node, says) {
    const reason = make("textarea"); reason.name = "reason"; reason.rows = 2; reason.maxLength = 500;
    const all = proofs.map(f => { const c = make("input"); c.type = "checkbox"; c.name = "proof"; c.value = f.id; return make("label", "check", c, make("span", "", `${f.text}. `, make("span", "note", [f.origin, f.at].filter(Boolean).join(", ")))); }), proof = make("fieldset", "", make("legend", "", "What proves it?"), ...all);
    const go = sender("Ask for the second signature", async () => update(await ask("second_ask", { ...given(), reason: reason.value, proof: [...proof.querySelectorAll("input:checked")].map(c => c.value) }), "It is asked for. Until somebody else signs, nothing runs."), wrong, node);
    return { fields: [make("label", "field", "Why it should be done", reason), proof, make("p", "note", says ?? "Until somebody else signs, nothing runs. They see what you write only after saying themselves what proves it.")], go };
  }
  const signing = x => leave => {
    const wrong = alarm(), given = data_(x), [phone, label] = box("phone", "The customer has confirmed by phone");
    const s = second(x.proofs, () => ({ action: x.action, target: x.target, parameters: given.read(), phone: phone.checked }), wrong, () => node), node = make("div", "boxed stack", ...given.labels, label, ...s.fields, make("div", "row", s.go, button("Cancel", leave, "plain")), wrong); return node;
  };
  const lacking = (a, proofs) => leave => { const wrong = alarm(), s = second(proofs, () => ({ prepared: a.id }), wrong, () => node), node = make("div", "boxed stack", ...s.fields, make("div", "row", s.go, button("Cancel", leave, "plain")), wrong); return node; };
  function proving(x) {
    const wrong = alarm(), go = sender("Ask them to prove who they are", async () => update(await ask("case_prepare", { action: x.action, target: x.target }), "The customer has the question in the chat."), wrong, () => node), node = make("div", "stack", go, wrong); return node;
  }
  const answering = r => leave => {
    const wrong = alarm(), text = make("textarea"); text.name = "text"; text.rows = 3; text.maxLength = 500;
    const all = r.proofs.map(f => { const c = make("input"); c.type = "checkbox"; c.name = "proof"; c.value = f.id; c.checked = r.proof.includes(f.id); return make("label", "check", c, make("span", "", f.text)); }), proof = make("fieldset", "", make("legend", "", "What proves it?"), ...all);
    const go = sender("Send it", async () => update(await ask("second_reply", { id: r.id, text: text.value, proof: [...proof.querySelectorAll("input:checked")].map(c => c.value) }), "It is sent. The time goes on."), wrong, () => node), node = make("div", "boxed stack", make("label", "field", "Your answer", text), proof, make("div", "row", go, button("Cancel", leave, "plain")), wrong); return node;
  };

  /** `values`: those that were authorised, which cannot be others */
  function preparing(x, values) {
    return leave => {
      const [phone, label] = box("phone", "The customer has confirmed by phone"), wrong = alarm(), given = data_(x, values), may = make("div", "stack");
      if (values) given.inputs.forEach(([, i]) => { i.readOnly = true; });
      if (!x.chat) phone.checked = phone.disabled = true;
      const go = sender("", async () => {
        may.replaceChildren(); let got;
        try { got = await ask("case_prepare", { action: x.action, target: x.target, parameters: given.read(), phone: phone.checked }); } catch (e) {
          if (e.now?.proofs) { const s = second(e.now.proofs, () => ({ action: x.action, target: x.target, parameters: given.read(), phone: true }), wrong, () => node); may.replaceChildren(...s.fields, s.go); }
          if (e.now?.may_ask) { const r = reasoned(x, given.read, wrong, () => node); may.replaceChildren(...r.fields, r.go); }
          throw e;
        }
        update(got, phone.checked ? "It is written down that they confirmed it by telephone." : "The customer has the card to confirm it.");
      }, wrong, () => node), words = make("p", "note");
      const say_ = () => { go.textContent = phone.checked ? "Do it now" : "Prepare the change"; words.textContent = phone.checked ? "It is done as soon as you press. It is noted that you say that they confirmed it." : "The customer gets a card in the chat. Nothing changes until they confirm it."; };
      phone.onchange = say_; say_();
      const node = make("div", "boxed stack", ...given.labels, ...(x.phone ? [label] : []), words, make("div", "row", go, button("Cancel", leave, "plain")), wrong, may); return node;
    };
  }

  // ---- What was asked of a supervisor
  const HOW = { asked: "wait", authorised: "good", another: "wait", refused: "bad" }, SIGNED = { asked: "wait", more: "wait", signed: "good", refused: "bad", expired: "bad" }, asked = make("div", "stack"), able = make("div", "stack");
  let shown = "";
  const now = data => JSON.stringify([data.exceptions, data.seconds, data.prepared, data.lacks, data.can.map(x => [x.sign, x.prove, x.result])]);
  function exceptions(data) {
    const one = r => {
      const x = data.can.find(o => o.action === r.action && o.target === r.target);
      return make("li", "stack tight", make("div", "row", make("b", "", r.name), make("span", `tag ${HOW[r.state] ?? ""}`, r.state_says)), make("p", "", r.values), make("p", "", r.says), ...(r.note ? [make("p", "quote small", r.note)] : []),
        ...(data.acts && x && (r.chat || r.phone) ? [opener("Prepare it", preparing({ ...x, chat: r.chat, phone: r.phone, fields: r.fields }, r.parameters), "main")] : []),
        ...(data.acts && x && r.other ? [opener("Ask for that", asking({ ...x, fields: r.fields }, r.other))] : []));
    };
    const signature = r => make("li", "stack tight", make("div", "row", make("b", "", r.name), make("span", `tag ${SIGNED[r.state] ?? ""}`, r.state_says)), make("p", "", r.says), ...(r.why ? [make("p", "quote small", r.why)] : []), ...(r.asks ? [make("p", "quote small", r.asks)] : []),
      ...(data.acts && r.asks ? [opener("Answer", answering(r), "main")] : []));
    shown = now(data);
    asked.replaceChildren(...(data.prepared.length ? [make("ul", "rows", ...data.prepared.map(a => make("li", "stack tight", make("p", "", `${a.says} ${a.state_says}`), ...(data.acts && data.lacks[a.id] ? [opener("Ask for the second signature", lacking(a, data.lacks[a.id]), "main")] : []))))] : []),
      ...(data.seconds.length ? [make("h3", "", "Second signatures"), make("ul", "rows", ...data.seconds.map(signature))] : []), ...(data.exceptions.length ? [make("h3", "", "What you have asked a supervisor"), make("ul", "rows", ...data.exceptions.map(one))] : []));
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
  /** Whether a supervisor has decided something. It waits while a form is open in it, so nobody loses what they were writing */
  const news = data => { if (now(data) === shown || [asked, able].some(x => x.querySelector("input,textarea"))) return false; exceptions(data); actions(data); return true; };
  function actions(data) {
    const own = data.can.filter(x => x.about), rest = data.can.filter(x => !x.about), first = own.length ? own : rest, things = [...new Set(rest.map(x => x.thing))];
    const none = data.known ? data.acts || data.can.length ? "There is no action on what they have." : data.stop : "It is not known who writes, so nothing can be done in anybody's name.";
    able.replaceChildren(...(first.length && data.acts ? [...(own.length ? [make("ul", "rows", ...own.map(option))] : []), ...things.map(t => fold(t, make("ul", "rows", ...rest.filter(x => x.thing === t).map(option))))] : [make("p", "note", none)]));
  }
  return { news, paint(data) {
    exceptions(data); actions(data);
    const done = make("p", "note", told); done.setAttribute("role", "status");
    return [
      make("section", "panel", make("h2", "", data.complaint ? "What applied that day" : "What it is based on"), ...(data.basis.length ? data.basis.map(based) : [make("p", "note", "The chat used no piece in this conversation.")])),
      make("section", "panel", make("h2", "", "What you can do"), asked, able,
        ...(data.services.length ? [fold("What else the team has", make("ul", "rows", ...data.services.map(s => make("li", "stack tight", make("b", "", s.name), make("p", "", s.text), ...(s.hours ? [make("p", "note", s.hours)] : []), ...(s.phone ? [make("p", "note", s.phone)] : [])))))] : [])),
      make("section", "panel", make("h2", "", "Something is wrong here"), fault(data), done, ...(data.reports.length ? [reports(data.reports)] : [])),
      ...(data.acts && !data.complaint ? [make("section", "panel", make("h2", "", "How it ends"), ending(data))] : [])];
  } };
}
