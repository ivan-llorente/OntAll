"use client";
// A new question: from nothing, from a topic (?topic=), from another question (?item=) or from what a customer wrote (?conversation=).
import { useRef, useState } from "react";
import { Screen } from "@/frame/screen";
import type { Desk } from "@/lib/desk";
import { type Engine, useAct, useAfter, Wrong } from "@/parts/parts";
import { To } from "@/parts/to";
import { type Body, bodyOf, Conditions, Examples, examplesOf, rowsOf, type Unit } from "../form";
import { Accepts, NEEDS, Panel, Propose, Trail, useTry, Written } from "../shared";

type Card = { id: string; name: string; topic?: string };
type Start = { asks: string; market: string; language: string; topic?: string; card?: string; said: string[]; conditions: Body; examples: { text: string; good: boolean }[] };
type Data = { may: false } | { may: true; start: Start; cards: Card[]; topics: Record<string, string>; markets: Record<string, string>; languages: Record<string, string>; units: Unit[]; engine: Engine; price?: number; reserve: boolean };

export default () => <Screen name="tests" exact={false} load={async desk => {
  const asked = new URLSearchParams(location.search), from = Object.fromEntries(["item", "topic", "conversation"].filter(k => asked.get(k)).map(k => [k, asked.get(k)]));
  return { said: "conversation" in from, data: await desk.call<Data>("test_get", { new: true, ...from }) };
}}>{(desk, { said, data }) => <><Trail><To href="/tests">Tests</To></Trail>
  <div className="head"><div><h1>Write a new question</h1><p className="note">It runs in the experiments once somebody else has accepted it.</p></div></div>
  {data.may ? <New desk={desk} data={data} said={said} /> : <p className="notice">Only Quality can write a new question.</p>}</>}</Screen>;

function New({ desk, data, said }: { desk: Desk; data: Data & { may: true }; said: boolean }) {
  const s = data.start, [cards, setCards] = useState(data.cards), [asks, setAsks] = useState(s.asks), [language, setLanguage] = useState(s.language), [rows, setRows] = useState(() => rowsOf(s.conditions, data.units)), [list, setList] = useState(() => examplesOf(s.examples)), [why, setWhy] = useState(""), [apart, setApart] = useState(false), [failed, setFailed] = useState("");
  /** The topics and the cards that there are in that country, and what is still chosen */
  const fit = (cards: Card[], market: string, topic: string, card: string) => { const at = cards.some(c => c.topic === topic) ? topic : ""; return { market, topic: at, card: cards.some(c => c.id === card && (!at || c.topic === at)) ? card : "" }; };
  const [at, setAt] = useState(() => fit(data.cards, s.market, s.card ? "" : s.topic ?? "", s.card ?? "")), mine = cards.filter(c => !at.topic || c.topic === at.topic), topics = Object.entries(data.topics), wanted = useRef(at.market), box = useRef<HTMLDivElement>(null), after = useAfter(), act = useAct();
  const body = { new: true, asks, market: at.market, language, card: at.card || null, body: bodyOf(rows), examples: list.map(({ text, good }) => ({ text, good })) }, { last: x, failed: bad, fresh } = useTry(desk, body);
  async function country(market: string) {
    wanted.current = market; setAt({ ...at, market });
    try { const got = await desk.call<Data & { may: true }>("test_get", { new: true, market }); if (!desk.alive() || market !== wanted.current) return; setCards(got.cards); setLanguage(got.start.language); setAt(now => fit(got.cards, market, now.topic, now.card)); setFailed(""); } catch (e) { setFailed((e as Error).message); }
  }
  const save = () => act.run(async () => { try { const got = await desk.call("test_new", { ...body, why, ...(apart ? { reserved: true } : {}) }); if (desk.alive()) await desk.visit(`/tests/${encodeURIComponent(got.item)}`); } catch (e) { const { field } = e as { field?: string }; if (field) after(() => box.current?.querySelector<HTMLElement>(`[name="${field}"]`)?.focus()); throw e; } });
  return <>
    <Panel title="The question">{s.said.length > 1 && <label className="field narrow">What the customer wrote<select defaultValue={s.said[0]} onChange={e => setAsks(e.target.value)}>{s.said.map(x => <option key={x} value={x}>{x}</option>)}</select></label>}
      {said && <p className="note">Take out names and anything that says who the customer is: a question is kept, and others read it.</p>}
      <div className="stack" ref={box}><label className="field narrow">As a customer would write it<textarea name="asks" rows={2} maxLength={300} value={asks} onChange={e => setAsks(e.target.value)} /></label>
        <div className="pair"><label className="field">Country<select name="market" value={at.market} onChange={e => country(e.target.value)}>{Object.entries(data.markets).map(([k, name]) => <option key={k} value={k}>{name}</option>)}</select></label>
          <label className="field">Language<select name="language" value={language} onChange={e => setLanguage(e.target.value)}>{Object.entries(data.languages).map(([k, name]) => <option key={k} value={k}>{name}</option>)}</select></label>
          {!!topics.length && <label className="field">Topic<select value={at.topic} onChange={e => setAt(fit(cards, at.market, e.target.value, at.card))}><option value="">Any topic</option>{topics.filter(([k]) => cards.some(c => c.topic === k)).map(([k, name]) => <option key={k} value={k}>{name}</option>)}</select></label>}
          <label className="field">The card that answers<select name="card" value={at.card} onChange={e => setAt({ ...at, card: e.target.value })}><option value="">{mine.length ? "Choose it" : "None in this country"}</option>{mine.map(c => <option key={c.id} value={c.id}>{c.name}</option>)}</select></label></div></div>
      {data.reserve && <><label className="check"><input type="checkbox" checked={apart} onChange={e => setApart(e.target.checked)} />Reserved</label><p className="note">Only Quality and Risk read a reserved question, so that nobody writes only to pass it.</p></>}</Panel>
    <Panel title="What the reply has to say"><Conditions units={data.units} rows={rows} set={setRows} /><Propose desk={desk} engine={data.engine} cost={data.price} body={body} then={got => setRows(rowsOf(got, data.units))} /><Wrong>{bad?.field !== "examples" && bad?.message}</Wrong><h3>What it does</h3><div className="stack" aria-live="polite">{x && <Accepts says={x.says} />}</div></Panel>
    <Panel title="Before saving"><p className="note">{NEEDS}</p><Examples rows={list} set={setList} told={x?.examples ?? []} made={x?.more ?? []} /><Wrong>{bad?.field === "examples" && bad.message}</Wrong></Panel>
    <Panel title="Save"><Written label="What it is for, if you want to say it" value={why} set={setWhy} /><p className="note">{x?.stops}</p>{failed ? <Wrong>{failed}</Wrong> : act.wrong}<div className="row"><button type="button" className="main" disabled={act.busy || !fresh || !!x?.stops} onClick={save}>Save and ask somebody to accept it</button></div></Panel></>;
}
