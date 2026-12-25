"use client";
// One second signature: /signatures/<id>. What code has checked and what nobody has are apart, and the opinion of whoever asks only arrives
// after saying what proves it. The server decides everything.
import { useParams } from "next/navigation";
import { type ReactNode, useEffect, useRef, useState } from "react";
import { Screen } from "@/frame/screen";
import { type Desk, type Refused, whole } from "@/lib/desk";
import { Facts, useEvery, Wrong } from "@/parts/parts";
import { To } from "@/parts/to";
import { left } from "../left";

type Opinion = { reason: string; proof: string[]; wrote: { what: string; text: string }[]; answers: string[] };
type Signature = {
  name: string; customer: string; country: string; by: string; number: string; team: string; state: string; ended?: string; expires?: string; seconds?: number; changes: string[]; values: string[];
  facts: { text: string; origin?: string; at?: string }[]; against: { text: string; quote?: string }[]; options: { id: string; text: string }[]; answer?: string; opinion?: Opinion; asked: string[]; replied?: boolean };
type Held = { data: Signature; end: number };      // `end`: when its time passes, in the clock of this computer
const held = (data: Signature): Held => ({ data, end: Date.now() + (data.seconds ?? 0) * 1000 });
const WRITING = { more: ["Ask for more proof", "Which proof is missing"], refuse: ["Refuse", "Why you refuse it"] } as const;
type How = keyof typeof WRITING;

export default function One() {
  const said = useParams<{ id: string }>().id, id = Number(said);
  return <Screen name="signatures" exact={false} load={async desk => held(await desk.call<Signature>("second_get", { id: whole("request", said) }))}>{(desk, first) => <Asked desk={desk} id={id} first={first} />}</Screen>;
}

const Block = ({ name, children }: { name: string; children: ReactNode }) => <section className="panel"><h2>{name}</h2>{children}</section>;

