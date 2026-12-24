import { notFound } from "next/navigation";
import { Earlier } from "@/frame/earlier";
import { SCREENS, type ScreenName } from "@/screens";

/** The page stays while the rest of its address changes, so that its side does not jump. What the address says after the page is read by the page itself */
export default async function Layout({ params }: LayoutProps<"/[screen]">) {
  const { screen } = await params;
  if (!Object.hasOwn(SCREENS, screen)) notFound();
  return <Earlier key={screen} screen={screen as ScreenName} />;
}
