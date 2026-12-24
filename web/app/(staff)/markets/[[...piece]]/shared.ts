// What the list of a country and the decision on one of its pieces have in common.
export type Own = { name: string; text: string }[];
export type Market = { market: string; country: string; markets: Record<string, string>; who: string[] };
export const at = (x: { kind: string; id: string }) => `/markets/${x.kind}/${encodeURIComponent(x.id)}`;
export const content = (x: { kind: string; id: string }) => `/content/${x.kind}/${encodeURIComponent(x.id)}`;
