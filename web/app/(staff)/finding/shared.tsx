"use client";
// What the table of the topics and the page of one topic do alike: run a test, follow it, and open the draft that would correct it.
import { useEffect, useRef } from "react";
import type { Desk } from "@/lib/desk";
import { many } from "@/lib/words";
import { type Engine, price, useAct } from "@/parts/parts";

export const HOME = "/finding", WAIT = 1500;
export type Run = { running: boolean; stopping: boolean; done: number; planned: number; of?: string; here: boolean; label: string };
/** What both pages get. `each`: what one phrase costs, if it is known */
export type Common = { run?: Run; can: boolean; busy: boolean; engine: Engine; each?: number; model?: string };
export type Fixable = { name: string; do?: "apart" | "improve"; change?: { kind: string; card: string }; instead?: { id: string; name: string } };
export type Act = ReturnType<typeof useAct>;
/** The draft that the address asks about. Without it, what is published */
export type Draft = string | null;
export const draftOf = (): Draft => new URLSearchParams(location.search).get("draft");
export const bodyOf = (draft: Draft) => draft ? { draft: Number(draft) } : {};

/** Asks how the run goes until it ends */
export function useFollow(desk: Desk, data: Common, load: () => Promise<unknown>) {
  const was = useRef(false), { run } = data;
  useEffect(() => {
    if (!run?.running) { if (was.current) desk.say(`Finished. Tested ${run?.done ?? 0} of ${run?.planned ?? 0}.`); was.current = false; return; }
    was.current = true; let t = setTimeout(ask, WAIT);
    function ask() { load().catch(() => { if (desk.alive()) t = setTimeout(ask, WAIT * 3); }); }
    return () => clearTimeout(t);
  }, [data]);
}

/** The run that is going on, or how the last one ended */
export function Running({ desk, run }: { desk: Desk; run?: Run }) {
  const act = useAct(); if (!run) return null;
  const text = `Tested ${run.done} of ${run.planned} phrases${run.of ? ` of ${run.of}` : ""}`, stopping = act.busy || run.stopping;
  if (!run.running) return run.done < run.planned && <p className="notice">{text}. The last test did not get to the end. What was done is kept.</p>;
  return <div className="stack boxed"><div className="row"><p>{text}{!run.here && `, ${run.label}`}</p><div className="push"><button type="button" disabled={stopping} onClick={() => act.run(() => desk.call("finding_stop"))}>{stopping ? "Stopping…" : "Stop"}</button></div></div>{act.wrong}<progress max={run.planned} value={run.done} aria-label="Phrases tested" /></div>;
}

/** A button that tests some phrases, with what it costs */
export const Tester = ({ desk, act, name, n, data, scope, draft, load, cls }: { desk: Desk; act: Act; name: string; n: number; data: Common; scope: object; draft: Draft; load: () => Promise<unknown>; cls?: string }) =>
  <button type="button" className={cls} disabled={act.busy || !n || !data.engine.ready || data.busy} onClick={() => act.run(async () => { await desk.call("finding_run", { scope, ...bodyOf(draft) }); desk.say("Testing…"); await load(); })}>Test {name} · {many(n, "phrase")} · {price(data.each == null ? null : data.each * n)}</button>;

/** What can be done with a topic. Without permission it is only said */
export function Fix({ desk, act, row, draft }: { desk: Desk; act: Act; row: Fixable; draft: Draft }) {
  if (!row.do) return <span className="note">Nothing</span>;
  const name = { apart: "Tell them apart", improve: "Improve the description" }[row.do], apart = row.do === "apart", { change } = row;
  if (!change) return <span>{name}</span>;
  return <button type="button" disabled={act.busy} aria-label={`${name}: ${row.name}${apart ? ` and ${row.instead!.name}` : ""}`} onClick={() => act.run(async () => desk.visit(`/drafts/${draft ?? (await desk.call("draft_open", { kind: change.kind, card: change.card })).id}`, { ...change, ...(apart ? { with: row.instead!.id } : {}) }))}>{name}</button>;
}
export const whose = (data: Common) => data.model && `Results with ${data.model}. ${data.model === data.engine.model ? "" : `The next test will be with ${data.engine.model}, the model of the chat now, and its results are not mixed with these. `}`;
