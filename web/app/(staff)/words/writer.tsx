"use client";
// Writing a fixed text. Its blanks cannot be typed: they are pieces that move with the text, and a button puts the one that is missing.
import { useEffect, useRef, useState } from "react";
import type { Desk, Refused } from "@/lib/desk";
import { Wrong } from "@/parts/parts";
import { named, pieces, type Put, put } from "./shared";

function blank(name: string) { const s = document.createElement("span"); s.className = "blank"; s.textContent = named(name); s.dataset.blank = name; s.contentEditable = "false"; return s; }
/** What a box says, with its blanks between braces */
const inside = (node: Node): string => [...node.childNodes].map(x => x instanceof Text ? x.data : x instanceof HTMLElement && x.dataset.blank ? `{${x.dataset.blank}}` : x.nodeName === "BR" ? " " : inside(x)).join("");
const read = (node: Node) => inside(node).replaceAll("\u00a0", " ").replace(/\s+/g, " ").trim();

/** `path`: the address of the text. `was`: what it said when it was opened */
type Given = { desk: Desk; path: string; value: string; was: string; name: string; blanks: string[]; note?: string; done: (got: Put<string>) => unknown; cancel: () => void };
export function Writer({ desk, path, value, was, name, blanks, note, done, cancel }: Given) {
  const [missing, setMissing] = useState<string[]>([]), [wrong, setWrong] = useState(""), [busy, setBusy] = useState(false), area = useRef<HTMLDivElement>(null), caret = useRef<Range | null>(null);
  function typed() { const now = read(area.current!); setMissing(blanks.filter(b => !now.includes(`{${b}}`))); setWrong(""); }
  useEffect(() => { area.current!.replaceChildren(...pieces(value).map(x => x.blank ? blank(x.blank) : x.text!)); typed(); area.current!.focus(); }, []);      // what is inside belongs to the browser, not to React
  function noted() { const s = getSelection(); if (s?.rangeCount && area.current!.contains(s.anchorNode)) caret.current = s.getRangeAt(0).cloneRange(); }
  function place(name: string) {
    const box = area.current!, node = blank(name), end = () => { const r = document.createRange(); r.selectNodeContents(box); r.collapse(false); return r; };
    let range = caret.current && box.contains(caret.current.startContainer) ? caret.current : end();
    if (range.startContainer.parentElement?.closest(".blank")) range = end();
    range.deleteContents(); range.insertNode(node); node.after("\u00a0");
    const after = document.createRange(); after.setStartAfter(node.nextSibling!); after.collapse(true); box.focus();
    getSelection()!.removeAllRanges(); getSelection()!.addRange(after); caret.current = after; typed(); desk.say(`${named(name)} is in the text`);
  }
  async function keep() {
    if (busy) return;
    setBusy(true); setWrong("");
    try { const got = await put(desk, path, read(area.current!), was); desk.say("Saved in your draft."); await done(got); }
    catch (e) { const x = e as Refused; setBusy(false); setWrong(x.status === 409 ? `${x.message} It says now: “${(x.now as { value: string }).value}”. Your text is still here: copy it and open the page again.` : x.message); area.current?.focus(); }
  }
  return <div className="stack tight">
    <div className="writing" ref={area} contentEditable suppressContentEditableWarning role="textbox" aria-multiline="true" aria-label={name} aria-invalid={!!wrong || undefined} lang={path.split(".").pop()} spellCheck onInput={typed} onBlur={noted} onKeyUp={noted} onMouseUp={noted} onDrop={e => e.preventDefault()}
      onKeyDown={e => { if (e.key === "Enter") { e.preventDefault(); if (e.ctrlKey || e.metaKey) keep(); } if (e.key === "Escape") cancel(); }} onPaste={e => { e.preventDefault(); document.execCommand("insertText", false, e.clipboardData.getData("text/plain").replace(/\s+/g, " ")); }} />
    {!!blanks.length && <p className="note small">The marked pieces are filled in by the program. They move with the text, and all of them have to be there.</p>}
    {!!missing.length && <div className="row">{missing.map(b => <button key={b} type="button" onMouseDown={e => e.preventDefault()} onClick={() => place(b)}>Put “{named(b)}” where it goes</button>)}</div>}
    {note && <p className="note">{note}</p>}<Wrong>{wrong}</Wrong>
    <div className="row"><button type="button" className="main" disabled={busy} onClick={keep}>Save in a draft</button><button type="button" className="plain" onClick={cancel}>Cancel</button></div></div>;
}
