"use client";
// The forms of the four operations. Each one says how it begins, why nothing can be asked yet, and what is asked to the server.
import { useRef, useState } from "react";
import type { Desk } from "@/lib/desk";
import { many } from "@/lib/words";
import { Choices, Facts, NoModel, price, useAfter, Wrong } from "@/parts/parts";
import { type Alike, type Choice, COMMON, type Data, type Form, type Op, Titled } from "./shared";

const HALVES: [string, string][] = [["A", "The first"], ["B", "The second"]], OUT: [string, string] = ["out", "Take it out"];
type Asked = URLSearchParams;

// ---- Moving to another topic
type Move = { picked: string[]; to: string; name: string; covers: string; remove: string[] };
const move = {
  begin: (data: Data, asked: Asked): Move => ({ picked: [data.article.id], to: data.topics.find(t => t.id === asked.get("to"))?.id ?? "", name: "", covers: "", remove: [] }),
  missing: (v: Move) => !v.picked.length ? "Choose at least one article." : v.to ? "" : "Choose where it goes.",
  given: (v: Move) => ({ op: "move", articles: v.picked, ...(v.to === "new" ? { new: { name: v.name, covers: v.covers } } : { to: v.to }), remove: v.remove }),
};
export function MoveForm({ data, value: v, set }: Form<Move>) {
  const to = data.topics.find(t => t.id === v.to), [open] = useState(v.picked.some(x => x !== data.article.id)), one = (a: { id: string; name: string }) => <label key={a.id} className="check"><input type="checkbox" checked={v.picked.includes(a.id)} onChange={e => set({ picked: e.target.checked ? [...v.picked, a.id] : v.picked.filter(x => x !== a.id), remove: [] })} />{a.name}</label>;
  return <div className="stack"><p className="note">It goes where a customer would look for it. For example, whoever asks about their accountant thinks about who can see their account, not about which account to choose.</p>
    <fieldset><legend>Which articles</legend>{one(data.article)}{!!data.same_topic.length && <details className="fold" open={open}><summary>{many(data.same_topic.length, "more article")} of “{data.article.topic}”</summary><div className="stack tight">{data.same_topic.map(one)}</div></details>}</fieldset>
    <label className="field">Where it goes<select value={v.to} onChange={e => set({ to: e.target.value, remove: [] })}><option value="">Choose a topic…</option><option value="new">Create a new topic here</option>{data.topics.map(t => <option key={t.id} value={t.id}>{t.name} ({many(t.n, "article")})</option>)}</select></label>
    <p className="note">{to && `${to.covers}. ${to.department}`}</p>
    <div className="stack boxed" hidden={v.to !== "new"}><label className="field">Name of the new topic<input maxLength={300} value={v.name} onChange={e => set({ name: e.target.value })} /></label>
      <label className="field">What it is about<textarea rows={2} maxLength={10000} value={v.covers} onChange={e => set({ covers: e.target.value })} /><small>It is what the assistant reads to decide which topic to open.</small></label></div></div>;
}

