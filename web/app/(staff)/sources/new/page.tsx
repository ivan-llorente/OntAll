"use client";
// Adding a source, or with ?source= a version of one: the document is read, a person says what is a customer's and what it is, and then it is saved.
// The server reads the file, hides customers' data and checks everything again when it saves.
import { useEffect, useRef, useState } from "react";
import { Screen } from "@/frame/screen";
import type { Desk, Refused } from "@/lib/desk";
import { many } from "@/lib/words";
import { useAct, useAfter, Wrong } from "@/parts/parts";
import { To } from "@/parts/to";
import { begin, Days, Describe, type Form, given, type Hints, mine, SaysDates, Weigh } from "../describe";
import { Changes, type Compared, type Passage, Passages, Trail, Unread } from "../shared";

const BIGGEST = 20e6, TYPES = ".pdf,.docx,.html,.htm,.md,.markdown,.txt,.csv,.xlsx,.eml,.vtt,.json";
type Already = { id: number; name: string; number: number };
type Found = { value: string; says: string; times: number; kept: boolean; may_keep: boolean };
type Read = { already?: Already; total: number; passages: Passage[]; found: Found[]; customer_data: boolean; says: Hints; changes?: Compared; unread?: number[]; notices?: string[] };
type Of = { id: number; name: string; revision: number } | null;
/** What was sent to read: it is sent again each time, because nothing is kept until it is saved */
type Sent = { source?: number } & ({ file_name: string; content: string } | { text: string });

const encoded = (file: File) => new Promise<string>((done, no) => { const r = new FileReader(); r.onload = () => { const x = r.result as string; done(x.slice(x.indexOf(",") + 1)); }; r.onerror = () => no(new Error("The browser could not read this file.")); r.readAsDataURL(file); });
const lines = (x: string) => x.split("\n").filter(y => y.trim());
const Loaded = ({ x }: { x: Already }) => <p className="wrong" role="alert">This document is already loaded: <To href={`/sources/${x.id}`}>{x.name}</To>, version {x.number}.</p>;
const told = (desk: Desk, x: Already) => desk.say(`This document is already loaded: ${x.name}, version ${x.number}.`);

export default () => <Screen name="sources" exact={false} load={async desk => {
  const asked = new URLSearchParams(location.search), id = Number(asked.get("source"));
  return { form: await desk.call<Form>("source_form"), of: id ? await desk.call<Of>("source_get", { id }) : null, department: asked.get("department") };
}}>{(desk, { form, of, department }) => <Add desk={desk} form={form} of={of} department={form.departments.some(d => d.id === department) ? department! : undefined} />}</Screen>;

function Add({ desk, form, of, department }: { desk: Desk; form: Form; of: Of; department?: string }) {
  const [text, setText] = useState(""), [already, setAlready] = useState<Already | null>(null), [read, setRead] = useState<{ n: number; sent: Sent; r: Read } | null>(null), file = useRef<HTMLInputElement>(null), turn = useRef(0), act = useAct();
  const look = () => act.run(async () => {
    setAlready(null); setRead(null); desk.say("Reading…");
    const f = file.current?.files?.[0];
    if (!f && !text.trim()) throw new Error("Choose a file, or paste a text.");
    if (f && f.size > BIGGEST) throw new Error("This file is too big: 20 MB at most.");
    const sent: Sent = { ...(f ? { file_name: f.name, content: await encoded(f) } : { text }), ...(of ? { source: of.id } : {}) }, r = await desk.call<Read>("source_read", sent);
    if (!desk.alive()) return;
    if (r.already) { setAlready(r.already); told(desk, r.already); } else setRead({ n: ++turn.current, sent, r });
  });
  return <>
    <div><Trail>{of && <To href={`/sources/${of.id}`}>{of.name}</To>}</Trail><div className="head"><div><h1>{of ? `A new version of “${of.name}”` : "Add a source"}</h1><p className="note">Reading it does not call the AI. Nothing is saved until you say so.</p></div></div></div>
    <form className="panel boxed" onSubmit={e => { e.preventDefault(); look(); }}><h2>1. Choose the document</h2>
      <label className="field">A file<input type="file" ref={file} accept={TYPES} onChange={e => e.target.files?.length && setText("")} /><small>PDF with text, DOCX, HTML, Markdown, TXT, CSV, XLSX, EML, VTT or JSON of messages. Up to 20 MB.</small></label>
      <label className="field">Or paste the text<textarea rows={5} value={text} onChange={e => { setText(e.target.value); if (e.target.value && file.current) file.current.value = ""; }} /></label>
      {act.wrong}{already && <Loaded x={already} />}<div className="row"><button className="main" disabled={act.busy}>{act.busy ? "Reading…" : "Read it"}</button></div></form>
    {read && <Step key={read.n} desk={desk} form={form} of={of} department={department} sent={read.sent} first={read.r} />}</>;
}

