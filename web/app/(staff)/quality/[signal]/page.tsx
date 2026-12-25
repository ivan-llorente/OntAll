"use client";
// One of the things to fix, /quality/<id>: its conversations and what can be decided. With ?do=propose, it begins in the question of a new article.
import { useRef, useState } from "react";
import { Screen, useRest } from "@/frame/screen";
import type { Desk } from "@/lib/desk";
import { many, when } from "@/lib/words";
import { place } from "@/lib/happened";
import { Area, Crumbs, Fold, useAct, useAfter, Wrong } from "@/parts/parts";
import { To } from "@/parts/to";
import { called, Drafting, type Group, Marks, Quote } from "../shared";

type Named = { id: string; name: string };
type Data = Group & { department?: string; affected: number; size: number; states: Record<string, string>; at: string; examples: { number: number; phrase?: string; reads: boolean; country: string; language: string; at: string }[]; people: Named[]; assigned_id?: string; drafts: { id: number; title: string }[]; topics: Named[] };
type Step = (work: () => Promise<Data | void>, text: string) => Promise<unknown>;

export default function Page() {
  const id = Number(useRest()[0]);
  return <Screen name="quality" exact={false} load={desk => desk.call<Data>("quality_get", { id: Number.isInteger(id) && id > 0 ? id : 0 })}>{(desk, data) => <One desk={desk} first={data} />}</Screen>;
}

function One({ desk, first }: { desk: Desk; first: Data }) {
  const [r, setData] = useState(first), [turn, setTurn] = useState(0), heading = useRef<HTMLHeadingElement>(null), box = useRef<HTMLDivElement>(null), sending = useRef(false), after = useAfter();
  const act = useAct(() => take(() => desk.call<Data>("quality_get", { id: r.id }), "This is how it is now."));
  async function take(work: () => Promise<Data | void>, text: string) { const got = await work(); if (!got || !desk.alive()) return; act.clear(); setData(got); setTurn(n => n + 1); desk.say(text); after(() => heading.current?.focus()); }
  const step: Step = async (work, text) => {      // its buttons stay as they are, so that the keyboard does not lose its place
    if (sending.current) return;
    sending.current = true; const ok = await act.run(() => take(work, text)); sending.current = false;
    if (!ok) after(() => box.current?.scrollIntoView({ block: "center" }));
  };
  return <>
    <div className="stack"><Crumbs><To href="/quality" more={{ invented: r.invented ? "1" : "" }}>What to fix today</To></Crumbs>
      <div className="head"><div className="stack tight"><h1 ref={heading} tabIndex={-1}>{called(r)}</h1><p>{r.says}{r.kind !== "no_answer" && r.about && "."}</p><p className="note">{[r.country, r.languages.join(", "), r.department].filter(Boolean).join(". ")}</p><Marks r={r} /></div>
        {r.about && ["topic", "article", "policy", "action"].includes(r.about.kind) && <To className="button" href={r.about.kind === "action" ? `/content/action/${encodeURIComponent(r.about.id)}` : place(r.about)}>See the piece</To>}</div>
      <p>{r.affected ? r.known : "Nobody has come across it since."}</p>
      {r.state !== "open" && <p className="notice">{r.states[r.state]}, says {r.by}, {when(r.at)}.{r.reason && ` “${r.reason}”`}{r.draft && <To className="button" href={`/drafts/${r.draft}`}>See the draft</To>}</p>}</div>
    <div ref={box} hidden={!act.failed}>{act.wrong}</div>
    <div className="columns signal"><div className="stack wide"><Examples key={turn} desk={desk} first={r} step={step} /></div>
      <div className="stack wide">{r.proposes && r.state === "open" && <Propose key={`propose ${turn}`} desk={desk} r={r} />}<Decide key={`decide ${turn}`} desk={desk} r={r} step={step} act={act} /></div></div></>;
}

