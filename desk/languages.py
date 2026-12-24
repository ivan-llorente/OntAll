"""What each word and each fixed text is: how to call it, where a customer meets it, which department looks after it, how risky it is to change it and what cannot be saved.
Everything comes from the company's cards and from the address of the text (assistant/texts.py)."""
import re

from assistant import texts
from assistant.knowledge import Company
from assistant.loading import FOLDER, check
from assistant.texts import CARD, KIND

from .errors import Mistake
from .people import listed

NAME = "Words and fixed texts"
LONGEST_WORD, MOST_WORDS, LONGEST_TEXT = 60, 30, 1000      # letters of a word, words of a concept in a language, letters of a text
APPROVED = {     # those that the program asks for by name. The rest belong to a rule that passes the case to a person
    "confirm": "Before an action that has no card of its own, to ask whether to go ahead", "verify": "When the identity has to be checked before an action", "handover": "When the conversation passes to a person",
    "offer_person": "When a rule offers a person", "expired": "When it would have to tell something that nobody has reviewed in time, and it passes to a person"}
PAGE = {     # where each group of the texts of the customer's page is seen
    "The heading of the customer's page and what is always there": "language_name hello assistant you contract write send writing failed language my_language close",
    "The customer's page, when somebody asks for a person": "person ask_person which_team not_sure already hours all_day theft theft_ask yes_now not_now",
    "The customer's page, to confirm an action or to check the identity": "confirm_yes confirm_no verify verify_yes verify_fail verify_silent cancel your_answer not_confirmed read_at",
    "Under each reply of the customer's page": "source looked_at original reviewed public_source simpler not_right what_wrong not_true no_answer not_clear note thanks",
    "The customer's page, to pass a request to a person": "by_person open_now opens local_time your_time how_write translated pass_on about you_want explained change send_request sent language_noted manager",
    "The customer's page, to make a complaint": "complain wants_answer complaint_review complaint_by complaint_no_date complaint_next complaint_until send_complaint complaint_number complaint_looking complaint_waiting complaint_answered copy copied",
    "The customer's page, when a person of the staff writes in it": "from_person auto_translated see_original prepared",
    "The customer's page, for whoever has not signed in or writes for another person": "not_signed_in sign_in which_country country on_behalf contact contact_name contact_phone contact_wrong contact_saved happening_now no what_happened hidden"}
PAGE = {name: where for where, names in PAGE.items() for name in names.split()}
GROUPS = {"approved_texts": "Said by code in the conversation", "interface_texts": "The customer's page", "urgent": "Theft or fraud, without signing in", "action_texts": "Actions",
          "departments": "Names of the departments", "markets": "Names of the countries"}


def spoken(name):
    return str(name).replace("_", " ").replace("-", " ")


def _capital(name):
    return spoken(name)[:1].upper() + spoken(name)[1:]


