"use client";
// What the list of the tests, the page of one and the one of a new question share. Trying a test is free: only "Propose" calls the model.
import { type ReactNode, useEffect, useRef, useState } from "react";
import type { Desk, Refused } from "@/lib/desk";
import { Crumbs, type Engine, price, useAct } from "@/parts/parts";
import { To } from "@/parts/to";
import type { Body, Told } from "./form";

export const STATE = { active: ["Runs", "tag good"], retired: ["Withdrawn", "tag"], proposed: ["Waits to be accepted", "tag wait"], refused: ["Not accepted", "tag bad"], dropped: ["Did not go on", "tag"] };
export type State = keyof typeof STATE;
export const SETS = { questions: "Question", cases: "Request to act", conversations: "When a person comes in" };
export type Marked = { critical?: string; agreed?: boolean; reserved?: boolean };
export const NEEDS = "The test has to accept the good one and refuse the bad ones. If not, it cannot be saved.";

export const Trail = ({ children }: { children?: ReactNode }) => <Crumbs><To href="/experiments">Experiments</To>{children}</Crumbs>;
export const Panel = ({ title, children }: { title: string; children: ReactNode }) => <section className="panel"><h2>{title}</h2>{children}</section>;
/** Critical, with its reason, and reserved */
export const Marks = ({ t, reasons }: { t: Marked; reasons: Record<string, string> }) => <>{t.critical && <span className="tag wait">Critical: {reasons[t.critical].toLowerCase()}{!t.agreed && ", proposed"}</span>}{t.reserved && <span className="tag other">Reserved</span>}</>;
export const Accepts = ({ says }: { says: string[] }) => says.length ? <ul>{says.map((x, n) => <li key={n}>{x}</li>)}</ul> : <p className="note">It looks for nothing in what is said.</p>;
export const Written = ({ label, value, set, focus }: { label: string; value: string; set: (value: string) => void; focus?: boolean }) => <label className="field narrow">{label}<textarea rows={2} maxLength={2000} value={value} autoFocus={focus} onChange={e => set(e.target.value)} /></label>;

export type Tried = { says: string[]; examples: Told[]; more: string[]; stops?: string };
/** What is written, tried with the server a moment after it changes. `last`: what the server said the last time. `fresh`: it is about what is written now */
export function useTry<T extends Tried>(desk: Desk, body: object) {
  const [last, setLast] = useState<T | null>(null), [failed, setFailed] = useState<Refused | null>(null), [about, setAbout] = useState(""), first = useRef(true), now = JSON.stringify(body);
  useEffect(() => {
    let on = true; setFailed(null);
    const t = setTimeout(async () => {
      try { const got = await desk.call<T>("test_try", body); if (on) { setLast(got); setAbout(now); } } catch (e) { if (on) setFailed(e as Refused); }
    }, first.current ? 0 : 400);
    first.current = false;
    return () => { on = false; clearTimeout(t); };
  }, [now]);
  return { last, failed, fresh: about === now && !failed };
}

/** The AI proposes a form. `then` gets it */
export function Propose({ desk, engine, cost, body, then }: { desk: Desk; engine: Engine; cost?: number; body: object; then: (conditions: Body) => void }) {
  const { busy, run, wrong } = useAct(), ask = () => run(async () => { const x = await desk.call<{ conditions: Body }>("test_propose", body); if (desk.alive()) { then(x.conditions); desk.say("Proposed. Read it before saving."); } });
  return <><div className="row"><button type="button" disabled={busy || !engine.ready} onClick={ask}>{busy ? "Proposing…" : "Propose"}</button><span className="note">{engine.ready ? `The AI proposes a form and you decide. 1 call to ${engine.model}, ${price(cost || null)}.` : `${engine.key || engine.model} is not set, so the AI cannot propose one.`}</span></div>{wrong}</>;
}
