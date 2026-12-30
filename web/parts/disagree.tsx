"use client";
// "This does not say what is published": the two sentences, what the AI says that they are, and what can be done about it. Nobody is told that they are wrong: sometimes it is what is published that is.
import { type ReactNode, useRef, useState } from "react";
import type { Desk } from "@/lib/desk";
import { and, when } from "@/lib/words";
import { Area, Marked, useAct, useAfter } from "./parts";
import { To } from "./to";

type Answer = "published" | "version" | "both" | "right" | "ask";
type Pair = { card: string; kind: string; other: string };
export type Notice = Pair & {
  name: string; place: string; in_draft: boolean; field: string; countries: string[]; said: string[]; published: string[]; found_by: "code" | "ai" | "both"; label: "" | "version" | "duplicate" | "datum" | "doubt"; why: string; blocks: boolean;
  state: "open" | "asked" | "answered"; answers: { id: Answer; text: string }[]; asked_to?: string; reason: string; by?: string; at?: string; reply?: { answer: "published" | "mine" | "right"; reason: string; by: string; at: string } };
export type Against = { notices: Notice[]; ai: boolean; ready: boolean; looked?: "done" | "failed"; changes: boolean; version_of?: { card: string; name: string; by: string; can: boolean } };
export type Disagreed = { ai: boolean; looked: boolean; answers: (Pair & { name: string; other_name: string; said: string[]; published: string[]; answer: Answer | "doubt"; says: string; reason: string; by: string | null; at: string | null })[] };
export type Lost = { lost: string[]; own: string[]; nowhere: string[] };

const IS = { version: "Same question, other facts.", duplicate: "It is already said.", datum: "Two questions that share a fact.", doubt: "Both can be true." };
const REPLY = { published: "what is published is right", mine: "what you write is right", right: "both are right" };
const at = (x: Pair) => x.kind === "policy" ? `/policies/${encodeURIComponent(x.other)}` : `/content/${x.kind}/${encodeURIComponent(x.other)}`;

const Two = ({ x, mine, now, children }: { x: { said: string[]; published: string[] }; mine: string; now: string; children?: ReactNode }) =>
  <div className="versus"><div><h4>{mine}</h4><Marked all={x.said} tag="mark" /></div><div><h4>{now}</h4><Marked all={x.published} tag="mark" />{children}</div></div>;

/** One notice under a field. `act` answers it, and says whether the draft is another. `went`: a piece has left the draft, and the page has to show the one that stays */
export function Differs({ x, act, went }: { x: Notice; act: (args: object, done: (reply: { version?: Lost }) => boolean) => Promise<boolean>; went: (to?: Pair) => void }) {
  const [form, setForm] = useState<"right" | "ask" | null>(null), [why, setWhy] = useState(""), [lost, setLost] = useState<Lost | null>(null), [keep, setKeep] = useState<string[]>([]), [busy, setBusy] = useState(false), box = useRef<HTMLElement>(null), after = useAfter();
  const settled = x.state === "answered", repeated = x.label === "duplicate", first = x.label && x.label !== "doubt" ? x.answers[0]?.id : undefined;
  async function send(answer: Answer, more: object = {}) {
    setBusy(true);
    try {
      if (await act({ card: x.card, kind: x.kind, other: x.other, answer, ...more }, reply => {
        if (reply.version) { setLost(reply.version); setKeep([]); after(() => box.current?.querySelector<HTMLElement>(".lost input, .lost button")?.focus()); return true; }
        if (answer === "version" || repeated) { went(answer === "version" ? x : undefined); return true; }
        return false;
      })) { setForm(null); setLost(null); setWhy(""); }
    } finally { setBusy(false); }
  }
  const choose = (a: Answer) => { setLost(null); if (a === "right" || a === "ask") { if (a === "right" && !why) setWhy(x.reply?.answer === "right" ? x.reply.reason : x.reason && settled ? x.reason : ""); setForm(a); after(() => box.current?.querySelector("textarea")?.focus()); } else { setForm(null); send(a); } };
  return <article className={`panel clash ${settled || !x.blocks ? "settled" : ""}`} ref={box}>
    <header><h3>{repeated ? "This is already said" : settled ? "Both are right" : !x.blocks ? "This may not say what is published" : "This does not say what is published"}</h3><span className="note small push">{x.countries.length ? and(x.countries) : "All countries"}</span></header>
    <Two x={x} mine="You are writing" now={x.in_draft ? "In this same draft" : "Customers get now"}><p className="note small"><To href={at(x)}>{x.name}</To> {x.place}{x.kind === "policy" && ". It is a rule of the company"}.</p></Two>
    {x.label && <p><span className="by by-model">AI</span> <b>{IS[x.label]}</b> {x.why}</p>}
    {settled ? <p className="said-text">{x.by}, {when(x.at!)}: “{x.reason}” Whoever signs has to agree.</p> : x.state === "asked" ? <p className="notice">{x.asked_to} has been asked, {when(x.at!)}. You can answer it yourself meanwhile.</p>
      : x.reply && <p className="notice">{x.reply.by} says that {REPLY[x.reply.answer]}{x.reply.reason && `: “${x.reply.reason}”`}{!/[.!?]$/.test(x.reply.reason) && "."} It is for you to answer.</p>}
    {!!x.answers.length && <div className="row">{x.answers.filter(a => !(settled && a.id === "right")).map(a => <button key={a.id} type="button" disabled={busy} className={a.id === first && !settled ? "main" : a.id === "ask" ? "plain" : undefined} aria-expanded={["right", "ask", "version"].includes(a.id) ? (a.id === "version" ? !!lost : form === a.id) : undefined} onClick={() => choose(a.id)}>{a.text}</button>)}</div>}
    {form && <form className="stack boxed" onSubmit={e => { e.preventDefault(); send(form, { reason: why }); }}>
      <Area label={form === "right" ? "What is the difference between them?" : "What do you want to ask? (if you want)"} help={form === "right" ? "Whoever signs reads it, and has to agree." : "It arrives with the two texts, in the inbox of the owners of the other one. The draft waits."} value={why} set={setWhy} max={1000} required={form === "right"} />
      <div className="row"><button className="main" disabled={busy || form === "right" && !why.trim()}>{form === "right" ? "Save it" : "Ask"}</button><button type="button" className="plain" onClick={() => setForm(null)}>Cancel</button></div></form>}
    {lost && <div className="stack boxed lost"><p><b>Your text will take the place of “{x.name}”, once it is signed.</b> It will be asked both ways, and what customers get now stays in Versions.</p>
      {lost.lost.length ? <fieldset><legend>This would not be said any more. Tick what has to stay:</legend>{lost.lost.map(s => <label key={s} className="check"><input type="checkbox" checked={keep.includes(s)} onChange={e => setKeep(e.target.checked ? [...keep, s] : keep.filter(k => k !== s))} /><span>{s}</span></label>)}</fieldset> : <p>Nothing else that it says is lost.</p>}
      {!!lost.own.length && <p className="note">{and(lost.own)} {lost.own.length === 1 ? "has a text of its own, and it does" : "have a text of their own, and they do"} not change.</p>}
      {!!lost.nowhere.length && <p className="note">That article does not exist in {and(lost.nowhere)}, so nothing will be said there.</p>}
      <div className="row"><button type="button" className="main" disabled={busy} onClick={() => send("version", { sure: true, keep })}>Make it the new version</button><button type="button" className="plain" onClick={() => setLost(null)}>Cancel</button></div></div>}
    {x.blocks && !settled && <p className="note">It cannot be sent to be signed until somebody answers.</p>}
    {x.label === "doubt" && !settled && <p className="note">It does not stop you. Whoever signs will read it.</p>}
  </article>;
}

