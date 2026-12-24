"use client";
// What the parts of the customer's page share: the conversation, the language of now, and how somebody's message looks.
import { createContext, type ReactNode, useContext, useId, useRef, useState } from "react";
import type { Speech, Told } from "./speech";
import type { Now, Talk } from "./talk";

export const Context = createContext<{ talk: Talk; say: Speech; now: Now } | null>(null);
export const Lang = () => useContext(Context)!;

/** `who`: whose message it is, for whoever listens to the page */
export const Msg = ({ id, cls = "", who = "assistant", children }: { id: number; cls?: string; who?: "assistant" | "you" | "person"; children: ReactNode }) => <div className={`msg ${cls}`} data-item={id}><span className="only-read">{Lang().say.t(who)}: </span>{children}</div>;
export const Simulated = ({ children }: { children: ReactNode }) => <div className="row simulated note small" lang="en">{children}</div>;
export const Fold = ({ title, children }: { title: string; children: ReactNode }) => <details className="fold"><summary>{title}</summary>{children}</details>;
/** A text that is not there when it says nothing */
export const Line = ({ children }: { children: string }) => children && <p>{children}</p>;
/** What somebody of the team wrote. With a translation, the original is always there too */
export function Original({ of: m, block }: { of: Told; block?: boolean }) {
  const { say } = Lang();
  return m.original && <><small>{say.t("auto_translated")}</small><Fold title={say.t("see_original")}>{block ? <p className="said-text" lang={m.written_in}>{m.original}</p> : <span lang={m.written_in}>{m.original}</span>}</Fold></>;
}

/** Sends a form once at a time. `wrong`: which text says what failed */
export function useSend() {
  const [busy, setBusy] = useState(false), [wrong, setWrong] = useState(""), on = useRef(false), { say } = Lang();
  async function send(work: () => Promise<void>, why: (e: Error) => string = () => "failed") {
    if (on.current) return; on.current = true; setBusy(true); setWrong("");
    try { await work(); } catch (e) { setWrong(why(e as Error)); } finally { on.current = false; setBusy(false); }
  }
  return { busy, send, say: setWrong, wrong: <p className="wrong" role="alert">{wrong && say.t(wrong)}</p> };
}

/** In which language, when the team does not speak that of the customer */
export function Ways({ all, language, now, set }: { all: string[]; language: string; now: string; set: (to: string) => void }) {
  const { say } = Lang(), called = say.called(language), name = useId();
  return <fieldset><legend>{say.t("how_write", { language: called })}</legend>{all.map(to => <label key={to} className="check"><input type="radio" name={name} value={to} required checked={to === now} onChange={() => set(to)} /><span>{to === "translation" ? say.t("translated", { language: called }) : say.called(to)}</span></label>)}</fieldset>;
}