function Asked({ desk, id, first }: { desk: Desk; id: number; first: Held }) {
  const [{ data, end }, setHeld] = useState(first), [clock, setClock] = useState(first.end - (first.data.seconds ?? 0) * 1000), [told, setTold] = useState(""), [wrong, setWrong] = useState(""), [busy, setBusy] = useState(false), [picked, setPicked] = useState<string | null>(null);      // `picked`: until the server has noted it
  const [writing, setWriting] = useState<How | null>(null), [note, setNote] = useState(""), page = useRef<HTMLDivElement>(null), focus = useRef("");
  const short = data.by.split(" ")[0], can = !!data.answer && data.answer !== "nothing", seconds = (end - clock) / 1000;
  useEffect(() => { if (focus.current && !busy) { page.current?.querySelector<HTMLElement>(focus.current)?.focus(); focus.current = ""; } });
  const paint = (data: Signature) => { setHeld(held(data)); setClock(Date.now()); };

  useEvery(10_000, async () => {      // whether it still waits
    setClock(Date.now());
    try { const got = await desk.call<Signature>("second_get", { id }); if (desk.alive() && got.state !== data.state) { paint(got); desk.say(got.ended ?? "It waits for a signature again."); } } catch { /* the next time */ }
  });
  async function failed(e: Refused) {
    if (!desk.alive()) return;
    if (e.status !== 409) { setWrong(e.message); focus.current = `[name="${e.field}"]`; return; }
    let ended = false;
    try { const now = await desk.call<Signature>("second_get", { id }); paint(now); setWriting(null); ended = !!now.ended; focus.current = "h1"; } catch { /* the first reason is the one that matters */ }
    if (ended) desk.say(e.message); else setTold(e.message);
  }
  async function run(work: () => Promise<void>) { setBusy(true); setWrong(""); try { await work(); } catch (e) { await failed(e as Refused); } setBusy(false); }
  const answer = async (value: string) => { setPicked(value); await run(async () => {
    const before = data.answer, now = await desk.call<Signature>("second_answer", { id, answer: value });
    if (!desk.alive()) return;
    paint(now); setWriting(null); focus.current = `[name=answer][value="${CSS.escape(value)}"]`; desk.say(before ? "Your answer is noted." : `You can read now what ${short} says.`);
  }); setPicked(null); };
  const decide = (given: { how: string; note?: string }) => run(async () => {
    const done = await desk.call<{ says: string }>("second_decide", { id, ...given });
    const now = await desk.call<Signature>("second_get", { id });
    if (!desk.alive()) return;
    paint(now); setWriting(null); setTold(done.says); focus.current = "h1";
  });

  return <div className="stack wide" ref={page}>
    <nav className="crumbs" aria-label="Where you are"><To href="/signatures">Second signatures</To></nav>
    <div className="head"><div>
      <h1 tabIndex={-1}>{data.name}, {data.customer}</h1>
      <p className="note">{data.country}. {data.by} asks for it. {data.expires && <span>{seconds > 0 ? `It expires in ${left(seconds).toLowerCase()}.` : "Its time has passed."}</span>}</p>
      <p className="note">Case {data.number}, {data.team}</p>
    </div></div>
    {data.ended && <div className={`notice ${data.state === "signed" ? "good" : ""}`}><p>{data.ended}</p><To href="/signatures">See the others</To></div>}
    <p className="note told" role="status">{told}</p>
    {!!data.changes.length && <Block name="What will change"><ul>{data.changes.map(x => <li key={x}>{x}</li>)}</ul>{!!data.values.length && <p className="note">{data.values.join(". ")}</p>}</Block>}
    <div className="pair">
      <Block name="In favour">
        <p className="note">Only what code has checked.</p>
        {data.facts.length ? <ul className="rows">{data.facts.map((f, n) => <li key={n}>{f.text}<p className="note">{[f.origin, f.at].filter(Boolean).join(", ")}</p></li>)}</ul> : <p>Nothing has been checked.</p>}
      </Block>
      <Block name="Against, or not checked">
        {data.against.length ? <ul className="rows">{data.against.map((x, n) => <li key={n}>{x.text}{x.quote ? ":" : "."}{x.quote && <p className="quote small">{x.quote}</p>}</li>)}</ul> : <p>Nothing was found against it. That does not mean that everything is right.</p>}
      </Block>
    </div>
    {data.state !== "asked" ? data.opinion && <Says by={data.by} opinion={data.opinion} /> : <section className="panel decide">
      <h2>Your decision</h2>
      {data.asked.map((x, n) => <p key={n} className="note">More proof was asked for: “{x}”</p>)}
      {data.replied && !data.answer && <p className="note">{short} has answered. You will see it after yours.</p>}
      <fieldset disabled={busy}>
        <legend>What proof supports it?</legend>
        {data.options.map(o => <label key={o.id} className="check"><input type="radio" name="answer" value={o.id} checked={(picked ?? data.answer) === o.id} onChange={() => answer(o.id)} /><span>{o.text}</span></label>)}
      </fieldset>
      {data.opinion ? <Says by={data.by} opinion={data.opinion} /> : <p className="note">{short}&apos;s opinion will be seen after you answer.</p>}
      <div className="row ways">
        <button type="button" disabled={busy || !can} aria-describedby="why" onClick={() => decide({ how: "sign" })}>Sign it</button>
        <button type="button" data-how="more" disabled={busy || !data.answer} onClick={() => { setWriting("more"); focus.current = "[name=note]"; }}>Ask for more proof</button>
        <button type="button" data-how="refuse" disabled={busy || !data.answer} onClick={() => { setWriting("refuse"); focus.current = "[name=note]"; }}>Refuse</button>
      </div>
      <p className="note" id="why">{!data.answer ? "Answer first what proof supports it." : can ? "When you sign, the gate checks everything again. If anything of the customer's has changed, the request expires." : "You have said that no proof is sufficient, so you cannot sign it."}</p>
      {writing && <div className="boxed stack">
        <label className="field">{WRITING[writing][1]}<textarea name="note" rows={3} maxLength={500} value={note} onChange={e => setNote(e.target.value)} disabled={busy} /></label>
        <div className="row">
          <button type="button" disabled={busy} onClick={() => decide({ how: writing, note })}>{WRITING[writing][0]}</button>
          <button type="button" className="plain" disabled={busy} onClick={() => { focus.current = `[data-how=${writing}]`; setWriting(null); }}>Cancel</button>
        </div>
      </div>}
      <Wrong>{wrong}</Wrong>
    </section>}
  </div>;
}

const Says = ({ by, opinion: o }: { by: string; opinion: Opinion }) => <section className="panel">
  <h2 id="opinion" tabIndex={-1}>What {by} says</h2>
  <Facts rows={[["Why", o.reason], ["What proves it", <ul key="proof">{o.proof.map(x => <li key={x}>{x}</li>)}</ul>], ...o.wrote.map((x): [string, ReactNode] => [x.what, x.text]),
    ...(o.answers.length ? [["Asked for more proof, they answered", <div key="answers" className="stack">{o.answers.map((x, n) => <p key={n}>{x}</p>)}</div>] as [string, ReactNode]] : [])]} />
</section>;
