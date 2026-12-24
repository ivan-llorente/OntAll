"use client";
// What is of the complaint alone, and not of its case: the decision, the notes for the staff, who has read the answer, and how it is closed.
import { useRef, useState } from "react";
import { when } from "@/lib/words";
import { Facts, Fold, useAct, useAfter } from "@/parts/parts";
import { type Ask, Secret, type Update } from "../../cases/shared";
import { type Complaint, type Reading, Text } from "../shared";

type Part = { data: Complaint; ask: Ask; update: Update };

export function Decision({ data, ask, update }: Part) {
  const [draft, setDraft] = useState<{ outcome?: string; done?: string; why?: string }>({}), heading = useRef<HTMLHeadingElement>(null), act = useAct(), after = useAfter(), d = data.decision, { outcome, done, why } = { ...d, ...draft };
  if (!data.case.acts || data.answer) return <section className="panel"><h2>Decision</h2>{d.outcome ? <Facts rows={[["Who is right", data.outcomes[d.outcome]], ["Why", d.why], ["What is done", data.ways[d.done!]], ["Who decided", d.by]]} /> : <p className="note">Nobody has decided yet.</p>}</section>;
  const choice = (name: "outcome" | "done", legend: string, all: Record<string, string>, now?: string) => <fieldset><legend>{legend}</legend>{Object.entries(all).map(([k, text]) => <label key={k} className="check"><input type="radio" name={name} value={k} checked={k === now} onChange={() => setDraft({ ...draft, [name]: k })} />{text}</label>)}</fieldset>;
  const next = done === "correct" ? data.case.prepared.length ? "What you have prepared is below, in “What you can do”." : "Prepare it below, in “What you can do”. The same rules apply as in any case."
    : done === "report" && (data.case.reports.length ? "You have reported it." : "Report it below, in “Something is wrong here”. Whoever is in charge of the piece looks at it.");
  return <section className="panel"><h2 ref={heading} tabIndex={-1}>Decision</h2>{choice("outcome", "Is the customer right?", data.outcomes, outcome)}
    <label className="field">Why<textarea rows={4} maxLength={2000} value={why ?? ""} onChange={e => setDraft({ ...draft, why: e.target.value })} /></label><p className="note">For the staff. The customer reads your answer, not this.</p>{choice("done", "What is done", data.ways, done)}{next && <p className="note">{next}</p>}
    <div className="row"><button type="button" className="main" disabled={act.busy} onClick={() => act.run(async () => { const got = await ask("complaint_decide", { outcome, done, why: why ?? "" }); setDraft({}); update(got, "The decision is saved."); after(() => heading.current?.focus()); })}>{d.outcome ? "Save the change" : "Save the decision"}</button></div>{act.wrong}</section>;
}

export function Notes({ data, ask, update }: Part) {
  const [text, setText] = useState(""), act = useAct();
  return <section className="panel"><h2>Notes</h2><p><Secret /></p>{!!data.notes.length && <ul className="rows">{data.notes.map((n, k) => <li key={k} className="stack tight"><p className="note small">{n.by}, {when(n.at)}</p><Text>{n.text}</Text></li>)}</ul>}
    {data.case.acts ? <><label className="field">A note for whoever looks into it<textarea rows={3} maxLength={4000} value={text} onChange={e => setText(e.target.value)} /></label>
      <div className="row"><button type="button" disabled={act.busy} onClick={() => act.run(async () => { const got = await ask("complaint_note", { text }); setText(""); update(got, "The note is saved."); })}>Add the note</button></div>{act.wrong}</> : !data.notes.length && <p className="note">There are none.</p>}</section>;
}

export const Readings = ({ all }: { all: Reading[] }) => all.length > 0 && <section className="panel"><h2>Who has read the answer</h2><ul className="rows">{all.map((r, n) => <li key={n} className="stack tight"><p>{r.good === null ? "Waiting to be read" : r.good ? `${r.read_by}: it reads well` : `${r.read_by} sent it back: ${r.note}`}</p><Fold title="The text"><Text lang={r.language}>{r.text}</Text></Fold></li>)}</ul></section>;

export function Ending({ ask, update }: Part) {
  const act = useAct();
  return <section className="panel"><h2>Is anything left to do?</h2><p>Close it when there is nothing else to correct. What the customer has not confirmed yet is withdrawn.</p>
    <div className="row"><button type="button" className="main" disabled={act.busy} onClick={() => act.run(async () => update(await ask("complaint_close"), "The complaint is closed."))}>Close the complaint</button></div>{act.wrong}</section>;
}
