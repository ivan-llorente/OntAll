"use client";
// The page of a topic, of an article and of any other piece. Each one brings what it needs first, and gives back its heading and what goes under it.
import { type ReactNode, useRef, useState } from "react";
import type { Desk } from "@/lib/desk";
import { and, capital, moment } from "@/lib/words";
import { dates, type Dated, day, NextReview } from "@/parts/dates";
import { Crumbs, Facts, OpenDraft, Origin, type Source, Table, useAct, useAfter } from "@/parts/parts";
import { Ask, One, short, type Suggestion, useFollow, useOpened } from "@/parts/suggested";
import { To } from "@/parts/to";
import { Failed, type Get, PieceLink } from "./shared";

type Linked = { kind: string; id: string; name: string; before?: string };
type Sees = { sees: { market: string; exists: boolean; listed: boolean; line: string; limit: number; opens: string }; opens_with: Record<string, Linked[]>; markets: Record<string, string> };
type Row = { id: string; questions: string[]; answer?: string; exists: string[]; own: string[] };
type Topic = Sees & { topic: { id: string; name: string; covers: string; department: string; made: boolean; change: boolean; write: boolean; concepts: Linked[] }; page: number; size: number; total: number; articles: Row[] };
type Article = Sees & {
  article: { id: string; questions: string[]; answer?: string; common_in: string[]; reviewed: string; sources: Source[]; department: string; change: boolean; topic: { id: string; name: string; made: boolean }; concepts: Linked[] };
  by_country: { name: string; state: "same" | "own" | "none"; answer?: string; questions?: string[]; sources?: Source[] }[] };
type Field = { name: string; internal: boolean; links?: Linked[]; lines: string[] };
type Card = { card: { title: string; department: string; internal: boolean; sources: Source[]; change: boolean; fields: Field[] }; by_country: { name: string; state: "same" | "own" | "none"; fields: Field[]; sources?: Source[] }[] };
type Change = { id: number; title: string; look?: boolean; reason: string; asked_by: string; signed: string[]; at: string };
type Given = { desk: Desk; get: Get; market: string; choose: (market: string) => void; stop?: ReactNode };
/** `stop`: the button to stop it, if there is one */
export type Piece = (given: Given) => { head: ReactNode; body: ReactNode };
type Load = (desk: Desk, get: Get, kind: string, id: string, market?: string) => Promise<Piece>;

// ---- Small parts
const Links = ({ all }: { all: Linked[] }) => <ul className="links">{all.map(x => <li key={`${x.before} ${x.kind} ${x.id}`}>{x.before}<PieceLink kind={x.kind} id={x.id}>{x.name}</PieceLink></li>)}</ul>;
const Lines = ({ all }: { all: string[] }) => all.length > 1 ? <ul>{all.map((x, n) => <li key={n}>{x}</li>)}</ul> : <p>{all[0] ?? "None"}</p>;
const Internal = () => <span className="tag other">Internal: customers never see it</span>;
const Made = () => <span className="tag other">Made from the concept</span>;
const From = ({ sources }: { sources?: Source[] }) => sources?.length ? <div className="note">Source: <Origin sources={sources} /></div> : null;
const Panel = ({ title, children }: { title: string; children: ReactNode }) => <section className="panel"><h2>{title}</h2>{children}</section>;
const Columns = ({ children, about }: { children: ReactNode; about: [string, ReactNode][] }) => <div className="columns"><div className="stack wide">{children}</div><aside className="boxed"><Facts rows={about} /></aside></div>;

function countries({ exists, own }: Row, names: Record<string, string>) {
  const all = Object.keys(names), out = all.filter(m => !exists.includes(m)), of = (list: string[]) => and(list.map(m => names[m]));
  const where = !out.length ? "All" : !exists.length ? "None" : out.length < exists.length ? `All but ${of(out)}` : `Only ${of(exists)}`, theirs = own.length ? `${own.length} ${own.length === 1 ? "has its" : "have their"} own answer` : "";
  return where === "All" && theirs ? theirs : [where, theirs].filter(Boolean).join(". ");
}

