import { type ReactNode, Suspense } from "react";
import { index } from "@/lib/docs";
import { Contents } from "./contents";

/** How it works: the contents stay at the side while one goes from page to page. It also opens when no company is loaded */
export default async function Layout({ children }: { children: ReactNode }) {
  const { alone, sections } = await index();
  return <><Suspense><Contents alone={alone} sections={sections} /></Suspense>{children}</>;
}
