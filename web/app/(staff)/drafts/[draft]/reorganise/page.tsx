"use client";
// Moving, splitting and joining the articles of a draft: /drafts/<id>/reorganise, with ?card= for the article and &op= for what to do.
// What follows from it, before and after, is asked to the server a moment after each change, and nothing is saved until the button is pressed.
import { type ReactNode, useEffect, useRef, useState } from "react";
import { Screen, useRest } from "@/frame/screen";
import type { Desk, Refused } from "@/lib/desk";
import { many } from "@/lib/words";
import { Choices, Fold, useAfter, Versus, Wrong } from "@/parts/parts";
import { To } from "@/parts/to";
import { type Data as Draft, Trail } from "../../shared";
import { FORMS, JoinForm, MoveForm, OwnForm, SplitForm, type Values } from "./forms";
import { type Data, gone, type Op, Titled, type Tried } from "./shared";

const WAIT = 350, PARTS = 4;
const OPS: [Op, string][] = [["move", "Move to another topic"], ["split", "Split in two"], ["join", "Join two"], ["own_answer", "Give a country its own answer"]];
const STATE = { changed: ["Changes", "tag wait"], new: ["New", "tag good"], removed: ["It goes", "tag bad"] };

export default function Reorganise() {
  const id = Number(useRest()[0]);
  return <Screen name="drafts" exact={false} load={async desk => {
    const asked = new URLSearchParams(location.search), card = asked.get("card");
    return card ? { asked, data: await desk.call<Data>("organise_get", { draft: id, card, ...(asked.get("with") ? { with: asked.get("with") } : {}) }) } : { draft: await desk.call<Draft>("draft_get", { id }) };
  }}>{(desk, got) => got.draft ? <Which id={id} data={got.draft} /> : <Organise desk={desk} id={id} asked={got.asked!} data={got.data!} />}</Screen>;
}
const Top = ({ trail, children }: { trail: ReactNode; children?: ReactNode }) => <div><Trail>{trail}</Trail><div className="head"><div><h1>Change how the content is organised</h1><p className="note">Sometimes the text is right but in the wrong place, or answers too many things. Each change stays in a draft.</p></div></div>{children}</div>;

function Which({ id, data: { draft, pieces } }: { id: number; data: Draft }) {
  const articles = pieces.filter(p => p.kind === "article" && p.state !== "removed");
  return <><Top trail={<To href={`/drafts/${id}`}>{draft.title}</To>} />{articles.length ? <Titled title="Which article?"><ul className="list">{articles.map(p => <li key={p.id}><To href={`/drafts/${id}/reorganise`} more={{ card: p.id }}>{p.name}</To></li>)}</ul></Titled>
    : <div className="empty"><p>This draft has no article yet. Open the one that you want to move, split or join, and press Change.</p><To className="button" href="/content">See the content</To></div>}</>;
}

