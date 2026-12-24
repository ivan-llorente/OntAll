"use client";
// Below what to fix: samples that a person reads each week, because the figures do not say whether something was well done.
import { type ReactNode, useRef, useState } from "react";
import type { Desk } from "@/lib/desk";
import { many, when } from "@/lib/words";
import { Fold, Table, useAct, useAfter } from "@/parts/parts";
import { To } from "@/parts/to";
import type { List } from "./page";
import { day, Quote } from "./shared";

type Row = { country: string; language: string; state: "none" | "known" | "few"; last?: string; text: string; read: number; yes: number; unknown: number; soon: number; sample: { number: number; phrase?: string }[] };
type Signatures = { least: number; days: number; people: { name: string; n: number; seconds: number; approved: number }[]; read: Record<"well" | "should_not" | "unknown", number>; sample: { id: number; draft: number; title: string; by: string; approved: boolean; seconds: number | null; at: string }[] };
type Solved = { rows: Row[]; visitors: number; signatures?: Signatures };
type Said = { days: number; languages: { id: string; language: string; reads: boolean; well: number; understood: number; wrong: number; replies: { number: number; texts: string[] }[] }[] };
export type Rest = { solved?: Solved; said?: Said; failed?: string };

/** What this person may see of it */
export async function rest(desk: Desk, { quality, language }: List, invented: boolean): Promise<Rest> {
  try { return { solved: quality ? await desk.call<Solved>("quality_solved", { invented }) : undefined, said: quality || language ? await desk.call<Said>("quality_said", { invented }) : undefined }; } catch (e) { return { failed: (e as Error).message }; }
}
export const Below = ({ desk, solved, said, failed }: Rest & { desk: Desk }) => <div className="stack wide">{failed && <p className="notice bad">{failed}</p>}{solved && <Alone desk={desk} data={solved} />}{said && <Languages desk={desk} data={said} />}{solved?.signatures && <Quick desk={desk} data={solved.signatures} />}</div>;

const VERDICTS = { solved: [["yes", "Yes"], ["no", "No"], ["unknown", "I do not know"]], said: [["well", "Well said"], ["understood", "It is understood, but nobody would say it"], ["wrong", "Wrong"]], signature: [["well", "Well decided"], ["should_not", "It should not have been signed"], ["unknown", "I do not know"]] };
/** One of a sample, with a verdict and a note if they want. It says what was answered once it is read */
function Sample({ desk, what, of, children }: { desk: Desk; what: keyof typeof VERDICTS; of: number; children: ReactNode }) {
  const [note, setNote] = useState(""), [read, setRead] = useState(""), li = useRef<HTMLLIElement>(null), { busy, run, wrong } = useAct(), after = useAfter();
  const give = (verdict: string, name: string) => run(async () => { await desk.call("quality_read", { what, of, verdict, note }); desk.say(`Noted: ${name}.`); setRead(name); after(() => li.current?.focus()); });
  return <li className="stack tight" ref={li} tabIndex={read ? -1 : undefined}>{children}{read ? <p className="note">Read: {read}.</p> : <div className="stack tight"><div className="row">{VERDICTS[what].map(([value, name]) => <button key={value} type="button" disabled={busy} onClick={() => give(value, name)}>{name}</button>)}</div>
    <label className="field note-of">Note, if you want<input maxLength={500} value={note} onChange={e => setNote(e.target.value)} /></label>{wrong}</div>}</li>;
}

