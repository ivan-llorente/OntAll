// The pages that are still elements made by hand, by their address. One that passes to React leaves this list and gets its folder in app/(staff).
type Page = { show: (box: HTMLElement, desk: object, ...rest: string[]) => Promise<void>; fill?: boolean; shown?: () => void };
const all = {
  access: () => import("./access.js"), autonomy: () => import("./autonomy.js"), bench: () => import("./bench.js"), cases: () => import("./cases.js"), complaints: () => import("./complaints.js"),
  content: () => import("./content.js"), conversations: () => import("./conversations.js"), drafts: () => import("./drafts.js"), experiments: () => import("./experiments.js"), finding: () => import("./finding.js"),
  history: () => import("./history.js"), inbox: () => import("./inbox.js"), markets: () => import("./markets.js"), policies: () => import("./policies.js"), quality: () => import("./quality.js"),
  reviews: () => import("./reviews.js"), settings: () => import("./settings.js"), shift: () => import("./shift.js"), signatures: () => import("./signatures.js"), sources: () => import("./sources.js"),
  tests: () => import("./tests.js"), topics: () => import("./topics.js"), versions: () => import("./versions.js"), words: () => import("./words.js"),
};
export type ScreenName = keyof typeof all;
export const SCREENS = all as unknown as Record<ScreenName, () => Promise<Page>>;
