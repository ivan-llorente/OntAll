"use client";
// The conversation of a case, with the original and its translation, and the reply. The AI writes a draft or a translation only when
// somebody presses its button, and nothing goes to the customer until they press the one that sends it.
import { type ReactNode, useEffect, useRef, useState } from "react";
import type { Desk, Refused } from "@/lib/desk";
import { when } from "@/lib/words";
import { Fold, NoModel, price, useAfter, Wrong } from "@/parts/parts";
import { To } from "@/parts/to";
import type { Ask, Case, Draft, Message, Update } from "./shared";

const flat = (text: string) => text.toLowerCase().match(/[\p{L}\p{N}]+/gu)?.join(" ") ?? "";
const KEEP = 1200;        // ms without writing until it is kept
type Translation = { id: number; text: string; translated: string; to: string; back: string; breaks: string[]; differs: boolean; internal: string[] };
/** What is being written. `before`: what there was when the AI wrote its draft. `last`: the last draft */
type Written = { text: string; draft: Draft | null; translation: Translation | null; before: string | null; last: Draft | null };
const NOTHING: Written = { text: "", draft: null, translation: null, before: null, last: null };
const written = new Map<string, Written>();      // in each case, for whoever goes to another page and comes back
/** What a complaint does in another way. `before`: what goes above the message. `name`: that of the button that sends it. `send` returns nothing if the person thinks better of it */
export type Own = { title: string; before: ReactNode; name: string; send: (given: object) => Promise<unknown> };

