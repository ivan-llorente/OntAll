import { redirect } from "next/navigation";
import { inside } from "@/lib/door";
import { signedIn } from "@/lib/session";

const WHY: Record<string, string> = {
  closed: "The company's sign-in does not answer. Try again in a few minutes.", no: "The company does not let you in here. If you think that you should come in, ask your company's support team.",
  again: "The sign-in was not finished. Sign in again." };

/** Nobody is asked for a name or a password here, and nobody is shown: the company's sign-on knows who they are */
export default async function SignIn({ searchParams }: PageProps<"/sign-in">) {
  const { to, why } = await searchParams, page = inside(String(to ?? "/")), wrong = WHY[String(why)];
  if (!why && !to && await signedIn()) redirect("/");
  return <><h1>Sign in</h1>
    <p>One sign-in for Work, Team knowledge and Company knowledge.</p>
    {wrong && <p className="notice bad" role="alert">{wrong}</p>}
    <a className="button main" href={`/sign-in/start?${new URLSearchParams({ to: page })}`}>Sign in</a></>;
}
