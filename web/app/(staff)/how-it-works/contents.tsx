"use client";
// The contents of the documentation, at the side; or, while somebody looks for something, what has been found.
import { usePathname, useSearchParams } from "next/navigation";
import { useRef, useState } from "react";
import { Side, useFrame } from "@/frame/frame";
import { Arrive } from "@/frame/screen";
import type { Doc, Index } from "@/lib/docs";
import { search } from "@/lib/search";
import { To } from "@/parts/to";

const at = (path: string) => path === "start" ? "/how-it-works" : `/how-it-works/${path}`;

export function Contents({ alone, sections }: Index) {
  const { move } = useFrame(), here = usePathname(), path = here.replace(/^\/how-it-works\/?/, "") || "start", asked = useSearchParams().get("q") ?? "";
  const [words, setWords] = useState(asked), [open] = useState(!!asked), found = useRef<HTMLDivElement>(null);
  const best = words.trim() ? search([...alone, ...sections.flatMap(s => s.groups.flatMap(g => g.pages))], words) : null;
  const item = (p: Doc, more = "") => <li key={p.path}><To href={at(p.path)} aria-current={p.path === path ? "page" : undefined}>
    <span>{p.title}{more && <span className="note small"><br />{more}</span>}</span>{p.pending && <span>To write</span>}
  </To></li>;
  const arrive = <Arrive screen="how-it-works" exact={path === "start"} />;
  if (path === "tour") return arrive;      // it brings its own side
  return <>{arrive}<Side title="Contents" open={open}>
    <form className="stack" onSubmit={e => { e.preventDefault(); found.current?.querySelector("a")?.click(); }}>
      <label className="field"><span>Search the documentation</span><input type="search" value={words} onChange={e => { setWords(e.target.value); move(here, { q: e.target.value }); }} /></label>
    </form>
    <div ref={found}>{best ? <>
      <p className="note">{best.length ? best.length === 1 ? "1 page" : `${best.length} pages` : "Nothing says that. Try another word."}</p>
      <ul className="list">{best.map(x => item(x.page, x.where.length > 90 ? `${x.where.slice(0, 90)}…` : x.where))}</ul>
    </> : <>
      <ul className="list">{alone.map(p => item(p))}<li><To href="/how-it-works/tour" aria-current={path === "tour" ? "page" : undefined}><span>The interactive tour</span></To></li></ul>
      {sections.map(s => <details key={`${s.id} ${path.startsWith(`${s.id}/`)}`} className="fold" open={path.startsWith(`${s.id}/`)}>
        <summary>{s.name}</summary>
        {s.groups.map(g => <div key={g.name}><p className="note small">{g.name}</p><ul className="list">{g.pages.map(p => item(p))}</ul></div>)}
      </details>)}
    </>}</div>
  </Side></>;
}