/** Its conversations, some at a time, to take apart those that are about something else */
function Examples({ desk, first, step }: { desk: Desk; first: Data; step: Step }) {
  const [data, setData] = useState(first), [page, setPage] = useState(0), [chosen, setChosen] = useState<number[]>([]), heading = useRef<HTMLHeadingElement>(null), after = useAfter(), act = useAct(), several = data.conversations > 1, pages = Math.ceil(data.conversations / data.size);
  const go = (text: string, n: number) => <button type="button" disabled={act.busy} onClick={() => act.run(async () => { const got = await desk.call<Data>("quality_get", { id: data.id, page: n }); if (!desk.alive()) return; setData(got); setPage(n); after(() => heading.current?.focus()); })}>{text}</button>;
  const split = () => step(async () => { const made = await desk.call("quality_split", { id: data.id, revision: data.revision, conversations: chosen }); await desk.visit(`/quality/${made.id}`); }, "");
  return <section className="panel"><h2 ref={heading} tabIndex={-1}>{many(data.conversations, "conversation")}</h2>{!data.examples.length ? <p>There are none in the last 7 days.</p> : <>
      <ul className="rows">{data.examples.map(x => <li key={x.number} className="example-of">{several && <label className="check"><input type="checkbox" aria-label={`Choose conversation ${x.number}`} checked={chosen.includes(x.number)} onChange={e => setChosen(e.target.checked ? [...chosen, x.number] : chosen.filter(n => n !== x.number))} /></label>}
        <div className="stack tight"><Quote text={x.phrase} /><div className="row found">{x.reads ? <To className="go" href={`/conversations/${x.number}`}>Conversation {x.number}</To> : <span>Conversation {x.number}</span>}<span className="note">{x.country}. {x.language}. {when(x.at)}</span></div></div></li>)}</ul>
      <div className="row">{!!page && go("The ones before", page - 1)}{pages > 1 && <span className="note">Page {page + 1} of {pages}</span>}{page + 1 < pages && go("The next ones", page + 1)}</div>{act.wrong}
      {several && <Fold title="Are they about different things?"><p>Choose the ones that are about something else. They stay apart from then on.</p><button type="button" disabled={!chosen.length} onClick={split}>Take the chosen ones to a group of their own</button></Fold>}</>}
    {data.examples.some(x => !x.reads) && <p className="note">Only whoever may read conversations opens the whole of one.</p>}</section>;
}

function Decide({ desk, r, step, act }: { desk: Desk; r: Data; step: Step; act: ReturnType<typeof useAct> }) {
  const known = r.people.some(p => p.id === r.assigned_id), [who, setWho] = useState(known ? r.assigned_id! : ""), [why, setWhy] = useState(""), [draft, setDraft] = useState("");
  const set = (state: string, more = {}) => step(() => desk.call<Data>("quality_set", { id: r.id, revision: r.revision, state, ...more }), "Noted.");
  return <section className="panel"><h2>What to do</h2>{!!r.piece && !r.draft && <div className="row"><Drafting desk={desk} r={r} act={act} /></div>}
    <div className="row filters"><label className="field">Who looks at it<select value={who} onChange={e => setWho(e.target.value)}><option value="">Nobody</option>{r.people.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}</select></label>
      <button type="button" onClick={() => step(() => desk.call<Data>("quality_assign", { id: r.id, revision: r.revision, person: who || null }), who ? "Assigned. They find it in their inbox." : "Nobody has it now.")}>Assign</button></div>
    {r.assigned && !known && <p className="note">{r.assigned} has it, and does not see it any more.</p>}
    {r.state !== "open" ? <button type="button" onClick={() => set("open")}>Look at it again</button> : <>
      <Fold title="It is not a problem"><Area label="Why" value={why} set={setWhy} max={500} /><button type="button" onClick={() => set("not_problem", { reason: why })}>It is not a problem</button><p className="note">It comes back only if it grows by half or more.</p></Fold>
      {!!r.drafts.length && <Fold title="It is already being fixed"><label className="field">In which draft<select value={draft} onChange={e => setDraft(e.target.value)}><option value="">Choose one</option>{r.drafts.map(d => <option key={d.id} value={d.id}>{d.title}</option>)}</select></label>
        <button type="button" onClick={() => set("fixing", { draft: Number(draft) || 0 })}>It is being fixed there</button><p className="note">When that draft is published, only what comes later is counted.</p></Fold>}</>}</section>;
}

function Propose({ desk, r }: { desk: Desk; r: Data }) {
  const [question, setQuestion] = useState(""), [topic, setTopic] = useState(""), [missing, setMissing] = useState(false), form = useRef<HTMLFormElement>(null), { busy, run, wrong, failed } = useAct(), after = useAfter();
  if (!r.topics.length) return <section className="panel"><h2>Propose an article</h2><p>There is no topic in which you may write.</p></section>;
  async function send() {
    setMissing(!topic); if (!topic) return form.current!.querySelector("select")!.focus();
    if (!await run(async () => { const d = await desk.call("quality_propose", { id: r.id, revision: r.revision, topic, question }); await desk.visit(`/drafts/${d.id}`, { kind: d.kind, card: d.card }); })) after(() => form.current?.querySelector("input")?.focus());
  }
  return <form className="panel boxed" id="propose" ref={form} onSubmit={e => { e.preventDefault(); send(); }}><h2>Propose an article</h2><p>It opens a draft with what customers asked, and with a gap where the answer goes. Nobody invents the answer: whoever is responsible for the topic is asked for the source.</p>
    <label className="field">The question that it answers, in English<input maxLength={300} value={question} onChange={e => setQuestion(e.target.value)} autoFocus={new URLSearchParams(location.search).get("do") === "propose"} aria-invalid={failed?.field === "question" || undefined} /></label>
    <label className="field">Topic<select value={topic} onChange={e => setTopic(e.target.value)}><option value="">Choose one</option>{r.topics.map(t => <option key={t.id} value={t.id}>{t.name}</option>)}</select></label>
    <div className="row"><button className="main" disabled={busy}>Propose an article</button></div>{missing ? <Wrong>Choose the topic where it goes.</Wrong> : wrong}</form>;
}
