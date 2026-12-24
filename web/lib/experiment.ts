// What the replies of an experiment say, alone or beside another one. What counts is the first attempt of each test; the others say whether it always fails.
import type { Event } from "@/parts/trace";
import type { Failing, Named } from "./happened.ts";
import { words } from "./words.ts";

type Chosen = { only?: string; limit?: number; again?: number; waiting?: boolean };
export type Ran = { id: number; started: string; model: string; purpose?: string; chosen: Chosen; source?: string; release?: number; unpublished?: boolean; release_note?: string; code?: string; note?: string; good: number; done: number; tried: number; cost: number | null; seconds: number | null };
/** How one attempt of a test ended. Without an answer, or with its card not there, it is neither right nor wrong */
export type Attempt = Failing & { attempt: number; outcome: "pass" | "fail" | "error" | "not_checked"; reply?: string; trace: Event[] };

export const wrong = (x: Attempt) => x.outcome === "fail", checked = (x: Attempt) => wrong(x) || x.outcome === "pass";
export const some = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;

export type Result = Attempt & { position: number; item?: string; item_version?: number; kind: string; asked: string; language: string; market?: string; about?: string; reserved?: boolean; only_topic?: boolean; seconds: number | null };
export type Layer = { id: string; name: string; does: string; fix: string; items: string[] };
export type Seen = { state: string; correct?: string; cause?: string; who?: string };
export type Report = Ran & { company: string; running: boolean; planned: number; repeat: number; talks: number; errors: number; not_checked: number; used?: { calls?: number; judge?: { cost?: number } }; results: Result[]; topics?: { names: Record<string, string>; without: string[] }; names: { markets: Record<string, string>; languages: Record<string, string> }; failures?: Record<string, Seen>;
  broke?: { layers: Layer[]; models: { model: string; experiment: number; failed: number; tried: number; layers: Record<string, number> }[]; every: string[]; unknown: number; kept: boolean; tests: Record<string, { name: string }> } | null };
export type Change = "" | "same" | "broken" | "fixed";
export type Reading = ReturnType<typeof reading>;

export function reading(r: Report, other: Report | null) {
  const first = r.results.filter(x => x.attempt === 1), others = new Map<number, Result[]>(first.map(x => [x.position, []]));
  for (const x of r.results) if (x.attempt > 1) others.get(x.position)?.push(x);
  const again = (x: Result) => { const all = others.get(x.position)!, pass = all.filter(y => y.outcome === "pass").length, fail = all.filter(wrong).length; return { all, pass, of: pass + fail, lost: all.length - pass - fail }; };
  const weight = (x: Result) => { const { pass, of } = again(x); return !of ? 2 : !pass ? 0 : pass < of ? 1 : 3; };      // those that always fail first, and last those that did not fail again
  const before = other && !r.running ? pairs(first, other.results.filter(x => x.attempt === 1)) : new Map<Result, Result>();
  const change = (x: Result): Change => { const y = before.get(x); return !y || !checked(y) || !checked(x) ? "" : wrong(y) === wrong(x) ? "same" : wrong(x) ? "broken" : "fixed"; };
  const named: Named = { topic: id => r.topics?.names[id] || words(id), language: id => r.names.languages[id] || id, market: id => r.names.markets[id] || id };
  return {
    first, again, before, change, named, failed: first.filter(wrong).sort((a, b) => weight(a) - weight(b) || a.position - b.position), none: first.filter(x => !checked(x)),
    /** Those whose question changed between the two */ moved: [...before].filter(([x, y]) => x.item_version && y.item_version && x.item_version !== y.item_version).map(([x]) => x),
    meaning: (x: Result) => { const { pass, of } = again(x); return !of ? "Not repeated" : !pass ? "Always fails" : pass < of ? "Sometimes it passes" : "It did not happen again"; },
    tally: (x: Result) => { const { all, pass, of, lost } = again(x); return `The other ${some(all.length, "time")}: ${pass} of ${of} pass${lost ? `, ${lost} without an answer` : ""}`; },
    where: (x: Result) => x.reserved ? "Not shown" : [x.market ? named.market(x.market) : x.about, named.language(x.language)].filter(Boolean).join(", "),
  };
}

/** The title: it counts questions, not attempts. What did not fail again still counts as a failure */
export function heading(r: Report, { failed, again }: Reading) {
  if (r.running) return `Experiment ${r.id} is running`;
  const bad = failed.length, never = failed.filter(x => { const { pass, of } = again(x); return of > 0 && !pass; }).length, tail = r.not_checked ? `. ${r.not_checked} ${r.not_checked === 1 ? "was" : "were"} not checked` : "";
  if (!r.done) return `No question gave a result${tail}`;
  if (!bad) return (r.done === 1 ? "The question passes" : `All ${r.done} questions pass`) + tail;
  const known = r.repeat && r.results.some(x => x.attempt > 1 && checked(x));
  const rest = !known ? "" : bad === 1 ? never ? ", and it always fails" : ", but it does not always fail" : !never ? ", but none always fails" : never === bad ? ", and all of them always fail" : `, and only ${never} always ${never === 1 ? "fails" : "fail"}`;
  return `${bad} of ${some(r.done, "question")} ${bad === 1 ? "does" : "do"} not pass${rest}${tail}`;
}

const test = (x: Result) => JSON.stringify([x.kind, x.language, x.asked]);
/** Each result with that of the same test in the other one: by its id or, in the earliest runs, by its words. Old files do not say which customer it was, so there the order decides */
function pairs(now: Result[], then: Result[]) {
  const known = new Map(then.filter(y => y.item).map(y => [y.item, y])), found = new Map<Result, Result>();
  for (const x of now) if (x.item && known.has(x.item)) found.set(x, known.get(x.item)!);
  const used = new Set(found.values()), left = new Map<string, Result[]>();
  for (const y of then) if (!used.has(y)) left.set(test(y), [...left.get(test(y)) ?? [], y]);
  for (const x of now) {
    if (found.has(x)) continue;
    const all = (left.get(test(x)) ?? []).filter(y => !x.item || !y.item), y = all.find(y => y.about === x.about) ?? (all[0] && (!all[0].about || !x.about) ? all[0] : null);
    if (y) { found.set(x, y); left.set(test(x), left.get(test(x))!.filter(z => z !== y)); }
  }
  return found;
}
