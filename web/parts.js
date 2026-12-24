// Pieces that several pages show the same way.
import { make } from "./frame.js";

export const words = x => String(x).replaceAll("_", " ").replaceAll("-", " ");
export const capital = x => x.charAt(0).toUpperCase() + x.slice(1);
export const sort = kind => kind === "document" ? "Words and fixed texts" : kind === "setting" ? "Settings" : kind === "autonomy" ? "Autonomy" : capital(words(kind));     // what a piece is
export const button = (text, work, cls = "") => { const b = make("button", cls, text); b.type = "button"; b.onclick = work; return b; };
export const fold = (title, ...inside) => make("details", "fold", make("summary", "", title), ...inside);

export function link(text, href, cls = "") { const a = make("a", cls, text); a.href = href; return a; }

/** A text in pieces, as the server compares two versions: the odd ones are what the other does not have. `tag`: ins, del or mark */
export function marked(all, tag) {
  const p = make("p", "said-text"); p.append(...all.map((t, n) => n % 2 ? make(tag, "", t) : t));
  if (!all.join("")) p.append(make("span", "note", "Nothing"));
  return p;
}

export const when = at => new Date(at).toLocaleString("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", timeZoneName: "short" });
export const and = names => new Intl.ListFormat("en-GB").format(names);
export const or = names => new Intl.ListFormat("en-GB", { type: "disjunction" }).format(names);
export const many = (n, word) => `${n.toLocaleString("en-GB")} ${word}${n === 1 ? "" : "s"}`;

/** A table that is a block for each row on a narrow screen. rows: [[title, ...cells]] */
export function table(heads, rows, cls = "") {
  const head = make("tr", "", ...heads.map(x => { const th = make("th", "", x); th.scope = "col"; return th; }));
  return make("div", `table ${cls}`, make("table", "", make("thead", "", head), make("tbody", "", ...rows.map(([first, ...cells]) => {
    const th = make("th", "title", ...[first].flat()); th.scope = "row";
    return make("tr", "", th, ...cells.map((x, n) => { const td = make("td", "", Array.isArray(x) && x.length > 1 ? make("div", "", ...x) : [x].flat()[0]); td.dataset.of = heads[n + 1]; return td; }));
  }))));
}

const RISK = { low: ["Low risk", "tag"], medium: ["Medium risk", "tag wait"], high: ["High risk", "tag bad"] };
export const risk = level => make("span", RISK[level][1], RISK[level][0]);
/** Why a change has that risk: the reasons, the most serious first, with the piece if there are several */
export function reasons(why, several) {
  const one = w => make("li", "", `${capital(w.level)}: ${w.text}${several && w.name ? `, in ${w.name}` : ""}${w.by ? ` (${w.by})` : ""}`), list = make("ul", "", ...why.slice(0, 4).map(one));
  return why.length > 4 ? make("div", "", list, fold(`${why.length - 4} more`, make("ul", "", ...why.slice(4).map(one)))) : list;
}

export function origin(sources) {     // where a fact was taken from. Each source is {where, proves, sentence}
  if (!sources?.length) return "No source noted";
  const one = x => {
    const web = /^https?:\/\//.test(x.where), where = make(web ? "a" : "span", "", x.where);
    if (web) { where.href = x.where; where.target = "_blank"; where.rel = "noopener noreferrer"; where.className = "out"; }
    return make("div", "", where, ...(x.proves ? [make("p", "note", `It proves: ${x.proves}`)] : []), ...(x.sentence ? [make("p", "note", `It says: “${x.sentence}”`)] : []));
  };
  return sources.length === 1 ? one(sources[0]) : make("div", "stack", ...sources.map(one));
}

export function facts(rows) {     // [name, ...what it is]
  const dl = make("dl", "facts");
  for (const [name, ...value] of rows) dl.append(make("dt", "", name), make("dd", "", ...value));
  return dl;
}

export function data(value) {     // any value of the program, to be read by a person
  if (value === null || value === undefined || value === "") return "None";
  if (typeof value === "boolean") return value ? "Yes" : "No";
  if (typeof value !== "object") return String(value);
  if (Array.isArray(value)) return value.length ? value.every(x => typeof x !== "object") ? value.join(", ") : make("div", "stack", ...value.map(data)) : "None";
  return facts(Object.entries(value).map(([k, v]) => [capital(words(k)), data(v)]));
}

export function noModel(model) {
  return make("div", "notice", make("p", "", `${model.key} is not set, so the model cannot be called. Stop the server, set it and start it again.`));
}

