"use client";
import { type ReactNode, useState } from "react";
import type { Desk } from "@/lib/desk";
import { useAct } from "./parts";

function save(name: string, text: string) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([text], { type: "application/json" })); a.download = name; a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

/** A button that saves a file and says its fingerprint. `wrong`: what failed, for the page to put it where it wants */
export function useExporter(desk: Desk, given: object, name: string): { file: ReactNode; wrong: ReactNode } {
  const { busy, run, wrong } = useAct(), [mark, setMark] = useState("");
  const get = () => run(async () => {
    const f = await desk.call<{ name: string; text: string; fingerprint: string }>("trace_export", given);
    save(f.name, f.text); setMark(`Saved as ${f.name}. Fingerprint: ${f.fingerprint}`); desk.say("The file is saved, and it is noted that you exported it.");
  });
  return { wrong, file: <div className="stack tight"><button type="button" disabled={busy} onClick={get}>{name}</button><p className="note small print">{mark}</p></div> };
}
