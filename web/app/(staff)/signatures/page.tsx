"use client";
// The second signatures that wait for this person: /signatures. What nobody may do alone, and who asks for it.
import { useRef, useState } from "react";
import { Screen } from "@/frame/screen";
import type { Desk } from "@/lib/desk";
import { useEvery, Wrong } from "@/parts/parts";
import { To } from "@/parts/to";
import { left } from "./left";

type Asked = { id: number; name: string; customer?: string; number: string; team: string; country: string; by: string; seconds: number };
type List = { signatures: Asked[]; quick: { says: string }[] };
const HEADS = ["What it is", "Country", "Who asks for it", "Time left"];

export default () => <Screen name="signatures" load={desk => desk.call<List>("second_list")}>{(desk, first) => <Waiting desk={desk} first={first} />}</Screen>;

function Waiting({ desk, first }: { desk: Desk; first: List }) {
  const text = (x: List) => JSON.stringify([x.signatures.map(({ seconds, ...s }) => [s, left(seconds)]), x.quick]);
  const [got, setGot] = useState(first), [lost, setLost] = useState(""), was = useRef(text(first));
  useEvery(10_000, async () => {
    try {
      const now = await desk.call<List>("second_list");
      if (!desk.alive()) return;
      setLost(""); if (text(now) === was.current) return;
      was.current = text(now); setGot(now); desk.say("The list has changed.");
    } catch (e) { setLost(`This is not up to date. ${(e as Error).message}`); }
  });
  return <>
    <div className="head"><div><h1>Second signatures</h1><p className="note">What one person may not do alone on a customer&apos;s data. Nothing runs until somebody else signs.</p></div></div>
    <Wrong>{lost}</Wrong>
    <div className="stack wide">
      {got.signatures.length ? <div className="table attended"><table>
        <thead><tr>{HEADS.map(h => <th key={h} scope="col">{h}</th>)}</tr></thead>
        <tbody>{got.signatures.map(s => <tr key={s.id}>
          <th className="title" scope="row"><To href={`/signatures/${s.id}`}>{s.customer ? `${s.name}, ${s.customer}` : s.name}</To><span className="note">{s.number}, {s.team}</span></th>
          <td data-of={HEADS[1]}>{s.country}</td><td data-of={HEADS[2]}>{s.by}</td><td data-of={HEADS[3]}><span className={s.seconds < 300 ? "tag bad" : ""}>{left(s.seconds)}</span></td>
        </tr>)}</tbody>
      </table></div> : <div className="empty"><h2>Nothing waits for your signature</h2><p>An action that nobody may do alone appears here when somebody asks for its second signature. You do not see those of a case in which you have taken part.</p></div>}
      {got.quick.map((q, n) => <p key={n} className="notice">{q.says}</p>)}
    </div>
  </>;
}
