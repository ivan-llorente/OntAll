"use client";
// The card of a change: what there is now and what there will be, before it is confirmed. The test bench and the customer's page show it.
import { type ReactNode, useEffect, useRef, useState } from "react";
import { Facts } from "./parts";

/** What the server writes on a card. `change`: what can be corrected on it, without writing to the assistant */
export type Card = { title: string; note?: string; rows: [string, string][]; warning?: string; go?: string; change?: { label: string; value: string | number; number?: boolean } };
export const Change = ({ card: c, lang, children }: { card: Card; lang?: string; children?: ReactNode }) => <div className="change" lang={lang}>{c.note && <p className="changed">{c.note}</p>}<h3>{c.title}</h3><Facts rows={c.rows} />{children}{c.warning && <p className="note small">{c.warning}</p>}</div>;

/** Another value for what can be corrected. `send`: the value, and how it was written */
export function Correct({ change, texts, send, back }: { change: NonNullable<Card["change"]>; texts: { send: string; cancel: string }; send: (value: string | number, written: string) => void; back: () => void }) {
  const [text, setText] = useState(String(change.value)), box = useRef<HTMLInputElement>(null);
  useEffect(() => { box.current!.focus(); box.current!.select(); }, []);
  return <form className="stack" onSubmit={e => { e.preventDefault(); e.stopPropagation(); const value = text.trim(); if (value) send(change.number ? Number(value) : value, value); }}>
    <label className="field"><span>{change.label}</span><input ref={box} {...(change.number ? { type: "number", min: "0.01", step: "0.01", inputMode: "decimal" } : { maxLength: 1000 })} required value={text} onChange={e => setText(e.target.value)} /></label>
    <div className="row"><button className="main">{texts.send}</button><button type="button" onClick={back}>{texts.cancel}</button></div></form>;
}
