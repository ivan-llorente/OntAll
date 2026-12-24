"use client";
// The pieces without a review date, by department and topic, to give them one: /content?undated=1
import { useEffect, useRef, useState } from "react";
import type { Desk } from "@/lib/desk";
import { many } from "@/lib/words";
import { type About, cannot, named, path, type Place, StillCorrect } from "@/parts/dates";
import { Fold, Origin, useAfter } from "@/parts/parts";
import { To } from "@/parts/to";

type Group = { id: string; name: string; undated: number; all: number };
type List = { all: number; undated: number; departments: { id: string; name: string; groups: Group[] }[] };
type Pieces = About & { pieces: Place[] };
const key = (p: Place) => JSON.stringify([p.kind, p.card, p.market]);
export const undated = (desk: Desk) => desk.call<List>("expiry_undated");

export function Undated({ desk, first }: { desk: Desk; first: List }) {
  const [data, setData] = useState(first), [turn, setTurn] = useState(0), page = useRef<HTMLDivElement>(null), after = useAfter();
  const again = async () => { const got = await undated(desk); if (desk.alive()) { setData(got); setTurn(t => t + 1); after(() => page.current?.querySelector("summary")?.focus()); } };
  return <div className="stack wide" ref={page}>
    <div className="head"><div><h1>Without a review date</h1><p className="note">{data.undated.toLocaleString("en-GB")} of {many(data.all, "text")}. Those of each country count apart. Without a date, nothing expires.</p></div><To className="button" href="/content">All the content</To></div>
    {data.departments.length ? data.departments.map((d, n) => <details key={`${d.id} ${turn}`} className="fold undated" open={!n}><summary>{d.name} ({d.groups.reduce((s, g) => s + g.undated, 0)})</summary><div className="stack tight">{d.groups.map(g => <Some key={g.id} desk={desk} department={d.id} g={g} again={again} />)}</div></details>)
      : <p className="notice good">{data.all - data.undated ? "Every piece has a review date." : "There is nothing published."}</p>}
  </div>;
}

/** A topic: its pieces are asked for when somebody opens it */
function Some({ desk, department, g, again }: { desk: Desk; department: string; g: Group; again: () => Promise<void> }) {
  const [data, setData] = useState<Pieces | "loading" | Error | null>(null), [picked, setPicked] = useState<string[]>([]), [giving, setGiving] = useState(false), go = useRef<HTMLButtonElement>(null), every = useRef<HTMLInputElement>(null), after = useAfter();
  async function open() {
    setData("loading");
    try { const got = await desk.call<Pieces>("expiry_undated", { department, group: g.id }); setData(got); desk.say(`${g.name}: ${many(got.pieces.length, "text")}.`); } catch (e) { setData(e as Error); }
  }
  const pick = (all: string[]) => { setPicked(all); setGiving(false); };
  const ready = data && data !== "loading" && !(data instanceof Error) ? data : null, mine = ready?.pieces.filter(p => p.can) ?? [], some = !!picked.length && picked.length < mine.length;
  useEffect(() => { if (every.current) every.current.indeterminate = some; }, [some]);
  return <details className="fold" onToggle={e => { if (e.currentTarget.open && !data) open(); }}><summary>{g.name}: {g.undated === g.all ? g.undated : `${g.undated} of ${g.all}`}</summary><div className="stack">
    {data === "loading" ? <p className="note">Loading…</p> : data instanceof Error ? <><p className="notice">{data.message}</p><button type="button" onClick={open}>Try again</button></> : ready && <>
      {mine.length > 1 && <label className="check"><input type="checkbox" ref={every} checked={picked.length === mine.length} onChange={e => pick(e.target.checked ? mine.map(key) : [])} /><b>All those that you can review ({mine.length})</b></label>}
      <ul className="rows">{ready.pieces.map(p => <li key={key(p)} className="stack tight"><label className="check"><input type="checkbox" disabled={!p.can} checked={picked.includes(key(p))} onChange={e => pick(e.target.checked ? [...picked, key(p)] : picked.filter(k => k !== key(p)))} /><span>{named(p)}</span></label>
        <Fold title="What it says">{p.says.map((x, n) => <div key={n} className="stack tight">{p.says.length > 1 && <h4>{x.name}</h4>}<p className="quote">{x.text}</p></div>)}<div className="note">Source: <Origin sources={p.sources} /></div><To href={path(p)}>Open it</To></Fold>{!p.can && <p className="note">{cannot(p)}</p>}</li>)}</ul>
      {!!mine.length && <>{!giving && <div className="row"><button type="button" className="main" ref={go} disabled={!picked.length} onClick={() => setGiving(true)}>{picked.length ? `Give a date to ${picked.length}` : "Choose some"}</button></div>}
        <div>{giving && <StillCorrect desk={desk} places={mine.filter(p => picked.includes(key(p)))} about={ready} done={again} cancel={() => { setGiving(false); after(() => go.current?.focus()); }} />}</div></>}</>}
  </div></details>;
}
