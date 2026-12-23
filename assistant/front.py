"""What the customer's page may ask the server for: POST /api/chat/<name>. Nothing outside CALLS can be called.
It answers only with what a customer may read: never the rules, the trace, the names that the program uses or why something failed."""
import json
import traceback

from . import checking
from .chat import SAME, Busy, start, to_a_person
from .db import as_jsonb
from .loading import FOLDER, check

WRONG = ("not_true", "no_answer", "not_clear")      # what can be said of a reply
ALL_DAY = ("24 hours", "24/7")                       # how a card says that there is always somebody
LONGEST, NOTE = 4000, 1000


def teams(company):
    return (check.read(FOLDER / "settings.yaml").get(company) or {}).get("chat") or {}


def words(given, name, most):
    value = given.get(name)
    if not isinstance(value, str) or "\0" in value:
        raise ValueError(f"{name} is not a text")
    return value.strip()[:most]


def language(given):
    """The one that the customer chose for the replies, or None for the one they write in. If the page does not say it, nothing changes."""
    return given["language"] if "language" in given else SAME


def mine(app, given):
    """The conversation, if it is a customer's. Its id is what proves whose it is: it cannot be guessed."""
    row = isinstance(given.get("id"), str) and app.db.one("select c.*, r.company from conversation c join release r on r.id = c.release where c.id = %s", given["id"])
    if not row or row["session"].get("agent"):
        raise ValueError("there is no such conversation")
    return row


def team(company, market, department):
    """How a team is called in each language, and when there are people."""
    hours = company.group(market, "customer", "department")[department]["human_hours"]
    return {"names": {x: company.department(department, x) for x in company.languages["languages"]}, "hours": hours, "all_day": hours.strip().lower() in ALL_DAY}


def open_page(app, given):
    """What the page needs before anybody writes. Without a customer, those there are to choose from: the sign-in is simulated."""
    names = {r["company"]: r["name"] for r in app.db.all("""select r.company, d.body->>'name' as name from release r
        join document d on d.release = r.id and d.name = 'company' where r.active order by r.company""")}
    folder = given.get("company") or next(iter(names), None)
    if folder not in names:
        return {"missing": "There is no such company" if names else "Nothing is loaded. Run: python load.py"}
    systems = app.systems(folder)
    company, customers = systems.company, systems.customers()
    texts, markets = company.languages.get("interface_texts"), company.info["markets"]
    if not texts or not texts.keys() >= company.model["interface_texts"].keys() or not company.languages.get("action_texts"):
        return {"missing": "The published content is from before this page. Run: python load.py"}
    result = {"company": folder, "name": names[folder], "customers": [{"id": k, "name": c["name"], "market": markets[c["market"]]["name"]} for k, c in customers.items()]}
    customer = customers.get(given.get("customer")) if isinstance(given.get("customer"), str) else None
    if not customer:
        return result
    market, urgent = markets[customer["market"]], teams(folder).get("urgent")
    first = market["languages"]
    return {**result, "customer": customer["name"], "main": market["main"], "countries": company.languages["markets"][customer["market"]],
            "languages": {"here": first, "others": sorted((x for x in company.languages["languages"] if x not in first), key=lambda x: texts["language_name"][x])},
            "texts": {k: v for k, v in texts.items() if k != "native_review"}, "urgent": team(company, customer["market"], urgent) if urgent else None}


def begin(app, given):
    return {"id": start(app.systems(given.get("company")), words(given, "customer", 200), language=language(given))}


def shown(app, row, r):
    """A turn, as the customer gets it."""
    company, session = app.company(row["company"], row["release"]), row["session"]
    pieces = company.pieces(session["market"], "customer", r["used"]) if r["reply"] else []
    topics = company.group(session["market"], "customer", "topic")
    return {"message": r["message"], "language": r["language"], "first": r["first"], "results": r["results"], "checking": r["checking"], "reply": r["reply"], "notices": r["notices"],
            "question": r["question"] and {k: r["question"][k] for k in ("kind", "text", "card")},
            "sources": pieces, "looked": [topics[t]["name"] for t in r["looked"]] if r["reply"] and not pieces else []}


