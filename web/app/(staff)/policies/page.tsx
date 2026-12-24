"use client";
// The rules of the assistant: the policies that code checks before every action, and the actions with what each one asks for.
import { Screen } from "@/frame/screen";
import { and, many } from "@/lib/words";
import { Table } from "@/parts/parts";
import { at, type Kind, STATE } from "@/parts/told";
import { To } from "@/parts/to";

type Rule = { id: string; name: string; department: string; used: string[]; level?: string; checks: string; own: string[]; reports: number; drafts: { id: number; by?: string; state: string }[] };

export default () => <Screen name="policies" load={desk => desk.call<{ policies: Rule[]; actions: Rule[] }>("policy_list")}>{(_, data) => <>
  <div className="head"><div><h1>Policies</h1><p className="note">Code checks them before every action. The assistant can neither change them nor go past them.</p></div></div>
  <div className="stack wide"><All kind="policy" title="Policies" note="What has to be met, whatever the customer says." rows={data.policies} />
    <All kind="action" title="Actions" note="What the assistant can do. Each one has conditions of its own, and the policies that it has to meet." rows={data.actions} /></div>
</>}</Screen>;

const All = ({ kind, title, note, rows }: { kind: Kind; title: string; note: string; rows: Rule[] }) => <section className="panel"><h2>{title}</h2><p className="note">{note}</p>
  {rows.length ? <Table cls="ruled" heads={[kind === "policy" ? "Policy" : "Action", "What the code checks", "Now"]} rows={rows.map(r => ({ key: r.id, cells: [
    <><To href={at(kind, r.id)}>{r.name}</To><p className="note">{r.department}{!!r.used.length && `. For: ${and(r.used)}`}{r.level && `. Level: ${r.level}`}</p></>, r.checks,
    <div key="now"><div className="row">{!!r.own.length && <span className="tag other">Its own in {and(r.own)}</span>}{!!r.reports && <span className="tag bad">{many(r.reports, "report")}</span>}{!r.own.length && !r.reports && !r.drafts.length && <span className="note">The same everywhere</span>}</div>
      {r.drafts.map(d => <p key={d.id} className="note"><To href={`/drafts/${d.id}`}>A draft</To> of {d.by ?? "the AI"}, {STATE[d.state]}</p>)}</div>] }))} />
    : <p>{kind === "policy" ? "This company has no policies." : "This company has no actions."}</p>}</section>;
