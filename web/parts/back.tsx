"use client";
import { useSearchParams } from "next/navigation";
import { backTo } from "@/lib/back";

/** For whoever came from a piece of work: the way back to it, over the title. Whoever came by the bar or by a link does not have it. The web of the other product is asked first whether it answers */
export function Back() {
  const to = backTo(useSearchParams().get("back"));
  return to && <p><a className="button" href={`/go/${to.product}?${new URLSearchParams({ to: to.path })}`}>Back to {to.name}</a></p>;
}