class Texts:
    """The words and the fixed texts of some documents and cards."""

    def __init__(self, documents, cards, company):
        self.languages, self.cards = documents["languages"], cards
        self.names, self.original = self.languages["languages"], documents["model"]["knowledge_language"]
        self.where, self.flat = texts.places(self.languages), texts.flat(self.languages)
        about = check.read(FOLDER / "settings.yaml").get(company) or {}
        first = next(iter(cards["department"]))
        self.about = {**about, "maintains": about["maintains"] if about.get("maintains") in cards["department"] else first}
        self.owners = {(kind, id): x["_dep"] for kind in ("concept", *texts.PIECES) for id, x in cards[kind].items()}
        # What is said when somebody may be in danger: the first words of an urgent rule
        self.rules = {f"approved_texts.{e['say_first']}": e for e in sorted(cards["escalation"].values(), key=lambda e: bool(e.get("urgent"))) if "say_first" in e}
        self.emergencies = {text for text, e in self.rules.items() if e.get("urgent")}

    def keys(self, address):
        """The parts of an address. One that is not there any more is taken apart as it is written."""
        return self.where.get(address) or tuple(address.split("."))

    def is_word(self, address):
        return self.keys(address)[0] == "words"

    def is_original(self, address):
        return not self.is_word(address) and self.keys(address)[-1] == self.original

    def is_emergency(self, address):
        return texts.split(address)[0] in self.emergencies

    def source(self, address):
        """The original of a text."""
        return self.flat.get(f"{texts.split(address)[0]}.{self.original}", "")

    def department(self, address):
        found = texts.department(self.keys(address), self.owners, self.about)
        return found if found in self.cards["department"] else self.about["maintains"]

    # ---- In words

    def _card(self, kind, id):
        card = self.cards[kind].get(id)
        return card["name"] if card else spoken(id)

    def _stopped(self, id):
        """The name of the piece that has a text prepared for when it is stopped."""
        card = next((self.cards[kind][id] for kind in texts.PIECES if id in self.cards[kind]), {})
        return card.get("name") or (card.get("questions") or [None])[0] or card.get("means") or spoken(id)

    def called(self, address):
        """The text, without its language."""
        section, *rest, _ = self.keys(address)
        if section == "words":
            return f"Words for «{self._card('concept', rest[0])}»"
        if section == "departments":
            return f"Department «{self._card('department', rest[0])}»"
        if section == "markets":
            return f"Country «{self.flat.get(f'markets.{rest[0]}.{self.original}', rest[0])}»"
        if section == "urgent" and rest[0] == "options":
            return f"{_capital(rest[1])}, {'what to do now' if rest[2] == 'advice' else rest[2]}"
        if section == "action_texts" and rest[0] == "actions":
            return f"{self._card('action', rest[1])}: {spoken(rest[2])}"
        if section == "action_texts" and rest[0] == "states":
            return f"{self._card('concept', rest[1])}: {spoken(rest[2])}"
        if section == "action_texts" and rest[0] == "lasts":
            return f"How long: {spoken(rest[1])}"
        if section == "approved_texts" and rest[0].startswith(texts.STOP):
            return f"If it is stopped: {self._stopped(rest[0].removeprefix(texts.STOP))}"
        return _capital(rest[-1])

    def named(self, address):
        language = self.keys(address)[-1]
        return f"{self.called(address)}, in {self.names.get(language, language)}"

    def seen(self, text):
        """Where somebody meets a text. `text`: its address without the language."""
        section, *rest, _ = self.keys(f"{text}.{self.original}")
        if section == "approved_texts":
            if rest[0].startswith(texts.STOP):
                return f"When this piece is stopped, as the case passes to its team: {self._stopped(rest[0].removeprefix(texts.STOP))}"
            return f"Before anything else, when this rule passes the case to a person: {self.rules[text]['name']}" if text in self.rules else APPROVED.get(rest[0], "In the conversation")
        if section == "interface_texts":
            return PAGE.get(rest[0], "The customer's page")
        if section == "urgent":
            return "The button of theft or fraud, for whoever has not signed in"
        if section == "action_texts":
            return {"fixed": "The card to confirm an action, and what is said of its result", "lasts": "The card to confirm an action: how long it lasts", "states": "The card to confirm an action: how something is now and how it will be"}.get(
                rest[0], f"The card to confirm the action «{self._card('action', rest[1])}», and its result" if len(rest) > 1 else "The card to confirm an action")
        return "When the conversation passes to that department" if section == "departments" else "The customer's page, wherever the country is named"

    def line(self, address, value=None):
        """The line of the map that the assistant reads about a concept, as it is or with other words in one language."""
        concept = self.keys(address)[1]
        by = self.languages["words"][concept]
        return Company.concept_line(concept, self.cards["concept"][concept], {**by, self.keys(address)[-1]: value} if value is not None else by)

    # ---- The risk, and which changes go together

    def risk(self, changes):
        """The reasons, [(level, text)], the most serious first."""
        found = []
        for address in changes:
            language = self.names.get(self.keys(address)[-1], self.keys(address)[-1])
            if self.is_word(address):
                found.append(("low", f"it changes the words that customers use in {language} for «{self._card('concept', self.keys(address)[1])}»"))
            elif self.is_emergency(address):
                found.append(("high", "it changes what is said in an emergency"))
            elif self.is_original(address):
                found.append(("high", f"it changes the original of «{self.called(address)}», from which the other languages are written"))
            else:
                found.append(("medium", f"it changes a fixed text in {language}"))
        return sorted(dict.fromkeys(found), key=lambda x: ["high", "medium", "low"].index(x[0]))

    def lot(self, address):
        """What goes in the same draft, because the same people sign it: the words of a department, its originals, or its texts in one language. Those of an emergency go apart."""
        language = self.keys(address)[-1]
        return self.department(address), "words" if self.is_word(address) else "emergency" if self.is_emergency(address) else "text", None if self.is_word(address) else language

    def title(self, address):
        department, what, language = self.lot(address)
        name = self.cards["department"][department]["name"]
        return f"Words of customers: {name}" if what == "words" else f"{'Emergency' if what == 'emergency' else 'Fixed'} texts in {self.names[language]}: {name}"

    def touched(self, changes):
        """As signing._touched says it of a card: what, department, countries and languages. A text belongs to a language, not to a country."""
        found = [(KIND, self.department(a), (), None if self.is_word(a) or self.is_emergency(a) or self.is_original(a) else self.keys(a)[-1]) for a in changes]
        return list(dict.fromkeys(found))

    # ---- What cannot be saved

    def wrong(self, address, value):
        """Why a value cannot be saved, or nothing."""
        if self.is_word(address):
            if not value:
                return "The assistant needs at least one word in each language."
            if len(value) > MOST_WORDS or any(len(w) > LONGEST_WORD for w in value):
                return f"At most {MOST_WORDS} words, of {LONGEST_WORD} letters each."
            return next((f"“{w}” cannot have a comma or a bracket: write each word by itself." for w in value if re.search(r"[,;{}\[\]<>`]", w)), None)
        if not value:
            return "It cannot be empty."
        if len(value) > LONGEST_TEXT:
            return f"That text is too long: {LONGEST_TEXT:,} letters at most."
        wanted = texts.blanks(self.source(address))      # those of the original do not change: code fills them in
        found, loose = texts.blanks(value), re.sub(texts.BLANK, "", value)
        lacks, more = [x for x in wanted if x not in found], [x for x in found if x not in wanted]
        if lacks:
            return f"It lacks {listed(['{' + x + '}' for x in lacks])}, which the program fills in."
        if more or "{" in loose or "}" in loose:
            return f"{listed(['{' + x + '}' for x in more])} is not one of its blanks." if more else "It has a loose { or }. They are only for the blanks."
        return None

    def also(self, address, value):
        """The words that other concepts have too, in any language, because the assistant reads them all together: [{"word", "in": names of concepts}]."""
        mine, found = self.keys(address)[1], []
        for word in value:
            others = [self._card("concept", c) for c, by in self.languages["words"].items() if c != mine and c in self.cards["concept"] and any(word.lower() == w.lower() for all_ in by.values() for w in all_)]
            found += [{"word": word, "in": others}] if others else []
        return found


def known(address, there):
    if not isinstance(address, str) or address not in there:
        raise Mistake("There is no such text in what customers get now.", "path")
    return address


__all__ = ["CARD", "KIND", "NAME", "Texts", "known"]
