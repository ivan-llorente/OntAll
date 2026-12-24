"use client";
// Two articles face to face, ?a= and ?b=: whether their topics can be told apart, and what each one answers in each country.
import { type ReactNode, useRef, useState } from "react";
import { Screen } from "@/frame/screen";
import type { Desk } from "@/lib/desk";
import { and, when } from "@/lib/words";
import { Crumbs, OpenDraft, useAct, useAfter } from "@/parts/parts";
import { Keep } from "@/parts/suggested";
import { To } from "@/parts/to";

type Topic = { kind: string; id: string; name: string; covers: string; department: string; change: boolean };
type Article = { id: string; name: string; change: boolean; topic: Topic };
type Answer = { answer: string; own?: boolean } | null;
type Country = { name: string; a: Answer; b: Answer; figures?: { a: string[]; b: string[] } };
type Pair = { a: Article; b: Article; twin?: { by: string; at: string; differ: string[] }; apart: boolean; asked: boolean; tested: string[]; countries: Country[]; loses: string[] };

export default () => <Screen name="topics" exact={false} load={async desk => {
  const asked = new URLSearchParams(location.search), ids = { a: asked.get("a"), b: asked.get("b") };
  return { ids, first: await desk.call<Pair>("topic_pair", ids) };
}}>{(desk, all) => <Compare desk={desk} {...all} />}</Screen>;

const Versus = ({ a, b }: { a: ReactNode; b: ReactNode }) => <div className="versus"><div>{a}</div><div>{b}</div></div>;

function Compare({ desk, ids, first }: { desk: Desk; ids: { a: string | null; b: string | null }; first: Pair }) {
  const [data, setData] = useState(first), act = useAct(), linked = useRef<HTMLDivElement>(null), after = useAfter(), { a, b, twin } = data, both = [a, b], topics = both.map(x => x.topic), changes = topics.find(t => t.change), mine = both.find(x => x.change);
  const again = async () => { const got = await desk.call<Pair>("topic_pair", ids); if (desk.alive()) { setData(got); after(() => linked.current?.focus()); } };
  const groups = new Map<string, Country[]>(); for (const c of data.countries) { const key = JSON.stringify([c.a, c.b]); groups.set(key, [...(groups.get(key) ?? []), c]); }
  const topic = (t: Topic) => <><h3><To href={`/content/topic/${encodeURIComponent(t.id)}`}>{t.name}</To></h3><p className="quote">{t.covers}</p><p className="note">{t.department}</p></>;
  const article = (x: Article) => <><h3><To href={`/content/article/${encodeURIComponent(x.id)}`}>{x.name}</To></h3>{!data.apart && <p className="note">{x.topic.name}</p>}</>;
  const said = (x: Answer) => x ? <><p className="said-text">{x.answer}</p>{x.own && <span className="tag other">Its own answer</span>}</> : <p className="note">It does not exist here.</p>;
  return <>
    <div><Crumbs><To href="/content">Content</To><To href="/topics">Topic map</To></Crumbs><div className="head"><div><h1>{first.twin ? "Two linked articles" : first.apart ? "Two topics that overlap" : "Two articles, face to face"}</h1></div></div></div>
    <div className="stack wide">
      {twin && <div className="notice good" id="twin" tabIndex={-1} ref={linked}><p>{twin.by} linked them, {when(twin.at)}. If a change makes their figures different, whoever signs it sees it and a suggestion appears.{!!twin.differ.length && ` In ${and(twin.differ)} one of them already gave figures that the other does not: you are only warned if there are more.`}</p>
        {mine && <button type="button" disabled={act.busy} onClick={() => act.run(async () => { await desk.call("twin_remove", ids); await again(); desk.say("They are not linked any more."); })}>Stop warning</button>}</div>}
      {data.apart && <section className="panel"><h2>What the assistant reads of each topic</h2><Versus a={topic(a.topic)} b={topic(b.topic)} />{data.tested.map(t => <p key={t} className="notice">{t}</p>)}
        <p className="note">{data.asked && !data.tested.length ? "In the last test, no phrase of one opened the other." : "The system sees that the texts are alike. It does not know whether the assistant gets confused until you test it."}</p>
        <ul className="links">{topics.map((t, n) => <li key={n}><To href={`/finding/${encodeURIComponent(t.id)}`}>How “{t.name}” is found</To></li>)}</ul></section>}
      <section className="panel"><h2>What each article answers</h2><Versus a={article(a)} b={article(b)} />
        {[...groups].map(([key, all]) => <div key={key} className="stack tight"><h4 className="part">{all.length === data.countries.length ? "Every country" : and(all.map(c => c.name))}</h4><Versus a={said(all[0].a)} b={said(all[0].b)} />
          {all[0].figures && <p><span className="tag wait">Different figures</span> {[all[0].figures.a, all[0].figures.b].map((x, n) => x.length ? `${n ? "The second" : "The first"} says ${and(x)}.` : "").filter(Boolean).join(" ")}</p>}</div>)}</section>
      <section className="panel"><h2>What you can do</h2>{!!data.loses.length && <p className="notice">If you join them without looking, {and(data.loses)} {data.loses.length === 1 ? "loses its answer" : "lose their answer"}.</p>}
        {data.apart && changes || mine ? <div className="row">
          {data.apart && changes && <OpenDraft desk={desk} act={act} piece={changes} more={{ kind: changes.kind, card: changes.id, with: topics.find(t => t !== changes)!.id }}>Clarify the descriptions</OpenDraft>}
          {mine && !twin && <Keep desk={desk} act={act} a={a.id} b={b.id} changed={again} />}
          {mine && <OpenDraft desk={desk} act={act} piece={{ kind: "article", id: mine.id }} path="/reorganise" more={{ card: mine.id, op: "join", with: both.find(x => x !== mine)!.id }}>Join them, country by country</OpenDraft>}
        </div> : <p>You can read them, but not change them.</p>}
        {mine && !twin && <p className="note">The warning looks at amounts, rates, dates and deadlines. It does not notice other differences.</p>}{act.wrong}</section>
    </div>
  </>;
}
