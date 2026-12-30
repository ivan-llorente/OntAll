"use client";
// What goes beside the piece in a draft: how it was organised, what the documents say, the other pieces of the draft and what the assistant will see.
import { useRef, useState } from "react";
import type { Desk } from "@/lib/desk";
import { and, many } from "@/lib/words";
import { Choices, Facts, Fold, useAfter } from "@/parts/parts";
import { To } from "@/parts/to";
import type { Piece, Step } from "../shared";
import { Link } from "./said";
import type { Reply, Writing } from "./writing";

export type Passage = { text: string; name: string; source: number };
export const Passages = ({ all }: { all: Passage[] }) => !!all.length && <section className="panel"><h2>What the documents say</h2>{all.map((x, n) => <div key={n} className="from"><p className="said-text">{x.text}</p><p className="note small"><To href={`/sources/${x.source}`}>{x.name}</To></p></div>)}</section>;

export function InDraft({ w, desk }: { w: Writing; desk: Desk }) {
  const { pieces, draft, variants, piece, sees, disagree: against } = w.data, left = w.data.left, says = { changed: "Changed", new: "New", removed: "Removed" };
  return <><section className="panel"><h2>In this draft</h2>
      {pieces.length ? <ul className="list">{pieces.map(x => <li key={`${x.kind} ${x.id}`}><Link w={w} p={x} now={x.kind === w.at?.kind && x.id === w.at.card}><span>{x.name}</span><span>{says[x.state]}</span></Link></li>)}</ul> : <p className="note">Nothing has been changed yet.</p>}
      {!!draft.authors.length && <p className="note">Written by {and(draft.authors)}, who cannot sign it.</p>}
      {variants.map(x => { const one = x.markets.length === 1; return <div key={`${x.kind} ${x.id}`} className="notice"><div className="stack tight"><p>{pieces.length > 1 && `${x.name}: `}{and(x.markets.map(m => m.name))} {one ? "has its" : "have their"} own text. {one ? "Its reviewers" : "Their reviewers"} will be told when it is published.</p>
        <ul className="links">{x.markets.map(m => <li key={m.id}><To href={`/markets/${x.kind}/${encodeURIComponent(x.id)}`} more={{ market: m.id }}>What {m.name} says</To></li>)}</ul></div></div>; })}</section>
    {!!pieces.length && !draft.says && <section className="panel"><h2>Before somebody signs it</h2>{left.length ? <ul>{left.slice(0, 8).map(t => <li key={t}>{t}</li>)}{left.length > 8 && <li>And {left.length - 8} more</li>}</ul> : <p><span className="tag good">Nothing is left to put right in the text</span></p>}
      {against?.changes && (!against.ai || against.looked !== "done") && <p className="note">{against.ai ? "The AI has not looked at this text yet" : "The AI does not look for contradictions in your company"}: only the figures of articles that are asked the same have been compared.</p>}</section>}
    {(draft.write || !draft.says && piece?.kind !== "document") && <section className="panel"><Another w={w} desk={desk} />{draft.write && <To className="button" href="/drafts/new" more={{ draft: w.id, kind: "article", topic: sees?.topic }}>Write a new one in this draft</To>}</section>}</>;
}

type Found = { kind: string; id: string; name: string };
type Group = { items: { id: string; name: string[] }[] };
const APART = ["policy", "action", "escalation"];      // they have an editor of their own
/** Another piece, by its words, to change it in this draft too */
function Another({ w, desk }: { w: Writing; desk: Desk }) {
  const [text, setText] = useState(""), [found, setFound] = useState<Found[] | string | null>(null);
  async function look() {
    try {
      const got = await desk.call<{ topics: Group; articles: Group; others: (Group & { kind: string })[] }>("content_search", { words: text });
      const all = [{ kind: "topic", ...got.topics }, { kind: "article", ...got.articles }, ...got.others.filter(o => !APART.includes(o.kind))].flatMap(g => g.items.slice(0, 5).map(x => ({ kind: g.kind, id: x.id, name: x.name.join("") })));
      setFound(all); desk.say(many(all.length, "piece"));
    } catch (e) { setFound((e as Error).message); desk.say((e as Error).message); }
  }
  return <form className="stack" onSubmit={e => { e.preventDefault(); if (text.trim()) look(); }}><label className="field">Add another piece<input type="search" placeholder="Words of the piece" maxLength={200} value={text} onChange={e => setText(e.target.value)} /></label><button>Search</button>
    <ul className="list">{typeof found === "string" ? <li className="wrong">{found}</li> : found && !found.length ? <li className="note">Nothing with those words.</li> : found?.map(x => <li key={`${x.kind} ${x.id}`}><Link w={w} p={x}><span>{x.name}</span><span>{x.kind}</span></Link></li>)}</ul></form>;
}

