"""Finding a demand and reading it. What it needs from outside is in the two ports: where the demands are kept, and what looks for words in some texts."""
import dataclasses
import re
import unicodedata
from typing import Protocol

from .demand import Demand


class Demands(Protocol):
    def areas(self, company) -> list: """The areas of a company, in their order."""
    def all(self, company) -> list: """Its demands, in their order, with drafts."""


class Words(Protocol):
    def find(self, typed, texts) -> dict: """Of {id: [texts]}, those that have all the words typed, the best first: {id: [each text in pieces, where the odd ones are the words found]}."""
    def some(self, words, texts) -> list: """The ids of {id: [texts]} that have any of the words, first those that have more of them."""


@dataclasses.dataclass(frozen=True)
class Found:
    """A demand in a list. `title` and `where` in pieces, with the words found in the odd ones. `where`: another of its sentences, if the words are not in the title."""
    demand: Demand
    title: list
    where: list | None = None


@dataclasses.dataclass(frozen=True)
class Called:
    """A demand found by its name. `exactly`: what was typed is its whole name, or its id."""
    demand: Demand
    exactly: bool
    replaced_by: Demand | None = None


def plain(text):
    """The words of a name, to compare it with another: capitals, accents and signs do not count."""
    bare = "".join(c for c in unicodedata.normalize("NFD", text) if not unicodedata.combining(c))
    return re.findall(r"[^\W_]+", bare.casefold())


class Reading:
    def __init__(self, demands: Demands, words: Words):
        self.demands, self.words = demands, words

    def areas(self, company):
        return self.demands.areas(company)

    def readable(self, company, day):
        """Those that anybody may read: a demand of which there is only a draft is not one of them."""
        return [d for d in self.demands.all(company) if d.shown(day)]

    def list(self, company, day, typed=None):
        """All of them, or those that have the words typed, also the retired ones."""
        demands = self.readable(company, day)
        if not typed:
            return [Found(d, [d.shown(day).text.title]) for d in demands]
        found = self.words.find(typed, {d.id: self._texts(d, day) for d in demands})
        every = {d.id: d for d in demands}
        return [Found(every[id], title, None if len(title) > 1 else next((t for t in others[:-1] if len(t) > 1), None)) for id, (title, *others) in found.items()]

    def called(self, company, day, typed):
        """Those whose name or id has every word typed, or a longer one that begins like it. What a demand says does not count: that is `list`."""
        every, asked, found = {d.id: d for d in self.readable(company, day)}, plain(typed), []
        for d in every.values() if asked else ():
            names = [plain(d.shown(day).text.title), plain(d.id)]
            if all(any(word.startswith(w) for name in names for word in name) for w in asked):
                found.append(Called(d, asked in names, every.get(d.replaced_by)))
        return found

    def saying(self, company, day, words):
        """Those that say any of the words, in whatever sentence, for whoever looks for an answer and does not know how it is written."""
        every = {d.id: d for d in self.readable(company, day)}
        return [every[id] for id in self.words.some(words, {id: self._texts(d, day) for id, d in every.items()})]

    def one(self, company, id, day):
        """The demand and the one that replaces it, if there is one. (None, None): there is no such demand, or it is only a draft."""
        every = {d.id: d for d in self.readable(company, day)}
        demand = every.get(id)
        return demand, demand and every.get(demand.replaced_by)

    @staticmethod
    def _texts(demand, day):
        text = demand.shown(day).text
        return [text.title, text.asks, text.applies_when, text.why, demand.area.name]      # the area goes last: its name is already over the demand
