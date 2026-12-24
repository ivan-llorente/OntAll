"""What the customer's page may ask the server for: POST /api/chat/<name>. Nothing outside CALLS can be called.
It answers only with what a customer may read: never the rules, the trace, the names that the program uses or why something failed."""
import json
import re
import traceback

from . import attending, checking, complaints, requests
from . import chat as talk
from .chat import SAME, Busy, start, to_a_person
from .db import as_jsonb
from .hiding import hide
from .loading import teams
from .systems import Systems

WRONG = ("not_true", "no_answer", "not_clear")      # what can be said of a reply
ALL_DAY = ("24 hours", "24/7")                       # how a card says that there is always somebody
LONGEST, NOTE = 4000, 1000
NOBODY = ("visitor", "representative")               # who may come in without being a customer


def words(given, name, most):
    value = given.get(name)
    if not isinstance(value, str) or "\0" in value:
        raise ValueError(f"{name} is not a text")
    return hide(value).strip()[:most]       # the number of a card or a code does not go further than here


def language(given):
    """The one that the customer chose for the replies, or None for the one they write in. If the page does not say it, nothing changes."""
    return given["language"] if "language" in given else SAME


def mine(app, given):
    """The conversation, if it is a customer's. Its id is what proves whose it is: it cannot be guessed."""
    row = isinstance(given.get("id"), str) and app.db.one("select c.*, r.company from conversation c join release r on r.id = c.release where c.id = %s", given["id"])
    if not row or row["session"].get("agent"):
        raise ValueError("there is no such conversation")
    return row


def systems_of(app, row):
    return Systems(app.db, app.company(row["company"], row["release"]), row["space"])


def systems_now(app, row):
    """With what is published now, which is what a person of the staff decides with. The conversation goes on with what it began with."""
    return Systems(app.db, app.systems(row["company"]).company, row["space"])


def identified(row):
    return row["session"].get("kind", "customer") == "customer"


def contact(given):
    """The name and telephone to call. Nothing says whether they are of a customer: nobody looks."""
    name, phone = words(given, "name", 100), given.get("phone")
    good = isinstance(phone, str) and re.fullmatch(r"\+?[\d ().\-/]{6,25}", phone.strip()) and 6 <= len(re.sub(r"\D", "", phone)) <= 15 and hide(phone) == phone
    if not name or not good:
        raise ValueError("a name and a telephone are needed")
    return {"name": name, "phone": phone.strip()}


def team(company, market, department):
    """How a team is called in each language, and when there are people: now, and in the words of the card. Without a country, only if it is the same in all of them."""
    every = {company.group(m, "customer", "department")[department]["human_hours"] for m in ([market] if market else company.info["markets"]) if department in company.group(m, "customer", "department")}
    hours = every.pop() if len(every) == 1 else ""
    hours = "" if hours.startswith("[Missing") else hours      # nobody has said it yet
    return {"names": requests.names(company, department), "when": requests.when(company, department, market), "hours": hours, "all_day": hours.strip().lower() in ALL_DAY}


def open_page(app, given):
    """What the page needs before anybody writes. Without a customer, those there are to choose from: the sign-in is simulated."""
    names = {r["company"]: r["name"] for r in app.db.all("""select r.company, d.body->>'name' as name from release r
        join document d on d.release = r.id and d.name = 'company' where r.active and r.company not like '%%~check' order by r.company""")}
    folder = given.get("company") or next(iter(names), None)
    if folder not in names:
        return {"missing": "There is no such company" if names else "Nothing is loaded. Run: uv run python load.py"}
    systems = app.systems(folder)
    company, customers = systems.company, systems.customers()
    texts, markets = company.languages.get("interface_texts"), company.info["markets"]
    if not texts or not texts.keys() >= company.model["interface_texts"].keys() or not company.languages.get("action_texts") or not {"send_request", "complaint_looking"} <= texts.keys():
        return {"missing": "The published content is from before this page. Run: uv run python load.py"}
    result = {"company": folder, "name": names[folder], "customers": [{"id": k, "name": c["name"], "market": markets[c["market"]]["name"]} for k, c in customers.items()]}
    if given.get("as") in NOBODY:
        return visitors_page(company, result, given["as"])
    customer = customers.get(given.get("customer")) if isinstance(given.get("customer"), str) else None
    if not customer:
        return result
    market, urgent = markets[customer["market"]], teams(folder).get("urgent")
    first = market["languages"]
    return {**result, "customer": customer["name"], "main": market["main"], "countries": company.languages["markets"][customer["market"]], "complaints": complaints.of_customer(app.db, systems.space, given["customer"]),
            "languages": {"here": first, "others": sorted((x for x in company.languages["languages"] if x not in first), key=lambda x: texts["language_name"][x])},
            "texts": {k: v for k, v in texts.items() if k != "native_review"}, "urgent": urgent_team(company, customer["market"], urgent)}


