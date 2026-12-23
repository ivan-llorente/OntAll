// How it works is one file that also opens by itself, without a server. Here it goes inside the frame: its contents at the side and the rest in the page.
let scripts = [];

export async function show(box, { make, side }) {
  const answer = await fetch("/static/how-it-works.html");
  if (!answer.ok) throw new Error("how-it-works.html did not come. Is it next to server.py?");
  const file = new DOMParser().parseFromString(await answer.text(), "text/html"), main = file.querySelector("main");
  scripts = [...file.querySelectorAll("script")].map(old => { const s = make("script"); s.type = old.type; s.id = old.id; s.textContent = old.textContent; return s; });
  side("On this page", [file.querySelector(".side nav")]);
  box.append(make("div", "how", ...main.childNodes)); box.firstChild.prepend(file.getElementById("own"));
}

export const shown = () => document.querySelector(".how").append(...scripts);     // they look for the page in the document
