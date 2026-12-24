"use client";
// What the history of the experiments, one of them and the page of a failure share: what the server says of a run, and with what to run the tests.
import { type ReactNode, useState } from "react";
import type { Desk } from "@/lib/desk";
import type { Ran } from "@/lib/experiment";
import { type Engine, price, useAct } from "@/parts/parts";

export const SETS: Record<string, string> = { questions: "Questions", cases: "Requests to act", conversations: "When a person comes in" };
type Release = { id: number; note?: string; loaded: string; active: boolean; activated?: string };
export type Found = { releases: Release[]; models: (Engine & { each?: number; guess?: boolean })[]; runs: Ran[]; repeat: number; running: number | null };
export const dollars = (n: number) => n < 0.01 ? "less than $0.01" : `$${n.toFixed(2)}`, seconds = (n: number) => `${n < 10 ? n.toFixed(1) : Math.round(n)} s`;
export const when = (at: string) => new Date(at).toLocaleString("en-GB", { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" });
export const good = (r: Ran) => `${r.good} of ${r.done}`;
export const cards = (r: Ran) => r.release ? `Release ${r.release}${r.unpublished ? ", not published" : ""}${r.release_note ? `, ${r.release_note}` : ""}` : "Not known";
export const ran = (r: Ran) => r.purpose === "check" ? "Full check" : r.chosen.again ? `What did not pass in ${r.chosen.again}` : r.source ? "From a file" : r.chosen.waiting ? "New tests, not accepted yet"
  : [SETS[r.chosen.only!] || (r.chosen.limit ? "" : "Everything"), r.chosen.limit ? r.chosen.only ? "some" : "Short test" : ""].filter(Boolean).join(", ");

/** What was picked stays while the web is open. By company, the release to run with: while it is the published one, it follows what is published */
const kept = { releases: {} as Record<string, number | null>, model: "", repeat: true };

/** With what the tests run: the model, the cards, and whether what fails is asked again. `first`: the model that is proposed */
export function useRunner(desk: Desk, { models, releases, repeat: times }: Found) {
  const published = releases.find(r => r.active), fit = models.find(m => m.model === kept.model && m.ready) ?? models.find(m => m.ready) ?? models[0];
  const [model, setModel] = useState(fit.model), [release, setRelease] = useState((releases.find(r => r.id === kept.releases[desk.company]) ?? published ?? releases[0])?.id), [repeat, setRepeat] = useState(kept.repeat);
  return {
    ready: models.some(m => m.ready), model: models.find(m => m.model === model)!,
    /** What a button is going to cost */
    priced(n: number, name = model) { const each = models.find(m => m.model === name)?.each; return (each && n ? `, ${price(each * n)}` : "") + (repeat && n ? `, up to ${n * times} more if there are failures` : ""); },
    begin: async (body: object, against?: number) => { const { id } = await desk.api("test_run", { repeat, release: release ?? null, model, ...body }); await desk.visit(`/experiments/${id}`, { against }); },
    engines: <label className="field">Model<select value={model} onChange={e => { kept.model = e.target.value; setModel(e.target.value); }}>{models.map((m, n) => <option key={m.model} value={m.model} disabled={!m.ready}>{m.model}{!n && ", the one of the chat"}{!m.ready && ` (${m.key} is not set)`}</option>)}</select></label>,
    content: <label className="field">Cards<select value={release} onChange={e => { const id = Number(e.target.value); kept.releases[desk.company] = id === published?.id ? null : id; setRelease(id); }}>{releases.map(r => <option key={r.id} value={r.id}>{r.active ? `Published, release ${r.id}` : [`Release ${r.id}`, !r.activated && "not published", when(r.loaded), r.note].filter(Boolean).join(", ")}</option>)}</select></label>,
    repeats: <label className="check"><input type="checkbox" checked={repeat} onChange={e => { kept.repeat = e.target.checked; setRepeat(kept.repeat); }} />Repeat failures {times} times</label>,
  };
}

/** Those already talking finish, so it takes a moment */
export function Stop({ work, stopping }: { work: () => Promise<unknown>; stopping?: boolean }) {
  const { busy, run, wrong, failed } = useAct(), [asked, setAsked] = useState(false), off = busy || asked || !!stopping;
  return <><button type="button" disabled={off} onClick={async () => { if (await run(work)) setAsked(true); }}>{off ? "Stopping…" : "Stop"}</button>{failed && wrong}</>;
}

type Head = { name: string; cls?: string };
/** A table of figures, or one whose rows open something when they are pressed anywhere */
export const Listing = ({ heads, rows, cls = "" }: { heads: Head[]; rows: { key: string | number; cells: ReactNode[]; open?: () => void }[]; cls?: string }) => <div className={`table ${cls}`}><table>
  <thead><tr>{heads.map(h => <th key={h.name} scope="col" className={h.cls === "num" ? "num" : undefined}>{h.name}</th>)}</tr></thead>
  <tbody>{rows.map(({ key, cells, open }) => <tr key={key} onClick={open && (e => { if (!(e.target as Element).closest("a, button")) open(); })}>{cells.map((x, n) => <td key={n} className={heads[n].cls} data-of={heads[n].name}>{x}</td>)}</tr>)}</tbody>
</table></div>;
