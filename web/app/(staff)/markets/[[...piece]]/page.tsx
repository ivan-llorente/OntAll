"use client";
// What each country says of its own: /markets?market= (what has changed in the originals, and all its own texts) and /markets/<kind>/<id>?market= (&original=, the draft that is going to change it), to decide on one.
import { useEffect, useState } from "react";
import { Screen, useRest } from "@/frame/screen";
import type { Desk } from "@/lib/desk";
import { many, or, sort, when } from "@/lib/words";
import { Fold, Marked, Table, Wrong } from "@/parts/parts";
import { To } from "@/parts/to";
import { Decide, type Decision } from "./decide";
import { at, content, type Market, type Own } from "./shared";

type Item = { kind: string; id: string; name: string; own?: Own };
type Change = { changed: { name: string; before: string[]; after: string[] }[]; style?: boolean };
type Row = Item & Change & { there: boolean; since: string; state: keyof typeof STATE; did?: string; by?: string; at: string; decides: boolean };
type List = Market & { pending: number; covers: boolean; rows: Row[]; soon: (Item & Change & { draft: number })[]; own: Item[]; none: Item[]; rules: Item[] };

const STATE = { pending: ["Pending", "tag wait"], decided: ["Decided", "tag good"], not_applicable: ["Not applicable", "tag"] };

export default function Markets() {
  const [kind, id] = useRest();
  return <Screen name="markets" exact={!id} load={async desk => {
    const asked = new URLSearchParams(location.search), market = asked.get("market"), original = Number(asked.get("original"));
    if (!id) return { list: await desk.call<List>("market_list", market ? { market } : {}) };
    const piece = { kind, card: id, market: market || (await desk.call<List>("market_list")).market, ...(original ? { original } : {}) };
    return { piece, data: await desk.call<Decision>("market_get", piece) };
  }}>{(desk, got) => got.list ? <Country desk={desk} first={got.list} /> : <Decide desk={desk} piece={got.piece!} first={got.data!} />}</Screen>;
}

function Country({ desk, first }: { desk: Desk; first: List }) {
  const [data, setData] = useState(first), [wrong, setWrong] = useState(""), { country, market, who, pending: n } = data;
  useEffect(() => desk.move("/markets", { market }), [market]);
  const title = (d: List) => d.pending ? `${d.country}: ${many(d.pending, "original")} ${d.pending === 1 ? "has" : "have"} changed and ${d.rows.some(r => r.decides) ? "your" : "its"} answer is different` : `${d.country}: no original waits for a decision`;
  async function pick(market: string) {
    try { const got = await desk.call<List>("market_list", { market }); if (!desk.alive()) return; setData(got); setWrong(""); desk.say(title(got)); } catch (e) { setWrong((e as Error).message); }
  }
  const kinds = [...new Set(data.own.map(x => x.kind))];
  return <>
    <div className="head"><div><h1>{title(data)}</h1>
      <p className="note">{who.length ? `${or(who)} ${who.length === 1 ? "decides" : "decide"} here.` : data.covers ? "Nobody reviews the countries in this company, so the owner of each piece decides." : "Nobody reviews this country now."} Until then, customers get what {country} says today.</p></div></div>
    <label className="field narrow">Country<select value={market} onChange={e => pick(e.target.value)}>{Object.entries(data.markets).map(([id, name]) => <option key={id} value={id}>{name}</option>)}</select></label>
    <Wrong>{wrong}</Wrong>
    <div className="stack wide">
      <section className="panel"><h2>Originals that have changed</h2>{data.rows.length ? <Table cls="variants" heads={["Piece", "What changed in the original", `What ${country} says`, "Since", "State"]} rows={data.rows.map((r, n) => ({ key: n, cells: [
        <>{r.there ? <To href={at(r)} more={{ market }}>{r.name}</To> : <span>{r.name}</span>}<p className="note">{sort(r.kind)}</p></>, <Changes key="changes" x={r} />, <Says key="says" own={r.own} />, when(r.since),
        <><span className={STATE[r.state][1]}>{STATE[r.state][0]}</span>{r.did ? <p className="note">{r.did}.{r.by && ` ${r.by}, ${when(r.at)}.`}</p> : r.state === "not_applicable" && <p className="note">The original is again as it was, or the piece was removed.</p>}</>] }))} />
        : <p>No original has changed where {country} has its own text.</p>}</section>
      {!!data.soon.length && <section className="panel"><h2>Originals that are going to change</h2><p className="note">They wait for a signature. You can prepare yours now, and publish both at once.</p>
        <Table cls="variants" heads={["Piece", "What is going to change", `What ${country} says`]} rows={data.soon.map((x, n) => ({ key: n, cells: [<><To href={at(x)} more={{ market, original: x.draft }}>{x.name}</To><p className="note">{sort(x.kind)}</p></>, <Changes key="changes" x={x} />, <Says key="says" own={x.own} />] }))} /></section>}
      <section className="panel"><h2>What {country} says of its own ({data.own.length})</h2>{data.own.length ? <div className="stack">{kinds.map(k => { const some = data.own.filter(x => x.kind === k); return <Fold key={`${market} ${k}`} title={`${sort(k)} (${some.length})`}><Pieces all={some} market={market} /></Fold>; })}</div> : <p>It takes the original in everything.</p>}</section>
      <section className="panel"><h2>What does not exist in {country} ({data.none.length})</h2>{data.none.length ? <Fold key={market} title="See them"><Pieces all={data.none} market={market} /></Fold> : <p>Everything exists here.</p>}</section>
      {!!data.rules.length && <section className="panel"><h2>Rules</h2><p className="note">A rule can be stricter in {country} than in the rest: a shorter time, a lower maximum.</p>
        <ul className="rows">{data.rules.map(x => <li key={x.id} className="row"><To href={at(x)} more={{ market }}>{x.name}</To>{x.own && <span className="tag other">Its own</span>}</li>)}</ul></section>}
    </div></>;
}

const own = (all: Own = []) => all.map(x => all.length > 1 ? `${x.name}: ${x.text}` : x.text).join("\n") || "Only its source";
const Says = ({ own: all }: { own?: Own }) => <p className="said-text">{own(all)}</p>;
const Changes = ({ x }: { x: Change }) => <>{x.changed.map((c, n) => <div key={n} className="stack tight">{x.changed.length > 1 && <h4 className="part">{c.name}</h4>}<Marked all={c.before} tag="del" /><Marked all={c.after} tag="ins" /></div>)}{x.style && <span className="tag">Only the wording changes</span>}</>;
/** The pieces that this country has of its own open to decide on them, and the others in Content */
const Pieces = ({ all, market }: { all: Item[]; market: string }) => <ul className="rows">{all.map(x => <li key={`${x.kind} ${x.id}`} className="stack tight">
  <div className="row">{x.own ? <To href={at(x)} more={{ market }}>{x.name}</To> : <To href={content(x)}>{x.name}</To>}<span className="note">{sort(x.kind)}</span></div>{x.own && <Says own={x.own} />}</li>)}</ul>;
