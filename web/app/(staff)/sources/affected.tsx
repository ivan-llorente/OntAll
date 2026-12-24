"use client";
// "What this version changes", in the page of a source: the pieces that its new version touches, and the button that writes their drafts.
import type { Desk } from "@/lib/desk";
import { many } from "@/lib/words";
import { type Engine, NoModel, price, useAct } from "@/parts/parts";
import { on } from "@/parts/signing";

type Touched = { name: string; sentences?: string[]; text?: string; how?: string };
export type Compare = { nothing: boolean; version: number; says: string; on?: string; pieces: number; calls: number; cost?: number; engine: Engine; busy: boolean; may: boolean; list: Touched[]; lost: Touched[] };

export function Affected({ desk, source, r, done }: { desk: Desk; source: number; r: Compare; done: () => Promise<unknown> }) {
  const { busy, run, wrong } = useAct(), cost = price(r.cost);
  const part = (title: string, note: string, all: Touched[]) => !!all.length && <><h3>{title}</h3><p className="note">{note}</p><ul className="rows">{all.map((x, n) => <li key={n} className="stack tight"><b>{x.name}</b>{(x.sentences ?? [x.text]).map((t, i) => <p key={i} className="note said-text">“{t}”</p>)}</li>)}</ul></>;
  const apply = () => run(async () => { await desk.call("source_apply", { source, version: r.version }); desk.say(r.pieces ? "Writing the drafts…" : "Told."); await done(); });
  return <section className="panel"><h2>What version {r.version} changes in the pieces</h2><p className="strong">{r.says}</p>
    {part("Written again", "A draft with the before and after, for somebody to sign.", r.list.filter(x => x.how === "again"))}
    {part("Only the link to the document", "The document says the same with other words, so the sentence stays.", r.list.filter(x => x.how === "link"))}
    {part("Without a proof", "The passage is no longer there. What is published stays, and its owner decides.", r.lost)}
    {r.on && <p className="notice">This version is valid from {on(r.on)}. The drafts can be signed now, and they are published when that day begins.</p>}
    {r.calls && !r.engine.ready ? <NoModel engine={r.engine} /> : r.busy ? <p className="notice">Another run is going on now. Wait until it finishes.</p>
      : r.may ? <div className="row"><button type="button" className="main" disabled={busy} onClick={apply}>{r.pieces ? `Change ${many(r.pieces, "piece")}` : "Tell their owners"}</button><span className="note">{r.calls ? `${many(r.calls, "call")} to the model (${r.engine.model}). ${cost[0].toUpperCase()}${cost.slice(1)}.` : "It does not call the model."}</span></div>
      : <p className="note">Only the owner of its department can apply it.</p>}{wrong}</section>;
}