/** Where a piece is, its name, what it is and what can be done with it */
const Heading = ({ crumbs, title, what, internal, children }: { crumbs: ReactNode; title: string; what: string; internal?: boolean; children: ReactNode }) => <div><Crumbs>{crumbs}</Crumbs><div className="head"><div><h1>{title}</h1><p className="note">{what}</p>{internal && <p><Internal /></p>}</div><div className="row">{children}</div></div></div>;
const Versions = ({ desk, kind, id }: { desk: Desk; kind: string; id: string }) => !desk.me.only_reads && <To className="button" href={`/versions/${kind}/${encodeURIComponent(id)}`}>Versions</To>;
function Change({ desk, kind, id }: { desk: Desk; kind: string; id: string }) {
  const act = useAct();
  return <div><OpenDraft desk={desk} act={act} piece={{ kind, id }} cls="main">Change</OpenDraft>{act.wrong}</div>;
}

/** Its review date, and what was changed in it from here. If they cannot be read, the page opens the same. They are how it is made, so whoever only reads does not see them */
async function rest(desk: Desk, kind: string, id: string) {
  if (desk.me.only_reads) return { next: null, past: null };
  const [dated, { changes }] = await Promise.all([dates(desk, kind, id), desk.call<{ changes: Change[] }>("review_history", { kind, card: id }).catch(() => ({ changes: [] }))]);
  return { next: <Next desk={desk} kind={kind} id={id} first={dated} />, past: !!changes.length && <Panel title="Published changes"><ul className="rows">{changes.map(c => <li key={c.id} className="row found"><To href={`/reviews/${c.id}`}>{c.title}</To>{c.look && <span className="tag wait">You have not looked at it</span>}
    <span className="note">{c.reason} Written by {c.asked_by}, signed by {and(c.signed)}.</span><span className="note push">{moment(c.at)}</span></li>)}</ul></Panel> };
}
/** Before which day it has to be reviewed. After "Still correct" the whole page is read again, because it may have been stopped */
const Next = (given: { desk: Desk; kind: string; id: string; first: Dated | string }) => <NextReview desk={given.desk} kind={given.kind} card={given.id} first={given.first} then={() => given.desk.visit(location.pathname, Object.fromEntries(new URLSearchParams(location.search)))} />;

// ---- What the assistant sees: the only part that depends on the country chosen, so it changes by itself
const NAMES: Record<string, string> = { product: "Products", reason: "Reasons", policy: "Policies", action: "Actions" };
function Seen({ desk, data, again, choose }: { desk: Desk; data: Sees; again: (market: string) => Promise<Sees>; choose: (market: string) => void }) {
  const [now, setNow] = useState(data), [picked, setPicked] = useState(data.sees.market), [failed, setFailed] = useState<{ e: Error; market: string } | null>(null), turn = useRef(0), select = useRef<HTMLSelectElement>(null), after = useAfter(), s = now.sees, where = data.markets[s.market];
  async function change(market: string) {
    const mine = ++turn.current; setPicked(market); desk.say("Loading…");
    try {
      const next = await again(market);
      if (mine !== turn.current) return;
      setNow(next); setFailed(null); choose(market); after(() => select.current?.focus()); desk.say(`Now as in ${data.markets[market]}.`);
    } catch (e) { if (mine === turn.current) { setPicked(s.market); setFailed({ e: e as Error, market }); } }
  }
  return <div className="stack wide">
    <section className="panel"><header><h2>What the assistant sees</h2><label className="row">Read it as in <select ref={select} value={picked} onChange={e => change(e.target.value)}>{Object.entries(data.markets).map(([m, name]) => <option key={m} value={m}>{name}</option>)}</select></label></header>
      {!s.exists ? <p>Nothing: this topic does not exist in {where}.</p> : <><h3>Before it opens the topic</h3>
        {s.listed ? <pre>{s.line}</pre> : <p>The company has more than {s.limit} topics, so they are not listed for it. It finds this one by the words of its name, its description and its questions.</p>}
        <details key={s.market} className="fold"><summary>What it gets when it opens it in {where}</summary><pre className="long" tabIndex={0} aria-label="What the assistant gets">{s.opens}</pre></details></>}
      {failed && <Failed e={failed.e} again={() => change(failed.market)} />}</section>
    <Panel title="What else opens with it"><p className="note">When the assistant opens this topic in {where}, these pieces come too.</p>
      {Object.keys(now.opens_with).length ? <Facts rows={Object.entries(now.opens_with).map(([k, all]) => [NAMES[k], <Links key={k} all={all} />])} /> : <p>Nothing else.</p>}</Panel>
  </div>;
}

