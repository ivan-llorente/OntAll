// /go/<product>: from here to another product of the portal, if its web answers. If it does not, it is said here, where the rest is at hand.
// /go/find?q= is the box of the bar: the other web is the one that looks in every product, and opens what has that name.
// With ?to=, back to the piece of that product from which somebody came, and not to its first page.
import type { Metadata } from "next";
import { notFound, redirect } from "next/navigation";
import { backTo } from "@/lib/back";
import { answers, other } from "@/lib/door";
import { Silent } from "./silent";

const WHERE: Record<string, { path: string; name: string }> = { home: { path: "/", name: "Home" }, work: { path: "/work", name: "Work" }, "team-knowledge": { path: "/team-knowledge", name: "Team knowledge" }, find: { path: "/find", name: "The search" } };

/** The other web finds there where they were: it kept it before they left */
const returned = (path: string) => { const url = new URL(path, "http://there.invalid"); url.searchParams.set("returned", "1"); return url.pathname + url.search + url.hash; };

type Asked = { params: Promise<{ product: string }>; searchParams: Promise<{ to?: string | string[]; q?: string | string[] }> };
const asked = async ({ params }: Asked) => { const { product } = await params; return Object.hasOwn(WHERE, product) ? WHERE[product] : null; };

export async function generateMetadata(page: Asked): Promise<Metadata> { const to = await asked(page); return to ? { title: { absolute: to.name } } : {}; }

export default async function Go(page: Asked) {
  const to = await asked(page), { to: said, q } = await page.searchParams, piece = typeof said === "string" ? backTo(said) : null;
  const there = to && other(piece && piece.product === (await page.params).product ? returned(piece.path) : to.path);
  if (!there) notFound();
  if (to === WHERE.find && typeof q === "string") there.searchParams.set("q", q);
  if (await answers(there)) redirect(there.href);
  return <Silent name={to.name} />;
}
