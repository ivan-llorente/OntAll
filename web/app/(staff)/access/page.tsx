"use client";
// Who may do what, and for how long: /access has everybody, what waits for an answer and the record.
import { useRef, useState } from "react";
import { Screen } from "@/frame/screen";
import type { Desk } from "@/lib/desk";
import { and, many } from "@/lib/words";
import { Table, useAfter, Wrong } from "@/parts/parts";
import { To } from "@/parts/to";
import { type Again, AllAsked, day, type Got, type Names, type Noted, type Pending, type Request, Review, Rows, Told, useSend } from "./shared";

type Person = { id: string; name: string; department?: string; roles: string[]; deputies: string[]; signs: boolean; used: number; decides?: string; state: keyof typeof STATE; permissions: { name: string; deputy_of?: string; state: string; from: string; where: string[] }[] };
type List = { all: boolean; give: boolean; pending: number; today: string; solve: { says: string; person?: string }[]; requests: Request[]; review?: Pending; names: Names; people: Person[] };
type Found = { rows: Noted[]; more: boolean };
const STATE = { fine: ["tag good", "Up to date"], pending: ["tag wait", "Pending"], alone: ["tag bad", "A deputy is missing"], suspended: ["tag bad", "Suspended"] };

export default () => <Screen name="access" load={async desk => { const first = await desk.call<List>("access_list"); return { first, record: first.all ? await desk.call<Found>("access_record", { words: "", start: 0 }) : null }; }}>{(desk, data) => <Everybody desk={desk} {...data} />}</Screen>;

function Everybody({ desk, first, record }: { desk: Desk; first: List; record: Found | null }) {
  const [data, setData] = useState(first), [told, setTold] = useState<Got>(), [turn, setTurn] = useState(0), h1 = useRef<HTMLHeadingElement>(null), after = useAfter(), past = useRecord(desk, record);
  const again: Again = async got => {
    const now = await desk.call<List>("access_list");
    if (!desk.alive()) return;
    setData(now); setTold(got); setTurn(t => t + 1); after(() => h1.current?.focus({ preventScroll: true }));
    if (!got) desk.say("This is how it is now.");
    if (record) await past.look();
  };
  const { busy, send, wrong } = useSend(desk, again), common = { desk, again, today: data.today };
  return <>
    <div className="head">
      <div><h1 ref={h1} tabIndex={-1}>Review of permissions: {data.pending ? `${many(data.pending, "decision")} pending` : "nothing pending"}</h1>
        <p className="note">{data.all ? "Each permission has a department, country, kind of piece and end date. The person responsible for each one decides; whoever gives access applies the change." : "You are responsible for these people, so you decide on their permissions."}</p></div>
      {data.give && !data.review && <div className="row"><button type="button" disabled={busy} onClick={() => send("access_begin_review", {})}>Begin a review</button></div>}
    </div>
    <Told got={told} />{wrong}
    <div className="stack wide" key={turn}>
      {!!data.solve.length && <div className="notice bad"><div className="stack tight"><b>To solve</b><ul>{data.solve.map(x => <li key={x.says}>{x.says}{x.person && <> <To href={`/access/${encodeURIComponent(x.person)}`}>See their permissions</To></>}</li>)}</ul></div></div>}
      {data.review?.notice && <div className="notice"><p>{data.review.notice}</p></div>}
      <AllAsked all={data.requests} {...common} />
      {data.review && <Review r={data.review} names={data.names} {...common} />}
      <section className="panel"><h2>{data.all ? "People" : "Your people"}</h2>
        {data.people.length ? <Table cls="access" heads={["Person", "What they can sign or do", "Where", "Use in 6 months", "Who decides", "State"]} rows={data.people.map(p => ({ key: p.id, cells: [
          <><To href={`/access/${encodeURIComponent(p.id)}`}>{p.name}</To><span className="note">{p.department ?? "No department"}. {p.deputies.length ? `Deputy: ${and(p.deputies)}` : "Deputy: not assigned"}</span></>,
          p.permissions.length ? <div>{p.permissions.map((x, n) => <div key={n}>{x.name}{x.deputy_of && `, for ${x.deputy_of}`}{x.state === "suspended" ? " (suspended)" : x.state === "not begun" && ` (from ${day(x.from)})`}</div>)}{p.roles.map(r => <div key={r}>{r}, from their department</div>)}</div> : p.roles.length ? <div>{p.roles.map(r => <div key={r}>{r}, from their department</div>)}</div> : "Nothing",
          <div key="where">{p.permissions.map((x, n) => <div key={n}>{x.where.join("; ")}</div>)}</div>,
          p.signs ? many(p.used, "signature") : <span className="note">Not counted</span>, p.decides ?? "Nobody", <span className={STATE[p.state][0]}>{STATE[p.state][1]}</span>] }))} />
          : <div className="empty"><p>There is nobody.</p></div>}
        <p className="note">The use counts the signatures of changes to the content and the second signatures. Signing a setting or a plan of autonomy, saying that something is still correct, stopping something and attending a case are not in it.</p>
      </section>
    </div>
    {record && past.node}
  </>;
}

function useRecord(desk: Desk, first: Found | null) {
  const [found, setFound] = useState(first), [words, setWords] = useState(""), [asked, setAsked] = useState(""), [failed, setFailed] = useState("");
  async function look(start = 0) {
    setFailed("");
    try {
      const got = await desk.call<Found>("access_record", { words, start });
      if (!desk.alive()) return;
      const rows = start ? [...found!.rows, ...got.rows] : got.rows;
      setFound({ rows, more: got.more }); setAsked(words); return rows.length;
    } catch (e) { setFailed((e as Error).message); }
  }
  return { look, node: <section className="panel">
    <h2>Record</h2><p className="note">Who gave what to whom, when and why. It is not edited.</p>
    <form className="row" onSubmit={async e => { e.preventDefault(); const n = await look(); if (n !== undefined) desk.say(`${many(n, "row")}.`); }}>
      <label className="field grow">Look for a person, an action or a reason<input type="search" maxLength={200} value={words} onChange={e => setWords(e.target.value)} /></label><button>Search</button>
    </form>
    <Wrong>{failed}</Wrong>
    <div className="stack">{found?.rows.length ? <Rows all={found.rows} /> : <p className="note">{asked ? "Nothing with those words." : "Nobody has changed a permission yet."}</p>}{found?.more && <div className="row"><button type="button" onClick={() => look(found.rows.length)}>See more</button></div>}</div>
  </section> };
}
