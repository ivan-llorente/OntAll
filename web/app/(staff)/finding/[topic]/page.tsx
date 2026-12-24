"use client";
// Whether one topic is found, /finding/<topic>: its phrases, those that the AI suggests, and what the assistant sees when it chooses. With ?draft= it is about a draft.
import { useEffect, useState } from "react";
import { Screen, useRest } from "@/frame/screen";
import type { Desk, Refused } from "@/lib/desk";
import { many } from "@/lib/words";
import { Area, Crumbs, NoModel, price, Table, useAct } from "@/parts/parts";
import { To } from "@/parts/to";
import { bodyOf, type Common, type Draft, draftOf, Fix, type Fixable, HOME, Running, Tester, useFollow, whose } from "../shared";

type Named = { id: string; name: string };
type Result = { verdict: keyof typeof VERDICT; opened: Named[]; error?: string; at: string };
type Phrase = { id: number; text: string; state: string; origin: keyof typeof ORIGIN; article?: Named; language: string; market: string; change: boolean; result?: Result; reason?: string };
type Data = Common & Pick<Fixable, "do" | "change" | "instead"> & {
  topic: Named & { department: string }; draft?: number; label: string; tested: number; right: number; errors: number; ready: number; word?: string; phrases: Phrase[]; suggested: Phrase[]; write: { n: number; cost?: number }; sees?: { listed: boolean; market: string; lines: { name: string; line: string }[] };
  languages: Record<string, string>; markets: Record<string, string>; main: Record<string, string>; place: string; allowed: string[]; articles: Named[] };
