// The first page, /: in a portal, what the company asks of the work; alone, the overview of the assistant.
import { redirect } from "next/navigation";
import Overview from "./overview/page";

export default async function First({ searchParams }: { searchParams: Promise<Record<string, string | string[] | undefined>> }) {
  if (!process.env.WORK_URL) return <Overview />;
  const { company } = await searchParams;
  redirect(typeof company === "string" ? `/demands?${new URLSearchParams({ company })}` : "/demands");
}
