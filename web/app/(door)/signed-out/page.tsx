import type { Metadata } from "next";
import { redirect } from "next/navigation";
import { out, signedIn } from "@/lib/session";

export const metadata: Metadata = { title: "You have signed out" };

/** Says that whoever was here has signed out, and what could not be done then */
export default async function SignedOut() {
  const missed = await out();
  if (!missed || await signedIn()) redirect("/");
  return <><h1>You have signed out</h1>
    <p role="status">{missed.includes("work") ? "You are out of Company knowledge in this browser." : "You are out of Work, Team knowledge and Company knowledge in this browser."}</p>
    {missed.includes("work") && <p className="notice bad" role="alert">Work and Team knowledge did not answer, so you may still be signed in there. Open them and sign out there too.</p>}
    {missed.includes("sign-on") && <p className="notice bad" role="alert">The company&apos;s sign-in did not answer, so it may still know you in this browser. If others use this computer, close the browser.</p>}
    <a className="button main" href="/sign-in">Sign in</a></>;
}