const VERDICT = { right: ["good", "Right"], wrong: ["bad", "Wrong"], many: ["bad", "Opens too many"], none: ["bad", "Opens none"], error: ["wait", "No result"] };
const ORIGIN = { person: "From a person", ai: "Written by the AI", question: "A test question" };
const when = (at: string) => new Date(at).toLocaleString("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });

export default function Page() {
  const id = useRest()[0];
  return <Screen name="finding" exact={false} load={async desk => { const draft = draftOf(); return { draft, data: await desk.call<Data>("finding_topic", { topic: id, ...bodyOf(draft) }) }; }}>{(desk, { draft, data }) => <Topic desk={desk} id={id} draft={draft} first={data} />}</Screen>;
}

function Topic({ desk, id, draft, first }: { desk: Desk; id: string; draft: Draft; first: Data }) {
  const [data, setData] = useState(first), [editing, setEditing] = useState<{ id: number; text: string } | null>(null), [removed, setRemoved] = useState<Phrase | null>(null), [writing, setWriting] = useState(false), act = useAct();
  const more = draft ? { draft } : {}, load = async () => { const got = await desk.call<Data>("finding_topic", { topic: id, ...bodyOf(draft) }); if (desk.alive()) { setData(got); setRemoved(null); } }, given = { desk, act, data, draft, load };
  useFollow(desk, data, load);
  useEffect(() => { if (act.failed) document.querySelector("#finding-wrong")?.scrollIntoView({ block: "center" }); }, [act.failed]);

  const set = (p: Phrase, change: { state: string; text?: string }, done: string) => act.run(async () => {
    try { await desk.call("phrase_set", { id: p.id, was: { text: p.text, state: p.state }, ...change }); } catch (e) { if ((e as Refused).status === 409) { setEditing(null); await load().catch(() => {}); } throw e; }
    setEditing(null); await load(); desk.say(done); if (change.state === "removed") setRemoved(p);      // it is easy to press by mistake
  });
  const write = async () => { setWriting(true); setRemoved(null); desk.say("The model is writing…"); await act.run(async () => { const got = await desk.call("phrase_suggest", { topic: id, ...bodyOf(draft) }); await load(); desk.say(`${many(got.added, "phrase")} suggested. Keep, correct or remove each one.`); }); setWriting(false); };

  function cells(p: Phrase, suggested: boolean) {
    const edited = editing?.id === p.id ? editing : null, save = () => set(p, { text: edited!.text, state: "kept" }, "Saved."), named = (text: string, work: () => void, cls?: string) => <button type="button" className={cls} disabled={act.busy} aria-label={`${text}: ${p.text}`} onClick={work}>{text}</button>, r = p.result;
    return [edited ? <input id="phrase" autoFocus maxLength={300} aria-label="The phrase, corrected" value={edited.text} onChange={e => setEditing({ id: p.id, text: e.target.value })} onKeyDown={e => { if (e.key === "Enter") save(); if (e.key === "Escape") setEditing(null); }} />
        : <><div>{p.text}</div><div className="note small">{[p.article?.name, ORIGIN[p.origin]].filter(Boolean).join(" · ")}</div></>, `${p.language}, ${p.market}`,
      ...(suggested ? [] : [<div key="opened">{p.reason || !r ? <><span className="tag">Not tested</span>{p.reason && <div className="note small">{p.reason}</div>}</> : <><span className={`tag ${VERDICT[r.verdict][0]}`}>{VERDICT[r.verdict][1]}</span>
          <div>{r.opened.map((t, n) => <span key={t.id}>{!!n && ", "}{t.id === id ? t.name : <To href={`${HOME}/${encodeURIComponent(t.id)}`} more={more}>{t.name}</To>}</span>)}</div>{r.error && <div className="note small">The model failed: {r.error}</div>}</>}</div>, r && !p.reason ? when(r.at) : null]),
      <div key="act" className="row">{edited ? <><button type="button" className="main" disabled={act.busy} onClick={save}>{suggested ? "Save and keep" : "Save"}</button><button type="button" className="plain" onClick={() => setEditing(null)}>Cancel</button></>
        : p.change && <>{suggested && named("Keep", () => set(p, { state: "kept" }, "Kept."))}{p.origin !== "question" && named("Correct", () => setEditing({ id: p.id, text: p.text }), "plain")}{named("Remove", () => set(p, { state: "removed" }, "Removed."), "plain")}</>}</div>];
  }
  const table = (all: Phrase[], suggested = false) => <Table cls="phrases" heads={["Phrase", "Language and country", ...(suggested ? [] : ["Topic opened", "Tested"]), "What to do"]} rows={all.map(p => ({ key: p.id, cells: cells(p, suggested) }))} />;
  const t = data.topic, s = data.sees;
  return <>
    <div><Crumbs><To href="/content">Content</To><To href={HOME} more={more}>How topics are found</To></Crumbs><div className="head"><div><h1>Is “{t.name}” found?</h1><p className="note">{t.department}.{data.draft && ` ${data.label}.`} All these phrases should open this topic.</p></div>
      <div className="row">{data.do && <Fix desk={desk} act={act} row={{ ...data, name: t.name }} draft={draft} />}<To className="button" href={`/content/topic/${encodeURIComponent(id)}`}>See the topic</To></div></div></div>
    {(removed || data.run) && <div className="stack">{removed && <div className="notice"><p>Removed: “{removed.text}”</p><button type="button" disabled={act.busy} onClick={() => set({ ...removed, state: "removed" }, { state: removed.state }, "It is back.")}>Undo</button></div>}<Running desk={desk} run={data.run} /></div>}
    <div id="finding-wrong" hidden={!act.failed}>{act.wrong}</div>
    <div className="columns finding-one"><div className="stack wide">
        {!!data.tested && <><dl className="metrics"><div className="first"><dt>phrases open it</dt><dd>{data.right} of {data.tested}</dd></div>{!!data.errors && <div><dt>no result: the model failed</dt><dd>{data.errors}</dd></div>}</dl><p className="note">{whose(data)}</p></>}
        {!!data.suggested.length && <section className="panel"><h2>Suggested by the AI ({data.suggested.length})</h2><p className="note">They do not count until somebody keeps them. Would a customer say it like this?</p>{table(data.suggested, true)}</section>}
        <section className="panel"><header><h2>Phrases ({data.phrases.length})</h2>{data.can && <><Tester {...given} name="this topic" n={data.ready} scope={{ topic: id }} cls="main" />
            <button type="button" disabled={act.busy || !data.engine.ready || !data.write.n} onClick={write}>{writing ? "The model is writing…" : `Write phrases for this topic · ${data.write.n} · ${price(data.write.cost)}`}</button></>}</header>
          {data.can && !data.engine.ready && <NoModel engine={data.engine} />}{data.phrases.length ? table(data.phrases) : <p>This topic has no phrases, so nobody knows whether it is found. Not tested does not mean wrong.</p>}</section>
        {data.can && <Adder desk={desk} id={id} draft={draft} data={data} load={load} />}</div>
      <aside className="stack wide"><section className="panel"><h2>What the assistant sees when choosing</h2>{!s ? <p>Nothing: the topic does not exist in any country.</p> : <>
        <p className="note">{s.listed ? `Only these lines, in ${s.market}, among those of the other topics. It has not read any article yet.` : `There are too many topics to list, so it finds them by these words and by the questions of their articles. In ${s.market}.`}</p>
        {s.lines.map((l, n) => <div key={n} className="stack tight"><h3>{l.name}</h3><pre>{l.line}</pre></div>)}{data.word && <p className="notice">Suspicious word: “{data.word}”. It could confuse them. It is confirmed by removing it in a draft and testing again.</p>}</>}</section></aside></div></>;
}

/** The phrases that a person has heard from customers */
function Adder({ desk, id, draft, data, load }: { desk: Desk; id: string; draft: Draft; data: Data; load: () => Promise<unknown> }) {
  const [text, setText] = useState(""), [market, setMarket] = useState(data.place), [language, setLanguage] = useState(data.main[data.place]), [article, setArticle] = useState(""), [already, setAlready] = useState(0), { busy, run, wrong } = useAct();
  const add = () => { setAlready(0); return run(async () => {
    const got = await desk.call("phrase_add", { topic: id, text, market, language, ...(article ? { article } : {}), ...bodyOf(draft) });
    setText(""); await load(); desk.say(`${many(got.added, "phrase")} added.${got.already ? ` ${got.already} were already there.` : ""}`); setAlready(got.already);
  }); };
  return <form className="panel boxed" onSubmit={e => { e.preventDefault(); add(); }}><h2>Add your own phrases</h2><p className="note">The ones you hear from customers are worth more than the ones the system invents.</p>
    <Area label="Phrases, one on each line" help="As they said it, without names, emails or numbers of accounts, cards or telephones." value={text} set={setText} rows={4} max={100000} required />
    <div className="pair"><label className="field">Country<select value={market} onChange={e => { setMarket(e.target.value); setLanguage(data.main[e.target.value]); }}>{data.allowed.map(m => <option key={m} value={m}>{data.markets[m]}</option>)}</select></label>
      <label className="field">Language<select value={language} onChange={e => setLanguage(e.target.value)}>{Object.entries(data.languages).map(([k, name]) => <option key={k} value={k}>{name}</option>)}</select></label></div>
    <label className="field">Article that should answer, if you know it<select value={article} onChange={e => setArticle(e.target.value)}><option value="">Any of this topic</option>{data.articles.map(a => <option key={a.id} value={a.id}>{a.name}</option>)}</select></label>
    {already ? <p className="wrong" role="alert">{many(already, "phrase")} already there, for the same country and language.</p> : wrong}<div className="row"><button disabled={busy}>Add</button></div></form>;
}
