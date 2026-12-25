"use client";
// One source, /sources/<id>, with ?version= for one of its versions: its passages, how much it weighs, and what comes out of it.
import { useState } from "react";
import { Screen, useRest } from "@/frame/screen";
import { askFor, type Desk, whole } from "@/lib/desk";
import { many } from "@/lib/words";
import { Facts, Fold, useAct, Wrong } from "@/parts/parts";
import { To } from "@/parts/to";
import { Affected, type Compare } from "../affected";
import { begin, Describe, type Form, given, type Said, Weigh } from "../describe";
import { Changes, type Compared, day, Meanings, type Passage, Passages, review, type Standing, Stands, Trail, Unread, type Weight, WEIGHTS, where } from "../shared";
import { planOf, Turn, type Turned } from "../turn";

type Version = { id: number; number: number; added: string; by: string; passages: number; valid_from?: string; valid_until?: string; replaces?: number; replaces_name?: string; file_name?: string; customer_data: boolean; unread?: number[]; notices?: string[] };
type Source = {
  name: string; department: string; department_name: string; kind: string; reads: boolean; revision: number; standing: Standing; weight?: Weight; customer_data: boolean; may: Record<"version" | "stop" | "again" | "weigh" | "correct", boolean>; replaced_by?: { id: number; name: string };
  versions: Version[]; shown: number; counts?: number; passages: Passage[]; notes: Record<number, string>; after?: number; language: string; language_id: string; markets: string[]; market_ids: string[]; internal: boolean; pieces: number; topics: { id: string; name: string }[]; changes?: Compared };
type Data = { s: Source; turned: Turned | null; touched: Compare | null };
const HOME = "/sources";
const SAYS: Partial<Record<Standing, string>> = { waiting: "It cannot be used until somebody of its department says how much it weighs.", expired: "Its passages only count as history.", future: "Its passages do not count yet.", stopped: "Nothing new will come out of it.", replaced: "Its passages only count as history." };

export default function Page() {
  const said = useRest()[0], id = Number(said);
  return <Screen name="sources" exact={false} load={async (desk): Promise<Data> => {
    const s = await desk.call<Source>("source_get", { id: whole("source", said), version: Number(new URLSearchParams(location.search).get("version")) || undefined });
    if (!s.reads) return { s, turned: null, touched: null };
    const turned = s.may.weigh && s.weight && s.standing !== "stopped" && s.shown === s.counts ? await planOf(desk, { source: id }) : null, touched = s.versions.length > 1 && s.weight && s.weight !== "signal" ? await desk.call<Compare>("source_compare", { source: id }) : null;
    return { s, turned, touched: touched?.nothing ? null : touched };
  }}>{(desk, data) => <One desk={desk} id={id} {...data} />}</Screen>;
}

