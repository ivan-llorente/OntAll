"use client";
// What the parts of the content share: how it is asked for, the links that keep the country and the list chosen, and what is said when something does not come.
import { createContext, type ReactNode, useContext, useEffect } from "react";
import { useFrame } from "@/frame/frame";
import { nothingCalled } from "@/lib/desk";
import { To } from "@/parts/to";

export const HOME = "/content";
export type Get = <T = any>(name: string, body?: object) => Promise<T>;
export type Page = { page: number; size: number; items: { id: string; name: string; articles?: number }[] };
export type Tree = {
  kind: string; at?: string; articles: number; topics: number; write: boolean; made: boolean; markets: Record<string, string>; kinds: { id: string; name: string; total: number }[];
  departments: { id: string; name: string; articles: number; total: number; open?: Page }[] };

/** The country and the list chosen, which go in every link */
export const Where = createContext<{ market: string; kind?: string }>({ market: "" });
export const PieceLink = ({ kind, id, children, ...rest }: { kind: string; id: string; children: ReactNode; "aria-current"?: "page" | "true" }) => <To href={`${HOME}/${encodeURIComponent(kind)}/${encodeURIComponent(id)}`} more={useContext(Where)} {...rest}>{children}</To>;
export const Open = ({ path, kind, children }: { path: string; kind: string; children: ReactNode }) => <To href={path} more={{ kind, market: useContext(Where).market }}>{children}</To>;

/** The words that the server found, marked */
export const Marks = ({ all }: { all: string[] }) => <>{all.map((x, n) => n % 2 ? <mark key={n}>{x}</mark> : x)}</>;

/** In the place of what did not come, so that the rest of the page stays */
export function Failed({ e, again }: { e: Error & { status?: number; missing?: string }; again: () => void }) {
  const { say } = useFrame();
  useEffect(() => say(e.message), [e, say]);
  return <div className="stack">{e.missing !== undefined && <h1>{nothingCalled(e.missing)}</h1>}<p className="notice">{e.message}{e.missing !== undefined && " Check the link, or search for it in the list."}</p>{![400, 403].includes(e.status!) && <button type="button" onClick={again}>Try again</button>}</div>;
}