/** For the owner of the other piece, in the inbox. What they say changes no text, so they can still sign */
export function Asked({ desk, r, again }: { desk: Desk; r: { draft: number; by?: string; at: string; note: string; says: Record<"published" | "mine" | "right", string>; full: Notice }; again: (said?: string) => Promise<void> }) {
  const [why, setWhy] = useState(""), { busy, run, wrong, failed } = useAct(() => again()), x = r.full;
  const send = (answer: string) => run(async () => { await desk.call("disagree_reply", { draft: r.draft, card: x.card, kind: x.kind, other: x.other, answer, reason: why }); await again("Said. Whoever writes decides."); });
  return <li className="stack tight"><article className="panel clash"><header><h3>{x.name}</h3><span className="tag other">Two texts do not agree</span></header>
    <p>{r.by} is writing something that does not say what this piece of yours says, and asks you which one is right, {when(r.at)}.</p>{r.note && <p className="quote">{r.note}</p>}
    <Two x={x} mine={`What ${r.by} writes`} now="Customers get now" />
    <Area label="Why (compulsory if both are right)" value={why} set={setWhy} max={1000} />
    <div className="row">{(["published", "mine", "right"] as const).map(a => <button key={a} type="button" disabled={busy || a === "right" && !why.trim()} onClick={() => send(a)}>{r.says[a]}</button>)}<To className="button" href={`/drafts/${r.draft}`}>See the draft</To></div>
    {failed ? wrong : null}</article></li>;
}

/** For whoever signs: what did not agree, what was answered and by whom */
export const Answers = ({ d }: { d: Disagreed }) => <section className="panel"><h2>What did not agree</h2>
  {d.answers.map(x => <div key={`${x.card} ${x.kind} ${x.other}`} className="stack tight"><h3>{x.says}</h3><Two x={x} mine={`Written in “${x.name}”`} now={`It was said in “${x.other_name}”`} /><p>{x.by && x.at ? <>{x.by}, {when(x.at)}{x.reason ? <>: “{x.reason}”</> : "."}</> : <span className="said-by"><span className="by by-model">AI</span> {x.reason}</span>}</p></div>)}
  {!d.answers.length && <p className="note">Nothing was found.</p>}
  {!d.looked && <p className="notice">{d.ai ? "The AI has not looked at this text" : "The AI does not look for this in your company"}: only the figures of articles that are asked the same have been compared.</p>}</section>;
