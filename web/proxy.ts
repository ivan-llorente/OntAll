// Before a page of the staff opens: whoever has not signed in goes to sign in, and comes back to it. What the page shows comes from Python, which checks it again.
import { type NextRequest, NextResponse } from "next/server";
import { ours } from "@/lib/server";
import { WHO } from "@/lib/session";

export function proxy(request: NextRequest) {
  if (request.cookies.has(WHO)) return NextResponse.next();
  const { pathname, search } = request.nextUrl;
  return NextResponse.redirect(new URL(`/sign-in/start?${new URLSearchParams({ to: pathname + search, quietly: "1" })}`, ours(request)));
}

// Open: the customer's chat, which is not for the staff; signing in and out; and what has no page. Python answers for /api, /portal and /docs
export const config = { matcher: "/((?!api/|portal/|docs/|_next/|icon\\.svg|chat(?:/|$)|sign-in(?:/|$)|sign-out(?:/|$)|signed-out$).*)" };
