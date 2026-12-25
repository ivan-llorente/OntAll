"use client";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import type { ComponentProps } from "react";
import { useFrame } from "@/frame/frame";
import type { More } from "@/lib/desk";

/** A link to another page of the staff, with the company of this one. `more`: what else goes in the address. From a demand to another, the way back to the work goes on */
export function To({ href, more, ...rest }: Omit<ComponentProps<typeof Link>, "href"> & { href: string; more?: More }) {
  const { address } = useFrame(), [path, hash] = href.split("#"), back = useSearchParams().get("back"), all = back && /^\/demands(\/|$)/.test(path) ? { back, ...more } : more;
  return <Link href={address(path, all) + (hash ? `#${hash}` : "")} prefetch={false} {...rest} />;
}
