"use client";
// Reviewing a language, one text after another, each one beside its original. What is finished is not shown again.
import { type ReactNode, useRef, useState } from "react";
import { Screen, useRest } from "@/frame/screen";
import type { Desk } from "@/lib/desk";
import { many } from "@/lib/words";
import { Area, useAct, useAfter } from "@/parts/parts";
import { To } from "@/parts/to";
import { type Draft, Filled, Heading, type Known, Knows, open, Others, type Put, Saved } from "../../shared";
import type { Texts } from "../../texts/page";
import { Writer } from "../../writer";

type Said = Known & { path: string; name: string; seen: string; text: string; original: string; blanks: string[]; emergency: boolean; drafts: Draft[]; asked?: { note: string; answer?: string; answered_by?: string }; finished?: boolean };
type Review = { name: string; may: boolean; done: number; left: Said[] };

export default function Page() {
  const language = useRest()[1];
  return <Screen name="words" exact={false} load={desk => Promise.all([desk.call<Review>("words_review", { language }), desk.call<Texts>("words_texts")])}>{(desk, [data, all]) => <>
    <Heading now={language} title={`Review ${data.name}`} note="Each text beside its original. What is said in an emergency comes first, and then what is out of date." languages={all.languages} reviews={all.reviews} />
    {!data.may && <p className="notice">Only a reviewer of {data.name} can say whether a text is right.</p>}
    <OneByOne desk={desk} language={language} data={data} all={all} /></>}</Screen>;
}

function OneByOne({ desk, language, data, all }: { desk: Desk; language: string; data: Review; all: Texts }) {
  const [left, setLeft] = useState(data.left), [n, setN] = useState(0), [done, setDone] = useState(data.done), [last, setLast] = useState<ReactNode>(null), page = useRef<HTMLDivElement>(null), after = useAfter();
  const x = left[n], waiting = left.filter(y => !y.finished).length;
  /** To another text. `more`: what this one has now, `said`: what is told above the next one */
  function next(step: number, more: Partial<Said> = {}, said: ReactNode = null) {
    if (!desk.alive()) return;
    const now = left.map((y, i) => i === n ? { ...y, ...more } : y); let to = n + step;
    if (n >= left.length && step < 0) to = now.findIndex(y => !y.finished);
    while (step > 0 && now[to]?.finished) to++;
    to = Math.max(0, to); setLeft(now); setN(to); setLast(said);
    after(() => { if (now[to]) { page.current?.querySelector("h2")?.focus({ preventScroll: true }); desk.say(`${now[to].name}. ${to + 1} of ${now.length}`); } else page.current?.querySelector<HTMLElement>("button, a")?.focus(); });
  }
  if (!x) return <div className="stack" ref={page}>{last}<div className="empty"><p>{left.length ? `You have seen them all. ${many(waiting, "text")} of ${data.name} ${waiting === 1 ? "is" : "are"} still without a review.` : `Nothing is left to review in ${data.name}.`}</p>
    {waiting ? <button type="button" onClick={() => next(-1)}>See those that are left</button> : <To className="button" href="/words/texts">See the fixed texts</To>}</div></div>;
  return <div className="stack" ref={page}>{last}<section className="panel reviewing">
    <div className="row"><p className="note">{done} of {data.left.length + data.done} reviewed. This is number {n + 1} of the {left.length} that were left.</p>
      <div className="row push"><button type="button" className="plain" disabled={!n} onClick={() => next(-1)}>Previous</button><button type="button" className="plain" onClick={() => next(1)}>Leave it for later</button></div></div>
    <div className="row"><h2 tabIndex={-1}>{x.name}</h2>{x.emergency && <span className="tag bad">Emergency</span>}</div><p className="note">{x.seen}.</p>
    <div className="versus"><div><h3>{all.languages[all.original]}</h3><Filled large value={x.original} lang={all.original} /></div><div><h3>{data.name}</h3><Filled large value={x.text} lang={language} /><Knows x={x} /></div></div>
    <Others drafts={x.drafts} />
    {x.asked && <p className="notice">{x.asked.answer ? `Somebody asked: “${x.asked.note}” ${x.asked.answered_by} answered: “${x.asked.answer}”` : `Somebody has asked about the original: “${x.asked.note}” There is no answer yet.`}</p>}
    {data.may && <Ways key={x.path} desk={desk} x={x} name={data.name}
      well={() => { setDone(done + 1); next(1, { finished: true }); }} wrote={got => next(1, { finished: !!got.draft, ...(got.draft ? { drafts: [{ id: got.draft, mine: true, state: "open", by: desk.me!.name, value: got.value }] } : {}) }, <Saved draft={got.draft} />)}
      asked={(note, department) => next(1, { asked: { note } }, <div className="notice good"><p>Sent to {department}.</p></div>)} />}</section></div>;
}

/** The three things that whoever reviews can say of a text */
function Ways({ desk, x, name, well, wrote, asked }: { desk: Desk; x: Said; name: string; well: () => void; wrote: (got: Put<string>) => void; asked: (note: string, department: string) => void }) {
  const [area, setArea] = useState<"write" | "ask" | null>(null), [note, setNote] = useState(""), act = useAct(), after = useAfter(), other = useRef<HTMLButtonElement>(null), draft = open(x.drafts) ?? x.text;
  const shut = () => { setArea(null); after(() => other.current?.focus()); };
  const say = () => act.run(async () => { await desk.call("words_say", { path: x.path, said: x.text, original: x.original }); desk.say("Noted."); well(); });
  const ask = () => act.run(async () => { const r = await desk.call<{ department: string }>("words_ask", { path: x.path, note }); desk.say("Sent."); asked(note, r.department); });
  return <><div className="row ways"><button type="button" disabled={act.busy} onClick={say}>Well said</button><button type="button" ref={other} disabled={act.busy} onClick={() => setArea("write")}>I would say it like this</button><button type="button" disabled={act.busy} onClick={() => { setNote(""); setArea("ask"); }}>I do not understand the original</button></div>
    <div className="stack tight">{area === "write" ? <Writer desk={desk} path={x.path} value={draft} was={draft} name={`${x.name}, in ${name}`} blanks={x.blanks} done={wrote} cancel={shut} />
      : area && <form className="stack tight" onSubmit={e => { e.preventDefault(); ask(); }}><Area label="What is not clear" help="The department that looks after the original gets it." value={note} set={setNote} max={1000} required focus /><div className="row"><button className="main" disabled={act.busy}>Send the question</button><button type="button" className="plain" onClick={shut}>Cancel</button></div></form>}</div>
    {act.wrong}</>;
}
