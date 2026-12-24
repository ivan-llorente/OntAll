"use client";
// What the page of everybody and that of one person share. Whoever gives access asks, and whoever is responsible for that person decides.
// What each thing would let somebody do, and what is not allowed, is said by the server.
import { type ReactNode, useEffect, useRef, useState } from "react";
import type { Desk, Refused } from "@/lib/desk";
import { capital, many, when } from "@/lib/words";
import { Area, Fold, Wrong } from "@/parts/parts";
import { To } from "@/parts/to";

export type Scope = "departments" | "markets" | "languages" | "kinds";
export type Names = Record<Scope, Record<string, string>>;
type Limits = Partial<Record<Scope, string[]>>;
export type Request = { id: number; person: string; name: string; says: string[]; reason: string; by: string; at: string; can: boolean; here: boolean; decides?: string; withdraw: boolean };
type Item = Limits & { id: number; person: string; of: string; name: string; deputy_of?: string; says: string; until?: string; can: boolean; here: boolean; decides?: string; limits: Scope[]; used: number | null; last?: string };
export type Pending = { begun: string; due: string; notice?: string; items: Item[] };
export type Noted = { by: string; what: string; about?: string; says?: string; why?: string; at: string; decided?: string; answered?: string; how?: string };
export type Got = { done: string; moved?: string[] };
export type Again = (got?: Got) => Promise<void>;

const SCOPE: Record<Scope, [string, string]> = { departments: ["In which departments", "All the departments"], markets: ["In which countries", "All the countries"], languages: ["Which languages", "All the languages"], kinds: ["Which kinds of piece", "All the kinds"] };
export const day = (d?: string) => d ? new Date(`${d}T12:00:00`).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" }) : "";
export const used = (p: { used: number | null; last?: string }) => p.used === null ? "Its use is not counted" : p.used ? `${many(p.used, "signature")} in 6 months, the last one on ${day(p.last!.slice(0, 10))}` : "No signature in 6 months";
export const Day = ({ label, value, set, min, max }: { label: string; value: string; set: (value: string) => void; min?: string; max?: string }) => <label className="field">{label}<input type="date" min={min} max={max || undefined} value={value} onChange={e => set(e.target.value)} /></label>;

/** Sends something, and then shows what there is after it. If the server says that something has to be known first, it is asked again with that in view */
export function useSend(desk: Desk, again: Again) {
  const [busy, setBusy] = useState(false), [failed, setFailed] = useState<Refused | null>(null), [sure, setSure] = useState<{ says: string; yes: () => void } | null>(null), yes = useRef<HTMLButtonElement>(null);
  useEffect(() => { if (sure) yes.current?.focus(); }, [sure]);
  async function send(name: string, given: object, known = false) {
    setBusy(true); setFailed(null); setSure(null);
    try {
      const got = await desk.call<Got & { sure?: string[] }>(name, { ...given, ...(known ? { sure: true } : {}) });
      if (!desk.alive()) return;
      if (got.sure) setSure({ says: got.sure.join(" "), yes: () => send(name, given, true) }); else await again(got);
    } catch (e) { setFailed(e as Refused); }
    setBusy(false);
  }
  const wrong = <Wrong>{sure ? <><span>{sure.says}</span> <button type="button" className="danger" ref={yes} onClick={sure.yes}>Save it anyway</button> <button type="button" className="plain" onClick={() => setSure(null)}>Cancel</button></>
    : failed && <>{failed.message}{failed.status === 409 && <> <button type="button" onClick={() => again().catch(setFailed)}>See how it is now</button></>}</>}</Wrong>;
  return { busy, send, wrong, clear: () => { setFailed(null); setSure(null); } };
}

/** What was done, and what is asked of others because of it. It stays on the page */
export const Told = ({ got }: { got?: Got }) => <div className="stack tight" role="status">{got && <div className="notice good"><div className="stack tight"><p>{got.done}</p>{!!got.moved?.length && <ul>{got.moved.map(x => <li key={x}>{x}</li>)}</ul>}</div></div>}</div>;

