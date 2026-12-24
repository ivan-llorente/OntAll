
export type Result = "done" | "refused" | "failed" | "unknown" | "halfway" | "app" | "person" | "answered" | "nothing";
/** A conversation in a list: without what was said */
export type Row = { number: number; cases: string[]; result: Result; says: string; at: string; lost: boolean; test: boolean; agent: boolean; action?: string; country?: string; language?: string };
const TAG: Record<Result, string> = { done: "good", refused: "bad", failed: "bad", unknown: "wait", halfway: "wait", app: "wait", person: "other", answered: "", nothing: "" };
export const Ended = ({ r }: { r: { result: Result; says: string } }) => <span className={`tag ${TAG[r.result]}`}>{r.says}</span>;
export const LOST = "Promised, and nobody has it";
