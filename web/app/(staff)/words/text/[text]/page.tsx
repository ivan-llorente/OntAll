"use client";
// One fixed text, a panel for each language: what it says, what is known of it, and writing it another way in a draft.
import { useRef, useState } from "react";
import { Screen, useRest } from "@/frame/screen";
import type { Desk } from "@/lib/desk";
import { useAct, useAfter } from "@/parts/parts";
import { To } from "@/parts/to";
import { day, type Draft, Filled, type Known, Knows, open, Others, Saved, Trail } from "../../shared";
import { Writer } from "../../writer";

type Said = Known & { id: string; name: string; path: string; text: string; drafts: Draft[]; review: boolean; write: boolean };
type Question = { note: string; by: string; language: string; at: string; answer?: string; answered_by?: string };
type Text = { name: string; seen: string; department: string; emergency: boolean; original: string; blanks: string[]; asked: Question[]; languages: Said[] };

export default function Page() {
  const id = useRest()[1];
  return <Screen name="words" exact={false} load={desk => desk.call<Text>("words_text", { text: id })}>{(desk, t) => <>
    <div><Trail><To href="/words/texts">Fixed texts</To></Trail><div className="head"><div><h1>{t.name}</h1><p className="note">{t.seen}. {t.department} looks after it.</p>
      {t.emergency && <p className="row"><span className="tag bad">Emergency</span><span className="note">Any change is high risk. It is used although nobody has reviewed it.</span></p>}</div></div></div>
    <div className="stack wide">{!!t.asked.length && <section className="panel"><h2>Somebody does not understand the original</h2><ul className="rows">{t.asked.map((q, n) => <li key={n} className="stack tight"><p>“{q.note}”</p><p className="note">{q.by}, who reviews {q.language}, on {day(q.at)}</p>
        {q.answer ? <p>{q.answered_by} answered: “{q.answer}”</p> : <p className="note">No answer yet.</p>}</li>)}</ul></section>}
      {t.languages.map(x => <Language key={x.id} desk={desk} id={id} t={t} first={x} />)}</div></>}</Screen>;
}

function Language({ desk, id, t, first }: { desk: Desk; id: string; t: Text; first: Said }) {
  const [x, setX] = useState(first), [was, setWas] = useState(open(first.drafts) ?? first.text), [writing, setWriting] = useState(false), [saved, setSaved] = useState<{ draft: number | null } | null>(null);
  const act = useAct(), after = useAfter(), change = useRef<HTMLButtonElement>(null), notes = useRef<HTMLDivElement>(null), original = x.id === t.original, others = t.languages.length - 1, back = () => after(() => change.current?.focus({ preventScroll: true }));
  const well = () => act.run(async () => {
    await desk.call("words_say", { path: x.path, said: x.text, original: t.languages[0].text }); desk.say("Noted. Thank you.");
    const now = (await desk.call<Text>("words_text", { text: id })).languages.find(l => l.id === x.id); if (now) setX(now); back();
  });
  return <section className="panel" id={x.id}>
    <div className="row"><h2>{x.name}</h2><To className="push" href={`/versions/document/${encodeURIComponent(x.path)}`} aria-label={`Versions in ${x.name}`}>Versions</To></div>
    <div><Knows x={x} /></div><Filled value={x.text} lang={x.id} />
    <div className="stack" ref={notes}>{saved ? <Saved draft={saved.draft} /> : <Others drafts={x.drafts} />}</div>
    <div className="stack tight">{writing ? <Writer desk={desk} path={x.path} value={was} was={was} name={`${t.name}, in ${x.name}`} blanks={t.blanks} note={original && others ? `When it is published, the other ${others} are left as “The original has changed” until somebody reviews them.` : undefined}
        done={got => { setWas(got.value); setSaved(got); setWriting(false); after(() => (notes.current?.querySelector("a") ?? change.current)?.focus()); }} cancel={() => { setWriting(false); back(); }} />
      : (x.write || x.review && x.state !== "reviewed") && <div className="row">{x.review && x.state !== "reviewed" && <button type="button" disabled={act.busy} aria-label={original ? undefined : `Well said in ${x.name}`} onClick={well}>Well said</button>}
        {x.write && <button type="button" ref={change} aria-label={original ? undefined : `Change the text in ${x.name}`} onClick={() => setWriting(true)}>{original ? "Change the original" : "Change it"}</button>}</div>}</div>
    {act.wrong}</section>;
}
