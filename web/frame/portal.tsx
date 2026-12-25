"use client";
// The bar of the portal, over the header, when this web is one of several products: which one this is, going to another, and who has signed in.
// The other web of the portal draws the same bar. Neither of them loads anything from the other.
import Link from "next/link";
import { type ReactNode, useEffect, useRef, useState } from "react";

type Id = "home" | "work" | "team-knowledge" | "company-knowledge";
/** Always in this order. The ones of the other web go through /go, which sees first whether it answers */
const PRODUCTS: { id: Id; name: string; what?: string; mark: string }[] = [
  { id: "home", name: "Home", mark: "M16 11.5 19.900 13.750v4.500L16 20.500l-3.900-2.250v-4.500Z" },
  { id: "work", name: "Work", what: "What we're building", mark: "M10.500 16h11M17 11.500l4.500 4.500L17 20.500" },
  { id: "team-knowledge", name: "Team knowledge", what: "What we know and how we build", mark: "M16 12.500c-1.500-1-3.500-1.200-5.500-1.200v8.700c2 0 4 .2 5.500 1.200 1.500-1 3.500-1.200 5.500-1.200v-8.700c-2 0-4 .2-5.500 1.200Zm0 0v8.700" },
  { id: "company-knowledge", name: "Company knowledge", what: "What the company asks of our work", mark: "m11 16.300 3.500 3.500 6.500-7" }];
const HERE = PRODUCTS[3];

const Mark = ({ of }: { of: (typeof PRODUCTS)[number] }) => <svg className="mark" data-product={of.id} viewBox="0 0 32 32" aria-hidden="true"><path d="M16 1.500 28.500 8.750v14.500L16 30.500 3.500 23.250V8.750Z" /><path d={of.mark} /></svg>;

/** `front`: the address of the first page of this web. `at`: the product that somebody tried to open, if it is not this one. `children`: who has signed in */
export function Portal({ front, at, page, children }: { front: string; at?: string; page: string; children: ReactNode }) {
  const [open, setOpen] = useState(false), box = useRef<HTMLDivElement>(null), button = useRef<HTMLButtonElement>(null), now = PRODUCTS.find(p => p.id === at) ?? HERE;
  useEffect(() => setOpen(false), [page]);
  useEffect(() => {
    if (!open) return;
    const outside = (e: PointerEvent) => { if (!box.current?.contains(e.target as Node)) setOpen(false); };
    document.addEventListener("pointerdown", outside);
    return () => document.removeEventListener("pointerdown", outside);
  }, [open]);
  return <header className="portal" data-product={now.id}>
    <div className="jump" ref={box} onBlur={e => { if (e.relatedTarget && !e.currentTarget.contains(e.relatedTarget)) setOpen(false); }}
      onKeyDown={e => { if (e.key === "Escape" && open) { e.stopPropagation(); setOpen(false); button.current?.focus(); } }}>
      <button ref={button} id="f-product" type="button" aria-label={`${now.name}, switch product`} aria-expanded={open} aria-controls="f-products" onClick={() => setOpen(!open)}><Mark of={now} /><b>{now.name}</b></button>
      <nav id="f-products" aria-label="Products" hidden={!open}><ul>{PRODUCTS.map(p => {
        const inside = <><Mark of={p} /><span><b>{p.name}</b>{p.what && <small>{p.what}</small>}</span></>, current = p === now ? "true" as const : undefined;
        return <li key={p.id}>{p === HERE ? <Link href={front} prefetch={false} aria-current={current} onClick={() => setOpen(false)}>{inside}</Link> : <a href={`/go/${p.id}`} aria-current={current}>{inside}</a>}</li>;
      })}</ul></nav>
    </div>
    {children}
  </header>;
}