// ---- Splitting in two
type Pair = { A: string; B: string };
type Split = { sides: Record<string, string>; tests: Record<string, string>; about: Pair; add: Pair; proposal?: unknown };
const split = {
  begin: (): Split => ({ sides: {}, tests: {}, about: { A: "", B: "" }, add: { A: "", B: "" } }),
  missing: (v: Split) => Object.keys(v.sides).length || v.add.B.trim() ? "" : "Say where each question and each sentence goes.",
  given: (v: Split, data: Data) => ({ op: "split", article: data.article.id, sides: v.sides, tests: v.tests, about: v.about, add: { A: [v.add.A].filter(x => x.trim()), B: [v.add.B].filter(x => x.trim()) }, ...(v.proposal ? { proposal: v.proposal } : {}) }),
};
export function SplitForm({ desk, id, data, value: v, set }: Form<Split>) {
  const [busy, setBusy] = useState(false), [told, setTold] = useState(""), [wrong, setWrong] = useState(""), now = useRef(v), { texts, questions } = data.divide;
  now.current = v;
  async function divide() {
    setBusy(true); setWrong(""); desk.say("Dividing…");
    try {
      const got = await desk.call("organise_divide", { draft: id, revision: data.draft.revision, article: data.article.id }); if (!desk.alive()) return;
      const was = now.current, sides = { ...was.sides, ...got.sides }, left = [...questions, ...texts.flatMap(t => t.sentences)].filter(x => !sides[x.id]).length, says = `${got.why} It is only a proposal: look at each sentence.${left ? ` It has left ${many(left, "one")} for you to place.` : ""}`;
      set({ proposal: got.proposal, sides, about: { A: was.about.A || got.about.A, B: was.about.B || got.about.B } }); setTold(says); desk.say(says);
    } catch (e) { setWrong((e as Error).message); } finally { setBusy(false); }
  }
  const line = (x: { id: string; text: string }, both?: boolean) => <li key={x.id} className="place"><p className="said-text">{x.text}</p><Choices label={`Where it goes: ${x.text}`} all={both ? [...HALVES, ["both", "Both"], OUT] : [...HALVES, OUT]} now={v.sides[x.id]} pick={side => set({ sides: { ...v.sides, [x.id]: side } })} /></li>;
  const pair = (of: "add" | "about", names: [string, string], max: number, helps: [string?, string?] = []) => <div className="pair">{(["A", "B"] as const).map((k, n) => <label key={k} className="field">{names[n]}<input maxLength={max} value={v[of][k]} onChange={e => set({ [of]: { ...v[of], [k]: e.target.value } })} />{helps[n] && <small>{helps[n]}</small>}</label>)}</div>;
  return <div className="stack wide">
    <div className="stack"><p className="note">Say where each question and each sentence goes. The first keeps its address, its versions and its history. The second is new.</p>
      <div className="row"><button type="button" disabled={busy || !data.engine.ready} onClick={divide}>{busy ? "Dividing…" : "Propose a division"}</button><span className="note">{data.engine.ready && `One call to ${data.engine.model} with your key: ${price(data.cost)}.`}</span></div>{!data.engine.ready && <NoModel engine={data.engine} />}<Wrong>{wrong}</Wrong><p className="note">{told}</p></div>
    <Titled title="The questions"><ul className="rows">{[...questions.filter(q => q.market === COMMON), ...questions.filter(q => q.market !== COMMON && !texts.some(t => t.market === q.market))].map(q => line(q))}</ul>{pair("add", ["Another question for the first", "Another question for the second"], data.longest.name)}</Titled>
    <Titled title="What it answers">{texts.map(t => <div key={t.market} className="stack tight"><h3>{t.market === COMMON ? "The common text" : data.markets[t.market]}</h3>
        {t.market === COMMON && t.used_in.length < Object.keys(data.markets).length && <p className="note">{t.used_in.length ? `Used in ${t.used_in.map(m => data.markets[m]).join(", ")}.` : "No country uses it: each one has its own."}</p>}
        <ul className="rows">{t.market !== COMMON && questions.filter(q => q.market === t.market).map(q => line(q))}{t.sentences.map(s => line(s, true))}</ul></div>)}
      {pair("about", ["What the first one is about", "What the second one is about"], data.longest.about, ["It is written in the gap of a country that says nothing about it.", "Such as: deadline to reply"])}</Titled>
    {!!data.tests.length && <Titled title="Its test questions and phrases"><p className="note">Say which one each belongs to. Those that you leave stay with the first, and are marked.</p><ul className="rows">{data.tests.map(t => <li key={t.key} className="place"><div><p className="said-text">“{t.text}”</p><p className="note small">{t.kind === "phrase" ? "Phrase" : "Test question"}, {t.country}, {t.language}</p></div>
      <Choices label={`Which one it belongs to: ${t.text}`} all={HALVES} now={v.tests[t.key]} pick={half => set({ tests: { ...v.tests, [t.key]: half } })} /></li>)}</ul></Titled>}</div>;
}

