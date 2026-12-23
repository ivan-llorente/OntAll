// The first page: what this person can do, and the last things in the record about them.
const when = at => new Date(at).toLocaleString("en-GB", { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit", timeZoneName: "short" });

export async function show(box, { call, make, me }) {
  const { can, record } = await call("home");
  const allowed = make("section", "card", make("h2", "", "What you can do"));
  allowed.append(can.length ? make("ul", "", ...can.map(text => make("li", "", text))) : make("p", "", "You have no permissions now. Ask the access administrator."));
  if (can.length && !me.sections.length) allowed.append(make("p", "note", "There are no sections yet. Each one will appear in the bar above when it is built, if you can use it."));
  const past = make("section", "card", make("h2", "", "Your last activity"));
  past.append(record.length ? make("ul", "log", ...record.map(r => {
    const time = make("time", "", when(r.at)); time.dateTime = r.at;
    return make("li", "", make("span", "", `${r.by} ${r.what}: ${r.about}`), time);
  })) : make("p", "note", "Nothing yet. What you do in the console will be noted here."));
  box.append(make("h1", "", me.name), allowed, past);
}