export function Sees({ w, p }: { w: Writing; p: Piece }) {
  const s = w.data.sees, names = w.data.markets, out = Object.keys(names).filter(m => p.body.markets && !p.body.markets.includes(m)), own = Object.keys(p.body.by_market ?? {}).filter(m => "answer" in p.body.by_market![m]);
  return s && <section className="panel"><h2>What the assistant will see</h2>
    {!s.line ? <p>Nothing: no article of this topic exists in any country yet.</p> : <><h3>Its topic</h3>{s.listed ? <pre>{s.line}</pre> : <p>The company has more than {s.limit} topics, so they are not listed for it. It finds this one by the words of its name, its description and its questions.</p>}
      {!!s.near.length && <><h3>{s.near.length === 1 ? "The topic most like it" : "The two topics most like it"}</h3><pre>{s.near.join("\n")}</pre></>}{s.notices.map(n => <p key={n} className="notice">{n}</p>)}<p className="note">As in {s.market}.</p></>}
    {p.kind === "article" && p.state !== "removed" && <>{!!out.length && <p className="notice">This piece does not exist in {and(out.map(m => names[m]))}.</p>}{!!own.length && <p className="notice">In {and(own.map(m => names[m]))} the answer is another.</p>}</>}
    <h3>Articles that open with the topic</h3><Facts rows={s.articles.map(a => [a.name, a.n ? a.n : "None, so the topic is not there"])} /></section>;
}

/** What was moved, split or joined in this draft, that can be undone whole, and the tests that nobody has placed */
export const Steps = ({ w, desk }: { w: Writing; desk: Desk }) => <section className="panel" id="steps" tabIndex={-1} hidden={!w.data.steps.length}><h2>How it was organised</h2>{w.data.steps.map(s => <One key={s.id} w={w} desk={desk} s={s} />)}</section>;

type Tests = { halves: { name: string }[]; can: boolean; tests: { key: string; text: string; country: string; language: string }[] };
function One({ w, desk, s }: { w: Writing; desk: Desk; s: Step }) {
  const [lost, setLost] = useState<string[] | null>(null), [tests, setTests] = useState<Tests | string | null>(null), undo = useRef<HTMLButtonElement>(null), under = useRef<HTMLDivElement>(null), after = useAfter(), write = !w.data.draft.says;
  function sure(reply: Reply) {
    if (!reply.lost) { desk.visit(`/drafts/${w.id}`, reply.piece ? { kind: reply.piece.kind, card: reply.piece.id } : {}); desk.say("Undone"); return true; }
    setTests(null); setLost(reply.lost); desk.say("Something would be lost"); after(() => under.current?.querySelector("button")?.focus()); return true;
  }
  async function place() { setLost(null); try { setTests(await desk.call<Tests>("organise_tests", { draft: w.id, step: s.id })); after(() => under.current?.querySelector("button")?.focus()); } catch (e) { setTests((e as Error).message); } }
  return <div className="stack tight"><p>{s.says}</p><p className="note">By {s.by}.</p>
    {!!s.lost.length && <Fold title={`${many(s.lost.length, "sentence")} not said any more`}><ul>{s.lost.map((x, n) => <li key={n}>“{x.text}”, in {x.where}</li>)}</ul></Fold>}
    {!!s.unsure && <div className="notice"><p>Nobody has said which half {many(s.unsure, "test")} belong{s.unsure === 1 && "s"} to. Meanwhile, the first.</p><button type="button" onClick={place}>Say which</button></div>}
    {write && <div className="row"><button type="button" ref={undo} className="plain" aria-label={`Undo this change: ${s.says}`} onClick={() => w.act("organise_undo", { draft: w.id, step: s.id }, sure)}>Undo this change</button></div>}
    <div className="stack" ref={under}>{lost && <div className="boxed stack"><p>Something was changed on top of it, and would be lost:</p><ul>{lost.map(x => <li key={x}>{x}</li>)}</ul><div className="row"><button type="button" className="danger" onClick={() => w.act("organise_undo", { draft: w.id, step: s.id, sure: true }, sure)}>Undo it all</button><button type="button" onClick={() => { setLost(null); undo.current?.focus(); }}>Leave it</button></div></div>}
      {typeof tests === "string" ? <p className="wrong">{tests}</p> : tests && <Belong got={tests} save={said => w.act("organise_belongs", { draft: w.id, step: s.id, tests: said }, () => { desk.visit(location.pathname, Object.fromEntries(new URLSearchParams(location.search)), "#steps"); return true; })} />}</div></div>;
}
function Belong({ got, save }: { got: Tests; save: (said: Record<string, string>) => void }) {
  const [said, setSaid] = useState<Record<string, string>>({}), names: [string, string][] = [["A", got.halves[0]?.name ?? "The first"], ["B", got.halves[1]?.name ?? "The second"]];
  return <div className="stack">{got.tests.map(t => <div key={t.key} className="stack tight"><p className="said-text">“{t.text}”</p><p className="note small">{t.country}, {t.language}</p>{got.can && <Choices label={`Which one it belongs to: ${t.text}`} all={names} now={said[t.key]} pick={v => setSaid({ ...said, [t.key]: v })} />}</div>)}
    {got.can && <div className="row"><button type="button" className="main" disabled={!Object.keys(said).length} onClick={() => save(said)}>Save</button></div>}</div>;
}
