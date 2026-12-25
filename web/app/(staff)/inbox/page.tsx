"use client";
// The inbox: the proposals that wait for this person, in the order in which the server says that they should be looked at, those they sent,
// and what they have to look at without signing. Nothing can be approved from here.
import { useEffect, useRef, useState } from "react";
import { Screen } from "@/frame/screen";
import { askFor, type Desk } from "@/lib/desk";
import { and, many, or, sort, when } from "@/lib/words";
import type { About } from "@/parts/dates";
import { Risk, Table, useAfter, Wrong } from "@/parts/parts";
import { To } from "@/parts/to";
import { type Expires, Expiring } from "./expiring";
import { type Look, Seen } from "./look";

type Tab = "sign" | "sent" | "back" | "expiring" | "look";
type Filters = { market: string; kind: string; risk: string };
type Proposal = {
  id: number; what?: string; title: string; kind: string; card: string; action?: string; market?: string; request?: { piece?: { kind: string; card: string } }; kinds: string[]; ai: boolean; by: string; asks?: string; again?: boolean;
  risk: "low" | "medium" | "high"; here: string; signers: { signed?: string; who: string[] }[]; overdue?: boolean; due_says: string; tell: string[]; state?: string; reason?: string; at: string };
type Data = { sign: Proposal[]; sent: Proposal[]; back: Proposal[]; expiring: Expires[]; look: Look[]; totals: Record<Tab, number>; risks: Record<string, number>; away: string[]; signs: boolean; markets: Record<string, string>; kinds: string[]; review: About };

const TABS: [Tab, string][] = [["sign", "For me"], ["sent", "Sent by me"], ["back", "Sent back"], ["expiring", "Expiring soon"], ["look", "To look at"]];
const NONE = { sent: "Nothing of yours waits for a signature.", back: "Nobody has sent back or rejected anything of yours.", expiring: "Nothing that you look after has to be reviewed in the next 30 days.", look: "Nothing new to look at." };
const NO: Filters = { market: "", kind: "", risk: "" };
const read = (desk: Desk, filters: Filters) => desk.call<Data>("inbox_list", Object.fromEntries(Object.entries(filters).filter(([, v]) => v)));

export default () => <Screen name="inbox" load={async desk => {
  const asked = Object.fromEntries(new URLSearchParams(location.search)), filters = { market: asked.market || "", kind: asked.kind || "", risk: asked.risk || "" };
  return { filters, tab: TABS.find(([k]) => k === asked.tab)?.[0] ?? "sign", data: await read(desk, filters) };
}}>{(desk, first) => <Inbox desk={desk} first={first} />}</Screen>;

