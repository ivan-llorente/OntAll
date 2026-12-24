"use client";
// What the parts of the page of a failure share: what the server says of it, and how something is sent.
import { type ReactNode, useRef, useState } from "react";
import type { Desk } from "@/lib/desk";
import type { Attempt } from "@/lib/experiment";
import { happened, type Named } from "@/lib/happened";
import { type Engine, useAfter } from "@/parts/parts";
import { Inside } from "../reply";

export type Kind = "text" | "topic" | "card" | "confirm";
type Piece = { kind: string; id: string; name: string };
export type Last = { running: boolean; stopping?: boolean; replies: Attempt[]; times: number; pass: number; of: number; lost: number; says?: string; by: string; at: string; model?: string; release?: number; cost?: number };
export type Step = { name: string; does: string; says: string; state: "ok" | "broken" | "off" | "unknown"; sure: boolean };
export type Failure = {
  experiment: number; asked: string; state: "new" | "watching" | "looking" | "assigned" | "solved" | "accepted"; market?: string; language: string; pass: number; of: number; lost: number; place: number; failed: number; next?: string; updated: unknown; can: boolean; reads: boolean; closed?: { how: string; experiment?: number; at: string; why?: string };
  has?: { mine: boolean; name: string }; reader?: string; readers: string[]; runs: number[]; names: Record<"topics" | "languages" | "markets", Record<string, string>>; replies: Attempt[]; passing?: number; correct?: "yes" | "no" | "unknown"; test?: { id: string };
  broke?: { layer: string; name: string; says: string; fix: string; sure: boolean; piece?: Piece; change?: unknown; check?: Kind; again: { of: number; same: number; layers: { n: number; name: string }[] }; points_to?: string; models: { model: string; experiment: number; passed: boolean; broke?: string }[]; also: { name: string; says: string; sure: boolean }[]; steps: Step[]; kept: boolean };
  cause?: { id: string; name: string; why?: string; notice?: string }; causes: { id: string; name: string; against?: string; to: string }[]; proposed?: string; opened_draft?: { id: number; title: string; state: keyof typeof DRAFT }; draft?: { new?: boolean };
  checks: Record<Kind, { why_not?: string; last?: Last }>; times: number; each?: number; engine: Engine; busy: boolean; passed?: number; done: { what: string; detail?: string; why?: string; by: string; at: string }[];
  facts: { opened: { name: string }[]; right: boolean | null; expected: { name: string }; delivered: boolean | null; looks?: [string, string[]][]; changed: boolean; lost: boolean; published: boolean; card?: { kind: string; id: string; name: string; text?: string; there: boolean; own: boolean } } };
export const DRAFT = { open: "open", returned: "sent back", in_review: "waiting for a signature", published: "published", rejected: "rejected", discarded: "discarded" };

/** Sends something about this failure. `at`: the part of the page to look at when it is done */
export type Send = (name: string, body: object, done: string, at?: string) => void;
export type Given = { desk: Desk; d: Failure; send: Send; busy: boolean };

/** Each part has its place, so that whoever sends something is taken to what follows */
export const Section = ({ id, title, children }: { id: string; title: string; children: ReactNode }) => <section className="panel"><h2 id={id} tabIndex={-1}>{title}</h2>{children}</section>;

/** A button that asks why before doing it. `beside`: what goes in the same row */
export function Reasoned({ name, label, cls, action, busy, send, beside }: { name: string; label: string; cls?: string; action: string; busy: boolean; send: (why: string) => void; beside?: ReactNode }) {
  const [open, setOpen] = useState(false), [why, setWhy] = useState(""), box = useRef<HTMLTextAreaElement>(null), after = useAfter();
  return <><div className="row">{beside}<button type="button" className={cls} aria-expanded={open} onClick={() => { setOpen(!open); after(() => box.current?.focus()); }}>{name}</button></div>
    {open && <div className="stack boxed"><label className="field narrow">{label}<textarea ref={box} rows={2} maxLength={2000} value={why} onChange={e => setWhy(e.target.value)} /></label><div className="row"><button type="button" className="main" disabled={busy} onClick={() => send(why)}>{action}</button></div></div>}</>;
}

const good = (r: Attempt) => r.outcome === "pass" ? ["Passes", "tag good"] : r.outcome === "fail" ? ["Does not pass", "tag bad"] : ["No answer", "tag"];
export const Reply = ({ r, named }: { r: Attempt; named: Named }) => <><p className="said-text">{r.reply || "(no text)"}</p>{!!r.problems.length && <p className={r.outcome === "fail" ? "wrong" : "note"}>{happened(r, named)}</p>}<Inside x={r} /></>;
export const Tried = ({ all, named }: { all: Attempt[]; named: Named }) => <ol className="attempts">{all.map((r, n) => <li key={n}><span className={good(r)[1]}>{good(r)[0]}</span><div className="stack"><Reply r={r} named={named} /></div></li>)}</ol>;