function Organise({ desk, id, asked, data }: { desk: Desk; id: number; asked: URLSearchParams; data: Data }) {
  const { article, can, draft } = data, card = article.id, home = { href: `/drafts/${id}`, more: { kind: "article", card } }, allowed = (op: Op) => op === "move" ? can.all && !!data.topics.length : op === "own_answer" ? !!can.markets.length : can.all, ops = OPS.filter(([op]) => allowed(op));
  const [op, setOp] = useState<Op>(() => (ops.find(o => o[0] === asked.get("op")) ?? ops[0] ?? OPS[0])[0]), [values, setValues] = useState<Values>(() => ({ move: FORMS.move.begin(data, asked), split: FORMS.split.begin(data, asked), join: FORMS.join.begin(data, asked), own_answer: FORMS.own_answer.begin(data, asked) }));
  const [last, setLast] = useState<{ op: Op; got: Tried } | null>(null), [fits, setFits] = useState(false), [wrong, setWrong] = useState(""), [stale, setStale] = useState(false), [busy, setBusy] = useState(false), [dirty, setDirty] = useState(false);
  const error = useRef<HTMLDivElement>(null), first = useRef(true), after = useAfter(), closed = !!draft.says || !can.all && !can.markets.length;
  const missing = (FORMS[op].missing as (v: unknown, data: Data) => string)(values[op], data), given = () => (FORMS[op].given as (v: unknown, data: Data) => object)(values[op], data), tried = last?.op === op ? last.got : null;
  const change = <K extends Op>(k: K) => (next: Partial<Values[K]>) => { setValues(all => ({ ...all, [k]: { ...all[k], ...next } })); setDirty(true); setFits(false); };
  const failed = (e: unknown) => { const x = e as Refused; setWrong(x.message); if (x.status === 409) setStale(true); };

  useEffect(() => {      // a moment after each change. What comes back of an earlier one is not looked at
    if (closed) return;
    let on = true; setFits(false);
    const t = setTimeout(async () => {
      setWrong(""); setStale(false); if (missing) return setLast(null);
      try { const got = await desk.call<Tried>("organise_try", { draft: id, revision: draft.revision, ...given() }); if (!on) return; setLast({ op, got }); setFits(true); desk.say(got.ready ? got.says : `${many(got.open.length, "thing")} to decide first`); } catch (e) { if (on) { setLast(null); failed(e); } }
    }, first.current ? 0 : WAIT);
    first.current = false;
    return () => { on = false; clearTimeout(t); };
  }, [op, values[op]]);
  useEffect(() => {
    if (!dirty || !last) return;
    const leaving = (e: BeforeUnloadEvent) => e.preventDefault(); addEventListener("beforeunload", leaving); return () => removeEventListener("beforeunload", leaving);
  }, [dirty, last]);
  async function save() {
    setBusy(true); setWrong("");
    try { const made = await desk.call("organise_save", { draft: id, revision: draft.revision, ...given() }); setDirty(false); await desk.visit(`/drafts/${id}`, { kind: made.kind, card: made.card }, "#improve"); }
    catch (e) { setBusy(false); failed(e); after(() => error.current?.scrollIntoView({ block: "center" })); }
  }

  const top = <Top trail={<><To href={`/drafts/${id}`}>{draft.title}</To>{article.name !== draft.title && <To {...home}>{article.name}</To>}</>}><p><b>{article.name}</b>{article.topic && <span className="note"> Topic: {article.topic}</span>}</p></Top>;
  if (closed) return <>{top}<div className="notice"><p>{draft.says || "You can read this article, but not change it."}</p><To className="button" {...home}>Back to the draft</To></div></>;
  const form = { desk, id, data, tried }, removed = op === "move" || op === "join" ? values[op].remove : null;
  return <>{top}
    {draft.waits && <p className="notice">This draft is waiting for a signature. If you change something, the request is withdrawn.</p>}
    {!can.all ? <p className="notice">You can only give an answer of its own to your countries. Whoever owns the article can move it, split it or join it.</p> : !data.topics.length && <p className="note">This company has no topics of its own: the program makes one from each concept, so nothing can be moved.</p>}
    <Choices label="What to do" all={ops} now={op} pick={next => { setOp(next); first.current = true; desk.move(`/drafts/${id}/reorganise`, { card, op: next }); }} />
    <div className="columns edit organise"><div className="stack wide">
        <div>{op === "move" ? <MoveForm {...form} value={values.move} set={change("move")} /> : op === "split" ? <SplitForm {...form} value={values.split} set={change("split")} /> : op === "join" ? <JoinForm {...form} value={values.join} set={change("join")} /> : <OwnForm {...form} value={values.own_answer} set={change("own_answer")} />}</div>
        <section className="panel"><div ref={error}><Wrong>{wrong}</Wrong></div><div className="stack wide">{stale ? <div className="row"><button type="button" onClick={() => desk.visit(`/drafts/${id}/reorganise`, { card, op })}>See it as it is now</button></div> : missing ? <p className="note">{missing} Then you will see here how it is left.</p>
          : tried && <><h2>Before and after</h2>{tried.pieces.map((p, n) => <Piece key={n} p={p} />)}</>}</div></section></div>
      <aside className="stack wide">{!missing && !stale && tried && <Follows r={tried} op={op} notice={n => <Notice n={n} remove={removed && op !== "split" && op !== "own_answer" ? on => change(op)({ remove: gone(removed, n.topic, on) }) : undefined} join={op === "move" && values.move.picked.length === 1 ? a => desk.visit(`/drafts/${id}/reorganise`, { card, op: "join", with: a }) : undefined} topic={`/drafts/${id}`} />} />}</aside></div>
    <div className="foot"><span className="note">{fits && tried && (tried.ready ? tried.says : `${many(tried.open.length, "thing")} to decide first`)}</span><div className="row push"><To className="button" {...home}>Cancel</To><button type="button" className="main" disabled={busy || !fits || !tried?.ready || !!missing} onClick={save}>Save in the draft and test</button></div></div>
  </>;
}