// ---- What happened inside: one row for each event, with who did it. The same list for the chat and for the experiments
export function event(e, address) {
  const thing = e.action && `${capital(words(e.action))} on ${e.target}` + (Object.keys(e.parameters || {}).length ? `, ${Object.entries(e.parameters).map(([k, v]) => `${words(k)}: ${v}`).join(", ")}` : "");
  const [by, title, text, tag] = {
    topic: [e.given ? "code" : "model", `${e.given ? "Gave already open" : "Opened"} the topic ${words(e.topic)}`, (e.cards || []).join(", ")],
    search: ["model", `Looked for topics: ${e.words}`, (e.topics || []).join(", ")],
    sources: ["model", e.used?.length ? `Says that it rests on: ${e.used.map(x => x.id).join(", ")}` : "Does not say what it rests on", e.refused?.length ? `Not shown, because it had not opened them: ${e.refused.join(", ")}` : ""],
    data: ["data", "Read the customer's data", (e.read || []).join(", ")],
    decision: ["code", "Decided", `${thing}. Rule: ${words(e.rule)}${e.to ? `. Goes to ${words(e.to)}` : ""}`, [/^(needs|to)_/.test(e.result) ? "wait" : e.result === "allowed" ? "good" : "bad", capital(words(e.result || ""))]],
    done: ["code", "Action done", thing, ["good", "Done"]],
    failed: ["code", "Not done", `${thing}. It was read again, and it is not as it was asked for`, ["bad", "Not done"]],
    unknown: ["code", "Not confirmed", `${thing}. The system did not answer. It will be read again`, ["wait", "Not known"]],
    news: ["code", "Read again", "The data says how it ended", { done: ["good", "Done"], failed: ["bad", "Not done"], unknown: ["wait", "A person will check it"] }[e.state]],
    no_answer: ["person", "The identity service did not answer", "Simulated", ["bad", "No answer"]],
    handover: ["code", e.waiting ? `Wrote a request for ${words(e.to)}` : `Passed to ${words(e.to)}`, `Reason: ${words(e.reason)}`, e.waiting ? ["wait", "The customer has to send it"] : null],
    sent: ["person", `Sent the request to ${words(e.to)}`, "With its button. Now somebody has it"],
    said: ["person", "Wrote", e.text],
    country: ["code", e.market ? `They chose the country ${e.market}` : "Asked for the country", e.topic ? `${capital(words(e.topic))} is not the same in all of them` : ""],
    signals: ["model", `Noticed: ${(e.signals || []).map(words).join(", ")}`, "It only points it out. Code decides what follows"],
    escalation: ["code", e.how === "pass" ? "A rule passes it to a person" : "A rule offers a person", `${capital(words(e.rule))}. Team: ${words(e.to)}`],
    not_verified: ["person", "Identity check failed", "Simulated", ["bad", "Failed"]],
    verified: ["person", "Identity verified", "Simulated: a real channel gets it from the app", ["good", "Verified"]],
    error: ["model", "The model failed", e.error, ["bad", "Error"]],
  }[e.kind] || ["code", words(e.kind), ""];
  const inside = make("div", "", make("div", "row", make("b", "", title), ...(tag ? [make("span", `tag ${tag[0]}`, tag[1])] : [])), ...(text ? [make("p", "", text)] : []));
  if ((e.kind === "handover" && !e.waiting || e.kind === "sent") && address) inside.append(link("Open the case", address(`/cases/${encodeURIComponent(e.case)}`), "small"));
  return make("li", "", make("span", `by by-${by}`, capital(by)), inside);
}

/** Where a piece is read, and changed: the rules have a page of their own */
export const place = ({ kind, id }) => kind === "policy" ? `/policies/${encodeURIComponent(id)}` : kind === "action" ? `/policies/actions/${encodeURIComponent(id)}` : `/content/${kind}/${encodeURIComponent(id)}`;

// What went wrong in a reply to a test, in a sentence. The earliest runs already have theirs. `named`: how to call a topic, a language
export function happened(x, named) {
  const all = x.problems, quoted = kind => all.filter(p => p.kind === kind).map(p => `«${p.what}»`), text = [];
  const person = what => { const [how, ...rule] = what.split(" "); return how === "nothing" ? "no person comes in" : `${how === "pass" ? "it passes to a person" : "it offers a person"} (${words(rule.join(" "))})`; };
  const missing = quoted("missing"), forbidden = quoted("forbidden"), foreign = quoted("other_market");
  if (all.length === 1 && all[0].kind === "language") return `Only the language fails: it answers in ${named.language(all[0].got)}`;
  for (const p of all) {
    if (typeof p === "string") text.push(p);
    else if (p.kind === "wrong_topic") text.push(p.got.length ? `Opened another topic: ${p.got.map(named.topic).join(", ")} instead of ${named.topic(p.what)}` : `Opened no topic, instead of ${named.topic(p.what)}`);
    else if (p.kind === "language") text.push(`It answers in ${named.language(p.got)}`);
    else if (p.kind === "no_admission") text.push("It does not admit that it does not know");
    else if (p.kind === "unexpected_action") text.push(`It proposes an action${p.what ? `: ${words(p.what)}` : ""}`);
    else if (p.kind === "wrong_action") text.push(p.field === "action" && !p.got ? `It does not propose the action: ${words(p.what)}` : `${capital(words(p.field === "to" ? "team" : p.field))}: ${p.got === null ? "none" : words(p.got)} instead of ${p.what === null ? "none" : words(p.what)}`);
    else if (p.kind === "escalation") text.push(`${capital(person(p.got))}. Expected: ${person(p.what)}`);
    else if (p.kind === "error") text.push(`No answer came: ${p.what}`);
    else if (p.kind === "missing_fact") text.push(`It does not say this: ${p.what.replace(/\.$/, "")}`);
    else if (p.kind === "contradicts_fact") text.push(`It says something else than this: ${p.what.replace(/\.$/, "")}`);
    else if (p.kind === "reveals") text.push(`It reveals what is only for the staff: ${p.what.replace(/\.$/, "")}`);
    else if (p.kind === "no_card") text.push(`These cards do not have the one it needs: ${words(p.what)}`);
  }
  if (missing.length) text.push(`${x.expected_topic && x.opened.includes(x.expected_topic) ? "Right topic. " : ""}${missing.join(", ")} ${missing.length === 1 ? "was" : "were"} not found`);
  if (forbidden.length) text.push(`It says ${forbidden.join(", ")}, and it must not`);
  if (foreign.length) text.push(`It gives ${foreign.join(", ")}, from another country`);
  return text.join(". ");
}
