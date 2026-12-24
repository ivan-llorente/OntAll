"use client";
// What a person says of a failure: whether the reply is correct for the customer and, if it is not, its cause.
import { Fragment, useState } from "react";
import { To } from "@/parts/to";
import { DRAFT, type Given, Reasoned } from "./shared";

const NOTES: Record<string, string> = { assistant: "It is the last cause to choose: rule out the test, the topic and the card first.", unknown: "The failure stays open in your name." };
const ANSWERS = [["yes", "Yes"], ["no", "No"], ["unknown", "I do not know"]];

export function Correct({ d, send, busy }: Given) {
  const said = d.correct, ask = d.can && !!d.readers.length;
  return <><p className="note">Answer before looking for the cause. Sometimes it is the test that fails.</p>
    {d.can || d.reads ? <div className="tabs answers" role="group" aria-label="Is it correct for the customer?">{ANSWERS.map(([value, name]) => <button key={value} type="button" aria-pressed={said === value} disabled={busy} onClick={() => send("failure_answer", { correct: value }, `${name}. Saved.`, value === "no" ? "cause" : "correct")}>{name}</button>)}</div>
      : <><p>{said ? { yes: "Somebody has said that it is.", no: "Somebody has said that it is not.", unknown: "Nobody knows yet." }[said] : "Nobody has said it yet."}</p>{!d.closed && <p className="note">Only Quality, the owner of the piece and whoever has the failure can answer.</p>}</>}
    {said === "yes" && <div className="notice"><p>Then the suspect is the test, not the card. Do not change the content.</p>{d.test ? <div className="row"><To className="button main" href={`/tests/${encodeURIComponent(d.test.id)}`} more={{ experiment: d.experiment }}>Correct the test</To><To className="button" href="/tests/new" more={{ item: d.test.id }}>Write a new question</To></div> : <p className="note">This test is not kept any more.</p>}</div>}
    {said === "unknown" && !d.reader && <><p>{d.readers.length ? `Ask a person who speaks ${d.language}. ` : `Nobody else here reviews texts in ${d.language}. `}Meanwhile the failure stays open{d.has?.mine ? " in your name." : d.has ? `, with ${d.has.name}.` : "."}</p>
      {ask && <div className="row"><button type="button" disabled={busy} onClick={() => send("failure_answer", { correct: "unknown", ask: true }, `${d.readers[0]} has been asked.`, "correct")}>Ask for a reading</button><span className="note">It goes to {d.readers[0]}.</span></div>}</>}</>;
}

export function Cause({ d, send, busy }: Given) {
  const [chosen, setChosen] = useState(d.cause?.id ?? d.proposed), [typed, setTyped] = useState<string | null>(null), why = typed ?? (chosen === d.cause?.id ? d.cause?.why ?? "" : "");
  const draft = d.can && d.draft && (d.draft.new ? <To className="button" href="/drafts/new">Write a new piece</To> : <button type="button" disabled={busy} onClick={() => send("failure_draft", {}, "Opening the draft.")}>Create a draft</button>);
  return <>{!d.can ? <p>{d.cause ? `${d.cause.name}.${d.cause.why ? ` “${d.cause.why}”` : ""}` : "Nobody has said it yet."}</p>
      : <fieldset className="causes"><legend className="only-read">Where it broke</legend>{d.causes.map(c => <Fragment key={c.id}><label className="check"><input type="radio" name="cause" value={c.id} checked={c.id === chosen} onChange={() => setChosen(c.id)} />{c.name}</label>
          {c.id === chosen && <div className="stack from">{c.against && <p><b>{c.against}.</b> You can still choose it, with a reason.</p>}{c.id === "missing" ? <p>Search first whether it is in another topic. <To href="/content" more={{ words: d.asked }}>Search the content</To></p> : NOTES[c.id] && <p>{NOTES[c.id]}</p>}
            <label className="field narrow">{c.against ? "Why you think so all the same" : "What you have seen, if you want to say it"}<textarea rows={2} maxLength={2000} value={why} onChange={e => setTyped(e.target.value)} /></label>
            <div className="row"><button type="button" className="main" disabled={busy} onClick={() => send("failure_cause", { cause: c.id, why }, "Saved.", "cause")}>Save the cause</button>{c.id !== "unknown" && <span className="note">{c.to === "Quality" ? "It stays with Quality." : `It goes to ${c.to}.`}</span>}</div></div>}</Fragment>)}</fieldset>}
    <p className="note">Code proposes the part above and gives no percentage of confidence about the cause: you decide. The cause is only proved if, when it is fixed, the question improves with the same repetitions.</p>
    {d.opened_draft && <p>To correct it there is a draft: <To href={`/drafts/${d.opened_draft.id}`}>{d.opened_draft.title}</To>, {DRAFT[d.opened_draft.state]}.</p>}
    {d.can && d.has?.mine && d.state === "assigned" ? <Reasoned name="It is not mine" label="Why it is not yours" action="Return it to Quality" busy={busy} beside={draft} send={why => send("failure_return", { why }, "Returned to Quality.", "cause")} /> : draft && <div className="row">{draft}</div>}</>;
}
