// What this person can do, and the last things in the record about them: /profile.
const when = at => new Date(at).toLocaleString("en-GB", { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit", timeZoneName: "short" });

export async function show(box, { call, make, me }) {
  const { can, record } = await call("home");
  const allowed = make("section", "panel", make("h2", "", "What you can do"));
  allowed.append(can.length ? make("ul", "", ...can.map(text => make("li", "", text))) : make("p", "", "You have no permissions now. Ask the access administrator."));
  const past = make("section", "panel", make("h2", "", "Your last activity"));
  past.append(record.length ? make("ul", "rows", ...record.map(r => {
    const time = make("time", "note push", when(r.at)); time.dateTime = r.at;
    return make("li", "row", make("span", "", `${r.by} ${r.what}: ${r.about}`), time);
  })) : make("p", "note", "Nothing yet. What you do here will be noted."));
  box.append(make("div", "head", make("div", "", make("h1", "", me.name), make("p", "note", me.role))), allowed, past);
}
