// /go/<product>: from here to another product of the portal, if its web answers. If it does not, it is said here, where the rest is at hand.
import type { Metadata } from "next";
import { notFound, redirect } from "next/navigation";
import { answers, other } from "@/lib/door";
import { Silent } from "./silent";

const WHERE: Record<string, { path: string; name: string }> = { home: { path: "/", name: "Home" }, work: { path: "/work", name: "Work" }, "team-knowledge": { path: "/team-knowledge", name: "Team knowledge" } };

type Asked = { params: Promise<{ product: string }> };
const asked = async ({ params }: Asked) => { const { product } = await params; return Object.hasOwn(WHERE, product) ? WHERE[product] : null; };

export async function generateMetadata(page: Asked): Promise<Metadata> { const to = await asked(page); return to ? { title: { absolute: to.name } } : {}; }

export default async function Go(page: Asked) {
  const to = await asked(page), there = to && other(to.path);
  if (!there) notFound();
  if (await answers(there)) redirect(there.href);
  return <Silent name={to.name} />;
}
