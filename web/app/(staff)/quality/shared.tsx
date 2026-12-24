"use client";
// What the page of what to fix and that of one group share.
import type { Desk } from "@/lib/desk";
import type { useAct } from "@/parts/parts";

export type Kind = "unused" | "no_answer" | "unfair" | "promise" | "again" | "fault" | "confused";
/** Something seen in the conversations. `revision`: which one, for what is decided on it */
export type Group = { id: number; revision: number; kind: Kind; says: string; phrase?: string; about?: { kind: string; id: string; name: string }; country: string; languages: string[]; known: string; state: "open" | "fixing" | "not_problem"; back?: boolean; fixed?: string; divided?: boolean; invented?: boolean; piece?: unknown; draft?: number; assigned?: string; mine?: boolean; by?: string; reason?: string; proposes: boolean; conversations: number };

export const day = (at: string) => new Date(at).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
export const called = (r: Group) => r.kind === "no_answer" ? r.phrase ? `“${r.phrase}”` : r.says : r.about ? r.about.name : r.says;
export const Quote = ({ text }: { text?: string }) => <p className="quote small">{text ? `“${text}”` : "What the customer wrote is not kept any more."}</p>;
export const Marks = ({ r }: { r: Group }) => (r.back || r.fixed && r.state === "open" || r.divided || r.invented) && <div className="row">{r.back && <span className="tag wait">It is back: it has grown by half</span>}{r.fixed && r.state === "open" && <span className="tag wait">After the change of {day(r.fixed)}</span>}{r.divided && <span className="tag">Split by hand</span>}{r.invented && <span className="tag other">Invented</span>}</div>;
/** Opens a draft with the piece that the group is about */
export const Drafting = ({ desk, r, act }: { desk: Desk; r: Group; act: ReturnType<typeof useAct> }) =>
  <button type="button" disabled={act.busy} onClick={() => act.run(async () => { const d = await desk.call("quality_draft", { id: r.id, revision: r.revision }); await desk.visit(`/drafts/${d.id}`, { kind: d.kind, card: d.card }); })}>Create a draft</button>;