def urgent_team(company, market, urgent):
    """The team of the theft button and, for whoever is not identified, what is asked and what to do now."""
    own = company.languages.get("urgent") or {}
    return {**team(company, market, urgent), "happening": own.get("happening"), "options": own.get("options", [])} if urgent else None


def visitors_page(company, page, kind):
    texts, urgent = company.languages["interface_texts"], teams(company.folder).get("urgent")
    if "visitor" not in company.model["assistants"]:
        return {"missing": "The published content is from before visitors could come in. Run: uv run python load.py"}
    return {**page, "as": kind, "main": company.model["knowledge_language"], "markets": {m: company.languages["markets"][m] for m in company.info["markets"]},
            "languages": {"here": [], "others": sorted(company.languages["languages"], key=lambda x: texts["language_name"][x])},
            "texts": {k: v for k, v in texts.items() if k != "native_review"}, "urgent": urgent_team(company, None, urgent)}


def begin(app, given):
    if given.get("as") in NOBODY:
        return {"id": start(app.systems(given.get("company")), kind=given["as"], language=language(given), speaks=given.get("speaks"))}
    return {"id": start(app.systems(given.get("company")), words(given, "customer", 200), language=language(given))}


def shown(app, row, r, written=None, text=None):
    """A turn, as the customer gets it. `written` and `text`: what they wrote and what was kept of it."""
    company, who = app.company(row["company"], row["release"]), "customer" if r["kind"] == "customer" else "visitor"
    pieces = company.pieces(r["market"], who, r["used"]) if r["reply"] else []
    topics = company.group(r["market"], who, "topic")
    return {"message": r["message"], "language": r["language"], "first": r["first"], "results": r["results"], "checking": r["checking"], "requests": r["requests"], "options": r["options"], "reply": r["reply"], "notices": r["notices"],
            "attended": attending.attended(app.db, row["id"]), "question": r["question"] and {k: r["question"][k] for k in ("kind", "text", "card")},
            "sources": pieces, "looked": [topics[t]["name"] for t in r["looked"] if t in topics] if r["reply"] and not pieces else [],
            **({"as": r["kind"], "market": r["market"], "contact": r["contact"]} if r["kind"] != "customer" else {}),
            **({"said": text} if text != written else {})}


def message(app, given):
    row, text = mine(app, given), words(given, "text", LONGEST)
    if not text:
        raise ValueError("nothing is written")
    # Written down first: if the model is down, whoever is called with the button still gets it
    app.db.run("update conversation set session = jsonb_set(session, '{last_words}', %s) where id = %s", as_jsonb(text), given["id"])
    attending.answered(systems_now(app, row), given["id"])
    with app.turn(given, language(given)) as chat:
        return shown(app, row, chat.send(text), given["text"].strip()[:LONGEST], text)


def country(app, given):
    """A visitor chooses the country, or another one."""
    row = mine(app, given)
    with app.turn(given, language(given)) as chat:
        return shown(app, row, chat.choose(given.get("market")))


def answer_question(app, given):
    row = mine(app, given)
    with app.turn(given, language(given)) as chat:
        return shown(app, row, chat.answer(given.get("yes") is True, given.get("failed") is True, given.get("silent") is True, given.get("change")))


def news(app, given):
    """What there is since the last time: how a change that nobody confirmed ended, and what the person who has the case has written or prepared. The page asks while something is being checked or somebody has the case."""
    row, on = mine(app, given), attending.attended(app.db, given["id"])      # asked first: what comes meanwhile is asked for again
    found = checking.news(app.db, given["id"], given.get("after"))
    of_person = attending.news(systems_now(app, row), row, given.get("after"))
    return {"news": sorted([*found["news"], *of_person], key=lambda x: x["id"]), "checking": found["checking"], "attended": on,
            "complaints": complaints.of_customer(app.db, row["space"], row["session"]["customer"]) if identified(row) else []}