function Piece({ p }: { p: Tried["pieces"][number] }) {
  const part = (c: { name: string; before: string[]; after: string[] }) => <div key={c.name} className="stack tight"><h4 className="part">{c.name}</h4><Versus before={c.before} after={c.after} /></div>, more = p.parts.slice(PARTS);
  return <div className="stack"><div className="row"><h3>{p.name}</h3><span className={STATE[p.state][1]}>{STATE[p.state][0]}</span>{p.kind === "topic" && <span className="note">Topic</span>}</div>
    {p.state === "removed" ? <p className="note">It will not exist when the draft is published. Its history stays, and says where it went.</p> : <>{p.parts.slice(0, PARTS).map(part)}{!!more.length && <Fold title={`${many(more.length, "more part")} that ${more.length === 1 ? "changes" : "change"}`}><div className="stack">{more.map(part)}</div></Fold>}</>}</div>;
}

function Notice({ n, remove, join, topic }: { n: Tried["notices"][number]; remove?: (on: boolean) => void; join?: (article: string) => void; topic: string }) {
  return <div className={n.kind === "empty" && !n.removed ? "notice bad" : "notice"}><p>{n.text}</p>
    {n.kind === "alike" && <><ul>{n.articles.map(a => <li key={a.id}>{a.name}</li>)}</ul>{join && n.articles.slice(0, 1).map(a => <button key={a.id} type="button" onClick={() => join(a.id)}>Join it with “{a.name}”</button>)}</>}
    {n.kind === "covers" && <To className="button" href={topic} more={{ kind: "topic", card: n.topic }}>Adjust the description</To>}
    {n.kind === "empty" && remove && <label className="check"><input type="checkbox" checked={!!n.removed} onChange={e => remove(e.target.checked)} />Remove that topic too</label>}</div>;
}

/** What to look at first, what will not be said any more, and what is updated by itself */
function Follows({ r, op, notice }: { r: Tried; op: Op; notice: (n: Tried["notices"][number]) => ReactNode }) {
  const auto = [op === "move" && "The phrases and the test questions expect the new topic: they follow their article.", !!r.tests.length && `${many(r.tests.length, "test")}, of questions and phrases, will ask about ${op === "join" ? "the one that stays" : "the second"}.`, op === "split" && "Both keep the concepts of the article.", op === "join" && "The one that goes stays in the history, with a link to the one that stays.",
    op === "own_answer" ? "Nothing else. The other countries stay as they are." : "It changes when the draft is published. Its test in the draft already counts with it."].filter(Boolean);
  return <><Titled title="Look at this first">{r.open.map((x, n) => <p key={`open ${n}`} className="notice bad">{x.text}</p>)}{!!r.unsure && <p className="notice">Nobody has said which one {many(r.unsure, "test")} belong{r.unsure === 1 && "s"} to. They stay with the first, marked.</p>}{r.notices.map((n, i) => <div key={i}>{notice(n)}</div>)}
      {!r.open.length && !r.unsure && !r.notices.length && <p><span className="tag good">Nothing to look at</span></p>}</Titled>
    {!!r.lost.length && <Titled title="What will not be said any more"><ul>{r.lost.map((x, n) => <li key={n}>“{x.text}”, in {x.where}</li>)}</ul></Titled>}
    <Titled title="It is updated by itself"><ul>{auto.map(x => <li key={x as string}>{x}</li>)}</ul></Titled></>;
}
