"use client";
// What the editor of the rules and the review of a change say the same way: where a rule is, which way it goes, and a decision that would be another.
import { To } from "./to";

export type Kind = "policy" | "action";
export type Case = { n: number; way: keyof typeof RESULT; real: boolean; reference?: string; situation: string; before: { says: string }; after: { says: string; text?: string }; wanted?: boolean | null; mine?: boolean; by?: string };
export type Replay = { days: number; at: string; same: number; allowed: number; refused: number; other: number; unknown: number; total: number; changes: number; few: boolean; more?: boolean; old?: boolean; cases: Case[] };

export const at = (kind: Kind, id: string) => `/policies/${kind === "action" ? "actions/" : ""}${encodeURIComponent(id)}`;
export const WAY: Record<string, string> = { widens: "tag wait", mixed: "tag wait", restricts: "tag good" };
export const STATE: Record<string, string> = { open: "being written", returned: "sent back", in_review: "waiting for a signature", scheduled: "signed" };
const RESULT = { allowed: ["It becomes allowed", "tag wait"], refused: ["It becomes refused", "tag bad"], other: ["Something else is asked for first", "tag"] };

export const figures = (r: Replay) => `${r.same.toLocaleString("en-GB")} the same, ${r.allowed} become allowed, ${r.refused} become refused${r.other ? `, ${r.other} are asked for something else first` : ""}, ${r.unknown} cannot be checked.`;

/** A decision that changes, in words: which one, what happened and what would */
export const Told = ({ c }: { c: Case }) => <><div className="row"><span className={RESULT[c.way][1]}>{RESULT[c.way][0]}</span>{!c.real ? <span className="tag other">Invented</span> : c.reference ? <To href={`/conversations/${c.reference}`}>Conversation {c.reference}</To> : <span className="note">A real decision</span>}</div>
  <p>{c.situation}</p><p className="note">Until now: {c.before.says}. With the change: {c.after.says}.</p>{c.after.text && <p className="note">The customer would hear: “{c.after.text}”</p>}</>;