// ---- Where a permission counts: for each limit, all of them or only some. Nothing is chosen beforehand for a new one
type Where = Partial<Record<Scope, { all: boolean; some: string[] }>>;
/** `now`: what there is, when it is to have less */
export const begin = (limits: Scope[], now?: Limits): Where => Object.fromEntries(limits.map(k => [k, now?.[k]?.length ? { all: false, some: now[k] } : { all: !!now || k === "kinds", some: [] }]));
export const where = (chosen: Where): Limits => Object.fromEntries(Object.entries(chosen).map(([k, x]) => [k, x.all ? [] : x.some.length ? x.some : undefined]));
export function Places({ names, limits, now, chosen, set }: { names: Names; limits: Scope[]; now?: Limits; chosen: Where; set: (chosen: Where) => void }) {
  return <>{limits.map(k => {
    const had = now?.[k] ?? [], ids = Object.keys(names[k]).filter(x => !had.length || had.includes(x)), x = chosen[k]!, quiet = k === "kinds";
    const group = <fieldset key={k}><legend className={quiet ? "only-read" : ""}>{SCOPE[k][0]}</legend><div className="row">
      {!had.length && <label className="check"><input type="checkbox" checked={x.all} onChange={e => set({ ...chosen, [k]: { all: e.target.checked, some: e.target.checked ? [] : x.some } })} />{SCOPE[k][1]}</label>}
      {ids.map(id => <label key={id} className="check"><input type="checkbox" checked={x.some.includes(id)} onChange={e => set({ ...chosen, [k]: { all: x.all && !e.target.checked, some: ids.filter(y => y === id ? e.target.checked : x.some.includes(y)) } })} />{capital(names[k][id])}</label>)}
    </div></fieldset>;
    return quiet ? <Fold key={k} title={SCOPE[k][0]}>{group}</Fold> : group;
  })}</>;
}

/** The answer of a management that does not use the console: the day, and how it was received */
type Answered = { on: string; how: string };
const NOT_YET: Answered = { on: "", how: "" };
const Received = ({ today, value, set }: { today: string; value: Answered; set: (value: Answered) => void }) => <div className="row"><Day label="When they answered" max={today} value={value.on} set={on => set({ ...value, on })} />
  <label className="field grow">How you received it<input maxLength={300} placeholder="An email, a meeting..." value={value.how} onChange={e => set({ ...value, how: e.target.value })} /></label></div>;

// ---- What waits for an answer
/** `alone`: in the page of its person, whose name is already there */
export function Asked({ r, desk, again, today, alone }: { r: Request; desk: Desk; again: Again; today: string; alone?: boolean }) {
  const { busy, send, wrong } = useSend(desk, again), [refusing, setRefusing] = useState(false), [why, setWhy] = useState(""), [noted, setNoted] = useState(NOT_YET), no = useRef<HTMLButtonElement>(null), outside = !r.here && r.can;
  const answer = (decision: string) => send("access_answer", { request: r.id, decision, ...(decision === "refuse" ? { reason: why } : {}), ...(outside ? noted : {}) });
  return <li className="stack tight">
    {!alone && <h3><To href={`/access/${encodeURIComponent(r.person)}`}>{r.name}</To></h3>}
    {r.says.map(x => <p key={x}>{x}</p>)}<p className="quote">{r.reason}</p>
    <p className="note">{r.by} asked for it, {when(r.at)}. {r.can && r.here ? "You decide." : r.here ? `${r.decides} decides.` : `${r.decides ?? "Nobody"} decides, and does not use this page${r.can ? ": note here what they answered." : "."}`}</p>
    {outside && <Received today={today} value={noted} set={setNoted} />}
    <div className="row">
      {r.can && <><button type="button" disabled={busy} onClick={() => answer("accept")}>Accept</button><button type="button" ref={no} disabled={busy} onClick={() => setRefusing(true)}>Refuse</button></>}
      {r.withdraw && <button type="button" className="plain" disabled={busy} onClick={() => send("access_withdraw", { request: r.id })}>Withdraw it</button>}
    </div>
    {refusing && <div className="stack boxed"><Area label="Why it is refused" value={why} set={setWhy} focus /><div className="row"><button type="button" disabled={busy} onClick={() => answer("refuse")}>Refuse it</button><button type="button" className="plain" onClick={() => { setRefusing(false); no.current?.focus(); }}>Cancel</button></div></div>}
    {wrong}
  </li>;
}
export const AllAsked = ({ all, ...rest }: { all: Request[]; desk: Desk; again: Again; today: string; alone?: boolean }) => !!all.length && <section className="panel"><h2>Asked for, without an answer</h2><ul className="rows">{all.map(r => <Asked key={r.id} r={r} {...rest} />)}</ul></section>;

