"use client";
// One draft, /drafts/<id>, with ?kind= and &card= for one of its pieces. What is typed is saved by itself a second later, and what is said of it is painted without touching what is being typed.
// &edit=1: it waits for a signature, and somebody wants to change it all the same. &with=: the other of two topics that are being told apart. &ask=: a request that is already chosen.
import { type ReactNode, useEffect, useReducer, useRef, useState } from "react";
import { Screen, useRest } from "@/frame/screen";
import type { Desk } from "@/lib/desk";
import { and, many, sort } from "@/lib/words";
import { Before, dates, type Dated } from "@/parts/dates";
import { Improve } from "@/parts/improve";
import { Invented } from "@/parts/invented";
import { useAfter, Versus } from "@/parts/parts";
import { jump, Signature } from "@/parts/signature";
import { To } from "@/parts/to";
import { type At, type Data, type Piece, Trail } from "../shared";
import { About, Countries, Field, go } from "./fields";
import { Link, Said } from "./said";
import { InDraft, type Passage, Passages, Sees, Steps } from "./side";
import { Wish } from "./wish";
import { Writing } from "./writing";

const STATE = { published: ["Published", "tag good"], changed: ["Draft: customers do not see it", "tag wait"], new: ["New: customers do not see it", "tag wait"], removed: ["Removed in this draft", "tag bad"] };

async function open(desk: Desk, id: number) {
  const asked = Object.fromEntries(new URLSearchParams(location.search)) as Record<string, string | undefined>, page: At | undefined = asked.kind && asked.card ? { kind: asked.kind, card: asked.card } : undefined, edit = asked.edit === "1";
  const first = await desk.call<Data>("draft_get", { id, edit, ...(page ? { page } : {}) }), p = first.piece, name = (topic: string) => desk.call("content_topic", { topic }).then(x => ({ id: topic, name: x.topic.name as string })).catch(() => null);
  const [dated, passages, one, two] = await Promise.all([p && p.kind !== "document" && p.state !== "new" ? dates(desk, p.kind, p.id) : null, p ? desk.call<{ passages: Passage[] }>("extract_passages", { draft: id, kind: p.kind, card: p.id }).then(x => x.passages, () => []) : [], page && asked.with ? name(page.card) : null, asked.with ? name(asked.with) : null]);
  return { id, asked, page, edit, first, dated, passages, pair: one && two ? [one, two] : null };
}

export default function Draft() {
  const id = Number(useRest()[0]);
  return <Screen name="drafts" exact={false} load={desk => open(desk, id)}>{(desk, all) => <Edit desk={desk} {...all} />}</Screen>;
}

function Edit({ desk, id, asked, page, edit, first, dated, passages, pair }: { desk: Desk } & Awaited<ReturnType<typeof open>>) {
  const [, paint] = useReducer((n: number) => n + 1, 0), [w] = useState(() => new Writing(desk, id, edit, page, first, paint)), [tried, setTried] = useState(0), [turns, setAsked] = useState(0), after = useAfter(), { data } = w, { draft, piece: p, topic } = data;
  useEffect(() => {
    w.recover(); if (!w.data.draft.says) w.leave();      // the AI may not have looked at it yet
    const leaving = (e: BeforeUnloadEvent) => { if (w.waiting()) { w.flush(); e.preventDefault(); } }, hidden = () => { if (document.hidden && w.waiting()) w.flush(); };
    addEventListener("beforeunload", leaving); document.addEventListener("visibilitychange", hidden);
    return () => { removeEventListener("beforeunload", leaving); document.removeEventListener("visibilitychange", hidden); };
  }, [w]);
  const act = async (name: string, args: object, focus?: string) => { if (await w.act(name, args) && focus) after(() => go(focus)); }, given = { desk, id, ready: w.ready, revision: w.revision };
  const apart = pair && page && <nav className="notice"><p>You are telling two topics apart. What you change in either goes in this same draft.</p><div className="row">{pair.map((t, n) => <To key={t.id} className="button" href={`/drafts/${id}`} more={{ kind: page.kind, card: t.id, with: pair[1 - n].id }} aria-current={n ? undefined : "page"}>{t.name}</To>)}</div></nav>;
  return <>
    <div className="stack"><Said w={w} desk={desk} apart={apart} /></div>
    <div>{p ? <Head w={w} desk={desk} p={p} dated={dated} /> : <div><Trail /><div className="head"><div><h1>{draft.title}</h1><p className="note">Nothing is left in this draft.</p></div></div></div>}</div>
    <div className="columns edit">
      <div className="stack wide">
        {p && w.at && p.state !== "removed" && p.written_here && p.kind !== "document" && !draft.says && <Wish w={w} desk={desk} at={w.at} asked={asked.ask ?? null} />}
        {p && (p.state === "removed" ? <section className="panel"><p>It will not exist when this draft is published. Until then, customers still get it.</p></section> : <>{p.kind === "article" && <ItsTopic w={w} p={p} topic={topic} />}<Written w={w} p={p} /></>)}
        <Invented {...given} changed={`${w.turn} ${turns}`} painted={() => setTried(n => n + 1)} correct={card => p?.kind === "article" && p.id === card ? go("article-answer") : desk.visit(`/drafts/${id}`, { kind: "article", card })} />
        <Improve {...given} changed={w.turn} act={act} painted={() => setTried(n => n + 1)} />
        <Signature {...given} changed={`${w.turn} ${tried}`} tries={() => { setAsked(n => n + 1); jump("invented"); }} />
      </div>
      <aside className="stack wide"><Steps w={w} desk={desk} />{p && <Passages all={passages} />}<InDraft w={w} desk={desk} />{p && <Sees w={w} p={p} />}</aside>
    </div>
    {!draft.says && <Foot w={w} desk={desk} />}
  </>;
}

