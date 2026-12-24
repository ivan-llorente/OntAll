"use client";
// "The documents do not agree": the question, a button for each value with who says it, and what the answer means. Whoever answers does not write the pieces: the server does.
import { useRef, useState } from "react";
import type { Desk } from "@/lib/desk";
import { and, when } from "@/lib/words";
import { useAct, useAfter } from "./parts";
import { To } from "./to";

const WEIGHT: Record<string, string> = { rules: "Rules", helps: "Helps", signal: "Signal only" };
type Said = { id: number; name: string; weight: string };
type Value = { n: number; value: string; published?: boolean; less?: boolean; sources: Said[] };
export type Clash = {
  id: number; revision: number; state: "open" | "asked" | "settled" | "noted"; question: string; values: Value[]; chosen?: number; answers: boolean; asks: boolean; equal?: boolean; says?: string; by?: string; at: string;
  document?: { name: string }; signed?: boolean; pieces: { kind: string; id: string; name: string }[]; asked_to?: string; team?: string; everywhere?: boolean; countries: string[] };

const from = (v: Value) => v.published && !v.sources.length ? "What is published" : and(v.sources.map(s => `${s.name} (${WEIGHT[s.weight] ?? "without a weight"})`));

/** `done`: what the page does after each answer */
export function Disagree({ desk, k, done }: { desk: Desk; k: Clash; done: () => Promise<unknown> }) {
  const [less, setLess] = useState<{ v: Value; given: Said[] } | null>(null), [document, setDocument] = useState(""), { busy, run, wrong } = useAct(done), buttons = useRef<HTMLDivElement>(null), more = useRef<HTMLDivElement>(null), after = useAfter(), settled = k.state === "settled";
  const send = (name: string, body: object, text: string) => run(async () => { await desk.call(name, { id: k.id, revision: k.revision, ...body }); desk.say(text); await done(); });
  const choose = (v: Value) => v.less ? run(async () => {      // a source with less weight needs another document that supports it
    const { sources } = await desk.call<{ sources: (Said & { standing: string; reads: boolean })[] }>("source_list");
    setDocument(""); setLess({ v, given: sources.filter(s => s.standing === "in_use" && s.weight !== "signal" && s.reads && !v.sources.some(x => x.id === s.id)) });
    after(() => more.current?.querySelector<HTMLElement>("select, a")?.focus());
  }) : send("clash_settle", { chosen: v.n }, `${v.value} stays.`);
  return <article className={`panel clash ${k.state}`}>
    <header><h3>{k.state === "noted" ? "Somebody does it another way" : settled ? "Answered" : "The documents do not agree"}</h3><span className="note small push">{k.everywhere || !k.countries.length ? "All countries" : and(k.countries)}</span></header>
    <p className="strong">{k.question}</p>
    <div className="row values" ref={buttons}>{k.state !== "noted" && k.values.map(v => <button key={v.n} type="button" className="value" disabled={busy || !k.answers} aria-pressed={settled ? v.n === k.chosen : undefined} onClick={() => choose(v)}><b>{v.value}</b><span>{from(v)}</span></button>)}</div>
    <div ref={more}>{less && <form className="stack boxed" onSubmit={e => { e.preventDefault(); send("clash_settle", { chosen: less.v.n, document: Number(document) }, `${less.v.value} stays, and Risk and compliance will be told.`); }}>
      <p>You have chosen the source with less weight. A document that supports it is needed, and Risk and compliance will be told.</p>
      {less.given.length ? <label className="field">Which document supports it?<select required value={document} onChange={e => setDocument(e.target.value)}><option value="">Choose one</option>{less.given.map(s => <option key={s.id} value={s.id}>{s.name}</option>)}</select></label>
        : <p className="note">There is no other document in use. Add it first in Sources.</p>}
      <div className="row">{less.given.length ? <button className="main" disabled={busy}>Use {less.v.value}</button> : <To className="button" href="/sources/new">Add a source</To>}
        <button type="button" className="plain" onClick={() => { setLess(null); after(() => buttons.current?.querySelector("button")?.focus()); }}>Cancel</button></div>
    </form>}</div>
    {k.state === "noted" ? <p>{and(k.values.filter(v => v.sources.some(s => s.weight === "signal")).map(v => `${from(v)}: ${v.value}`))}. It proves nothing, so nothing changes, but its department should know that somebody does it another way.</p>
      : settled ? <><p className="said-text">{k.says}</p><p className="note">Answered by {k.by}, {when(k.at)}.{k.document && ` It is supported by “${k.document.name}”.`} {k.signed ? "A piece that says it is already signed, so it cannot be changed here." : k.answers && "It can be changed until a piece that says it is signed."}</p></>
      : <p className="note">{k.equal ? "They weigh the same." : "The first one weighs more."} {k.pieces.length ? "Until somebody answers, these pieces cannot be sent to be signed:" : "No piece says it yet."}</p>}
    {!!k.pieces.length && k.state !== "noted" && <ul>{k.pieces.map(p => <li key={`${p.kind} ${p.id} ${p.name}`}>{p.name}</li>)}</ul>}
    {k.state === "asked" && <p className="notice">{k.asked_to} has been asked. The affected pieces wait; the rest can go on.</p>}
    {k.state !== "noted" && !k.answers && !settled && <p className="note">Only the owner of {k.team ?? "its department"} or Risk and compliance can answer.</p>}
    {k.asks && <div className="row"><button type="button" className="plain" disabled={busy} onClick={() => send("clash_ask", {}, "Risk and compliance has been asked.")}>I do not know, ask Risk and compliance</button></div>}
    {wrong}
  </article>;
}
