"use client";
// The content as customers get it: the search and the departments at the side; a topic, an article, another piece or what a search found in the page.
// Addresses: /content, /content/<kind>/<id>, and ?words=, ?market=, ?department=, ?kind= and ?undated= after them.
import { type ReactNode, useState } from "react";
import { Side } from "@/frame/frame";
import { Screen, useRest } from "@/frame/screen";
import type { Desk } from "@/lib/desk";
import { many } from "@/lib/words";
import { type Stop, Stopped, stops, useStopper } from "@/parts/stopping";
import { One, type Suggestion, Unready, useFollow } from "@/parts/suggested";
import { To } from "@/parts/to";
import { Left } from "./left";
import { articleOf, type Piece, pieceOf, topicOf } from "./piece";
import { Failed, type Get, HOME, Marks, Open, PieceLink, type Tree, Where } from "./shared";
import { Undated, undated } from "./undated";

type Found = { id: string; name: string[]; text?: string[]; own: Record<string, string[]> };
type Group = { total: number; items: Found[] };
type Results = { release: string; words: string; markets: Record<string, string>; topics: Group; articles: Group; others: (Group & { kind: string; name: string })[] };
type Asked = Record<string, string | undefined>;
type Centre = { stop?: Awaited<ReturnType<typeof stops>>; piece?: Piece; found?: Results; none?: Awaited<ReturnType<typeof undated>>; home?: Stop[]; failed?: Error & { status?: number }; which?: boolean };

const STOPS = ["article", "topic", "product", "reason", "action"];
const first: Record<string, string> = {};     // the release that this page saw first, by company. Reloading forgets it
const NEWER = "There is a newer version. Reload.";

/** Asks for the content, and tells `newer` if something has been published since this page was opened */
const reader = (desk: Desk, newer: () => void): Get => async (name, body = {}) => {
  const data = await desk.call(`content_${name}`, body);
  first[desk.company] ??= data.release;
  if (first[desk.company] !== data.release) newer();
  return data;
};

async function centreOf(desk: Desk, get: Get, asked: Asked, kind?: string, id?: string): Promise<Centre> {
  try {
    if (kind && !id) return { which: true };
    if (kind && id) {
      const [piece, stop] = await Promise.all([(kind === "topic" ? topicOf : kind === "article" ? articleOf : pieceOf)(desk, get, kind, id, asked.market), STOPS.includes(kind) ? stops(desk, kind, id) : undefined]);
      return { piece, stop };
    }
    if (asked.undated) return { none: await undated(desk) };
    if (asked.words) return { found: await get<Results>("search", { words: asked.words, market: asked.market || undefined, department: asked.department || undefined }) };
    return { home: (await desk.call<{ stops: Stop[] }>("stop_list").catch(() => ({ stops: [] }))).stops };
  } catch (e) { if ((e as Centre["failed"])!.status === 403) throw e; return { failed: e as Error }; }
}

export default function Content() {
  const [kind, id] = useRest();
  return <Screen name="content" exact={!kind} load={async desk => {
    let newer = false;
    const asked: Asked = Object.fromEntries(new URLSearchParams(location.search)), at = kind && id ? { kind, id } : null, get = reader(desk, () => { newer = true; });
    const wanted = at && !["topic", "article"].includes(kind) ? kind : asked.kind;      // the list of the kind that is open, and if none is, of the one chosen
    const [tree, centre] = await Promise.all([get<Tree>("tree", { ...(wanted ? { kind: wanted } : {}), ...(at ? { at } : {}) }).catch(e => { if (e.status !== 400) throw e; return get<Tree>("tree"); }),      // a kind that does not exist: the address is wrong, and the centre says it
      centreOf(desk, get, asked, kind, id)]);
    if (newer) desk.say(NEWER);
    return { kind, id, asked, tree, centre, newer };
  }}>{(desk, all) => <Page desk={desk} {...all} />}</Screen>;
}

function Page({ desk, kind, id, asked, tree, ...begin }: { desk: Desk; kind?: string; id?: string; asked: Asked; tree: Tree; centre: Centre; newer: boolean }) {
  const [centre, setCentre] = useState(begin.centre), [newer, setNewer] = useState(begin.newer), [market, setMarket] = useState(asked.market ?? ""), [turn, setTurn] = useState(0);
  const get = reader(desk, () => { if (!newer) { setNewer(true); desk.say(NEWER); } }), open = { market, kind: asked.kind };
  const again = async () => { const got = await centreOf(desk, get, asked, kind, id).catch(e => ({ failed: e as Error })); if (desk.alive()) { setCentre(got); setTurn(t => t + 1); } };
  const choose = (next: string) => { setMarket(next); desk.move(location.pathname, { ...asked, market: next }); };
  const { piece, stop, found, none, home, failed, which } = centre;
  return <Where value={open}>
    <Side title="Search or choose from the list" open={!(kind && id || asked.words)}><Left desk={desk} get={get} tree={tree} asked={asked} kind={kind} current={tree.at ?? id} /></Side>
    <div>{newer && <div className="notice"><p>{NEWER}</p><button type="button" onClick={() => location.reload()}>Reload</button></div>}</div>
    <div className="stack wide" key={turn}>
      {failed ? <Failed e={failed} again={again} /> : which ? <p className="notice">The address does not say which piece. Pick one from the list.</p> : none ? <Undated desk={desk} first={none} /> : found ? <Search data={found} />
        : home ? <Home desk={desk} tree={tree} stopped={home} /> : stop ? <Stoppable desk={desk} kind={kind!} id={id!} stop={stop}>{button => piece!({ desk, get, market, choose, stop: button })}</Stoppable> : <Plain {...piece!({ desk, get, market, choose })} />}
    </div>
  </Where>;
}

