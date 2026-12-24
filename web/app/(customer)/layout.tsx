import type { Metadata } from "next";
import type { ReactNode } from "react";
import "@/style.css";

export const metadata: Metadata = { title: "AI assistant" };

/** What a customer sees: no menu, and nothing about how it works inside */
export default ({ children }: { children: ReactNode }) => <html lang="en" suppressHydrationWarning><body className="customer">{children}</body></html>;