def message(app, given):
    row, text = mine(app, given), words(given, "text", LONGEST)
    if not text:
        raise ValueError("nothing is written")
    # Written down first: if the model is down, whoever is called with the button still gets it
    app.db.run("update conversation set session = jsonb_set(session, '{last_words}', %s) where id = %s", as_jsonb(text), given["id"])
    with app.turn(given, language(given)) as chat:
        return shown(app, row, chat.send(text))


def answer_question(app, given):
    row = mine(app, given)
    with app.turn(given, language(given)) as chat:
        return shown(app, row, chat.answer(given.get("yes") is True, given.get("failed") is True, given.get("silent") is True, given.get("change")))


def news(app, given):
    """What has been known since the last time about a change that nobody confirmed. The page asks while something is being checked."""
    mine(app, given)
    return checking.news(app.db, given["id"], given.get("after"))


def simpler(app, given):
    row = mine(app, given)
    with app.turn(given, language(given)) as chat:
        return shown(app, row, chat.simpler())


def person(app, given):
    """Passes the conversation to a person, or asks which team. It works while the assistant answers, and without a model."""
    row, chosen, asked = mine(app, given), language(given), given.get("team")
    company, market, own = app.company(row["company"], row["release"]), row["session"]["market"], teams(row["company"])
    if asked is not None and not isinstance(asked, str):
        raise ValueError("there is no such team")
    done = to_a_person(app.db, given["id"], own, asked, given.get("unsure") is True, given.get("urgent") is True, app.company, chosen)
    if done["to"]:
        return {"texts": done["texts"], "already": done["already"], "team": team(company, market, done["to"])}
    return {"teams": [{"id": k, "names": team(company, market, k)["names"]} for k in company.group(market, "customer", "department")], "unsure": bool(own.get("unsure"))}


def report(app, given):
    """Somebody says that a reply is not right. The page says which one: what it used is read here."""
    row, number, kind = mine(app, given), given.get("message"), given.get("kind")
    if kind not in WRONG or not isinstance(number, int) or isinstance(number, bool):
        raise ValueError("it does not say what is wrong")
    reply = app.db.one("select body from event where id = %s and conversation = %s and body->>'kind' = 'reply' and body->>'reply' <> ''", number, given["id"])
    if not reply:
        raise ValueError("there is no such reply")
    reply = reply["body"]
    cards = reply["used"] or [{"kind": "topic", "id": t} for t in reply["looked"]]
    app.db.run("""insert into fault_report (company, conversation, message, from_kind, kind, note, cards, release, market, language) values (%s, %s, %s, 'customer', %s, %s, %s, %s, %s, %s)
        on conflict (conversation, message, from_kind) do update set kind = excluded.kind, note = excluded.note, at = now()""",
               row["company"], given["id"], number, kind, words({"note": given.get("note") or ""}, "note", NOTE), as_jsonb(cards), row["release"], row["session"]["market"], reply["language"])
    return {}


CALLS = {"open": open_page, "start": begin, "message": message, "answer": answer_question, "simpler": simpler, "news": news, "person": person, "report": report}


def answer(app, name, body):
    """Status and reply. What went wrong is written where the server runs, and the page says it in the customer's words."""
    if name not in CALLS:
        return 404, {"error": "not found"}
    try:
        given = json.loads(body or "{}")
        if not isinstance(given, dict):
            raise ValueError("not an object")
        return 200, CALLS[name](app, given)
    except Busy:
        return 409, {"error": "busy"}
    except ValueError as error:
        print(f"chat/{name}: {error}")
        return 400, {"error": "refused"}
    except Exception:
        traceback.print_exc()
        return 500, {"error": "failed"}