def prepared(app, given):
    """The customer answers to an action that a person has prepared. No model takes part."""
    row, id, kind = mine(app, given), given.get("prepared"), given.get("kind")
    if not isinstance(id, int) or isinstance(id, bool) or kind not in ("verify", "confirm"):
        raise ValueError("it does not say which action")
    systems = systems_now(app, row)
    done = attending.answer(systems, row, id, given.get("yes") is True, given.get("failed") is True, given.get("silent") is True, kind)
    return {**done, "language": row["session"]["language"], "checking": systems.checking(given["id"])}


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
    done = to_a_person(app.db, given["id"], own, asked, given.get("unsure") is True, given.get("urgent") is True, app.company, chosen, given.get("manager") is True)
    if done["to"]:
        asks = {} if identified(row) or (done.get("request") or {}).get("sent") is False else {"contact": not systems_of(app, row).contact(given["id"])}
        return {"texts": done["texts"], "already": done["already"], "team": team(company, market, done["to"]), "request": done.get("request"), **asks}
    return {"teams": [{"id": k, "names": team(company, market, k)["names"]} for k in company.group(market, "customer" if identified(row) else "visitor", "department")], "unsure": bool(own.get("unsure"))}


def send(app, given):
    """The customer sends a request to a person, as they see it, or says in which language they want to go on."""
    row, id, note = mine(app, given), given.get("request"), given.get("text")
    if not isinstance(id, str):
        raise ValueError("it does not say which request")
    done = talk.send_request(app.db, given["id"], id, None if note is None else words(given, "text", LONGEST), given.get("answers"), app.company, language(given))
    company = app.company(row["company"], row["release"])
    return {"number": done["number"], "by": systems_now(app, row).answer_by(id) if done["number"] else None, "team": {"names": requests.names(company, done["to"])}, "contact": done["contact"], "attended": True}


def complaint(app, given):
    """What is proposed for a complaint, for the customer to write it as they want."""
    mine(app, given)
    return talk.complain(app.db, given["id"], None, app.company, language(given), LONGEST)


def complain(app, given):
    """The complaint, letter for letter. If something in it had to be hidden, nothing is sent: they see how it would be, and send it again."""
    row, text = mine(app, given), given.get("text")
    if not isinstance(text, str) or not text.strip() or len(text) > LONGEST or "\0" in text or any("\ud800" <= x <= "\udfff" for x in text):
        raise ValueError("there is nothing to complain about, or it is too long")
    if (seen := hide(text)) != text:
        return {"hidden": seen[:LONGEST]}
    return {**talk.complain(app.db, given["id"], text, app.company, language(given), answers=given.get("answers")), "checking": systems_of(app, row).checking(given["id"])}


def complaint_reply(app, given):
    """The customer answers what the desk has asked about one of their complaints. No model takes part."""
    row, text, number = mine(app, given), words(given, "text", LONGEST), given.get("number")
    if not identified(row) or not row["session"]["customer"] or not isinstance(number, str) or "\0" in number or not text:
        raise ValueError("it does not say which complaint, or nothing is written")
    if not complaints.reply(app.db, systems_now(app, row).company, row["space"], row["session"]["customer"], number, text):
        raise ValueError("that complaint does not wait for an answer")
    return {"complaints": complaints.of_customer(app.db, row["space"], row["session"]["customer"])}


def urgent(app, given):
    """Theft or fraud, from somebody who is not identified: what happened and where to call them. It works without a model."""
    row = mine(app, given)
    own, browser = teams(row["company"]).get("urgent"), given.get("browser")
    if not own or not isinstance(given.get("what"), str):
        raise ValueError("this is not a warning")
    company, market = app.company(row["company"], row["release"]), row["session"]["market"]
    browser = browser if isinstance(browser, str) and 0 < len(browser) <= 64 and "\0" not in browser else "unknown"       # those that do not say it count together
    done = talk.urgent(app.db, given["id"], own, given["what"], given.get("now") is True, contact(given), browser, app.company, language(given))
    if done:
        return {"texts": done["texts"], "already": done["already"], "team": team(company, market, done["to"]), "request": done.get("request")}
    number, texts = company.phone(market, own), company.languages["urgent"]
    return {"call": {x: texts["call_number"][x].replace("{number}", number) if number else texts["call"][x] for x in company.languages["languages"]}}


def leave_contact(app, given):
    """Where to call whoever is not identified, for a case that they already have."""
    row, where = mine(app, given), contact(given)
    if identified(row) or not systems_of(app, row).leave_contact(given["id"], where):
        raise ValueError("there is no case for it")
    return {}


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
        on conflict (conversation, message) where from_kind = 'customer' do update set kind = excluded.kind, note = excluded.note, at = now()""",
               row["company"], given["id"], number, kind, words({"note": given.get("note") or ""}, "note", NOTE), as_jsonb(cards), row["release"], reply.get("market") or row["session"]["market"], reply["language"])
    return {}


CALLS = {"open": open_page, "start": begin, "message": message, "answer": answer_question, "simpler": simpler, "news": news, "prepared": prepared, "person": person, "country": country, "send": send, "complaint": complaint, "complain": complain, "complaint_reply": complaint_reply, "urgent": urgent, "contact": leave_contact, "report": report}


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
