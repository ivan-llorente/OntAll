"use client";
// One action in one country, /autonomy/<action>?market=, with its plan, its next phase and the way back.
// Whether it can move on, and everything that is counted, is said by the server. The button only asks.
import { type ReactNode, useRef, useState } from "react";
import { Screen, useRest } from "@/frame/screen";
import { type Desk, Refused } from "@/lib/desk";
import { and, capital, many, or, when } from "@/lib/words";
import { Area, Facts, Fold, useAct, useAfter } from "@/parts/parts";
import { stops, useStopper } from "@/parts/stopping";
import { To } from "@/parts/to";
import type { List } from "../page";
import { able, path, type Phase, type State, TAG } from "../shared";

type Plan = { id: number; by: string; at: string; signed: string[]; phases: (Phase & { cases?: number; days?: number })[]; stop_when: { name: string; most: number }[]; reason: string };
type One = Phase & {
  name: string; country: string; level: string; department: string; markets: Record<string, string>; stopped?: boolean; figure?: string; since?: string; by?: string; reason?: string; notice?: string; can: { move: boolean; back: boolean }; back: Phase[]; steps: Phase[]; compared: number; signers: string[][];
  next?: Phase & { plan: number; phase: number; ok: boolean; missing: string[]; conditions: { name: string; says: string; ok: boolean | null }[] }; plan?: Plan; phase?: number; pending?: Plan & { mine: boolean; can: boolean; waits_for: string[][] }; rejected?: { by: string; at: string; why: string };
  history: { by: string; what: string; from?: string; to?: string; why?: string; at: string }[] };
type Send = (name: string, given: object, done: string) => Promise<void>;
type Common = { d: One; send: Send; again: () => Promise<void> };
const LIMITS = [["not_applied", "Not applied"], ["complaints", "Complaints"], ["corrected", "Corrected by a person"]] as const;
const short = (s: { state: State; share: number; says: string }) => s.state === "chat" ? `${s.share} %` : s.says;

export default function Action() {
  const [action] = useRest();
  return <Screen name="autonomy" exact={false} load={async desk => {
    let market = new URLSearchParams(location.search).get("market");
    if (!market) {      // an address without a country: the first one that has it
      const a = (await desk.call<List>("autonomy_list")).actions.find(x => x.id === action);
      if (!a) throw new Refused("There is no such action for the customers' chat in what is published now.", 400);
      market = Object.keys(a.cells)[0];
    }
    const [first, halted] = await Promise.all([desk.call<One>("autonomy_get", { action, market }), stops(desk, "action", action)]);
    return { action, market, first, halted };
  }}>{(desk, data) => <There desk={desk} {...data} />}</Screen>;
}

function There({ desk, action, market, first, halted }: { desk: Desk; action: string; market: string; first: One; halted: Awaited<ReturnType<typeof stops>> }) {
  const [d, setData] = useState(first), [turn, setTurn] = useState(0), body = useRef<HTMLDivElement>(null), after = useAfter();
  const show = (got: One) => { setData(got); setTurn(t => t + 1); };
  const again = async () => { const got = await desk.call<One>("autonomy_get", { action, market }); if (desk.alive()) show(got); };
  const send: Send = async (name, given, done) => { const got = await desk.call<One>(name, { action, market, ...given }); if (!desk.alive()) return; show(got); desk.say(done); after(() => body.current?.querySelector<HTMLElement>("h2")?.focus({ preventScroll: true })); };
  const stop = useStopper(desk, "action", action, halted, { markets: [market], then: again }), common: Common = { d, send, again: async () => { await again(); desk.say("This is how it is now."); } };
  const pending = d.pending && <Pending p={d.pending} {...common} />, write = d.can.move && !d.pending && d.steps.length > 1;      // whoever comes to sign finds it first
  return <>
    <div className="head">
      <div><p className="small"><To href="/autonomy">What the chat can do by itself</To></p><h1>{d.name} in {d.country}</h1><p className="note">{capital(d.level)} {d.department}.</p></div>
      <div className="row">{Object.keys(d.markets).length > 1 && <label className="field">Country<select value={market} onChange={e => desk.visit(path(action), { market: e.target.value })}>{Object.entries(d.markets).map(([id, name]) => <option key={id} value={id}>{name}</option>)}</select></label>}{stop.button}</div>
    </div>
    <div>{stop.node}</div>
    <div className="stack wide" ref={body} key={turn}>
      {d.notice && <div className="notice bad"><p>{d.notice}</p></div>}
      <div className="columns autonomy-one">
        <div className="stack wide">{d.pending?.can && pending}<Now {...common} /><Next {...common} />{d.can.back && !!d.back.length && <Back {...common} />}</div>
        <aside className="stack wide">
          {!d.pending?.can && pending}
          {d.rejected && !d.pending && <div className="notice"><p>{d.rejected.by} rejected your last plan, {when(d.rejected.at)}: “{d.rejected.why}”</p></div>}
          {d.plan && <Box name="The plan in force"><p className="note">Written by {d.plan.by} and approved by {and(d.plan.signed)}.</p><Steps plan={d.plan} here={d.phase} /></Box>}
          {write ? d.plan ? <Fold title="Write another plan"><Write {...common} /></Fold> : <Box name="Write a plan"><Write {...common} /></Box>
            : !d.plan && !d.pending && <Box name="The plan"><p>{d.steps.length > 1 ? "Nobody has written one." : d.state === "person" ? "Its level does not let the chat go further than this." : "It has already gone as far as it can."}</p></Box>}
          <Past all={d.history} />
        </aside>
      </div>
    </div>
  </>;
}

