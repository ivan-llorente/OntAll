"use client";
// Pieces that several pages in React show the same way. Those of screens/ have theirs in screens/parts.js.
import { Fragment, type ReactNode, useEffect, useRef, useState } from "react";
import { useFrame } from "@/frame/frame";
import type { Desk, More, Refused } from "@/lib/desk";

/** A few choices, one at a time */
export function Choices<T>({ label, all, now, pick, cls = "tabs" }: { label: string; all: [T, string][]; now: T; pick: (value: T) => void; cls?: string }) {
  return <div className={cls} role="group" aria-label={label}>{all.map(([value, text]) => <button key={text} type="button" aria-pressed={value === now} onClick={() => pick(value)}>{text}</button>)}</div>;
}

/** A command to copy */
export function Command({ children }: { children: string }) {
  const { say } = useFrame(), [copied, setCopied] = useState(false), code = useRef<HTMLElement>(null);
  async function copy() {
    try { await navigator.clipboard.writeText(children); setCopied(true); say("Copied"); setTimeout(() => setCopied(false), 2000); } catch { getSelection()?.selectAllChildren(code.current!); }
  }
  return <div className="command"><code ref={code}>{children}</code><button type="button" aria-label={`Copy: ${children}`} onClick={copy}>{copied ? "Copied" : "Copy"}</button></div>;
}

/** Who did something, and what */
export const Step = ({ by, children }: { by: "model" | "code" | "person" | "data"; children: ReactNode }) =>
  <li><span className={`by by-${by}`}>{by[0].toUpperCase() + by.slice(1)}</span><div><p>{children}</p></div></li>;

/** What went wrong, said at once to whoever listens to the page */
export const Wrong = ({ children }: { children?: ReactNode }) => <p className="wrong" role="alert">{children}</p>;

export const Facts = ({ rows }: { rows: [string, ReactNode][] }) => <dl className="facts">{rows.map(([name, value], n) => <Fragment key={n}><dt>{name}</dt><dd>{value}</dd></Fragment>)}</dl>;

/** A table that is a block for each row on a narrow screen. The first cell of each row is its title. `under`: what is open below it, in rows of their own */
export const Table = ({ heads, rows, cls = "" }: { heads: string[]; rows: { key: string | number; cells: ReactNode[]; under?: ReactNode[] }[]; cls?: string }) => <div className={`table ${cls}`}><table>
  <thead><tr>{heads.map(h => <th key={h} scope="col">{h}</th>)}</tr></thead>
  <tbody>{rows.map(({ key, cells: [first, ...cells], under }) => <Fragment key={key}><tr><th className="title" scope="row">{first}</th>{cells.map((x, n) => <td key={heads[n + 1]} data-of={heads[n + 1]}>{x}</td>)}</tr>
    {under?.map((x, n) => <tr key={n} className="opened"><td className="whole" colSpan={heads.length}>{x}</td></tr>)}</Fragment>)}</tbody>
</table></div>;

/** Calls `look` each `ms` until the page is closed: not while nobody is seeing it, and at once when somebody comes back to it. One look never begins before the earlier one has ended */
export function useEvery(ms: number, look: () => Promise<void>) {
  const now = useRef(look);
  useEffect(() => { now.current = look; });
  useEffect(() => {
    let on = true, busy = false, t = setTimeout(again, ms);
    async function again() {
      if (busy) return;
      clearTimeout(t); busy = true;
      if (!document.hidden) await now.current();
      busy = false;
      if (on) t = setTimeout(again, ms);
    }
    const back = () => { if (!document.hidden) again(); };
    document.addEventListener("visibilitychange", back);
    return () => { on = false; clearTimeout(t); document.removeEventListener("visibilitychange", back); };
  }, [ms]);
}

/** A text in pieces, as the server compares two versions: the odd ones are what the other does not have */
export const Marked = ({ all, tag: Tag }: { all: string[]; tag: "ins" | "del" | "mark" }) => <p className="said-text">{all.map((t, n) => n % 2 ? <Tag key={n}>{t}</Tag> : t)}{!all.join("") && <span className="note">Nothing</span>}</p>;

/** Something to do after the next painting: usually, where to look */
export function useAfter() {
  const todo = useRef<(() => void) | null>(null);
  useEffect(() => { const work = todo.current; todo.current = null; work?.(); });
  return (work: () => void) => { todo.current = work; };
}

