// What the server says of the flows, for their pages.
export type Actor = "model" | "code" | "person" | "data";
export type Asked = { id: string; name: string; about: boolean; long: boolean };
export type Example = { name: string; says: string; month?: string };
export type Flow = { id: string; name: string; definition: string; team: string; starts: { id: "operator" | "customer" | "schedule"; name: string; asks: Asked[] }[]; examples: Example[] };
export type State = "working" | "person" | "signature" | "identity" | "waiting" | "stuck" | "finished" | "closed";
export type Short = { id: string; number: string; name: string; customer: string | null; country: string; state: State; says: string; yours: boolean; changed: string };
export type Customer = { id: string; name: string; country: string; things: Record<string, { id: string; says: string }[]> };
export type List = { flows: Flow[]; cases: Short[]; customers: Customer[]; model: boolean };
export type Way = { name: string; actor: Actor; signature: boolean; maybe: boolean };
export type Waits = {
  why?: string; says: { action: string; says: string }[]; fields: { id: string; says: string }[]; until?: string; left?: number;
  action?: string; name?: string; effect?: string; choices?: string[]; who?: string[]; choice?: string | null; by?: string | null; rules?: string[]; why_not?: string | null };
export type Case = Short & {
  team: string; definition: string; started: string; internal: boolean; verification: "none" | "basic" | "strong"; waits: Waits; facts: { name: string; says: string }[];
  simulated: { operation: string; told: { name: string; says: string }[]; at: string }[]; done: { actor: Actor; by: string | null; says: string; at: string }[]; way: Way[]; customers: { id: string; name: string }[] };
export type StepOf = { id: string; name: string; effect: string; actor: Actor; place: number; needs: string[]; rules: { id: string; says: string; shared: boolean }[]; proof: string; signature: string; loose: boolean; anyway: boolean };
export type Process = {
  id: string; name: string; definition: string; team: string; goal: string[]; /** Whether it is about one */ customer: boolean; steps: StepOf[]; country: string; countries: { id: string; name: string }[];
  questions: { step: string; says: string; times: number; when: Record<string, unknown> }[]; seen: number; stuck: number; whole: boolean };

export const TAG: Record<State, string> = { working: "tag", person: "tag wait", signature: "tag wait", identity: "tag wait", waiting: "tag", stuck: "tag bad", finished: "tag good", closed: "tag" };
