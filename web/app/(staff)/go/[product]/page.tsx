// /go/<product>: from here to another product of the portal, if its web answers. If it does not, it is said here, where the rest is at hand.
import { notFound, redirect } from "next/navigation";
import { answers, other } from "@/lib/door";
import { Silent } from "./silent";

const WHERE: Record<string, { path: string; name: string }> = { home: { path: "/", name: "Home" }, work: { path: "/work", name: "Work" }, "team-knowledge": { path: "/team-knowledge", name: "Team knowledge" } };

export default async function Go({ params }: { params: Promise<{ product: string }> }) {
  const { product } = await params, to = Object.hasOwn(WHERE, product) ? WHERE[product] : null, there = to && other(to.path);
  if (!there) notFound();
  if (await answers(there)) redirect(there.href);
  return <Silent name={to.name} />;
}