function Head({ w, desk, p, dated }: { w: Writing; desk: Desk; p: Piece; dated: Dated | string | null }) {
  const { draft, topic, markets } = w.data, state = STATE[p.state], at = { kind: p.kind, card: p.id }, there = p.body.markets ? and(p.body.markets.map(m => markets[m])) || "No country" : "All countries";
  /** A new piece that is taken out leaves nothing to show here */
  const undo = () => w.act("undo", at, reply => {
    if (reply.piece) return false;
    const [next] = reply.pieces; desk.visit(next ? `/drafts/${w.id}` : "/drafts", next ? { kind: next.kind, card: next.id } : {}); return true;
  });
  const remove = () => w.act("remove", at, reply => { if (!reply.refers) return false; w.refers = { refers: reply.refers, more: reply.more ?? 0, questions: reply.questions ?? [] }; w.paint(); return true; });
  return <div><Trail><To href={`/drafts/${w.id}`}>{draft.title}</To></Trail><div className="head"><div><h1>{p.name}</h1><p className="row"><span className={state[1]}>{state[0]}</span><span className="note">{[sort(p.kind), p.kind === "article" ? `Topic: ${topic?.name ?? p.topic?.name ?? "none"}` : p.department, ...(["topic", "document"].includes(p.kind) ? [] : [there])].join(". ")}</span></p>
      {typeof dated === "string" ? <div className="note"><p className="notice">Its review date could not be read. {dated}</p></div> : dated && !!dated.places.length && <div className="note">{dated.places.filter(x => x.review_by || !x.market).map((x, n) => <p key={n} className="row">{x.name && `${x.name}:`}<Before p={{ ...x, kind: p.kind }} /></p>)}</div>}</div>
    <div className="row">{p.kind === "document" ? <To className="button" href="/words/texts">Words and texts</To> : (p.state !== "new" || draft.goes_back) && <To className="button" href={`/versions/${p.kind}/${encodeURIComponent(p.id)}`}>Versions</To>}
      {p.kind === "article" && p.state !== "removed" && !draft.says && (p.can.common || !!p.can.markets.length) && <To className="button" href={`/drafts/${w.id}/reorganise`} more={{ card: p.id }}>Move, split or join</To>}
      {p.undo && <button type="button" onClick={undo}>{p.state === "new" ? "Take it out of the draft" : "Undo everything in this piece"}</button>}
      {p.can.common && ["article", "topic"].includes(p.kind) && p.state !== "new" && <button type="button" className="danger" onClick={remove}>Remove this {p.kind}</button>}</div></div></div>;
}

function ItsTopic({ w, p, topic: t }: { w: Writing; p: Piece; topic?: Piece }) {
  return <section className="panel"><h2>Its topic</h2>{t && t.state !== "removed" ? t.fields.filter(f => ["name", "covers"].includes(f.name)).map(f => <Field key={f.name} w={w} p={t} field={f} target={w.of(t).body} may={t.can.common} />)
    : <p>{p.topic?.made ? <>It is made from the concept <Link w={w} p={{ kind: "concept", id: p.topic.id, name: p.topic.name }} />. Its description is the questions of its articles.</> : "It has no topic now."}</p>}<About w={w} p={p} f="topic" /></section>;
}

