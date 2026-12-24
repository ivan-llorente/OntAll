"use client";
// What the server says of a case, and what the list of the cases, the page of one and the complaints share: a complaint is also a case.
import { type ReactNode, useRef, useState } from "react";
import type { Refused } from "@/lib/desk";
import { sort, when } from "@/lib/words";
import { type Engine, useAct, useAfter } from "@/parts/parts";

export type Message = { id: number; who: "customer" | "model" | "person" | "code"; name: string; at: string; text: string; language?: string; translated?: string; wrote?: string };
export type Draft = { id: number; text: string; breaks: string[]; sentences: { text: string; refs: number[]; sourced: boolean; lost: string[] }[] };
export type Field = { name: string; label: string; number?: boolean; money?: boolean };
export type Proof = { id: string; text: string; origin?: string; at?: string };
export type Values = Record<string, string | number | null>;
export type Option = { action: string; target: string; name: string; thing: string; about: boolean; result: string; rule?: string; says: string; why?: string; policy?: { card: string; kind: string; name: string; country?: string }; chat: boolean; phone: boolean; sign?: boolean; prove?: boolean; may_ask?: boolean; fields: Field[]; proofs: Proof[] };
export type Basis = { n: number; kind: string; card: string; name: string; version?: number; country?: string; stopped?: boolean; internal?: boolean; steps?: string[]; text?: string; since?: string | null; never?: string | string[] };
export type Reported = { name: string; country?: string; says: string; harm: boolean; note?: string; decided?: string; at: string };
export type Asked = { id: number; name: string; state: string; state_says: string; says: string };
type Exception = Asked & { action: string; target: string; values: string; note?: string; chat: boolean; phone: boolean; fields: Field[]; parameters: Values; other?: Values };
type Second = Asked & { why?: string; asks?: string; proofs: Proof[]; proof: string[] };
type Row = { field: string; name: string; value: string; internal?: boolean };
export type Tried = { says: string; bad: boolean; action: string; rule?: string; text?: string };
export type Case = {
  number: string; title: string; kind: string; team: string; read: unknown; read_at: string; assigned?: string; mine: boolean; acts: boolean; can_take: boolean; labels: string[]; due?: string; overdue: boolean; state: keyof typeof TAG; state_says: string; secret: string[]; stop?: string; outcome?: string; complaint?: { number: string } | null;
  changed: { thing: string; field: string; name: string; before: string; now: string }[]; checked: { kind: string; id: string; name: string; target?: boolean; rows: Row[] }[]; known: boolean; asks: { text: string; by_model: boolean }; said: { what?: string; text: string }[]; contact?: Record<string, string> | null; tried: Tried[]; told: string[];
  earlier?: { team: string; by?: string; number: string; outcome: string; did: string[] }; talk: number; messages: Message[]; last: unknown; names: Record<string, string>; language: { mine: string; mine_name: string; to: string; name: string; says: string }; kept?: { text: string; by?: string } | null;
  help: { engine: Engine; prices: Record<string, number | null>; draft?: Draft | null }; basis: Basis[]; can: Option[]; services: { card: string; name: string; text: string; hours?: string; phone?: string; country?: string }[]; prepared: { id: number; says: string; state_says: string }[]; lacks: Record<string, Proof[]>; exceptions: Exception[]; seconds: Second[]; reports: Reported[]; wrong: Record<string, string>; teams: { id: string; name: string }[] };
/** What may be new without the person doing anything: it is asked for again and again */
export const fresh = ({ messages, prepared, exceptions, seconds, lacks, can }: Case) => ({ messages, prepared, exceptions, seconds, lacks, can });
export const decided = ({ prepared, exceptions, seconds, lacks, can }: Case) => JSON.stringify([exceptions, seconds, prepared, lacks, can.map(x => [x.sign, x.prove, x.result])]);

export const EVERY = 10000;      // ms between two looks at whether the customer has answered
export const TAG = { open: "", for_customer: "wait", passed: "", solved: "good" };
/** Asks the server for something of the case, with what the page had read, so that it says what has changed since then */
export type Ask = <T = any>(name: string, given?: object) => Promise<T>;
/** What there is now, and what to say of it */
export type Update = (got: any, said?: string) => void;
export const Secret = () => <span className="tag secret">Do not tell the customer</span>;
export const pieceName = (x: { kind: string; name: string; country?: string }) => `${sort(x.kind)} «${x.name}»${x.country ? `, ${x.country}` : ""}`;

/** The faults that this person has reported, with what was decided */
export const Reports = ({ all }: { all: Reported[] }) => <ul className="rows">{all.map((r, n) => <li key={n} className="stack tight"><div className="row"><b>«{r.name}»{r.country && `, ${r.country}`}</b><span className="tag">{r.says}</span>{r.harm && <span className="tag bad">It can do harm now</span>}</div>{r.note && <p>{r.note}</p>}<p className="note">{r.decided || `Nobody has decided yet. Reported on ${when(r.at)}.`}</p></li>)}</ul>;
export const Tries = ({ all }: { all: Tried[] }) => all.length ? <ul className="rows">{all.map((x, n) => <li key={n} className="stack tight"><div className="row"><span className={x.bad ? "tag bad" : "tag"}>{x.says}</span>{x.action}</div>{x.rule && <p className="note">{x.rule}</p>}{x.text && <p className="note">{x.text}</p>}</li>)}</ul> : <p className="note">The chat did not try to do anything.</p>;

/** Which piece at the side is lit, because somebody has asked what a sentence of the draft is based on */
export function useLit() {
  const box = useRef<HTMLDivElement>(null), [lit, setLit] = useState(0);
  return { box, lit, light: (n: number) => { const at = box.current?.querySelector<HTMLDetailsElement>(`details[data-n="${n}"]`); if (!at) return; setLit(n); at.open = true; at.scrollIntoView({ block: "nearest" }); at.querySelector("summary")!.focus({ preventScroll: true }); } };
}

/** A button that opens a form in its place, and gets the focus back when the form is left */
export function Opener({ name, cls, children }: { name: string; cls?: string; children: (leave: () => void) => ReactNode }) {
  const [open, setOpen] = useState(false), place = useRef<HTMLDivElement>(null), after = useAfter(), look = (what: string) => after(() => place.current?.querySelector<HTMLElement>(what)?.focus());
  return <div className="stack" ref={place}>{open ? children(() => { setOpen(false); look("button"); }) : <button type="button" className={cls} onClick={() => { setOpen(true); look("input,select,textarea,button"); }}>{name}</button>}</div>;
}

/** A form, with the button that sends it and what failed below. What is wrong gets the focus. `failed`: something else to do then */
export function Form({ go, work, leave, failed, cls = "boxed stack", under, children }: { go: string; work: () => Promise<unknown>; leave?: () => void; failed?: (e: Refused) => void; cls?: string; under?: ReactNode; children?: ReactNode }) {
  const node = useRef<HTMLDivElement>(null), act = useAct(), after = useAfter();
  async function send() {
    if (act.busy) return;
    let error: Refused | null = null;
    await act.run(async () => { try { await work(); } catch (e) { error = e as Refused; failed?.(error); throw e; } });
    if (error) after(() => node.current?.querySelector<HTMLElement>(`[name="${error!.field}"]`)?.focus());
  }
  return <div className={cls} ref={node}>{children}<div className="row"><button type="button" className="main" onClick={send}>{go}</button>{leave && <button type="button" className="plain" onClick={leave}>Cancel</button>}</div>{act.wrong}{under}</div>;
}
