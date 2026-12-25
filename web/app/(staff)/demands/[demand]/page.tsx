"use client";
// A demand: what it asks, why, when it applies and who answers for it. If it is not what applies today, that is said first.
import { Back } from "@/parts/back";
import { Screen, useRest } from "@/frame/screen";
import { Crumbs, Facts } from "@/parts/parts";
import { To } from "@/parts/to";
import { HOME, on, type Stands, State } from "../shared";

type Demand = Stands & {
  title: string; asks: string; why: string; applies_when: string; area: { name: string; ask: string | null };
  approved_by: string | null; approved_on: string | null; coming: { version: number; since: string } | null; replaced_by: { id: string; title: string } | null };

export default function Page() {
  const [id] = useRest();
  return <Screen name="demands" exact={false} load={desk => desk.call<Demand>("demand_get", { id })}>{(_, d) => <One d={d} />}</Screen>;
}

function One({ d }: { d: Demand }) {
  const { name, ask } = d.area;
  return <>
    <Back />
    <Crumbs><To href={HOME}>Demands</To></Crumbs>
    {d.standing === "retired" && <div className="notice"><p>Retired {on(d.retired_on!)}. {d.replaced_by ? <>This one replaces it: <To href={`${HOME}/${encodeURIComponent(d.replaced_by.id)}`}>{d.replaced_by.title}</To></> : "Nothing replaces it."}</p></div>}
    {d.standing === "coming" && <p className="notice">It doesn&apos;t apply yet. It applies from {d.since}.</p>}
    <div className="head"><div><p className="note">Demand from {name}</p><h1>{d.title}</h1></div></div>
    <p className="quote">{d.asks}</p>
    {!d.approved && <p>Loaded, not approved by anyone. It&apos;s an example, not a company decision.</p>}
    <section className="panel"><h2>Why</h2><p>{d.why}</p></section>
    <section className="panel"><h2>When it applies</h2><p>{d.applies_when}</p></section>
    <section className="panel"><h2>How it&apos;s checked</h2><p>We don&apos;t know. {name} hasn&apos;t said it here yet.</p></section>
    <section className="panel"><h2>Who answers for it</h2><Facts rows={[
      ["Area", name], ["Who to ask", ask ?? "Nobody has been named yet"],
      ["State", <span key="state" className="row"><State d={d} /></span>],
      ...(d.approved_by ? [["Approved", `By ${d.approved_by}, ${on(d.approved_on!)}`] as [string, string]] : []),
      ["Version", `${d.version}${d.coming ? `. Version ${d.coming.version} applies from ${d.coming.since}` : ""}`],
      [{ in_force: "Applies since", coming: "Applies from", retired: "Applied from" }[d.standing], d.since],
      ["Source", `No source. Ask ${ask ?? name} why.`]]} /></section>
  </>;
}
