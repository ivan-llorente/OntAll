// What a person will take, as the customer sees it before and after sending it, and the form of a complaint. The texts are those of the company's cards, and nothing is decided here.
import { make } from "./dom.js";

/** `on`: what the customer's page lends: its texts, its language and how to call the server. */
export function people(on) {
  const { t, named, live, call, add, tell, button, down, whom, watch, back } = on, shown = new Map();     // the requests on the screen that have not been sent
  const capital = x => x.charAt(0).toLocaleUpperCase(on.language()) + x.slice(1);
  const called = to => { try { return capital(new Intl.DisplayNames(on.language(), { type: "language" }).of(to)); } catch { return t("language_name"); } };
  const date = (iso, zone = "UTC") => new Intl.DateTimeFormat(on.language(), { dateStyle: "long", timeZone: zone }).format(new Date(iso));
  const line = write => live(make("p"), e => { e.textContent = write(); e.hidden = !e.textContent; });

  function moment(iso, zone, with_day) {     // without a zone, that of the browser
    const at = new Date(iso), show = options => new Intl.DateTimeFormat(on.language(), { ...options, timeZone: zone }).format(at);
    return { day: with_day ? show({ weekday: "long", day: "numeric", month: "long" }) : "", time: show({ timeStyle: "short" }) };
  }
  /** Whether there are people, in the time of the country of the contract, and in that of the browser if it is another one. */
  function hours(w, team) {
    if (w.open === null) return team?.hours ? t("hours", { hours: team.hours }) : "";
    if (w.always) return t("hours", { hours: t("all_day") });
    const iso = w.until ?? w.opens, there = moment(iso, w.zone, true), here = moment(iso, undefined, true);
    const near = w.opens && w.days < 2 ? `${new Intl.RelativeTimeFormat(on.language(), { numeric: "auto" }).format(w.days, "day")}, ` : "";
    const other = here.time !== there.time || here.day !== there.day ? t("your_time", { time: w.open && here.day === there.day ? here.time : `${here.day}, ${here.time}` }) : "";
    return [w.open ? t("open_now", { time: there.time }) : t("opens", { day: `${near}${there.day}`, time: there.time }), t("local_time", { market: on.country() }), other].filter(Boolean).join(" ");
  }

  function ways(r) {     // in which language, when the team does not speak that of the customer
    const all = r.languages.map(to => {
      const input = make("input"); input.type = "radio"; input.name = `ways-${r.id}`; input.value = to; input.required = true;
      return make("label", "check", input, live(make("span"), e => { e.textContent = to === "translation" ? t("translated", { language: called(r.language) }) : called(to); }));
    });
    return make("fieldset", "", live(make("legend"), e => { e.textContent = t("how_write", { language: called(r.language) }); }), ...all);
  }

  function pass(r) {     // what the team will receive. What they want can be written again
    const own = make("textarea"), wants = make("dd", "said-text", r.about.wants), facts = make("dl", "facts"), field = make("label", "field", named(make("span"), "you_want"), own);
    own.value = r.about.wants; own.maxLength = 4000; own.rows = 3; field.hidden = true;
    const change = named(button(() => { field.hidden = false; change.remove(); wants.previousSibling.remove(); wants.remove(); own.focus(); down(); }), "change");
    if (r.about.thing) facts.append(named(make("dt"), "about"), make("dd", "", r.about.thing));
    facts.append(named(make("dt"), "you_want"), wants);
    const told = r.about.explained ? [make("details", "fold", named(make("summary"), "explained"), make("p", "said-text", r.about.explained))] : [];
    return { node: make("div", "stack boxed", named(make("h3"), "pass_on"), facts, field, ...told), change, note: () => field.hidden ? undefined : own.value.trim() || undefined };
  }

  /** When they will be answered, in the time of the country of the contract. Nothing if it is not known */
  function before(by) { if (!by) return ""; const at = moment(by.at, by.zone, true); return `${t("answer_before", at)} ${t("local_time", { market: on.country() })}`; }

  /** The card of a request. If it was already sent, because it could not wait, only the language is asked. */
  function request(r, team) {
    const names = r.names, name = () => names[on.language()] ?? names.en;
    shown.get(r.id)?.remove(); shown.delete(r.id);
    if (r.sent && !r.languages) { const m = add("fixed", "assistant", line(() => [hours(r.when, team), t("sent", { number: r.number }), before(r.by)].filter(Boolean).join(" "))); return tell(m.lastChild.textContent, on.language()); }
    const error = make("p", "wrong"), go = named(make("button", "main"), r.sent ? "send" : "send_request"), what = r.sent ? null : pass(r);
    const form = make("form", "stack", ...(r.sent ? [line(() => [t("sent", { number: r.number }), before(r.by)].filter(Boolean).join(" "))] : [line(() => t("by_person", { department: name() }))]), line(() => hours(r.when, team)),
      ...(r.languages ? [ways(r)] : []), ...(what ? [what.node] : []), error, make("div", "row", go, ...(what ? [what.change] : [])));
    error.setAttribute("role", "alert");
    const whole = add("fixed wide", "assistant", make("div", "change", form));
    if (!r.sent) shown.set(r.id, whole);
    form.onsubmit = async e => {
      e.preventDefault(); if (go.disabled) return;
      go.disabled = true; error.textContent = "";
      let done;
      try { done = await call("send", { request: r.id, answers: form.elements[`ways-${r.id}`]?.value ?? null, text: what?.note() }); } catch { error.textContent = t("failed"); go.disabled = false; return; }
      shown.delete(r.id); watch();
      const end = line(() => r.sent ? t("language_noted") : done.number ? [t("sent", { number: done.number }), before(done.by)].filter(Boolean).join(" ") : t("already", { department: done.team.names[on.language()] }));
      form.replaceChildren(end, ...(r.sent ? [] : [line(() => hours(r.when, team))])); tell(end.textContent, on.language()); down();
      if (done.contact) whom("contact"); else back();
    };
    tell(form.innerText, on.language()); down();
  }

  const promise = c => [line(() => t("complaint_review")), line(() => c.due ? t("complaint_by", { date: date(c.due) }) : t("complaint_no_date")),
    ...(c.next ? [line(() => [t("complaint_next", { body: c.next }), ...(c.until ? [t("complaint_until", { date: date(c.until) })] : [])].join(" "))] : [])];
  let writing = null;     // only one complaint at a time on the screen
  async function complain() {
    if (writing?.isConnected) { writing.scrollIntoView({ block: "nearest" }); return writing.querySelector("textarea").focus({ preventScroll: true }); }
    let c;
    try { c = await call("complaint"); } catch { add("", "assistant", named(make("span"), "failed")); return back(); }
    const text = make("textarea"), error = make("p", "wrong"), go = named(make("button", "main"), "send_complaint"), no = named(button(() => { whole.remove(); back(); }), "not_now");
    const form = make("form", "stack", named(make("h3"), "complain"), make("label", "field", named(make("span"), "what_happened"), text), ...(c.languages ? [ways({ ...c, id: "complaint" })] : []), ...promise(c), error, make("div", "row", go, no));
    text.value = c.text; text.maxLength = 4000; text.rows = 6; text.required = true; error.setAttribute("role", "alert");
    const whole = writing = add("fixed wide", "assistant", make("div", "change", form));
    form.onsubmit = async e => {     // what is sent is what they are reading, with nothing added or taken away
      e.preventDefault(); if (go.disabled || !text.value.trim()) return;
      go.disabled = text.readOnly = true; error.textContent = "";
      let r;
      try { r = await call("complain", { text: text.value, ...(c.languages ? { answers: form.elements["ways-complaint"].value } : {}) }); } catch { error.textContent = t("failed"); }
      if (r?.hidden) { text.value = r.hidden; error.textContent = t("hidden"); }     // they see how it is now, and send it again
      if (!r || r.hidden) { go.disabled = text.readOnly = false; return; }
      form.replaceWith(receipt(r)); writing = null; whole.querySelector("[tabindex]").focus(); down();
      watch();      // the team may write
    };
    down(); text.focus({ preventScroll: true });
  }
  // ---- How each complaint is, also those of another day. The team writes the answer, and it stays here
  const cards = new Map();     // number: {place, same, state}
  const said = m => [Object.assign(make("p", "said-text"), { textContent: m.text, lang: m.language }), ...(m.original ? [live(make("small"), e => { e.textContent = t("auto_translated"); }), make("details", "fold", named(make("summary"), "see_original"), Object.assign(make("p", "said-text"), { textContent: m.original, lang: m.written_in }))] : [])];
  function how(c) {
    const by = c.late ? [] : [line(() => c.due ? t("complaint_by", { date: date(c.due) }) : t("complaint_no_date"))];     // a day that has passed is not promised
    if (c.state === "answered") return [named(make("p", "strong"), "complaint_answered"), ...said(c.answer)];
    if (c.state === "waiting_customer") return [named(make("p", "strong"), "complaint_waiting"), ...(c.question ? said(c.question) : []), answering(c), ...by];
    return [named(make("p"), c.state === "looking" ? "complaint_looking" : "complaint_review"), ...by, ...promise(c).slice(2)];
  }
  function answering(c) {     // what they write here reaches the team, whatever the conversation in which they are now
    const own = make("textarea"), error = make("p", "wrong"), go = named(make("button", "main"), "send"), form = make("form", "stack", live(make("label", "field"), e => { e.replaceChildren(t("write"), own); }), error, make("div", "row", go));
    own.rows = 3; own.maxLength = 4000; own.required = true; error.setAttribute("role", "alert");
    form.onsubmit = async e => {
      e.preventDefault(); if (go.disabled || !own.value.trim()) return; go.disabled = true; error.textContent = "";
      try { status((await call("complaint_reply", { number: c.number, text: own.value })).complaints); cards.get(c.number)?.place.focus(); watch(); } catch { error.textContent = t("failed"); go.disabled = false; }
    };
    return form;
  }
  /** Those that there are now. Only what has changed is painted again, so nobody loses what they were writing */
  function status(all, first = false) {
    for (const c of [...all].reverse()) {
      const same = JSON.stringify([c.state, c.due, c.late, c.question, c.answer]), had = cards.get(c.number); if (had?.same === same) continue;
      if (!had) { const place = make("div", "stack"); place.tabIndex = -1; cards.set(c.number, { place, same, state: c.state }); if (first) add("fixed wide", "assistant", make("div", "change", kept(c, place))); } else had.same = same;
      const { place } = cards.get(c.number); place.replaceChildren(...how(c)); if (had && had.state !== c.state) { had.state = c.state; tell(`${c.number}. ${place.innerText}`, on.language()); }
    }
  }
  const kept = (c, place) => make("div", "stack", line(() => t("complaint_number", { number: c.number })), make("details", "fold", line2(() => date(c.at)), make("p", "said-text", c.text)), place);
  const line2 = write => live(make("summary"), e => { e.textContent = write(); });

  function receipt(r) {     // to keep: the number, the date and the words
    const title = line(() => t("complaint_number", { number: r.number })), when = line(() => date(r.at, Intl.DateTimeFormat().resolvedOptions().timeZone)), words = make("p", "said-text boxed", r.text), rest = promise(r).slice(1), copied = make("p", "note small");
    title.tabIndex = -1; copied.setAttribute("role", "status");
    const copy = named(button(async () => {
      try { await navigator.clipboard.writeText([title, when, words, ...rest].map(x => x.textContent).join("\n\n")); copied.textContent = t("copied"); } catch { getSelection().selectAllChildren(words); }     // without permission, at least it is selected
    }), "copy");
    const place = make("div", "stack"); place.tabIndex = -1; cards.set(r.number, { place, same: "", state: "received" }); place.replaceChildren(...rest);
    return make("div", "stack", title, when, words, place, make("div", "row", copy, copied));
  }
  return { request, hours, complain, status };
}