function One({ desk, id, s, turned, touched }: Data & { desk: Desk; id: number }) {
  const [weight, setWeight] = useState(s.weight), [form, setForm] = useState<{ form: Form; said: Said } | null>(null), [failed, setFailed] = useState(""), act = useAct(), again = () => desk.visit(`${HOME}/${id}`);
  const send = (name: string, body: object, done: string) => { setFailed(""); return act.run(async () => { await desk.call(name, { id, revision: s.revision, ...body }); await again(); desk.say(done); }); };
  const tags = <div className="row"><Stands now={s.standing} /><span>{s.weight ? `Weight: ${WEIGHTS[s.weight][0]}` : "Nobody has said how much it weighs"}</span></div>;
  if (!s.reads) return <><div><Trail /><div className="head"><div><h1>{s.name}</h1><p className="note">{s.department_name}</p></div></div></div>{tags}<div className="notice"><p>This source has internal content. Only people with a permission in {s.department_name} can read it. {askFor(desk.me)}</p></div></>;

  const v = s.versions.find(x => x.number === s.shown)!, says = SAYS[s.standing];
  const weigh = <div className="boxed stack"><Weigh value={weight} set={setWeight} signal={s.customer_data} /><div className="row"><button type="button" className={s.weight ? undefined : "main"} disabled={act.busy} onClick={() => send("source_set", { weight: s.customer_data && weight !== "signal" ? undefined : weight }, "Saved.")}>{s.weight ? "Change the weight" : "Save the weight"}</button></div></div>;
  async function correct() {
    if (form) return;
    try { const got = await desk.call<Form>("source_form"); setForm({ form: got, said: begin(got, { name: s.name, department: s.department, language: s.language_id, markets: s.market_ids, internal: s.internal, valid_from: v.valid_from, valid_until: v.valid_until }) }); } catch (e) { setFailed((e as Error).message); }
  }
  const valid = v.valid_from && v.valid_until ? `${day(v.valid_from)} to ${day(v.valid_until)}` : v.valid_from ? `From ${day(v.valid_from)}` : v.valid_until ? `Until ${day(v.valid_until)}` : "It does not say";
  return <>
    <div><Trail /><div className="head"><div><h1>{s.name}</h1><p className="note">{s.department_name}. {s.kind}.</p></div><div className="row">
      {s.may.version && <To className="button" href={`${HOME}/new`} more={{ source: id }}>Add a version</To>}
      {s.may.stop && <button type="button" disabled={act.busy} onClick={() => send("source_use", { use: false }, "It is not used any more.")}>Stop using it</button>}
      {s.may.again && <button type="button" className="main" disabled={act.busy} onClick={() => send("source_use", { use: true }, "It is used again.")}>Use it again</button>}</div></div></div>
    {tags}{act.wrong}{failed && <Wrong>{failed}</Wrong>}
    {says && <div className="notice"><p>{says}{s.replaced_by && <> It was replaced by <To href={`${HOME}/${s.replaced_by.id}`}>{s.replaced_by.name}</To>.</>}</p></div>}
    {s.may.weigh && (s.weight ? <div><Fold title="Change how much it weighs">{weigh}</Fold></div> : weigh)}
    {s.may.correct && <div><details className="fold" onToggle={e => e.currentTarget.open && correct()}><summary>Correct what is said of it</summary><div className="boxed stack">{form && <><Describe known form={form.form} value={form.said} set={said => setForm({ ...form, said })} />
      <p className="note">The dates are those of version {v.number}.</p><div className="row"><button type="button" className="main" disabled={act.busy} onClick={() => send("source_set", { ...given(form.said), version: v.id }, "Saved.")}>Save</button></div></>}</div></details></div>}
    {touched && <Affected desk={desk} source={id} r={touched} done={again} />}{turned && <Turn desk={desk} first={turned} done={again} />}
    <div className="columns">
      <div className="stack wide">{s.changes && <Changes c={s.changes} />}<section className="panel"><h2>{many(v.passages, "passage")}{s.versions.length > 1 && ` in version ${v.number}`}</h2><Unread r={v} /><Read desk={desk} id={id} s={s} /></section></div>
      <aside className="stack wide"><Facts rows={[["Countries", where(s.markets)], ["Language", s.language], ["Valid", valid], ["Internal", s.internal ? "Yes" : "No"], ["Replaces", v.replaces ? <To href={`${HOME}/${v.replaces}`}>{v.replaces_name}</To> : "Nothing"], ["File", v.file_name || "Pasted text"], ["Customers' data", v.customer_data ? "It had. It is hidden, and the file is not kept" : "None found"],
          ["Pieces", s.pieces ? <div>{many(s.pieces, "piece")}{!!s.topics.length && <ul className="links">{s.topics.map(t => <li key={t.id}><To href={review(t.id)}>{t.name}</To></li>)}</ul>}</div> : "None yet"]]} />
        <section className="panel"><h2>Versions</h2><ul className="list">{s.versions.map(x => <li key={x.id}><To href={`${HOME}/${id}`} more={{ version: x.number }} aria-current={x.number === s.shown ? "true" : undefined}><span>Version {x.number}<span className="note small"> {day(x.added)}, {x.by}</span></span><span>{x.number === s.counts && "It counts"}</span></To></li>)}</ul></section><Meanings /></aside></div></>;
}

/** The passages of the version, some at a time */
function Read({ desk, id, s }: { desk: Desk; id: number; s: Source }) {
  const [{ passages, notes, after }, setRead] = useState(s), act = useAct();
  const next = () => act.run(async () => { const more = await desk.call<Source>("source_get", { id, version: s.shown, after }); setRead(was => ({ ...more, passages: [...was.passages, ...more.passages], notes: { ...was.notes, ...more.notes } })); desk.say(`${many(more.passages.length, "more passage")}.`); });
  return <div className="stack"><Passages all={passages} notes={notes} language={s.language_id} />{after && <div className="row"><button type="button" disabled={act.busy} onClick={next}>Show more</button></div>}{act.wrong}</div>;
}
