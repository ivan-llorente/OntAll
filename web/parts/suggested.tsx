"use client";
// What the system suggests: at the side of the content, in the articles of a topic and in the topic map. Code has seen it by counting words, and says which ones.
import { type ReactNode, useCallback, useEffect, useRef, useState } from "react";
import type { Desk } from "@/lib/desk";
import { OpenDraft, useAct, useAfter } from "./parts";
import { To } from "./to";

const WAIT = 1500;
type Piece = { kind: string; id: string };
type Half = { id: string; topic: { name: string } };
type State = "open" | "later" | "fine";
export type Suggestion = {
  id: string; rule: "covers" | "overlap" | "same" | "contradict" | "twins" | "split" | "dry" | "source"; state: State; says: string; why: string; tested?: string[]; articles?: { id: string; name: string }[];
  pieces: Piece[]; change: boolean[]; pairs?: { a: Half; b: Half }[]; can: boolean };

const other = (x: Suggestion, id: string) => x.pairs![0].a.id === id ? x.pairs![0].b : x.pairs![0].a;
/** What it says in a table, in a few words. `id`: the article of that row */
export const short = (x: Suggestion, id: string) => ({ covers: "Not in the description", overlap: x.pairs?.[0] && `Like one in “${other(x, id).topic.name}”`, same: x.pairs?.[0] && `Repeated in “${other(x, id).topic.name}”`, contradict: "Contradicts another", twins: "Its linked one says another figure", split: "Answers two things", dry: "Very dry answer", source: "No source" })[x.rule];
const article = (id: string) => `/content/article/${encodeURIComponent(id)}`;

/** Two articles that stay apart on purpose */
export const Keep = ({ desk, act, a, b, changed }: { desk: Desk; act: ReturnType<typeof useAct>; a: string; b: string; changed: () => Promise<unknown> }) =>
  <button type="button" disabled={act.busy} onClick={() => act.run(async () => { await desk.call("twin_add", { a, b }); desk.say("Linked. You will be warned if their figures stop matching."); await changed(); })}>Keep both and warn me if they stop matching</button>;

/** One suggestion, with what can be done about it. `changed` is called when the list is not as it was */
export function One({ desk, x, changed }: { desk: Desk; x: Suggestion; changed: () => Promise<unknown> }) {
  const [state, setState] = useState(x.state), [asking, setAsking] = useState(false), [why, setWhy] = useState(""), act = useAct(), box = useRef<HTMLDivElement>(null), after = useAfter(), pair = x.pairs?.[0];
  const at = x.change.indexOf(true), piece = x.pieces[at], next = x.pieces[1 - at];      // the first of its pieces that this person may change
  const set = (to: State, reason: string) => act.run(async () => {
    await desk.call("suggestion_set", { id: x.id, state: to, was: state, reason }); setState(to); setAsking(false);
    if (to === "open") desk.say("It is back."); else { desk.say("Set aside."); after(() => box.current?.querySelector("button")?.focus()); }
  });
  if (state !== "open") return <div className="stack tight suggestion" ref={box}><p className="note">{state === "fine" ? "It is fine as it is" : "Not now"}: {x.says} It comes back if the piece changes.</p><div className="row"><button type="button" disabled={act.busy} onClick={() => set("open", "")}>Undo</button></div>{act.wrong}</div>;
  const open = (text: string, path: string, more: object) => <OpenDraft desk={desk} act={act} piece={piece} path={path} more={{ kind: piece.kind, card: piece.id, ...more }}>{text}</OpenDraft>;
  const organise = (text: string, more: Record<string, string>) => <OpenDraft desk={desk} act={act} piece={piece} path="/reorganise" more={{ card: piece.id, ...more }}>{text}</OpenDraft>;
  const does = (): ReactNode => ({
    covers: () => open("Make it easier to find", "", { ask: "find" }), split: () => organise("Split it", { op: "split" }), overlap: () => open("Clarify the descriptions", "", { with: next.id }), dry: () => open("Edit", "", {}), source: () => open("Edit", "", {}),
    same: () => <>{organise("Join them", { op: "join", with: next.id })}{pair && <Keep desk={desk} act={act} a={pair.a.id} b={pair.b.id} changed={changed} />}</>, contradict: () => null, twins: () => null })[x.rule]();
  return <div className="stack tight suggestion" ref={box}>
    <p><b>{x.says}</b></p><p className="note">{x.why}</p>{x.tested?.map(t => <p key={t}>{t}</p>)}
    {x.articles && <details className="fold"><summary>Which articles</summary><ul>{x.articles.map(a => <li key={a.id}><To href={article(a.id)}>{a.name}</To></li>)}</ul></details>}
    <div className="row">{at >= 0 && does()}{pair ? <To className="button" href="/topics/compare" more={{ a: pair.a.id, b: pair.b.id }}>See both</To> : ["dry", "source", "split"].includes(x.rule) && <To className="button" href={article(x.pieces[0].id)}>See it</To>}</div>
    {x.can && <><div className="row"><button type="button" className="plain" disabled={act.busy} onClick={() => set("later", "")}>Not now</button><button type="button" className="plain" data-fine onClick={() => setAsking(true)}>It is fine as it is</button></div>
      {asking && <form className="stack tight boxed" onSubmit={e => { e.preventDefault(); set("fine", why); }}><label className="field">Why, if you want to say it<input autoFocus maxLength={500} value={why} onChange={e => setWhy(e.target.value)} /></label>
        <div className="row"><button disabled={act.busy}>It is fine</button><button type="button" className="plain" onClick={() => { setAsking(false); after(() => box.current?.querySelector<HTMLElement>("[data-fine]")?.focus()); }}>Cancel</button></div></form>}</>}
    {act.wrong}
  </div>;
}