function Step({ desk, form, of, department, sent, first }: { desk: Desk; form: Form; of: Of; department?: string; sent: Sent; first: Read }) {
  const [r, setRead] = useState(first), [kept, setKept] = useState<string[]>([]), [extra, setExtra] = useState(""), [hidden, setHidden] = useState<string[]>([]), [bad, setBad] = useState(""), [again, setAgain] = useState(false), [looked, setLooked] = useState(false);
  const [said, setSaid] = useState(() => begin(form, { department }, of ? undefined : first.says)), [other, setOther] = useState(""), [wrong, setWrong] = useState(""), [already, setAlready] = useState<Already | null>(null), [saving, setSaving] = useState(false);
  const turn = useRef(0), title = useRef<HTMLHeadingElement>(null), box = useRef<HTMLTextAreaElement>(null), after = useAfter(), who = mine(form, said);
  useEffect(() => { desk.say(title.current!.textContent!); title.current!.focus(); }, []);

  /** Reads it again with what is a customer's and what is not */
  async function reread(keep = kept) {
    const now = ++turn.current, hide = lines(extra); setKept(keep); setBad(""); setAgain(true);
    try { const got = await desk.call<Read>("source_read", { ...sent, kept: keep, hide }); if (now !== turn.current || !desk.alive()) return; setRead(got); setHidden(hide); setLooked(false); desk.say("Read again."); }
    catch (e) { if (now === turn.current) { setBad((e as Error).message); if ((e as Refused).field === "hide") after(() => box.current?.focus()); } } finally { if (now === turn.current) setAgain(false); }
  }
  async function save() {
    setWrong(""); setAlready(null);
    if (lines(extra).join("\n") !== hidden.join("\n")) return setWrong("There is something written to hide. Press “Hide it” first.");
    setSaving(true);
    try {
      const about = of ? { valid_from: said.valid_from, valid_until: said.valid_until, revision: of.revision } : { ...given(said), ...(who?.owner && !(r.customer_data && said.weight !== "signal") ? { weight: said.weight } : {}), replaces: Number(other) || null };
      const got = await desk.call<{ id: number; already?: Already }>("source_add", { ...sent, kept, hide: hidden, looked, ...about });
      if (got.already) { setAlready(got.already); told(desk, got.already); } else await desk.visit(`/sources/${got.id}`);
    } catch (e) { setWrong((e as Error).message); } finally { setSaving(false); }
  }
  return <div className="columns finding-one">
    <div className="stack wide">{r.changes && <Changes c={r.changes} />}
      <section className="panel"><h2 ref={title} tabIndex={-1}>We have read {many(r.total, "passage")}. Is anything missing?</h2><Unread r={r} /><Passages all={r.passages} notes={Object.fromEntries(r.passages.map(p => [p.position, p.text]))} />
        {r.total > r.passages.length && <p className="note">These are the first {r.passages.length}. All of them will be in the page of the source.</p>}</section></div>
    <div className="stack wide">
      <section className="panel"><h2>2. Customers' data</h2>{!r.found.length ? <p>We have not found any. We look for names beside an account, phones, emails and numbers, so a name by itself may be missed.</p> : <>
          <div className={r.customer_data ? "notice" : "notice good"}><p>{r.customer_data ? "This document has customers' data. It can only be a signal, and the data is hidden. The file itself is not kept." : "You say that nothing of this is a customer's."}</p></div>
          <ul className="rows">{r.found.map(f => <li key={f.value} className="row"><label className="check"><input type="checkbox" checked={!kept.includes(f.value)} disabled={!f.may_keep} onChange={e => reread(e.target.checked ? kept.filter(x => x !== f.value) : [...kept, f.value])} />Hide “{f.value}”</label><span className="note">{f.says}, {many(f.times, "time")}{f.kept && ". You say that it is not a customer's"}</span></li>)}</ul></>}
        <label className="field">Is there anything else to hide? One on each line<textarea ref={box} rows={2} value={extra} onChange={e => setExtra(e.target.value)} /></label><div className="row"><button type="button" onClick={() => reread()}>Hide it</button></div><Wrong>{bad}</Wrong>
        <label className="check"><input type="checkbox" checked={looked} onChange={e => setLooked(e.target.checked)} />I have looked at the passages, and no customer's data is left</label></section>
      <form className="panel boxed" onSubmit={e => { e.preventDefault(); save(); }}><h2>{of ? "3. When does it count?" : "3. What is it?"}</h2>
        {of ? <><Days value={said} set={setSaid} /><SaysDates dates={r.says.dates} /><p className="note">Without a date it counts from today. The earlier version is kept.</p></> : <>
          <Describe form={form} value={said} set={setSaid} says={first.says} />
          <label className="field">Does it replace another source?<select value={other} onChange={e => setOther(e.target.value)}><option value="">No</option>{form.replaceable.map(x => <option key={x.id} value={x.id}>{x.name}</option>)}</select><small>From the day this one counts, the other will only be history.</small></label>
          {who && (who.owner ? <Weigh value={said.weight} set={weight => setSaid({ ...said, weight })} signal={r.customer_data} /> : <p className="note">Somebody of {who.d.name} will say how much it weighs. Until then it cannot be used.</p>)}</>}
        <Wrong>{wrong}</Wrong>{already && <Loaded x={already} />}
        <div className="row"><button className="main" disabled={saving || again}>{of ? "Save the version" : "Save the source"}</button><To className="button" href={of ? `/sources/${of.id}` : "/sources"}>Cancel</To></div></form></div></div>;
}
