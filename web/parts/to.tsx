"use client";
import Link from "next/link";
import type { ComponentProps } from "react";
import { useFrame } from "@/frame/frame";

/** A link to another page of the staff, with the company of this one. For the pages that the server paints, which do not know it */
export function To({ href, ...rest }: Omit<ComponentProps<typeof Link>, "href"> & { href: string }) {
  const { address } = useFrame(), [path, hash] = href.split("#");
  return <Link href={address(path) + (hash ? `#${hash}` : "")} prefetch={false} {...rest} />;
}