// ---- The pages
export const topicOf: Load = async (desk, get, _, id, market) => {
  const data = await get<Topic>("topic", { topic: id, market: market || undefined }), t = data.topic, { next, past } = await rest(desk, "topic", id);
  return ({ desk, get, market, choose, stop }) => ({
    head: <Heading crumbs={t.department} title={t.name} what="Topic">{!desk.me.only_reads && <To className="button" href={`/finding/${encodeURIComponent(id)}`}>See how it is found</To>}{!t.made && <Versions desk={desk} kind="topic" id={id} />}
      {t.write && <To className="button" href="/drafts/new" more={{ kind: "article", topic: id }}>Write a new article here</To>}{t.change && <Change desk={desk} kind="topic" id={id} />}{stop}</Heading>,
    body: <Columns about={[["Department", t.department], ["Articles", String(data.total)], ["Concepts", <Links key="concepts" all={t.concepts} />], ...(t.made ? [["Origin", <Made key="made" />] as [string, ReactNode]] : [])]}>
      <Panel title="Description"><p className="quote">{t.covers}</p><p className="note">It is what the assistant reads to decide which topic to open.</p></Panel>
      <Articles desk={desk} first={data} id={id} more={page => get<Topic>("topic", { topic: id, market: market || undefined, page })} />
      {next}<Seen desk={desk} data={data} again={m => get<Topic>("topic", { topic: id, market: m })} choose={choose} />{past}</Columns> });
};

const COLUMNS = ["Question it answers", "Answer", "Countries"];
type Improve = { heads: string[]; cell: (a: Row) => ReactNode[]; under: (a: Row) => ReactNode[] };
/** The articles of a topic. Whoever may change them also sees what the system has seen in each one */
const Articles = (given: { desk: Desk; first: Topic; id: string; more: (page: number) => Promise<Topic> }) => given.desk.me.only_reads ? <Listed {...given} improve={{ heads: [], cell: () => [], under: () => [] }} /> : <Improvable {...given} />;

function Improvable(given: { desk: Desk; first: Topic; id: string; more: (page: number) => Promise<Topic> }) {
  const { desk, id } = given, { data, n, load } = useFollow<{ articles: Record<string, Suggestion[]> }>(desk, "suggestion_topic", { topic: id }), { all: open, flip } = useOpened(n);
  const seen = (a: Row) => !data ? <span className="note">Loading…</span> : data.state === "working" ? <span className="note">Being worked out</span> : data.state !== "ready" ? <button type="button" onClick={() => load(true)}>Try again</button>
    : data.articles[a.id] ? <div className="stack tight">{data.articles[a.id].map(x => <Ask key={x.id} open={open.includes(`${a.id} ${x.id}`)} flip={() => flip(`${a.id} ${x.id}`)}>{short(x, a.id)}</Ask>)}</div> : <span className="note">Nothing seen</span>;
  const under = (a: Row) => open.flatMap(k => data?.articles?.[a.id]?.filter(x => k === `${a.id} ${x.id}`) ?? []).map(x => <One key={x.id} desk={desk} x={x} changed={() => load()} />);
  return <Listed {...given} improve={{ heads: ["Can be improved"], cell: a => [seen(a)], under }} />;
}

/** A page at a time */
function Listed({ desk, first, more, improve }: { desk: Desk; first: Topic; more: (page: number) => Promise<Topic>; improve: Improve }) {
  const [rows, setRows] = useState(first.articles), [state, setState] = useState<"loading" | Error | null>(null), box = useRef<HTMLElement>(null), after = useAfter();
  async function next() {
    setState("loading");
    try {
      const got = await more(Math.floor(rows.length / first.size)), all = [...rows, ...got.articles];
      after(() => box.current?.querySelectorAll<HTMLElement>("tr:not(.opened) > th.title a")[rows.length]?.focus()); setRows(all); setState(null); desk.say(`Showing ${all.length} of ${first.total}`);
    } catch (e) { setState(e as Error); }
  }
  return <section className="panel" ref={box}><h2>Articles</h2>
    {first.total ? <Table cls="questions" heads={[...COLUMNS, ...improve.heads]} rows={rows.map(a => ({ key: a.id, cells: [<><PieceLink kind="article" id={a.id}>{a.questions[0]}</PieceLink>{a.questions.length > 1 && <span className="note"> +{a.questions.length - 1}</span>}</>,
      <span key="answer" className="two">{a.answer ?? "Each country has its own answer."}</span>, countries(a, first.markets), ...improve.cell(a)], under: improve.under(a) }))} /> : <p>This topic has no articles.</p>}
    <div className="turn">{state === "loading" ? <span className="note">Loading…</span> : state ? <Failed e={state} again={next} /> : first.total > first.size && <><span className="note">Showing {rows.length} of {first.total}</span>{rows.length < first.total && <button type="button" onClick={next}>Show more</button>}</>}</div></section>;
}

