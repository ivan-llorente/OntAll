"use client";
// The two products: how each one is called, its symbol and its front page. What belongs to both, such as the rules, is of neither.
export type Product = "assistant" | "flows";
export const PRODUCTS: { id: Product; name: string; about: string; front: string }[] = [
  { id: "assistant", name: "OntAll Assistant", about: "Answers customers, and acts for them", front: "/assistant" },
  { id: "flows", name: "OntAll Flows", about: "Carries the processes of operations to their end", front: "/flows" }];
export const nameOf = (id?: Product | null) => PRODUCTS.find(p => p.id === id)?.name;

/** The symbol of a product: something said, or steps that lead to an end */
export const Mark = ({ of }: { of?: Product | null }) => <svg className="mark" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinejoin="round" strokeLinecap="round">
  {of === "assistant" ? <path d="M4 5h16v11h-8l-5 4v-4H4zM8.500 10.500h7" /> : of === "flows" ? <><path d="M8 6h6a4 4 0 0 1 0 8h-4a2 2 0 0 0-2 2v0a2 2 0 0 0 2 2h6" /><circle cx="5.500" cy="6" r="2.300" /><circle cx="18.500" cy="18" r="2.300" fill="currentColor" /></> : <path d="M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h6v6h-6z" />}
</svg>;

/** The logo, for a ground that changes with the theme: a thing, another one and the relation between them */
export const Logo = () => <svg className="logo" viewBox="0 0 64 64" aria-hidden="true"><path d="M20 44 32.500 31.500" stroke="currentColor" strokeWidth="8" /><circle cx="41" cy="23" r="14.500" fill="none" stroke="currentColor" strokeWidth="8" /><circle cx="15.500" cy="48.500" r="11.500" className="other" /></svg>;
