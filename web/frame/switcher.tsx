"use client";
// The first thing of the header: which product you are in, and the way to the home page and to the other one.
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import type { Group } from "@/lib/desk";
import { Mark, nameOf, PRODUCTS, type Product } from "@/parts/product";

/** `menu`: what this person may open. A product of which they may open nothing is still said, without a link. `front`: the address of a page */
export function Switcher({ now, menu, front, both }: { now: Product | null; menu: Group[]; front: (path: string) => string; both: boolean }) {
  const [open, setOpen] = useState(false), box = useRef<HTMLDivElement>(null), button = useRef<HTMLButtonElement>(null), close = () => setOpen(false);
  useEffect(() => {
    if (!open) return;
    const outside = (e: Event) => { if (!box.current?.contains(e.target as Node)) close(); };
    document.addEventListener("pointerdown", outside); document.addEventListener("focusin", outside);
    return () => { document.removeEventListener("pointerdown", outside); document.removeEventListener("focusin", outside); };
  }, [open]);
  const shared = menu.filter(g => !g.product);
  return <div ref={box} className="switch" onKeyDown={e => { if (e.key === "Escape" && open) { e.stopPropagation(); close(); button.current?.focus(); } }}>
    <button ref={button} type="button" id="f-switch" aria-expanded={open} aria-controls="f-products" onClick={() => setOpen(!open)}><Mark of={now} /><span>{nameOf(now) ?? "Products"}</span></button>
    <nav id="f-products" aria-label="Products" hidden={!open}>
      <Link href={front("/")} prefetch={false} onClick={close}><Mark /><span><b>Home</b><small>The two products, and what waits for you</small></span></Link>
      <ul>{PRODUCTS.map(p => <li key={p.id}>{p.id === "assistant" || menu.some(g => g.product === p.id)
        ? <Link href={front(p.front)} prefetch={false} onClick={close} aria-current={now === p.id ? "true" : undefined}><Mark of={p.id} /><span><b>{p.name}</b><small>{p.about}</small></span></Link>
        : <p><Mark of={p.id} /><span><b>{p.name}</b><small>You do not have permission to open it</small></span></p>}</li>)}</ul>
      {both && <div><h2>Shared by both</h2><ul>{shared.map(g => <li key={g.name}><Link href={front(`/${g.pages[0].id}`)} prefetch={false} onClick={close}><span><b>{g.name}</b></span></Link></li>)}</ul></div>}
    </nav>
  </div>;
}
