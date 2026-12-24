"use client";
// What the chat does by itself in each country: /autonomy has every action.
import { useRef, useState } from "react";
import { Screen } from "@/frame/screen";
import type { Desk } from "@/lib/desk";
import { and, when } from "@/lib/words";
import { Facts, Fold, Table, useAfter } from "@/parts/parts";
import { stops, useStopper } from "@/parts/stopping";
import { To } from "@/parts/to";
import { able, path, type State, TAG } from "./shared";

type Cell = { state: State; says: string; stopped?: boolean; figure?: string; reason?: string };
type Action = { id: string; name: string; says: string; stop: boolean; cells: Record<string, Cell> };
export type List = { actions: Action[]; markets: Record<string, string>; anybody: boolean; notices: { says: string; action: string; market: string; stop: boolean }[]; waiting: { title: string; action: string; market: string; mine: boolean; by: string; at: string; can: boolean; waits_for: string[][] }[] };
type Halt = { action: string; markets?: string[]; first: Awaited<ReturnType<typeof stops>>; n: number };

export default () => <Screen name="autonomy" load={desk => desk.call<List>("autonomy_list")}>{(desk, first) => <All desk={desk} first={first} />}</Screen>;

function All({ desk, first }: { desk: Desk; first: List }) {
  const [data, setData] = useState(first), [choosing, setChoosing] = useState(false), [halt, setHalt] = useState<Halt | null>(null), open = useRef<HTMLButtonElement>(null), after = useAfter(), some = data.actions.filter(a => a.stop), markets = Object.entries(data.markets);
  const stop = async (action: string, markets?: string[]) => { const first = await stops(desk, "action", action); if (desk.alive()) setHalt(h => ({ action, markets, first, n: (h?.n ?? 0) + 1 })); };
  const again = () => { desk.call<List>("autonomy_list").then(got => { if (desk.alive()) setData(got); }, () => { /* what is stopped is already said above */ }); };
  const cell = (a: Action, m: string) => {
    const c = a.cells[m];
    return !c ? <span className="note">Not offered</span> : <div key={m} className="stack tight">
      <To href={path(a.id)} more={{ market: m }} className={c.stopped ? "tag bad" : TAG[c.state]} aria-label={`${a.name} in ${data.markets[m]}: ${c.stopped ? `stopped, and before it ${c.says}` : c.says}`}>{c.stopped ? "Stopped" : c.says}</To>
      {c.stopped && <small className="note">It was in “{c.says}”</small>}{c.figure && <small className="note">{c.figure}</small>}{c.reason && <small>{c.reason}</small>}</div>;
  };
  return <>
    <div className="head"><div><h1>What the chat can do by itself</h1><p className="note">The level of risk is the same in every country. Autonomy is decided country by country.</p></div>
      {!!some.length && <div className="row"><button type="button" className="danger" ref={open} onClick={() => setChoosing(true)}>Stop an action</button></div>}</div>
    {!data.anybody && <p className="notice">Nobody here is the owner of the actions, so nobody can write a plan. Ask the access administrator for one.</p>}
    {choosing && <div className="row"><label className="field">Which action<select autoFocus value="" onChange={e => { setChoosing(false); stop(e.target.value); }}><option value="">Choose one</option>{some.map(a => <option key={a.id} value={a.id}>{a.name}</option>)}</select></label>
      <button type="button" className="plain" onClick={() => { setChoosing(false); setHalt(null); after(() => open.current?.focus()); }}>Cancel</button></div>}
    {halt && <div className="stack"><Stopping key={halt.n} desk={desk} halt={halt} then={again} /></div>}
    {!!data.notices.length && <div className="stack">{data.notices.map(n => <div key={`${n.action} ${n.market} ${n.says}`} className="notice bad stop-band"><p>{n.says}</p><div className="row"><To className="button" href={path(n.action)} more={{ market: n.market }}>Look at it</To>{n.stop && <button type="button" className="danger" onClick={() => stop(n.action, [n.market])}>Stop now</button>}</div></div>)}</div>}
    {!!data.waiting.length && <section className="panel"><h2>Plans that wait for a signature</h2><ul className="rows">{data.waiting.map(w => <li key={`${w.action} ${w.market}`} className="stack tight"><h3><To href={path(w.action)} more={{ market: w.market }}>{w.title}</To></h3>
      <p className="note">Written by {w.mine ? "you" : w.by}, {when(w.at)}. {w.can ? "You can sign it." : `It is for ${and(w.waits_for.map(able))}.`}</p></li>)}</ul></section>}
    {data.actions.length ? <Table cls="autonomy" heads={["Action", ...markets.map(([, name]) => name)]} rows={data.actions.map(a => ({ key: a.id, cells: [<><b>{a.name}</b><small className="note">{a.says}</small></>, ...markets.map(([m]) => cell(a, m))] }))} />
      : <div className="empty"><p>The customers&apos; chat has no actions in what is published now.</p></div>}
    <Fold title="What each state means"><Facts rows={[["Off", "The chat does not do it in that country. It says so, and passes the customer to the team."], ["Person", "The chat collects the data, and a person does it."], ["Shadow", "The same, and what the chat would have done is noted apart, to compare it with what the person did. The customer notices nothing."],
      ["5 %, 25 %", "That part of the customers has it as “Chat”, and always the same ones. The rest, as “Person”."], ["Chat, or App", "The chat does it with its confirmation, or the customer signs it in the app."]]} /></Fold>
  </>;
}

/** The panel to stop an action, already open */
function Stopping({ desk, halt, then }: { desk: Desk; halt: Halt; then: () => void }) {
  const { node, none } = useStopper(desk, "action", halt.action, halt.first, { markets: halt.markets, begin: true, then });
  return none ? <p className="notice">It is already stopped wherever you can stop it.</p> : node;
}