export type Got<T> = T & { state: "ready" | "working" | "failed" | "error"; error?: string };

/** Asks for something until it is worked out. `n` changes each time that something comes, for what has to begin again. `load(again, body)`: `again` works it out once more, and `body` is what to ask for from now on */
export function useFollow<T extends object>(desk: Desk, name: string, body: object, first: Got<T> | null = null) {
  const [got, setGot] = useState<{ data: Got<T> | null; n: number }>({ data: first, n: 0 }), wanted = useRef(body), turn = useRef(0), wait = useRef<ReturnType<typeof setTimeout>>(undefined);
  const load = useCallback(async (again = false, now?: object) => {
    clearTimeout(wait.current); if (now) wanted.current = now;
    const mine = ++turn.current, data = await desk.call<Got<T>>(name, { ...wanted.current, ...(again ? { again } : {}) }).catch(e => ({ state: "error", error: (e as Error).message }) as Got<T>);
    if (mine !== turn.current || !desk.alive()) return null;
    setGot(g => ({ data, n: g.n + 1 }));
    if (data.state === "working") wait.current = setTimeout(load, WAIT);
    return data;
  }, [desk, name]);
  useEffect(() => {
    wait.current = setTimeout(load, first ? WAIT : 0);
    if (first && first.state !== "working") clearTimeout(wait.current);
    return () => { clearTimeout(wait.current); turn.current++; };
  }, [load]);      // `first` is only for the beginning
  return { ...got, load };
}

/** What is said when they are not there */
export const Unready = ({ data, again }: { data: { state: string; error?: string }; again: () => void }) => data.state === "working" ? <p className="note">Being worked out. It takes a few seconds after something is published.</p>
  : <div className="notice"><p>{data.error ?? "They could not be worked out. The details are in the window where the server runs."}</p><button type="button" onClick={again}>Try again</button></div>;

/** What is open under each row of a table. When `n` changes, everything is closed again */
export function useOpened(n: number) {
  const [open, setOpen] = useState<{ n: number; all: string[] }>({ n, all: [] }), all = open.n === n ? open.all : [];
  return { all, flip: (key: string) => setOpen({ n, all: all.includes(key) ? all.filter(k => k !== key) : [key, ...all] }) };
}
export const Ask = ({ children, open, flip }: { children: ReactNode; open: boolean; flip: () => void }) => <button type="button" className="ask" aria-expanded={open} onClick={flip}>{children}</button>;