type Common = { desk: Desk; again: Again; names: Names; alone?: boolean };
const DECISIONS = { keep: ["Keep", "Save: keep it", "Why, if you want to say it"], reduce: ["Reduce", "Save: reduce it", "Why"], remove: ["Remove", "Save: remove it", "Why"] };
type Decision = keyof typeof DECISIONS;
/** One permission in the review. Neither keeping, reducing nor removing it comes chosen */
function Reviewed({ x, desk, again, names, noted, alone }: Common & { x: Item; noted?: Answered }) {
  const { busy, send, wrong, clear } = useSend(desk, again), [chosen, setChosen] = useState<Decision | null>(null), [why, setWhy] = useState(""), [less, setLess] = useState(() => begin(x.limits, x)), [until, setUntil] = useState("");
  const pick = (k: Decision) => { setChosen(k); setWhy(""); setLess(begin(x.limits, x)); setUntil(""); clear(); };
  return <li className="stack tight">
    <div className="row">{!alone && <h3><To href={`/access/${encodeURIComponent(x.person)}`}>{x.of}</To></h3>}<b>{x.name}</b>{x.deputy_of && <span className="tag">Deputy of {x.deputy_of}</span>}</div>
    <p>{capital(x.says)}{x.until && `, until ${day(x.until)}`}.</p><p className="note">{used(x)}.</p>
    {x.can ? <>
      <div className="tabs choices" role="group" aria-label={`${x.of}: ${x.name}`}>{(Object.keys(DECISIONS) as Decision[]).map(k => <button key={k} type="button" aria-pressed={k === chosen} disabled={busy} onClick={() => pick(k)}>{DECISIONS[k][0]}</button>)}</div>
      {chosen && <div className="stack boxed">
        {chosen === "reduce" && <><Places names={names} limits={x.limits} now={x} chosen={less} set={setLess} /><Day label="Until, if it ends before" max={x.until} value={until} set={setUntil} /></>}
        <Area label={DECISIONS[chosen][2]} value={why} set={setWhy} />
        <div className="row"><button type="button" className="main" disabled={busy} onClick={() => send("access_review", { permission: x.id, decision: chosen, reason: why, ...(chosen === "reduce" ? { ...where(less), until } : {}), ...noted })}>{DECISIONS[chosen][1]}</button></div>
      </div>}
      {wrong}
    </> : <p className="note">{x.here ? `${x.decides} answers.` : `${x.decides ?? "Nobody"} answers, and somebody else has to note it.`}</p>}
  </li>;
}

export function Review({ r, today, ...rest }: Common & { r: Pending; today: string }) {
  const groups = [...Map.groupBy(r.items, x => x.decides ?? "Nobody")];
  return <section className="panel"><h2>{rest.alone ? "In the review" : `The review of ${day(r.begun)}`}</h2><p className="note">No option is marked beforehand. If nobody answers, it is suspended on {day(r.due)}.</p>
    {groups.map(([name, items]) => { const inside = <Together name={name} items={items} today={today} {...rest} />; return groups.length > 1 ? <Fold key={name} title={`${name}: ${many(items.length, "permission")}`}>{inside}</Fold> : <div key={name} className="stack">{!rest.alone && <h3>{name}</h3>}{inside}</div>; })}
  </section>;
}
function Together({ name, items, today, ...rest }: Common & { name: string; items: Item[]; today: string }) {      // what one person has to answer
  const outside = items.some(x => x.can && !x.here), [noted, setNoted] = useState(NOT_YET);
  return <>{outside && <><p className="note">{name} does not use this page. Write once when and how they answered, and then their answer about each permission.</p><Received today={today} value={noted} set={setNoted} /></>}
    <ul className="rows">{items.map(x => <Reviewed key={x.id} x={x} noted={outside ? noted : undefined} {...rest} />)}</ul></>;
}

export const Rows = ({ all }: { all: Noted[] }): ReactNode => <ul className="rows">{all.map((r, n) => <li key={n} className="stack tight"><p><b>{r.by}</b> {r.what}{r.about && ` ${r.about}`}.</p>{r.says && <p>{r.says}</p>}{r.why && <p className="quote">{r.why}</p>}
  <p className="note">{[when(r.at), r.decided && `${r.decided} decided it on ${day(r.answered)}. Received: ${r.how}`].filter(Boolean).join(". ")}</p></li>)}</ul>;
