// How the page speaks: the fixed texts of the company in the language of now, and dates, hours and languages as they are said in it. Nothing here is written by the model.
export type Names = Record<string, string>;      // the same thing in each language
export type Hours = { open: boolean | null; always?: boolean; until?: string; opens?: string; days: number; zone: string };
export type By = { at: string; zone: string } | null;
export type Page = {
  name: string; company: string; customer?: string; as?: "visitor" | "representative"; main: string; customers: { id: string; name: string; market: string }[]; texts: Record<string, Names>; countries?: Names; markets?: Record<string, Names>; languages: { here: string[]; others: string[] }; complaints?: Complaint[]; missing?: string;
  urgent?: { names: Names; all_day: boolean; happening: Names; options: { id: string; label: Names; advice: Names }[] } | null };
type Told = { text: string; language: string; original?: string; written_in?: string };
export type Complaint = { number: string; at: string; text: string; state: string; due?: string; late?: boolean; next?: string; until?: string; question?: Told | null; answer?: Told | null };
export type { Told };
export type Blanks = Record<string, string>;
export type Speech = ReturnType<typeof speech>;

/** `market`: the country that somebody who has not signed in chose */
export function speech(page: Page, language: string, market: string | null) {
  const t = (name: string, blanks: Blanks = {}) => Object.entries(blanks).reduce((all, [k, v]) => all.replace(`{${k}}`, v), page.texts[name][language] ?? page.texts[name].en);
  const own = (names?: Names) => names ? names[language] ?? names.en : "", country = () => own(page.markets ? page.markets[market!] : page.countries);
  const date = (iso: string, zone = "UTC") => new Intl.DateTimeFormat(language, { dateStyle: "long", timeZone: zone }).format(new Date(iso));
  const called = (to: string) => { try { const x = new Intl.DisplayNames(language, { type: "language" }).of(to)!; return x.charAt(0).toLocaleUpperCase(language) + x.slice(1); } catch { return t("language_name"); } };
  function moment(iso: string, zone?: string) {      // without a zone, that of the browser
    const show = (options: Intl.DateTimeFormatOptions) => new Intl.DateTimeFormat(language, { ...options, timeZone: zone }).format(new Date(iso));
    return { day: show({ weekday: "long", day: "numeric", month: "long" }), time: show({ timeStyle: "short" }) };
  }
  /** Whether there are people, in the time of the country of the contract, and in that of the browser if it is another one */
  function hours(w: Hours, team?: { hours: string }) {
    if (w.open === null) return team?.hours ? t("hours", { hours: team.hours }) : "";
    if (w.always) return t("hours", { hours: t("all_day") });
    const iso = (w.until ?? w.opens)!, there = moment(iso, w.zone), here = moment(iso);
    const near = w.opens && w.days < 2 ? `${new Intl.RelativeTimeFormat(language, { numeric: "auto" }).format(w.days, "day")}, ` : "";
    const other = here.time !== there.time || here.day !== there.day ? t("your_time", { time: w.open && here.day === there.day ? here.time : `${here.day}, ${here.time}` }) : "";
    return [w.open ? t("open_now", { time: there.time }) : t("opens", { day: `${near}${there.day}`, time: there.time }), t("local_time", { market: country() }), other].filter(Boolean).join(" ");
  }
  /** When they will be answered. Nothing if it is not known */
  const before = (by?: By) => by ? `${t("answer_before", moment(by.at, by.zone))} ${t("local_time", { market: country() })}` : "";
  return { language, t, own, country, date, called, hours, before };
}
