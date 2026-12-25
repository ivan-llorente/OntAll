"use client";
// How a demand stands, said the same in the list and in its page.
export const HOME = "/demands";
/** What Python says of any demand. The days come already in words */
export type Stands = { id: string; standing: "in_force" | "coming" | "retired"; approved: boolean; version: number; since: string; retired_on: string | null; changed: string | null };

/** A day in the middle of a sentence: "on 14 October", or "today" */
export const on = (day: string) => day === "today" || day === "tomorrow" ? day : `on ${day}`;

/** Two facts that do not depend on each other: whether it applies, and whether somebody has approved it */
export const State = ({ d }: { d: Stands }) => <>
  {d.standing === "retired" ? <span className="tag">Retired since {d.retired_on}</span> : d.standing === "coming" ? <span className="tag other">Applies from {d.since}</span> : d.approved && <span className="tag good">In force</span>}
  {!d.approved && d.standing !== "retired" && <span className="tag wait">Loaded, not approved by anyone</span>}
</>;
