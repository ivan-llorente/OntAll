"use client";
// At the side of the content: the search, and what each department holds.
import { useState } from "react";
import type { Desk } from "@/lib/desk";
import { many } from "@/lib/words";
import { Failed, type Get, HOME, type Page, PieceLink, type Tree } from "./shared";

/** `current`: what is open, or its topic if it is an article */
export function Left({ desk, get, tree, asked, kind, current }: { desk: Desk; get: Get; tree: Tree; asked: Record<string, string | undefined>; kind?: string; current?: string }) {
  const [words, setWords] = useState(asked.words ?? ""), [market, setMarket] = useState(asked.market && asked.market in tree.markets ? asked.market : ""), [department, setDepartment] = useState(tree.departments.some(d => d.id === asked.department) ? asked.department! : "");
  const [limits] = useState(!!(market || department));
  return <div className="stack wide">
    <form className="stack" role="search" onSubmit={e => { e.preventDefault(); if (words.trim()) desk.visit(HOME, { words: words.trim(), market, department, kind: asked.kind }); }}>
      <label className="field">Search the content<input type="search" maxLength={200} required value={words} onChange={e => setWords(e.target.value)} /></label>
      <details className="fold" open={limits}><summary>Limit the search</summary><div className="stack">
        <label className="field">Country<select value={market} onChange={e => setMarket(e.target.value)}><option value="">Any country</option>{Object.entries(tree.markets).map(([m, name]) => <option key={m} value={m}>{name}</option>)}</select></label>
        <label className="field">Department<select value={department} onChange={e => setDepartment(e.target.value)}><option value="">Any department</option>{tree.departments.map(d => <option key={d.id} value={d.id}>{d.name}</option>)}</select></label></div></details>
      <button className="main">Search</button>
    </form>
    <div className="stack">
      <label className="field">Show<select value={tree.kind} onChange={e => desk.visit(HOME, { kind: e.target.value === "topic" ? "" : e.target.value, market: asked.market })}><option value="topic">Topics and articles</option>{tree.kinds.map(k => <option key={k.id} value={k.id}>{k.name} ({k.total})</option>)}</select></label>
      {tree.made && <p className="note">Nobody has written topics for this company. These are made from its concepts.</p>}
      <nav aria-label="Departments">{tree.departments.map(d => <Branch key={d.id} desk={desk} get={get} d={d} kind={tree.kind} current={current} inside={kind === "article"} />)}</nav>
    </div>
  </div>;
}

/** A department. What it holds is asked for when somebody opens it, a page at a time */
function Branch({ desk, get, d, kind, current, inside }: { desk: Desk; get: Get; d: Tree["departments"][number]; kind: string; current?: string; inside: boolean }) {
  const [page, setPage] = useState<Page | "loading" | { failed: Error; wanted: number } | null>(d.open ?? null);
  async function load(n: number) {
    setPage("loading");
    try { const got = await get<Page>("tree", { kind, department: d.id, page: n }); setPage(got); desk.say(`${d.name} loaded.`); } catch (e) { setPage({ failed: e as Error, wanted: n }); }
  }
  const list = (p: Page) => {
    const from = p.page * p.size;
    return <>{p.items.length ? <ul className="list">{p.items.map(x => <li key={x.id}><PieceLink kind={kind} id={x.id} aria-current={current === x.id ? inside ? "true" : "page" : undefined}><span>{x.name}</span>{x.articles !== undefined && <span>{x.articles}<span className="only-read"> articles</span></span>}</PieceLink></li>)}</ul> : <p className="note">None in this department.</p>}
      <div className="turn">{d.total > p.size && <><span className="note">{from + 1} to {from + p.items.length} of {d.total}</span>{!!p.page && <button type="button" onClick={() => load(p.page - 1)}>Previous</button>}{from + p.items.length < d.total && <button type="button" onClick={() => load(p.page + 1)}>Next</button>}</>}</div></>;
  };
  return <details className="fold branch" open={!!d.open} onToggle={e => { if (e.currentTarget.open && !page) load(0); }}><summary><span>{d.name}</span><span className="count">{kind === "topic" ? many(d.articles, "article") : d.total}</span></summary>
    <div>{page === "loading" ? <p className="note">Loading…</p> : page && ("failed" in page ? <Failed e={page.failed} again={() => load(page.wanted)} /> : list(page))}</div></details>;
}
