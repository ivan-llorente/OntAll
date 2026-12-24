"use client";
// What came out of a question of the tests with two versions of the content. The full check of a draft and its review say it the same way.

export type Asked = { asked?: string; where?: string; critical: string | null; reserved: boolean };
export type Side = { there: boolean; pass: number; of: number; lost: number };
export type Reads = keyof typeof READS;
const READS = { worse: ["Gets worse", "tag bad"], better: ["Improves", "tag good"], unclear: ["Not clear", "tag wait"], none: ["No result", "tag"] };

/** What came out on one side */
export const passes = (x: Side) => !x.there ? "Not checked: its card is not there" : `${x.of ? `${x.pass} of ${x.of}` : "No answer"}${x.lost ? `, ${x.lost} without an answer` : ""}`;
/** A question and its marks. Of a reserved one, only that it is reserved */
export const Question = ({ r }: { r: Asked }) => <><p>{r.asked ?? "A reserved question"}</p><div className="row">{r.where && <span className="note">{r.where}</span>}{r.critical !== null && <span className="tag wait">{r.critical ? `Critical: ${r.critical.toLowerCase()}` : "Critical"}</span>}{r.reserved && <span className="tag other">Reserved</span>}</div></>;
export const Read = ({ as }: { as: Reads }) => <span className={READS[as][1]}>{READS[as][0]}</span>;
