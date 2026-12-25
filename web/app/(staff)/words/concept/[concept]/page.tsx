"use client";
// The words of one concept, a panel for each language. What is written goes to a draft: the server says what is wrong, what else has the same word and what the assistant would read.
import { useEffect, useRef, useState } from "react";
import { Screen, useRest } from "@/frame/screen";
import type { Desk, Refused } from "@/lib/desk";
import { useAfter, Wrong } from "@/parts/parts";
import { To } from "@/parts/to";
import type { Concept, Words } from "../../page";
import { open, Others, put, Saved, Trail } from "../../shared";

type Checked = { wrong?: string; also: string[]; before: string; after: string };
const same = (a: string[], b: string[]) => JSON.stringify(a) === JSON.stringify(b);

export default function Page() {
  const id = useRest()[1];
  return <Screen name="words" exact={false} load={desk => desk.call<Words>("words_list")}>{(desk, { concepts, languages, write }) => {
    const c = concepts.find(x => x.id === id);
    if (!c) return <><Trail /><div className="head"><h1>This concept is not there</h1></div><div className="empty"><p>It may have been removed.</p><To className="button" href="/words">See all the words</To></div></>;
    return <><div><Trail /><div className="head"><div><h1>Words for «{c.name}»</h1><p className="note">{c.department}. The first word of each language is also the name that customers read when the assistant asks them to confirm something.</p></div><To className="button" href={`/content/concept/${encodeURIComponent(id)}`}>See the concept</To></div></div>
      <div className="stack wide">{!write && <p className="notice">You can read them. To change them you need a permission to propose changes.</p>}{Object.keys(languages).map(x => <Language key={x} desk={desk} c={c} language={x} name={languages[x]} write={write} />)}</div></>;
  }}</Screen>;
}

function Language({ desk, c, language, name, write }: { desk: Desk; c: Concept; language: string; name: string; write: boolean }) {
  const published = c.words[language], drafts = c.drafts[language] ?? [], path = `words.${c.id}.${language}`;
  const [was, setWas] = useState(() => open(drafts) ?? published), [now, setNow] = useState(was), [typed, setTyped] = useState(""), [saved, setSaved] = useState<{ draft: number | null } | null>(null), [checked, setChecked] = useState<Checked | null>(null), [wrong, setWrong] = useState(""), [busy, setBusy] = useState(false);
  const input = useRef<HTMLInputElement>(null), notes = useRef<HTMLDivElement>(null), after = useAfter(), changed = !same(now, published);
  useEffect(() => {
    if (!write || !changed) { setChecked(null); setWrong(""); return; }
    let on = true;
    desk.call<Checked>("words_check", { path, value: now }).then(r => { if (on) { setChecked(r); setWrong(r.wrong ?? ""); } }, e => on && setWrong(e.message));
    return () => { on = false; };
  }, [now]);
  const change = (words: string[]) => { setNow(words); input.current?.focus(); };
  function add() {
    const w = typed.trim().replace(/\s+/g, " "); if (!w) return;
    if (now.some(x => x.toLowerCase() === w.toLowerCase())) return setWrong(`“${w}” is already here.`);
    setTyped(""); change([...now, w]); desk.say(`${w} added. It is not saved yet.`);
  }
  async function save() {
    setBusy(true); setWrong("");
    try { const got = await put(desk, path, now, was); setWas(got.value); setNow(got.value); setSaved(got); desk.say("Saved in your draft."); after(() => notes.current?.querySelector("a")?.focus()); }
    catch (e) { const x = e as Refused; setWrong(x.status === 409 ? `${x.message} Open the page again to see how it is now.` : x.message); } finally { setBusy(false); }
  }
  return <section className="panel" id={language}>
    <div className="row"><h2>{name}</h2><To className="push" href={`/versions/document/${encodeURIComponent(path)}`} aria-label={`Versions of the words in ${name}`}>Versions</To></div>
    <div className="stack" ref={notes}>{saved ? <Saved draft={saved.draft} /> : <Others drafts={drafts} />}</div>
    <div className="row">{now.map(w => { const fresh = !published.includes(w); return write ? <button key={w} type="button" className={`chip${fresh ? " fresh" : ""}`} lang={language} aria-label={`Remove ${w}${fresh ? ", new" : ""}`} onClick={() => change(now.filter(x => x !== w))}>{w}</button> : <span key={w} className="tag" lang={language}>{w}</span>; })}{!now.length && <span className="note">None</span>}</div>
    {write && <><form className="row adding" onSubmit={e => { e.preventDefault(); add(); }}><label className="field">Another word in {name}<input ref={input} maxLength={60} lang={language} autoCapitalize="off" spellCheck={false} value={typed} onChange={e => setTyped(e.target.value)} /></label><button>Add</button></form>
      <Wrong>{wrong}</Wrong>
      <div className="stack" aria-live="polite">{checked && <>{checked.also.map(x => <p key={x} className="notice">{x}</p>)}<h3>What the assistant will read of it</h3>
        <div className="versus"><div><h4>Now</h4><p className="said-text">{checked.before}</p></div><div><h4>With the change</h4><p className="said-text">{checked.after}</p></div></div></>}</div>
      {!same(now, was) && <div className="row"><button type="button" className="main" disabled={busy || !!checked?.wrong} onClick={save}>Save in a draft</button><button type="button" className="plain" onClick={() => change(was)}>Leave them as they were</button></div>}</>}
  </section>;
}
