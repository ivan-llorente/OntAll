import type { Metadata } from "next";
import { connection } from "next/server";
import type { ReactNode } from "react";
import { Frame } from "@/frame/frame";
import "@/style.css";

export const metadata: Metadata = { title: { default: "OntAll", template: "%s, How it works" } };

/** The document of the pages of the staff. The customer's has its own, without a menu */
export default async function Layout({ children }: { children: ReactNode }) {
  await connection();      // everything depends on the address and on what the server says now: nothing is prepared when building
  return <html lang="en"><body><Frame portal={!!process.env.WORK_URL}>{children}</Frame></body></html>;
}