const Box = ({ name, children }: { name: string; children: ReactNode }) => <section className="panel boxed stack"><h2 tabIndex={-1}>{name}</h2>{children}</section>;

function Now({ d, send, again }: Common) {
  const { busy, run, wrong } = useAct(again), [reason, setReason] = useState(""), rows: [string, ReactNode][] = [["What the customers get", <span key="now" className={d.stopped ? "tag bad" : TAG[d.state]}>{d.stopped ? `Stopped. It was in “${d.says}”` : d.says}</span>]];
  if (d.figure) rows.push(["Since then", d.figure]);
  rows.push(["Since", `${d.since ? when(d.since) : "The beginning"}${d.by ? `, by ${d.by}` : ""}`]);
  if (d.reason) rows.push(["Why", d.reason]);
  return <Box name="Now"><Facts rows={rows} />
    {d.can.back && d.by && !d.reason && d.history[0]?.what.startsWith("took") && <>      {/* it was urgent, and the reason can be written now */}
      <Area label="Why it went back" value={reason} set={setReason} /><div className="row"><button type="button" disabled={busy} onClick={() => run(() => send("autonomy_reason", { reason }, "Saved."))}>Save the reason</button></div>{wrong}</>}
  </Box>;
}

function Next({ d, send, again }: Common) {
  const { busy, run, wrong } = useAct(again), n = d.next;
  if (!n) return d.state === "chat" && d.share === 100 ? null : <Box name="Next phase"><p>{d.pending ? "There is no approved plan yet: one waits for a signature." : "There is no approved plan that goes further. It needs one, signed by another person."}</p></Box>;
  return <Box name={`Move ${d.country} from ${short(d)} to ${short(n)}`}>
    <ul className="conditions">{n.conditions.map(c => <li key={c.name}><span className={c.ok === null ? "tag" : c.ok ? "tag good" : "tag bad"}>{c.ok === null ? "To know" : c.ok ? "Met" : "Not met"}</span><span><b>{c.name}: </b>{c.says}</span></li>)}</ul>
    {d.can.move ? <div className="row"><button type="button" className="main" disabled={busy || !n.ok} aria-describedby={n.ok ? undefined : "missing"} onClick={() => run(() => send("autonomy_move", { plan: n.plan, phase: n.phase }, `Moved to ${n.says}.`))}>Move to {short(n)}</button><To className="button" href="/autonomy">Wait</To></div> : <p className="note">The owner of the action moves it.</p>}
    {!n.ok && <p className="note" id="missing">It cannot move on yet. Not met: {and(n.missing)}.</p>}{wrong}
  </Box>;
}

function Back({ d, send, again }: Common) {
  const { busy, run, wrong } = useAct(again), [to, setTo] = useState(0), [reason, setReason] = useState(""), first = d.back.find(s => s.state === "person"), others = d.back.filter(s => s !== first);
  const go = (s: Phase, reason?: string) => run(() => send("autonomy_back", { state: s.state, share: s.share, reason }, `It is in “${s.says}” from now on.`));
  const more = <div className="stack"><label className="field">To<select value={to} onChange={e => setTo(Number(e.target.value))}>{others.map((s, n) => <option key={n} value={n}>{s.says}</option>)}</select></label>
    <Area label="Why. To turn it off it is needed: everybody who looks at the page reads it" value={reason} set={setReason} /><div className="row"><button type="button" disabled={busy} onClick={() => go(others[to], reason)}>Go back</button></div></div>;
  return <Box name="Go back"><p className="note">It is immediate, and nobody has to sign it. It counts for the next message, also in the conversations that are open.</p>
    {first && <div className="row"><button type="button" className="danger" disabled={busy} onClick={() => go(first)}>Back to Person</button></div>}
    {!!others.length && (first ? <Fold title="To another phase, or off">{more}</Fold> : more)}{wrong}
  </Box>;
}

const Steps = ({ plan, here }: { plan: Plan; here?: number }) => <>
  <ol className="phases">{plan.phases.map((x, n) => <li key={n} aria-current={n === here ? "step" : undefined}>{x.says}{n < plan.phases.length - 1 && x.state !== "off" && `: ${many(x.cases!, "case")} and ${many(x.days!, "day")} to leave it`}{n === here && <> <span className="tag">Now</span></>}</li>)}</ol>
  <Facts rows={plan.stop_when.map(x => [`${x.name}, at most`, String(x.most)])} /><p className="quote">{plan.reason}</p>
</>;