/** What went well, by country and language */
function Alone({ desk, data }: { desk: Desk; data: Solved }) {
  const last = (at: string) => new Date(at).toDateString() === new Date().toDateString() ? new Date(at).toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" }) : day(at);
  const figure = (r: Row) => r.state === "none" ? <div><b>{r.last ? `No data since ${last(r.last)}.` : "No data yet."}</b><span className="note">It is not a zero.</span></div>
    : <div><b>{r.text}.</b>{r.read ? <span className="note">Of {r.read} read, {r.yes} {r.yes === 1 ? "was" : "were"}{!!r.unknown && `, and ${r.unknown} ${r.unknown === 1 ? "is" : "are"} not known`}.</span> : r.state === "known" && <span className="note">Nobody has read any of them yet.</span>}</div>;
  return <section className="panel"><h2>Conversations solved without a person</h2><p className="note">Solving without a person does not mean solving well: that is why a sample of each row is also reviewed.</p>
    {data.rows.length ? <Table cls="solved" heads={["Country", "Language", "Solved", "Too soon to know", "Sample of the week"]} rows={data.rows.map((r, n) => ({ key: n, cells: [r.country, <span key="language">{r.language}</span>, figure(r), r.soon ? `${r.soon.toLocaleString("en-GB")} of the last 7 days` : "",
        r.sample.length ? <Fold title={`Read ${r.sample.length}`}><p><b>Was it solved for the customer?</b></p><ul className="rows">{r.sample.map(x => <Sample key={x.number} desk={desk} what="solved" of={x.number}><Quote text={x.phrase} /><To className="go" href={`/conversations/${x.number}`}>Read conversation {x.number}</To></Sample>)}</ul></Fold> : <span className="note">{r.state === "known" && "Nothing left to read this week"}</span>] }))} />
      : <div className="empty"><p>Nothing has been counted yet.</p></div>}
    <Fold title="What counts as solved"><p>It ended without passing to a person, nobody marked a reply as not right, and the customer did not come back about the same thing in 7 days. So it is only known when those 7 days have passed: the figures are of the conversations that ended between 7 and 14 days ago.</p>
      <p>With fewer than 30 conversations it says how many, and not a percentage. {data.visitors ? `${many(data.visitors, "conversation")} of visitors ${data.visitors === 1 ? "is" : "are"} left out` : "Visitors are left out"}: nobody knows whether they came back.</p></Fold></section>;
}

/** Whether it is well said, and what this person has to read in their languages */
const Languages = ({ desk, data }: { desk: Desk; data: Said }) => <section className="panel"><h2>Is it well said in this language?</h2><p className="note">Somebody who reviews each language reads 5 conversations a week. What they said in the last {data.days} days.</p>
  <ul className="rows">{data.languages.map(x => { const n = x.well + x.understood + x.wrong; return <li key={x.id}><b>{x.language}: </b>{n ? `of ${n} read, ${x.well} well said, ${x.understood} understood but not how people say it, and ${x.wrong} wrong.` : `Nobody has read the replies in ${x.language}.`}</li>; })}</ul>
  {data.languages.filter(x => x.reads).map(x => <div key={x.id} className="stack"><h3>Replies in {x.language}, to read this week</h3>{x.replies.length ? <ul className="rows">{x.replies.map(r => <Sample key={r.number} desk={desk} what="said" of={r.number}>{r.texts.map((t, n) => <p key={n} className="quote" lang={x.id}>{t}</p>)}</Sample>)}</ul> : <p className="note">There is nothing to read now.</p>}</div>)}</section>;

/** How long signing takes */
function Quick({ desk, data }: { desk: Desk; data: Signatures }) {
  const n = Object.values(data.read).reduce((a, b) => a + b, 0), took = (s: number) => s < 90 ? many(s, "second") : s < 5400 ? many(Math.round(s / 60), "minute") : s < 172800 ? many(Math.round(s / 3600), "hour") : many(Math.round(s / 86400), "day");
  return <section className="panel"><h2>Signatures that are too quick</h2><p className="note">How long passes from opening a change to deciding on it, of whoever has signed more than {data.least} in {data.days} days. A short time does not say that it was wrong: that is why some are read.</p>
    {data.people.length ? <Table heads={["Who", "Signatures", "Median time", "Approved"]} rows={data.people.map((p, i) => ({ key: i, cells: [p.name, p.n, took(p.seconds), `${p.approved} %`] }))} /> : <p>Nobody has signed more than {data.least} yet.</p>}
    {!!n && <p>Of {n} read, {data.read.well} well decided, {data.read.should_not} should not have been signed, and {data.read.unknown} not known.</p>}
    {!!data.sample.length && <><h3>{many(data.sample.length, "signature")} by chance, to read this week</h3><ul className="rows">{data.sample.map(s => <Sample key={s.id} desk={desk} what="signature" of={s.id}><div><To className="go" href={`/reviews/${s.draft}`}>{s.title}</To></div><p className="note">{s.by} {s.approved ? "approved it" : "did not approve it"}{s.seconds !== null && `, ${took(s.seconds)} after opening it`}. {when(s.at)}.</p></Sample>)}</ul></>}</section>;
}