/** A piece that can be stopped: the button goes in its heading, and what is stopped goes under it */
function Stoppable({ desk, kind, id, stop, children }: { desk: Desk; kind: string; id: string; stop: Awaited<ReturnType<typeof stops>>; children: (button: ReactNode) => { head: ReactNode; body: ReactNode } }) {
  const { button, node } = useStopper(desk, kind, id, stop), { head, body } = children(button);
  return <>{head}{node}{body}</>;
}

const Plain = ({ head, body }: { head: ReactNode; body: ReactNode }) => <>{head}{body}</>;

const figure = (n: number, name: string) => <div><dt>{name}</dt><dd>{n.toLocaleString("en-GB")}</dd></div>;
function Home({ desk, tree, stopped }: { desk: Desk; tree: Tree; stopped: Stop[] }) {
  const only = desk.me.only_reads;
  return <div className={only ? undefined : "columns"}><div className="stack wide">
    <div className="head"><div><h1>Content</h1><p className="note">{many(tree.articles, "article")} in {many(tree.topics, "topic")}.{!only && " Open any of them to change it."}</p></div>
      {!only && <div className="row"><To className="button" href="/finding">See how it is found</To><To className="button" href="/drafts">Drafts</To><To className="button" href={HOME} more={{ undated: 1 }}>Without a review date</To>{tree.write && <To className="button main" href="/drafts/new">Write a new one</To>}</div>}</div>
    {!!stopped.length && <section className="stack"><h2 className="only-read">Stopped now</h2>{stopped.map((s, n) => <Stopped key={n} s={s} far />)}</section>}
    <dl className="metrics">{figure(tree.articles, "articles")}{figure(tree.topics, "topics")}{figure(tree.departments.length, "departments")}{figure(Object.keys(tree.markets).length, "countries")}</dl>
    <section className="panel"><h2>Other pieces</h2><p className="note">What the articles and the actions rest on.</p><ul className="links">{tree.kinds.filter(k => k.total).map(k => <li key={k.id}><Open path={HOME} kind={k.id}>{k.name} ({k.total})</Open></li>)}</ul></section>
  </div>{!only && <Suggests desk={desk} />}</div>;
}

function Suggests({ desk }: { desk: Desk }) {
  const { data, n, load } = useFollow<{ items: Suggestion[] }>(desk, "suggestion_list", {});
  return <aside className="panel boxed suggested"><h2>The system suggests</h2><p className="note">These are suggestions. You can change any piece even if it does not appear here.</p>
    <div className="stack" aria-live="polite">{!data ? <p className="note">Loading…</p> : data.state !== "ready" ? <Unready data={data} again={() => load(true)} /> : data.items.length ? <ul className="rows">{data.items.map(x => <li key={`${x.id} ${n}`}><One desk={desk} x={x} changed={() => load()} /></li>)}</ul> : <p>Nothing to point out now.</p>}</div>
    <To href="/topics">See the topic map</To></aside>;
}

function Search({ data }: { data: Results }) {
  const all = [{ kind: "topic", name: "Topics", ...data.topics }, { kind: "article", name: "Articles", ...data.articles }, ...data.others].filter(g => g.total);
  return <><div className="head"><h1>Results for “{data.words}”</h1></div>
    {all.length ? all.map(g => <section key={g.kind} className="panel"><h2>{g.name} ({g.total})</h2>
      <ul className="rows found">{g.items.map(x => <li key={x.id}><PieceLink kind={g.kind} id={x.id}><span><Marks all={x.name} /></span></PieceLink>{x.text && <p className="two"><Marks all={x.text} /></p>}
        {Object.entries(x.own).map(([m, text]) => <p key={m} className="note">In {data.markets[m]}: <Marks all={text} /></p>)}</li>)}</ul>
      {g.total > g.items.length && <p className="note">Showing {g.items.length} of {g.total}. Add a word to find fewer.</p>}</section>) : <p className="notice">Nothing with those words. Try a customer&apos;s word or another topic.</p>}</>;
}
