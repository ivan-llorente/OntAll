"use client";
// /how-it-works/tour is how-it-works.html, one file that also opens by itself, without a server. Here it is shown inside the web.
import { useEffect, useRef, useState } from "react";
import { Nodes, Side } from "@/frame/frame";
import { Loading, Tell } from "@/frame/screen";

export function Tour() {
  const box = useRef<HTMLDivElement>(null), [file, setFile] = useState<Document | null>(null), [side, setSide] = useState<Node[]>(), [failed, setFailed] = useState(false);
  useEffect(() => {
    let on = true;
    fetch("/docs/tour.html").then(async r => { if (!r.ok) throw new Error(); const text = await r.text(); if (!on) return; const file = new DOMParser().parseFromString(text, "text/html"); setSide([file.querySelector(".side nav")!]); setFile(file); }).catch(() => on && setFailed(true));
    return () => { on = false; };
  }, []);
  useEffect(() => {
    if (!file || !box.current || box.current.childNodes.length) return;
    const scripts = [...file.querySelectorAll("script")].map(old => { const s = document.createElement("script"); s.type = old.type; s.id = old.id; s.textContent = old.textContent; return s; });      // one that comes from DOMParser never runs
    box.current.append(file.getElementById("own")!, ...file.querySelector("main")!.childNodes, ...scripts);      // last, because they look for the page in the document
    document.getElementById(location.hash.slice(1))?.scrollIntoView();
  }, [file]);
  if (failed) return <Tell title="The interactive tour" text="how-it-works.html did not come. Is server.py running?" />;
  if (!file) return <Loading />;
  return <>
    <Side title="On this page"><Nodes all={side!} /></Side>
    <main className="page" id="f-main" tabIndex={-1}><div className="how" ref={box} /></main>
  </>;
}