export function Conversation({ desk, id, data, ask, update, light, own }: { desk: Desk; id: string; data: Case; ask: Ask; update: Update; light: (n: number) => void; own?: Own }) {
  const [now, setNow] = useState(() => written.get(id) ?? NOTHING), [reason, setReason] = useState(""), [language, setLanguage] = useState(""), [doing, setDoing] = useState(""), [status, setStatus] = useState(""), [wrong, setWrong] = useState("");
  const latest = useRef(now), working = useRef(false), text = useRef<HTMLTextAreaElement>(null), why = useRef<HTMLTextAreaElement>(null), clock = useRef<ReturnType<typeof setTimeout>>(undefined), keeping = useRef<Promise<unknown>>(undefined), loaded = useRef(false), after = useAfter();
  const put = (more: Partial<Written>) => { latest.current = { ...latest.current, ...more }; written.set(id, latest.current); setNow(latest.current); }, look = () => after(() => text.current?.focus());
  useEffect(() => {      // what somebody had left written
    if (loaded.current || !data.acts) return; loaded.current = true;
    const { kept } = data; if (!kept || latest.current.text.trim() && !kept.by) return;
    put({ text: kept.text }); if (kept.by) setStatus(`${kept.by} had written this. It has not been sent.`);
  }, [data.acts]);
  /** What is being written is kept with the case, so whoever gets it next goes on from there. It is not sent */
  const keep = () => { keeping.current = desk.call("case_keep", { case: id, text: latest.current.text }).catch(() => {}); };
  const write = (value: string) => { put({ text: value }); clearTimeout(clock.current); clock.current = setTimeout(keep, KEEP); };

  /** One thing at a time, and its button waits */
  async function work(words: string, job: () => Promise<unknown>) {
    if (working.current) return; working.current = true; setDoing(words); setWrong(""); setStatus("");
    try { await job(); } catch (e) { setWrong((e as Error).message); if ((e as Refused).field === "reason") after(() => why.current?.focus()); } finally { working.current = false; setDoing(""); }
  }
  const { help, language: l } = data, ready = help.engine.ready, cost = (kind: string) => price(help.prices[kind]), busy = !!doing, { draft, translation: t } = now, last = now.last ?? help.draft, empty = !now.text.trim();
  const direct = l.to === l.mine, checked = t?.text === now.text.trim(), left = draft?.sentences.filter(s => flat(now.text).includes(flat(s.text))) ?? [], risky = [...new Set([...draft?.breaks ?? [], ...(checked ? t!.breaks : [])])].filter(s => flat(now.text).includes(flat(s)));
  const drafting = () => work("The AI is writing a draft…", async () => { const got = await ask<Draft>("case_draft"); put({ before: latest.current.text.trim() ? latest.current.text : null, draft: got, last: got, translation: null, text: got.text }); look(); });
  const translate = () => work(`Translating into ${l.name}…`, async () => put({ translation: await ask<Translation>("case_translate", { text: latest.current.text }) }));
  const send = (given: object) => work("Sending…", async () => {
    clearTimeout(clock.current); await keeping.current;
    const message = { text: latest.current.text, last: data.last, ...(draft ? { draft: draft.id } : {}), ...(reason.trim() ? { reason } : {}), ...given }, got = await (own ? own.send(message) : ask("case_send", message)); if (!got) return;
    put(NOTHING); setReason(""); update(got, "Sent."); look();
  });
  const sends = own?.name ?? `Send in ${l.name}`, foreign = data.messages.some(m => m.language && m.language !== l.mine && !m.translated);
  return <div className="stack wide talk"><h2>The conversation</h2>
    <div className="row"><To href={`/conversations/${data.talk}`}>See what happened inside</To>{foreign && data.acts && ready && <button type="button" disabled={busy} onClick={() => work("Translating the conversation…", async () => update(await ask("case_translate_talk"), "The conversation is translated."))}>Translate it into {l.mine_name} ({cost("conversation")})</button>}</div>
    <Said all={data.messages} names={data.names} />
    <section className="panel reply">{!data.acts ? <><h2>{own?.title ?? "The reply"}</h2><p className="note">{data.stop}</p></> : <>
      <header><h2>{own?.title ?? "The reply"}</h2>{last && !draft && empty && <button type="button" className="plain" disabled={busy} onClick={() => { put({ draft: last, text: last.text }); look(); }}>Use the last draft</button>}<button type="button" disabled={busy || !ready} onClick={drafting}>Write a draft ({cost("draft")})</button></header>
      {own?.before}{!ready && <NoModel engine={help.engine} />}<p className="note">{l.says}. {direct ? "They will read it as you write it." : `Write in ${l.mine_name}. It will be sent in ${l.name}, and they will be able to see the original.`}</p>
      <label className="field">Message to the customer<textarea ref={text} rows={6} maxLength={4000} value={now.text} onChange={e => write(e.target.value)} /></label>
      <div className="stack">{draft && <div className="stack tight"><h3>What the draft is based on</h3>{left.length ? <ol className="sentences">{left.map((s, n) => <li key={n}><span>{s.text}</span>{s.refs.map(n => <button key={n} type="button" className="ref" aria-label={`See what it is based on, ${n}`} disabled={busy} onClick={() => light(n)}>{n}</button>)}{!s.sourced && <span className="tag wait">Without a source</span>}{!!s.lost.length && <span className="note">Its source does not say {s.lost.join(", ")}.</span>}</li>)}</ol> : <p className="note">Nothing is left of the draft.</p>}
          <p className="note">What you write yourself is not checked against anything.</p>{now.before && <button type="button" className="plain" disabled={busy} onClick={() => { put({ text: now.before!, draft: null, before: null, translation: null }); look(); }}>Put back what I had written</button>}</div>}
        {!!risky.length && <div className="notice bad stack"><p><b>This may promise what must never be promised</b></p>{risky.map(x => <p key={x} className="quote small">{x}</p>)}<p>Change it, or say why it can be sent. Your reason is kept.</p><label className="field">Why it can be sent<textarea ref={why} rows={2} maxLength={500} value={reason} onChange={e => setReason(e.target.value)} /></label></div>}</div>
      <div className="stack">{t && <div className={checked ? "boxed stack" : "boxed stack old"}><h3>{checked ? `How it will be read, in ${l.name}` : "You have changed the text since this translation"}</h3><p lang={t.to}>{t.translated}</p><p className="note">Translated back, to check it:</p><p>{t.back}</p>
        {t.differs && <p className="wrong">The figures of the translation are not those of your text. Look at them before sending it.</p>}{!!t.internal.length && <p className="wrong">It cannot be sent, because it has an internal sentence: “{t.internal[0]}”</p>}</div>}</div>
      <div className="row">{direct ? <button type="button" className="main" disabled={busy || empty} onClick={() => send({})}>{sends}</button> : <><button type="button" className={checked ? "" : "main"} disabled={busy || empty || !ready} onClick={translate}>See in {l.name} ({cost("translation")})</button>
        <button type="button" className={checked ? "main" : ""} disabled={busy || empty || !checked} onClick={() => send({ translation: t!.id })}>{sends}</button></>}</div>
      {!direct && <Fold title="I have written it in another language"><div className="row gap"><label className="field">It is written in<select value={language || l.to} onChange={e => setLanguage(e.target.value)}>{Object.entries(data.names).map(([k, name]) => <option key={k} value={k}>{name}</option>)}</select></label>
        <button type="button" disabled={busy || empty} onClick={() => send({ written_in: language || l.to })}>Send it as it is written</button></div><p className="note">It is sent without translating it.</p></Fold>}
      <p className="note" role="status">{doing || status}</p><Wrong>{wrong}</Wrong></>}</section></div>;
}

/** What was said. It goes to the end when there is something new */
function Said({ all, names }: { all: Message[]; names: Case["names"] }) {
  const box = useRef<HTMLDivElement>(null), last = all.at(-1)?.id;
  useEffect(() => { box.current!.scrollTop = box.current!.scrollHeight; }, [last]);
  return <div className="said" ref={box} tabIndex={0} role="log" aria-label="Messages">{all.length ? all.map(m => <div key={m.id} className={`msg${m.who === "customer" ? " me" : m.who === "model" ? "" : m.who === "person" ? " fixed person" : " fixed"}`}><small>{m.name}, {when(m.at)}</small><p lang={m.language || undefined}>{m.text}</p>
    {m.translated && <div className="translated"><small>{m.wrote ? `What was written, in ${names[m.wrote]}` : "Automatic translation"}</small><p>{m.translated}</p></div>}</div>) : <p className="note">Nothing was said in the chat: it was sent with a form.</p>}</div>;
}