const STATE = { same: ["Same answer", "tag good"], own: ["Its own answer", "tag other"], none: ["Does not exist here", "tag"] };
export const articleOf: Load = async (desk, get, _, id, market) => {
  const data = await get<Article>("article", { article: id, market: market || undefined }), a = data.article, some = a.common_in.length !== data.by_country.length, { next, past } = await rest(desk, "article", id);
  return ({ desk, get, choose, stop }) => ({
    head: <Heading crumbs={<>{a.department}<PieceLink kind="topic" id={a.topic.id}>{a.topic.name}</PieceLink></>} title={a.questions[0]} what="Article"><Versions desk={desk} kind="article" id={id} />{a.change && <Change desk={desk} kind="article" id={id} />}{stop}</Heading>,
    body: <Columns about={[["Topic", <><PieceLink kind="topic" id={a.topic.id}>{a.topic.name}</PieceLink>{a.topic.made && <p><Made /></p>}</>], ["Concepts", <Links key="concepts" all={a.concepts} />], ["Last review", day(a.reviewed)], ["Source", <Origin key="source" sources={a.sources} />], ["Id", a.id]]}>
      <Panel title={some ? "Common answer" : "Answer"}>{some && <p className="note">{a.common_in.length ? `This answer applies in ${and(a.common_in)}. See the other countries below.` : "No country uses this common answer. Each one has its own, below."}</p>}{a.answer && <p className="quote">{a.answer}</p>}</Panel>
      {a.questions.length > 1 && <Panel title="Other ways to ask it"><Lines all={a.questions.slice(1)} /></Panel>}
      <Panel title="By country"><Facts rows={data.by_country.map(c => [c.name, <><span className={STATE[c.state][1]}>{STATE[c.state][0]}</span>{c.answer && <p>{c.answer}</p>}{c.questions && <><p className="note">Its own questions:</p><Lines all={c.questions} /></>}{c.sources && <div className="note">Source: <Origin sources={c.sources} /></div>}</>])} /></Panel>
      {next}<Seen desk={desk} data={data} again={m => get<Article>("article", { article: id, market: m })} choose={choose} />{past}</Columns> });
};

const Fields = ({ all }: { all: Field[] }) => <Facts rows={all.map(f => [f.name, <>{f.internal && <Internal />}{!f.links ? <Lines all={f.lines} /> : f.links.length ? <Links all={f.links} /> : "None"}</>])} />;
export const pieceOf: Load = async (desk, get, kind, id) => {
  const { card: c, by_country } = await get<Card>("card", { kind, id }), { next, past } = await rest(desk, kind, id);
  return ({ desk, stop }) => ({
    head: <Heading crumbs={c.department} title={c.title} what={capital(kind)} internal={c.internal}><Versions desk={desk} kind={kind} id={id} />{c.change && <Change desk={desk} kind={kind} id={id} />}
      {!desk.me.only_reads && ["policy", "action"].includes(kind) && <To className="button" href={`/policies/${kind === "action" ? "actions/" : ""}${encodeURIComponent(id)}`}>Open its editor</To>}{stop}</Heading>,
    body: <Columns about={[["Department", c.department], ["Source", <Origin key="source" sources={c.sources} />], ["Id", id]]}>
      <Panel title="What it says"><Fields all={c.fields} /></Panel>
      <Panel title="By country"><Facts rows={by_country.map(x => [x.name, x.state === "own" ? <><span className="tag other">Changes here</span><Fields all={x.fields} /><From sources={x.sources} /></> : <span className={x.state === "same" ? "tag good" : "tag"}>{x.state === "same" ? "The same" : "Does not exist here"}</span>])} /></Panel>
      {next}{past}</Columns> });
};