function Inbox({ desk, first }: { desk: Desk; first: { filters: Filters; tab: Tab; data: Data } }) {
  const [data, setData] = useState(first.data), [filters, setFilters] = useState(first.filters), [tab, setTab] = useState(first.tab), [turn, setTurn] = useState(0), [wrong, setWrong] = useState(""), rows = useRef<HTMLDivElement>(null), tabs = useRef<HTMLDivElement>(null), after = useAfter();
  const at = (tab: Tab, filters: Filters) => desk.move("/inbox", { tab: tab === "sign" ? "" : tab, ...filters });
  useEffect(() => at(first.tab, first.filters), []);      // what the address had and does not exist goes
  async function load(now = filters) { const got = await read(desk, now); if (!desk.alive()) return; setData(got); setWrong(""); setTurn(t => t + 1); return got; }
  async function filter(next: Filters) {
    const was = filters; setFilters(next);
    try { const got = await load(next); if (got) { at(tab, next); desk.say(`${many(got[tab].length, "row")}.`); } } catch (e) { setFilters(was); setWrong((e as Error).message); }
  }
  const again = async (said?: string) => { await load(); if (said) desk.say(said); after(() => (rows.current?.querySelector<HTMLElement>("a, button") ?? tabs.current?.querySelector<HTMLElement>("[aria-pressed=true]"))?.focus()); };

  const { totals, risks, away } = data, n = totals.sign, all = data[tab], next = data.sign[0], filtered = Object.values(filters).some(Boolean), counted = Object.entries(risks).filter(([, x]) => x).map(([k, x]) => `${x} ${k} risk`);
  const none = filtered && totals[tab] ? "Nothing with these filters." : tab !== "sign" ? NONE[tab] : data.signs ? "Nothing waits for your signature." : `You do not sign changes. If you should, you need a permission. ${askFor(desk.me)}`;
  const choices: [keyof Filters, string, [string, string][]][] = [["market", "Country", Object.entries(first.data.markets)], ["kind", "Kind of piece", [...new Set([...first.data.kinds, ...(first.filters.kind ? [first.filters.kind] : [])])].map(k => [k, sort(k)])], ["risk", "Risk", [["high", "High"], ["medium", "Medium"], ["low", "Low"]]]];
  return <>
    <div className="head"><div><h1>{n ? `${many(n, "proposal")} ${n === 1 ? "waits" : "wait"} for your signature` : "Nothing waits for your signature"}</h1>
      <p className="note">{[n && `${counted.join(", ")}.`, away.length && data.signs && `If you are away, ${or(away)} ${n || away.length === 1 ? "signs" : "sign"}.`, !data.signs && "You do not sign changes. Here is what became of those you proposed."].filter(Boolean).join(" ")}</p></div>
      {next && <Change r={next} draft="reviews" cls="button main">Review the next one</Change>}</div>
    <div className="stack"><div className="tabs" role="group" aria-label="What to see" ref={tabs}>{TABS.map(([k, name]) => <button key={k} type="button" aria-pressed={k === tab} onClick={() => { setTab(k); setTurn(t => t + 1); at(k, filters); desk.say(`${name}: ${many(data[k].length, "row")}.`); }}>{name} ({totals[k]})</button>)}</div>
      <div className="row filters">{choices.map(([k, name, some]) => <label key={k} className="field">{name}<select value={filters[k]} onChange={e => filter({ ...filters, [k]: e.target.value })}><option value="">All</option>{some.map(([v, text]) => <option key={v} value={v}>{text}</option>)}</select></label>)}</div></div>
    <Wrong>{wrong}</Wrong>
    <div className="stack wide" ref={rows} key={turn}>
      {!!all.length && <About tab={tab} look={data.look} />}
      {!all.length ? <div className="empty"><p>{none}</p>{filtered && <button type="button" onClick={() => filter(NO)}>Remove the filters</button>}</div>
        : tab === "look" ? <ul className="rows">{data.look.map((r, n) => <Seen key={n} desk={desk} r={r} markets={data.markets} again={again} />)}</ul>
        : tab === "expiring" ? <ul className="rows">{data.expiring.map(r => <Expiring key={JSON.stringify([r.kind, r.card, r.market])} desk={desk} p={r} about={data.review} again={again} />)}</ul>
        : tab === "back" ? <Table cls="inbox" heads={["Change", "What happened", "Why", "Who decided", "When"]} rows={data.back.map((r, n) => ({ key: n, cells: [<><Change r={r} draft="drafts">{r.title}</Change><span className="note">{and(r.kinds.map(k => sort(k)))}</span></>, <span className="tag bad">{r.state === "returned" ? "Sent back" : "Rejected"}</span>, `“${r.reason ?? ""}”`, r.by, when(r.at)] }))} />
        : <Table cls="inbox" heads={["Change", "Risk", "Why it is up here", "Who can sign", "Due"]} rows={data[tab as "sign" | "sent"].map((r, n) => ({ key: n, cells: [<What key="what" r={r} />, <Risk key="risk" level={r.risk} />, r.here, <Signers key="who" r={r} />,
          <div key="due"><div>{r.overdue ? <span className="tag bad">{r.due_says}</span> : r.due_says}</div>{!!r.tell.length && <p className="note">{and(r.tell)} has to be told. Only whoever can sign it decides.</p>}</div>] }))} />}
    </div>
  </>;
}

/** What the list of each tab is for */
function About({ tab, look }: { tab: Tab; look: Look[] }) {
  if (tab === "sign") return <p className="note">Each proposal is decided in its own page, with the before and after in front of you. Nothing can be approved from this list.</p>;
  if (tab === "expiring") return <p className="note">What customers ask about most goes first. “Still correct” keeps the text and gives it another date.</p>;
  if (tab !== "look") return null;
  const rest = "are things that are yours to know, or that somebody says are wrong.";
  return <p className="note">{look.some(r => r.what === "access" || r.what === "access_review") ? `You are asked to decide on some permissions. The rest, if there is more, ${rest}` : look.some(r => r.what === "test" && r.refused === null) ? `Some tests wait for you to accept them. The rest ${rest}`
    : look.some(r => r.what === "variant" && r.decides) ? `Where an original has changed, you decide what your country says. The rest ${rest}` : "Nobody waits for you here: these are things that are yours to know, or that somebody says are wrong."}</p>;
}

/** A link to where it is decided, or corrected */
function Change({ r, draft, cls, children }: { r: Proposal; draft: "reviews" | "drafts"; cls?: string; children: React.ReactNode }) {
  const stopped = r.request?.piece ?? r;
  if (r.what === "autonomy") return <To className={cls} href={`/autonomy/${encodeURIComponent(r.action!)}`} more={{ market: r.market }}>{children}</To>;
  return <To className={cls} href={r.what === "hint" ? `/drafts/${r.id}/check` : r.what === "setting" ? `/settings#request-${r.id}` : r.what === "stop_request" ? `/content/${stopped.kind}/${encodeURIComponent(stopped.card)}` : `/${draft}/${r.id}`}>{children}</To>;
}
const What = ({ r }: { r: Proposal }) => <><Change r={r} draft="reviews">{r.title}</Change>
  {r.what === "stop_request" && <div className="row"><span className="tag bad">Stopped</span><span>{r.by} asks {r.asks}</span></div>}
  <span className="note">{and(r.kinds.map(k => sort(k)))}. {r.ai ? "Proposed by the AI at the request of" : "Proposed by"} {r.by}</span>{r.again && <span className="tag wait">The same text was rejected before</span>}</>;
const Signers = ({ r }: { r: Proposal }) => r.signers.length === 1 ? r.signers[0].who.length ? or(r.signers[0].who) : "Nobody can now"
  : <ol>{r.signers.map((s, n) => <li key={n}>{s.signed ? `Signed by ${s.signed}` : s.who.length ? or(s.who) : "Nobody can now"}</li>)}</ol>;