/** The piece: its fields, or only what changes if it is written in another page */
function Written({ w, p }: { w: Writing; p: Piece }) {
  const { data } = w, wrong = data.problems.filter(x => x.kind === p.kind && (p.kind === "document" || x.card === p.id)).map((x, n) => <p key={`problem ${n}`} className="wrong">{x.text}</p>);
  if (p.kind === "document") return <section className="panel"><h2>What changes</h2><p className="note">They are written in Words and texts. Each one that you save there comes to this draft if the same people sign it.</p>{wrong}
    {p.changes.map(c => <Changed key={c.field} name={c.name} before={c.before} after={c.after}>{p.undo && <button type="button" className="plain" aria-label={`Undo ${c.name}`} onClick={() => w.act("undo", { kind: p.kind, card: p.id, field: c.field })}>Undo</button>}</Changed>)}
    {!!p.maps.length && <><h2>What the assistant will read</h2>{p.maps.map(m => <div key={m.name} className="stack tight"><h3>{m.name}</h3><div className="versus"><div><h4>Now</h4><p className="said-text">{m.before}</p></div><div><h4>With the draft</h4><p className="said-text">{m.after}</p></div></div></div>)}</>}</section>;
  if (!p.written_here) {
    const text = (x: unknown) => typeof x === "string" ? x : JSON.stringify(x), all = p.changes.length ? p.changes : p.state === "new" ? p.fields.filter(f => f.name in p.body).map(f => ({ field: f.name, name: f.label, before: [""], after: [text(p.body[f.name])] })) : [];
    return <section className="panel"><h2>What changes</h2>{["policy", "action"].includes(p.kind) ? <div className="row"><span className="note">Its conditions are written in their own editor, with what would have happened with them.</span><To className="button" href={`/policies/${p.kind === "action" ? "actions/" : ""}${encodeURIComponent(p.id)}`} more={{ draft: w.id }}>Open its editor</To></div>
      : <p className="note">A piece of this kind cannot be written here yet: you can go back to one of its versions, or undo it.</p>}{wrong}{all.map(c => <Changed key={c.field} {...c} />)}</section>;
  }
  const came = data.disagree?.version_of, leave = p.kind === "article" ? () => { w.leave(); } : undefined;
  return <><section className="panel" onBlur={leave}><h2>{p.kind === "article" ? "The article" : "What it says"}</h2>
    {came && <div className="notice good"><div className="stack tight"><p><b>This is the new version of this article.</b> {came.by} wrote it as “{came.name}”. Customers get what they had until it is signed, and it stays in Versions.</p>{came.can && !data.draft.says && <div className="row"><button type="button" onClick={() => w.act("disagree_back", { card: came.card, other: p.id }, reply => { if (!reply.piece) return false; w.go({ kind: "article", card: came.card }); return true; })}>Go back to two articles</button></div>}</div></div>}
    {p.fields.map(f => <Field key={f.name} w={w} p={p} field={f} target={w.of(p).body} may={p.can.common} />)}<About w={w} p={p} f="" /></section>{p.kind !== "topic" && <div onBlur={leave}><Countries w={w} p={p} /></div>}</>;
}
const Changed = ({ name, before, after, children }: { name: string; before: string[]; after: string[]; children?: ReactNode }) => <div className="stack tight">{children ? <div className="row"><h3>{name}</h3>{children}</div> : <h3>{name}</h3>}<Versus before={before} after={after} /></div>;

function Foot({ w, desk }: { w: Writing; desk: Desk }) {
  const [sure, setSure] = useState(false), row = useRef<HTMLDivElement>(null), after = useAfter(), n = w.data.pieces.length, look = (cls: string) => after(() => row.current?.querySelector<HTMLElement>(cls)?.focus());
  return <div className="foot"><span className="note">{w.status}</span><button type="button" className="plain" onClick={() => jump("improve")}>Does it improve?</button><button type="button" className="plain" onClick={() => jump("signature")}>Ask for a signature</button>
    <div className="row push" ref={row}>{w.data.draft.mine && (sure ? <div className="row"><span>{n ? `${many(n, "changed piece")} will be lost.` : "Discard it?"}</span><button type="button" className="danger" onClick={() => w.discard()}>Yes, discard it</button><button type="button" onClick={() => { setSure(false); look(".plain"); }}>Keep it</button></div>
        : <button type="button" className="plain" onClick={() => { setSure(true); look(".danger"); }}>Discard the draft</button>)}
      <button type="button" className="main" onClick={async () => { if (await w.ready()) desk.visit("/drafts"); }}>Save and continue later</button></div></div>;
}