/** Sends something: `busy` while it goes, and `wrong` says beside the button what failed. If somebody else had changed it meanwhile, `again` brings how it is now */
export function useAct(again?: () => Promise<unknown>) {
  const [busy, setBusy] = useState(false), [failed, setFailed] = useState<Refused | null>(null);
  async function run(work: () => Promise<unknown>) {
    setBusy(true); setFailed(null);
    try { await work(); return true; } catch (e) { setFailed(e as Refused); return false; } finally { setBusy(false); }
  }
  const wrong = <Wrong>{failed && <>{failed.message}{failed.status === 409 && again && <> <button type="button" onClick={() => again().catch(setFailed)}>See how it is now</button></>}</>}</Wrong>;
  return { busy, run, wrong, failed, clear: () => setFailed(null) };
}

export const Fold = ({ title, open, children }: { title: string; open?: boolean; children: ReactNode }) => <details className="fold" open={open}><summary>{title}</summary>{children}</details>;

/** A text of several lines, with its name and what helps to write it */
export const Area = ({ label, help, value, set, rows = 2, max = 2000, focus, required }: { label: string; help?: string; value: string; set: (value: string) => void; rows?: number; max?: number; focus?: boolean; required?: boolean }) =>
  <label className="field">{label}<textarea rows={rows} maxLength={max} value={value} autoFocus={focus} required={required} onChange={e => set(e.target.value)} />{help && <small>{help}</small>}</label>;

const RISK = { low: ["Low risk", "tag"], medium: ["Medium risk", "tag wait"], high: ["High risk", "tag bad"] };
export type Level = keyof typeof RISK;
export const Risk = ({ level }: { level: Level }) => <span className={RISK[level][1]}>{RISK[level][0]}</span>;

export type Source = { where: string; proves?: string; sentence?: string };
/** Where a fact was taken from */
export function Origin({ sources }: { sources?: Source[] }) {
  if (!sources?.length) return "No source noted";
  const all = sources.map((x, n) => <div key={n}>{/^https?:\/\//.test(x.where) ? <a href={x.where} target="_blank" rel="noopener noreferrer" className="out">{x.where}</a> : <span>{x.where}</span>}
    {x.proves && <p className="note">It proves: {x.proves}</p>}{x.sentence && <p className="note">It says: “{x.sentence}”</p>}</div>);
  return all.length === 1 ? all[0] : <div className="stack">{all}</div>;
}

/** Where a page is, with the way back */
export const Crumbs = ({ children }: { children: ReactNode }) => <nav className="crumbs" aria-label="Where you are">{children}</nav>;

/** Opens the draft that this person has with a piece, or a new one. `path` and `more`: which of its pages, and what it needs to know */
export const OpenDraft = ({ desk, act, piece: { kind, id }, path = "", more, cls, children }: { desk: Desk; act: ReturnType<typeof useAct>; piece: { kind: string; id: string }; path?: string; more?: More; cls?: string; children: ReactNode }) =>
  <button type="button" className={cls} disabled={act.busy} onClick={() => act.run(async () => desk.visit(`/drafts/${(await desk.call("draft_open", { kind, card: id })).id}${path}`, more ?? { kind, card: id }))}>{children}</button>;

/** Two texts beside each other, with what one has and the other does not */
export const Versus = ({ before, after, names = ["Before", "After"] }: { before: string[]; after: string[]; names?: [string, string] }) => <div className="versus"><div><h4>{names[0]}</h4><Marked all={before} tag="del" /></div><div><h4>{names[1]}</h4><Marked all={after} tag="ins" /></div></div>;

export type Engine = { model: string; ready: boolean; key: string };
export const NoModel = ({ engine }: { engine: Engine }) => <div className="notice"><p>{engine.key} is not set, so the model cannot be called. Stop the server, set it and start it again.</p></div>;
/** What a call to the model may cost */
export const price = (n?: number | null) => n == null ? "price not known yet" : n < 0.01 ? "less than $0.01" : `about $${n.toFixed(2)}`;

/** For a part that is painted again by itself: `hold` notes where the keyboard is, and what it returns puts it back once the page is painted, or in the box if that is no longer there */
export function useHold(box: { current: HTMLElement | null }) {
  const after = useAfter();
  return () => {
    const had = document.activeElement, inside = !!box.current?.contains(had), id = had?.id;
    return () => { if (inside) after(() => { if (document.activeElement === document.body) ((id && document.getElementById(id)) || box.current)?.focus({ preventScroll: true }); }); };
  };
}
