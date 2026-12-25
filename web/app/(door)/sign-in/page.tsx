import { redirect } from "next/navigation";
import { inside } from "@/lib/door";
import { signedIn } from "@/lib/session";
import { Go } from "./go";

const FRONTS = ["/", "/demands"];      // whoever opens one of these has not been sent to a page

/** Why somebody is not in, and what to do about it. "no": to ask again would give the same, so there is no button but somebody to ask: ASK_FOR_ACCESS, one name for everybody */
const why = (asked: string): { text?: string; button?: string } => ({
  closed: { text: "The company sign-in isn't responding. This isn't about your permissions. Try again later.", button: "Try again" },
  no: { text: `Your company account can't open this portal. Ask ${process.env.ASK_FOR_ACCESS?.trim() || "the team that runs this portal"}.` },
  again: { text: "Your sign-in expired before you finished. Sign in again.", button: "Sign in again" } })[asked] ?? { button: "Sign in" };

/** Nobody is asked for a name or a password here, and nobody is shown: the company's sign-on knows who they are */
export default async function SignIn({ searchParams }: PageProps<"/sign-in">) {
  const { to, why: asked } = await searchParams, page = inside(String(to ?? "/")), { text, button } = why(String(asked));
  if (!asked && !to && await signedIn()) redirect("/");
  return <><h1>Sign in</h1>
    <p>One sign-in for Work, Team knowledge and Company knowledge.</p>
    {button && !FRONTS.includes(page.split(/[?#]/)[0]) && <p>Sign in to open the page you were sent.</p>}
    {text && <p className="notice bad" role="alert">{text}</p>}
    {button && <Go to={page}>{button}</Go>}</>;
}
