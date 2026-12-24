"use client";
// Before which day a piece has to be reviewed. "Still correct" keeps the text and gives it another date: it publishes nothing.
export const day = (iso: string) => new Date(iso).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });

/** What a version says of its review, in each country */
export const InVersion = ({ all }: { all: { country?: string; review_by: string; by: string; checked_against?: string }[] }) => <>{all.map((r, n) => <p key={n} className="note">{r.country && `In ${r.country}: `}Review before {day(r.review_by)}, says {r.by}.{r.checked_against && ` Still correct, checked against: ${r.checked_against}`}</p>)}</>;
