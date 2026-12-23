"""What the customer sees when a person has to take something: what happens with it, when there are people, in which language and what is passed on.
Code writes it. What is not urgent waits until they press the button, and until then nobody of the staff sees it."""
from . import changes, hours

SOMEBODY = "translation"        # how the customer says that they keep their language


def number(id):
    """How a case is called for people. The program uses its whole id."""
    return id[:6].upper()


def names(company, department):
    return {x: company.department(department, x) for x in company.languages["languages"]}


def when(company, department, market, now=None):
    """Whether there are people, for the page: the moments as text."""
    found = hours.when(company, department, market, now or hours.clock())
    return {k: v.isoformat() if k in ("until", "opens") and v else v for k, v in found.items()}


def thing(company, systems, session, body):
    """What the request is about, as the customer calls it."""
    action = company.cards["action"].get((body["attempt"] or {}).get("action"))
    if not action or not body["target"] or not session.customer or session.kind != "customer":
        return ""
    found = systems.customer_things(session.customer).get(action["target"], {}).get(body["target"])
    words = changes.Words(company, session.language)
    called = changes.which(words, action, found) if found else ""
    return " · ".join(x for x in (words.concept(action["target"]), called) if x)


def card(company, systems, session, id, body, waiting):
    asks = isinstance(body["human_language"], list) and not body["language_chosen"]
    return {"id": id, "sent": not waiting, "number": None if waiting else number(id), "by": None if waiting else systems.answer_by(id), "names": names(company, body["department"]), "when": when(company, body["department"], session.market),
            "language": body["customer_language"], "languages": [SOMEBODY, *(x for x in body["human_language"] if x != SOMEBODY)] if asks else None,
            "about": {"thing": thing(company, systems, session, body), "wants": body["original_words"], "explained": body["explained"] or ""} if waiting else None}


def chosen(body, language):
    """The language that they picked, if it was one of those offered. It has to be said when the team does not speak theirs."""
    if not isinstance(body["human_language"], list):
        return None
    if not isinstance(language, str) or language not in body["human_language"]:
        raise ValueError("the language was not chosen")
    return language
