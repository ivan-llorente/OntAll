"use client";
// The whole answer, as the customer will read it, before it is sent: it cannot be changed afterwards.
import { useEffect, useRef } from "react";
import { Fold, useAct, useAfter } from "@/parts/parts";
import { type Complaint, type Seen, Text } from "../shared";

/** `send`: returns the complaint if the answer has gone to the customer, and null if it was only asked for somebody to read it */
export function Confirm({ number, seen, send, close }: { number: string; seen: Seen; send: () => Promise<Complaint | null>; close: (sent: Complaint | null) => void }) {
  const box = useRef<HTMLDialogElement>(null), back = useRef<HTMLButtonElement>(null), sent = useRef<Complaint | null>(null), act = useAct(), after = useAfter(), { read } = seen, waits = read?.good === null, no = read?.good === false;
  useEffect(() => { if (!box.current!.open) box.current!.showModal(); }, []);
  const go = async () => { if (await act.run(async () => { sent.current = await send(); })) box.current?.close(); else after(() => back.current?.focus()); };
  return <dialog ref={box} className="giving" aria-labelledby="answer-title" onClose={() => close(sent.current)}><h2 id="answer-title">{seen.can_send ? "This is what the customer will read" : "Somebody has to read it first"}</h2>
    <p className="note">{number}. Your decision: {seen.outcome}. It cannot be changed afterwards.</p><div className="boxed stack" lang={seen.language}><Text>{seen.text}</Text><Text>{seen.next}</Text></div>
    {seen.original && <Fold title="What you wrote. The customer can see it too"><Text>{seen.original}</Text></Fold>}{waits ? <p>It is waiting to be read.</p> : no && <p>{read!.read_by} sent it back: {read!.note}</p>}{act.wrong}
    <div className="row">{!waits && !no && <button type="button" className="main" disabled={act.busy} onClick={go}>{seen.can_send ? `Send the answer in ${seen.language_name}` : `Ask ${seen.readers.join(" or ")} to read it`}</button>}<button type="button" ref={back} className="plain" disabled={act.busy} onClick={() => box.current!.close()}>Go back</button></div></dialog>;
}