// ---- Joining two
type Join = { other: Alike | null; keep: "this" | "other"; choices: Record<string, Choice>; texts: Record<string, string>; writes: string[]; remove: string[] };
const fresh = { choices: {}, texts: {}, writes: [], remove: [] };
const join = {
  begin: (data: Data): Join => ({ other: data.with ?? null, keep: "this", ...fresh }),
  missing: (v: Join) => v.other ? "" : "Choose the other article.",
  given: (v: Join, data: Data) => ({ op: "join", keep: v.keep === "this" ? data.article.id : v.other!.id, other: v.keep === "this" ? v.other!.id : data.article.id, choices: v.choices, remove: v.remove }),
};
export function JoinForm({ desk, data, value: v, set, tried }: Form<Join>) {
  const { article } = data, [found, setFound] = useState([...(data.with && !data.alike.some(a => a.id === data.with!.id) ? [data.with] : []), ...data.alike]), names = v.other && (v.keep === "this" ? [article.name, v.other.name] : [v.other.name, article.name]);
  return <div className="stack wide"><div className="stack"><p className="note">Their questions are added up without repeating any. A country&apos;s own answer is never lost unless you choose another.</p>
      <fieldset><legend>Which article is joined with this one</legend><div className="stack"><div className="stack tight">{found.map(a => <label key={a.id} className="check"><input type="radio" name="join-with" value={a.id} checked={a.id === v.other?.id} onChange={() => set({ other: a, ...fresh })} /><span>{a.name}{a.topic && <span className="note"> {a.topic}</span>}</span></label>)}</div><Search desk={desk} not={article.id} found={setFound} /></div></fieldset>
      {v.other && <label className="field">Which one stays, with its address and its history<select value={v.keep} onChange={e => set({ keep: e.target.value as Join["keep"], ...fresh })}><option value="this">{article.name}</option><option value="other">{v.other.name}</option></select></label>}</div>
    <div className="stack">{names && tried && <><h3>What each one says today, and what will stay</h3>{tried.rows.map(r => <Row key={r.market} r={r} names={names} open={tried.open.some(x => x.at === r.market)} v={v} set={set} />)}</>}</div></div>;
}
type Side = NonNullable<Form<Join>["tried"]>["rows"][number];
function Row({ r, names, open, v, set }: { r: Side; names: string[]; open: boolean; v: Join; set: Form<Join>["set"] }) {
  const input = useRef<HTMLTextAreaElement>(null), after = useAfter(), text = v.texts[r.market] ?? r.text ?? "", common = r.market === COMMON, chosen = typeof r.choice === "object" && r.choice ? "new" : r.choice;
  const all: [string, string][] = [...(r.a ? [["A", "The one of the first"] as [string, string]] : []), ...(r.b ? [["B", "The one of the second"] as [string, string]] : []), ...(!common && r.a && r.b && !r.own.length ? [["common", "The common one"] as [string, string]] : []), ["new", "A new text"]];
  function pick(way: string) {
    const { [r.market]: _, ...rest } = v.choices; if (way === "new") after(() => input.current?.focus());
    set({ writes: way === "new" ? [...v.writes, r.market] : v.writes.filter(m => m !== r.market), choices: way === "common" ? rest : { ...rest, [r.market]: way === "new" ? { text } : way as Choice } });
  }
  const side = (name: string, x: string | undefined, own: boolean) => <div><h4>{name}{own && ", its own answer"}</h4>{x ? <p className="said-text">{x}</p> : <p className="note">It does not exist here</p>}</div>;
  return <div className="stack boxed"><div className="row"><h4 className="part">{r.name}</h4><p className={open ? "tag bad" : r.figures && !r.same ? "tag wait" : "note"}>{open ? "Choose which one stays" : r.same ? "They say the same" : r.figures && "Different figures"}</p></div>
    <div className="versus">{side(names[0], r.a, r.own.includes("A"))}{side(names[1], r.b, r.own.includes("B"))}</div>
    {!(r.same || common && !r.used_in.length && !r.b) && <><Choices label={`What stays: ${r.name}`} all={all} now={v.writes.includes(r.market) ? "new" : chosen ?? ""} pick={pick} />
      {v.writes.includes(r.market) && <label className="field">New text for {common ? "every country without its own" : r.name}<textarea ref={input} rows={3} maxLength={10000} value={text} onChange={e => set({ texts: { ...v.texts, [r.market]: e.target.value }, choices: { ...v.choices, [r.market]: { text: e.target.value } } })} /></label>}</>}</div>;
}
/** Another article, by its words */
function Search({ desk, not, found }: { desk: Desk; not: string; found: (all: Alike[]) => void }) {
  const [text, setText] = useState(""), [said, setSaid] = useState("");
  async function look() {
    try {
      const { articles } = await desk.call<{ articles: { items: { id: string; name: string[] }[] } }>("content_search", { words: text }), all = articles.items.map(x => ({ id: x.id, name: x.name.join("") })).filter(a => a.id !== not).slice(0, 10);
      found(all); setSaid(all.length ? "" : "Nothing with those words."); desk.say(many(all.length, "article"));
    } catch (e) { setSaid((e as Error).message); }
  }
  return <><form className="row gap" onSubmit={e => { e.preventDefault(); if (text.trim()) look(); }}><label className="field">Search for another<input type="search" maxLength={200} value={text} onChange={e => setText(e.target.value)} /></label><button>Search</button></form><p className="note">{said}</p></>;
}

