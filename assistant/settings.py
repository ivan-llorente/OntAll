"""The decisions that each company may change: how many people sign, how often a test is repeated, how long data are kept.
This is the only place with their starting values. The rest of the code asks for them with setting() each time it needs one."""
import copy
import dataclasses
import json

from .loading import FOLDER, check, read


@dataclasses.dataclass(frozen=True)
class Setting:
    name: str
    starts: object
    choices: list       # (value, how the screen calls it). Nothing else is valid
    says: str = ""
    used: bool = True   # whether something in the code asks for it. If not, the screen says "Not used yet"


def _numbers(*values, unit=""):
    return [(n, f"{n}{unit}") for n in values]


YES_NO = [(True, "Yes"), (False, "No")]
SIGNATURES = _numbers(1, 2, 3)
SETTINGS = {
    "signatures.content.low": Setting("Low risk change", 1, SIGNATURES, "A typo, the description of a topic"),
    "signatures.content.medium": Setting("Medium risk change", 1, SIGNATURES, "The meaning of an answer, a new article"),
    "signatures.content.high": Setting("High risk change", 1, SIGNATURES, "A figure, a deadline, a requirement"),
    "signatures.country": Setting("A country's own answer", 1, SIGNATURES, "Its market reviewer signs first"),
    "signatures.policy": Setting("Policies and actions", 1, SIGNATURES, "Risk and compliance signs first"),
    "signatures.autonomy": Setting("What the chat does by itself", 1, SIGNATURES, "The owner of the action signs first"),
    "tests.repeat_failure": Setting("Repetitions to look into a failure", 5, _numbers(3, 5, 10)),
    "tests.repeat_check": Setting("Repetitions before signing", 3, _numbers(1, 3, 5), "With all the questions"),
    "tests.critical_blocks": Setting("If a critical question gets worse", True, [(True, "It blocks"), (False, "It asks for a reason")], "Scams, life at risk, money and taxes"),
    "tests.hide_reserved": Setting("Reserved questions", True, [(True, "Hidden"), (False, "In view")], "Those that whoever writes does not see"),
    "rehearsal.starts": Setting("Invented customers try a draft", "itself", [("itself", "By themselves"), ("hand", "Only before signing"), ("never", "Never")], "Before it can be signed"),
    "rehearsal.rounds": Setting("Times that each invented customer asks", 3, _numbers(1, 3, 5), "One that fails once counts"),
    "rehearsal.cap": Setting("Limit of what they may cost", 25, [*((n, f"${n} for each draft") for n in (5, 10, 25, 50, 100)), ("none", "No limit")], "Over it, they do not start and the author is asked"),
    "review.high": Setting("Review a high risk piece after", 6, _numbers(3, 6, 12, unit=" months")),
    "review.medium": Setting("Review a medium risk one after", 12, _numbers(6, 12, 24, unit=" months")),
    "review.when_expired": Setting("When a high risk one expires", "stop", [("stop", "The chat stops using it"), ("warn", "It only warns")]),
    "unsourced_figure": Setting("A figure without a source raises the risk", "same sentence",
                                [("same sentence", "If that sentence changes"), ("always", "Always"), ("never", "Never")]),
    "disagree.ai": Setting("The AI looks for what does not agree", True, YES_NO, "While somebody writes an article. Figures are always compared"),
    "disagree.candidates": Setting("Pieces that it compares with", 10, _numbers(5, 10, 20), "The most alike, and as many of the same topic"),
    "disagree.within": Setting("Where it looks for what does not agree", "company", [("company", "In the whole company"), ("department", "Only in the department of the piece")], "Only what is said in the same country, in any case"),
    "policies.country_may_tighten": Setting("May a country make a common policy stricter?", True, YES_NO, "It can never relax it"),
    "due": Setting("Working days to sign", {"high": 1, "medium": 2, "low": 5},
                   [({"high": 1, "medium": 2, "low": 5}, "1, 2 and 5"), ({"high": 2, "medium": 5, "low": 10}, "2, 5 and 10")], "High, medium and low risk"),
    "trace.keep_values": Setting("Keep what was checked in each decision", True, YES_NO, "Apart from the customer's identity"),
    "trace.days": Setting("Days that it is kept", 90, _numbers(30, 90, 365), "Then it is deleted"),
}


def _written(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, default=str)


def same(a, b):
    """Whether they are the same value. As JSON writes it, because for Python 1, 1.0 and True are equal."""
    return _written(a) == _written(b)


def checked(key, value):
    """The value, if that setting may have it."""
    if key not in SETTINGS:
        raise ValueError(f"There is no setting {key}")
    choices = [_written(v) for v, _ in SETTINGS[key].choices]
    if _written(value) not in choices:
        raise ValueError(f"The setting {key} cannot be {_written(value)}. It can be: {'; '.join(choices)}")
    return value


def of_file(company):
    """The starting values that the company changes in knowledge/settings.yaml. Fails if one is not valid."""
    own = (check.read(FOLDER / "settings.yaml").get(company) or read(company, "settings", missing={}) or {}).get("settings") or {}
    try:
        if not isinstance(own, dict):
            raise ValueError("The settings go one on each line, as key: value")
        return {key: checked(key, value) for key, value in own.items()}
    except ValueError as error:
        raise ValueError(f"knowledge/settings.yaml, {company}: {error}") from None


def starting(company, key):
    """What the setting is worth until somebody changes it in the console."""
    if key not in SETTINGS:
        raise ValueError(f"There is no setting {key}")
    return of_file(company).get(key, copy.deepcopy(SETTINGS[key].starts))


def setting(db, company, key, at=None):
    """The value in force: the last one signed or, without any, the starting one. It is read each time, so a change counts at once.
    `at`: the one that was in force at that moment, for what goes on with the rule with which it began."""
    # A key is only in one pending request at a time, so the last request is also the last one signed
    row = db.one("""select h.after from setting_change h join setting_request r on r.id = h.request
                    where r.company = %s and h.key = %s and r.state = 'active' and (%s::timestamptz is null or r.signed_at <= %s)
                    order by r.id desc limit 1""", company, key, at, at)
    return checked(key, row["after"]) if row else starting(company, key)
