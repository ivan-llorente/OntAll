import type { Metadata } from "next";
import type { ReactNode } from "react";
import "@/style.css";

export const metadata: Metadata = { title: "Sign in" };

/** The pages of whoever has not come in: nothing of the company is in them */
export default ({ children }: { children: ReactNode }) => <html lang="en"><body className="door"><main>{children}</main></body></html>;
