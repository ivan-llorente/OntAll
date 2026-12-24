"use client";
// Pieces that several pages in React show the same way. Those of screens/ have theirs in screens/parts.js.
import { Fragment, type ReactNode, useEffect, useRef, useState } from "react";
import { useFrame } from "@/frame/frame";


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

export const Facts = ({ rows }: { rows: [string, ReactNode][] }) => <dl className="facts">{rows.map(([name, value]) => <Fragment key={name}><dt>{name}</dt><dd>{value}</dd></Fragment>)}</dl>;

/** Calls `look` each `ms`, unless nobody is seeing the page, until it is closed. One look never begins before the earlier one has ended */
export function useEvery(ms: number, look: () => Promise<void>) {
  const now = useRef(look);
  useEffect(() => { now.current = look; });
  useEffect(() => {
    let on = true, t = setTimeout(async function again() {
      if (!document.hidden) await now.current();
      if (on) t = setTimeout(again, ms);
    }, ms);
    return () => { on = false; clearTimeout(t); };
  }, [ms]);
}
