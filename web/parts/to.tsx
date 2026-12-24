"use client";
import Link from "next/link";
import type { ComponentProps } from "react";
import { useFrame } from "@/frame/frame";
import type { More } from "@/lib/desk";

/** A link to another page of the staff, with the company of this one. `more`: what else goes in the address */
export function To({ href, more, ...rest }: Omit<ComponentProps<typeof Link>, "href"> & { href: string; more?: More }) {
  const { address } = useFrame(), [path, hash] = href.split("#");
  return <Link href={address(path, more) + (hash ? `#${hash}` : "")} prefetch={false} {...rest} />;
}
