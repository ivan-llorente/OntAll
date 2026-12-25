"use client";
// What the company asks of the work that is built, by area, with a search. In a portal it is the first page of this web.
// Addresses: /demands, and ?words= after it.
import { type ReactNode, useState } from "react";
import { useFrame } from "@/frame/frame";
import { Screen } from "@/frame/screen";
import type { Desk } from "@/lib/desk";
import { webName } from "@/lib/desk";
import { many } from "@/lib/words";
import { Back } from "@/parts/back";
import { Fold } from "@/parts/parts";
import { To } from "@/parts/to";
import { HOME, type Stands, State } from "./shared";

/** The texts come in pieces: the odd ones are the words found */
type Line = Stands & { title: string[]; where: string[] | null };
type List = { words: string; none: boolean; areas: { id: string; name: string; ask: string | null; demands: Line[] }[]; retired: (Line & { area: string })[] };

export default () => <Screen name="demands" load={desk => desk.call<List>("demand_list", { words: new URLSearchParams(location.search).get("words") ?? "" })}>{(desk, list) => <Demands desk={desk} list={list} />}</Screen>;

function Demands({ desk, list: { words, none, areas, retired } }: { desk: Desk; list: List }) {
  const { portal } = useFrame(), all = areas.flatMap(a => a.demands), untried = all.length > 0 && all.every(d => !d.approved);
  const gone = !!retired.length && <Fold title={`Retired, ${many(retired.length, "demand")}`} open={!!words}><ul className="rows">{retired.map(d => <One key={d.id} d={d}>{d.area}</One>)}</ul></Fold>;
  return <>
    <Back />
    <div className="head"><div><h1>{words ? `Results for “${words}”` : portal ? webName(portal) : "Demands"}</h1><p className="note">What the company asks of the work we build. A team can&apos;t turn one off.</p></div></div>
    {none ? <p className="notice">No demands yet. Until there are, nothing here applies to your work.</p> : <>
      <Search desk={desk} words={words} />
      {untried && <p className="notice">These were loaded to try things out. Nobody has approved them.</p>}
      {areas.map(a => <section key={a.id} className="panel"><div><h2>{a.name}</h2><p className="note">{a.ask ? `Ask ${a.ask}` : "Nobody has been named to ask yet"}</p></div><ul className="rows">{a.demands.map(d => <One key={d.id} d={d} />)}</ul></section>)}
      {!all.length && (words ? !retired.length && <p className="notice">No demands match “{words}”.</p> : <p className="notice">No demand applies now.</p>)}
      {gone}
      {portal && words && <p>Looking for how to do something? Guides are in <a href="/go/team-knowledge">Team knowledge</a>.</p>}
    </>}
  </>;
}

function Search({ desk, words }: { desk: Desk; words: string }) {
  const [typed, setTyped] = useState(words);
  return <form className="row adding" role="search" onSubmit={e => { e.preventDefault(); desk.visit(HOME, { words: typed.trim(), back: new URLSearchParams(location.search).get("back") }); }}>
    <label className="field">Search the demands<input type="search" maxLength={200} value={typed} onChange={e => setTyped(e.target.value)} /></label>
    <button>Search</button>{words && <To className="button" href={HOME}>Clear search</To>}
  </form>;
}

const Marks = ({ all }: { all: string[] }) => <>{all.map((x, n) => n % 2 ? <mark key={n}>{x}</mark> : x)}</>;

/** `children`: its area, if it is not under it */
const One = ({ d, children }: { d: Line; children?: ReactNode }) => <li className="stack tight">
  <To href={`${HOME}/${encodeURIComponent(d.id)}`}><Marks all={d.title} /></To>
  {d.where && <p><Marks all={d.where} /></p>}
  <div className="row"><State d={d} /><span className="note small">{children && <>{children}. </>}Version {d.version}{d.standing === "in_force" && `, applies since ${d.since}`}{d.changed && `. Changed ${d.changed}`}</span></div>
</li>;