function Pending({ p, send, again }: Common & { p: NonNullable<One["pending"]> }) {
  const { busy, run, wrong } = useAct(again), [no, setNo] = useState(false), [reason, setReason] = useState(""), reject = useRef<HTMLButtonElement>(null);
  return <Box name="A plan waits for a signature">
    <p className="note">Written by {p.mine ? "you" : p.by}, {when(p.at)}. {p.signed.length ? `Signed by ${and(p.signed)}. ` : ""}It is for {and(p.waits_for.map(able))}. Approving it does not change what customers get.</p><Steps plan={p} />
    {p.can ? <>
      <div className="row ways"><button type="button" disabled={busy} onClick={() => run(() => send("autonomy_sign", { plan: p.id, decision: "approve" }, "Signed. Customers get the same until somebody moves it."))}>Approve</button><button type="button" ref={reject} disabled={busy} onClick={() => setNo(true)}>Reject</button></div>
      {no && <div className="stack boxed"><Area label="Why you reject it" value={reason} set={setReason} focus /><div className="row"><button type="button" disabled={busy} onClick={() => run(() => send("autonomy_sign", { plan: p.id, decision: "reject", reason }, "Rejected. Nothing has changed."))}>Reject it</button><button type="button" className="plain" onClick={() => { setNo(false); reject.current?.focus(); }}>Cancel</button></div></div>}
    </> : p.mine && <div className="row"><button type="button" disabled={busy} onClick={() => run(() => send("autonomy_withdraw", { plan: p.id }, "Withdrawn. Nothing has changed."))}>Withdraw it</button></div>}{wrong}
  </Box>;
}

const Figure = ({ name, value, set, min = 0 }: { name: string; value: string; set: (value: string) => void; min?: number }) => <label className="field number">{name}<input type="number" inputMode="numeric" min={min} step={1} value={value} onChange={e => set(e.target.value)} /></label>;
function Write({ d, send, again }: Common) {
  const { busy, run, wrong } = useAct(again), [rows, setRows] = useState(() => d.steps.map(s => ({ s, on: true, cases: s.state === "shadow" ? String(d.compared) : "", days: "" }))), [limits, setLimits] = useState({ not_applied: "", complaints: "", corrected: "" }), [reason, setReason] = useState("");
  const last = rows.findLastIndex(r => r.on), asks = (n: number) => rows[n].on && n !== last && rows[n].s.state !== "off", number = (x: string) => x.trim() === "" ? null : Number(x), change = (n: number, more: object) => setRows(rows.map((r, i) => i === n ? { ...r, ...more } : r));      // the last one has nothing to go to
  const go = () => run(() => send("autonomy_propose", { reason, stop_when: Object.fromEntries(LIMITS.map(([id]) => [id, number(limits[id])])),
    phases: rows.flatMap((r, n) => r.on ? [{ state: r.s.state, share: r.s.share, ...(asks(n) ? { cases: number(r.cases), days: number(r.days) } : {}) }] : []) }, "Asked for. It waits for a signature."));
  return <div className="stack">
    <p className="note">Choose the phases, and what each one needs before the next. To skip one later, or to change a criterion, another plan is needed.</p>
    <ol className="phases form">{rows.map((r, n) => <li key={n}><label className="check"><input type="checkbox" checked={r.on} disabled={!n} onChange={e => change(n, { on: e.target.checked })} />{r.s.says}{!n && " (now)"}</label>
      {asks(n) && <div className="row" role="group" aria-label={`What “${r.s.says}” needs before the next phase`}><Figure name="Cases" min={r.s.state === "shadow" ? d.compared : 0} value={r.cases} set={cases => change(n, { cases })} /><Figure name="Days" value={r.days} set={days => change(n, { days })} /></div>}</li>)}</ol>
    <fieldset><legend>It cannot move on, and a notice says so, with more than</legend><div className="row">{LIMITS.map(([id, name]) => <Figure key={id} name={name} value={limits[id]} set={x => setLimits({ ...limits, [id]: x })} />)}</div></fieldset>
    <Area label="Reason" value={reason} set={setReason} />
    {!d.signers.length && <p className="notice">There is nobody else who can sign it. Ask the access administrator for another person.</p>}
    <div className="row"><button type="button" className="main" disabled={busy || !d.signers.length} onClick={go}>{d.signers.length === 1 ? `Ask for the signature of ${or(d.signers[0])}` : "Ask for the signatures"}</button></div>{wrong}
  </div>;
}

function Past({ all }: { all: One["history"] }) {
  const rows = (some: One["history"]) => <ul className="rows">{some.map((h, n) => <li key={n} className="stack tight"><p><b>{h.by}</b> {h.what}{h.from ? `, from “${h.from}” to “${h.to}”` : h.to && `, up to “${h.to}”`}.</p>{h.why && <p className="quote">{h.why}</p>}<p className="note">{when(h.at)}</p></li>)}</ul>;
  return <section className="panel"><h2 tabIndex={-1}>History</h2>{all.length ? rows(all.slice(0, 5)) : <p className="note">Nobody has changed anything here yet.</p>}{all.length > 5 && <Fold title={`${all.length - 5} earlier`}>{rows(all.slice(5))}</Fold>}</section>;
}