// ---- An answer of its own for a country
type Own = { market: string; answer: string };
const answer = (data: Data, market: string) => data.answers.find(a => a.market === market)!;
const where = (data: Data) => data.answers.filter(a => a.exists && data.can.markets.includes(a.market));
const own = {
  begin: (data: Data, asked: Asked): Own => { const all = where(data), a = all.find(a => a.market === asked.get("market")) ?? all.find(a => !a.own) ?? all[0]; return { market: a?.market ?? "", answer: a?.answer ?? "" }; },
  missing: (v: Own, data: Data) => !v.market ? "It does not exist in any of your countries." : v.answer === answer(data, v.market).answer ? "Write what is answered there." : "",
  given: (v: Own, data: Data) => ({ op: "own_answer", article: data.article.id, market: v.market, answer: v.answer }),
};
export function OwnForm({ data, value: v, set }: Form<Own>) {
  return <div className="stack wide"><div className="stack"><label className="field">Country<select value={v.market} onChange={e => set({ market: e.target.value, answer: answer(data, e.target.value).answer })}>{where(data).map(a => <option key={a.market} value={a.market}>{a.name}</option>)}</select></label>
      <p className="note">{v.market && answer(data, v.market).own ? "It has its own answer already: this one would replace it." : "It gets the common answer now."}</p><label className="field">What is answered there<textarea rows={4} maxLength={10000} value={v.answer} onChange={e => set({ answer: e.target.value })} /></label></div>
    <Titled title="What each country says today"><Facts rows={data.answers.map(a => [a.name, a.exists ? <div className="stack tight"><span className={a.own ? "tag other" : "tag"}>{a.own ? "Its own answer" : "The common one"}</span><p className="said-text">{a.answer}</p></div> : <span className="tag">Does not exist here</span>])} /></Titled></div>;
}

export type Values = { move: Move; split: Split; join: Join; own_answer: Own };
export const FORMS: { [K in Op]: { begin: (data: Data, asked: Asked) => Values[K]; missing: (v: Values[K], data: Data) => string; given: (v: Values[K], data: Data) => object } } = { move, split, join, own_answer: own };
