"""Finding a demand and reading it. What it needs from outside is in the two ports: where the demands are kept, and what looks for words in some texts."""
import dataclasses
from typing import Protocol

from .demand import Demand


class Demands(Protocol):
    def areas(self, company) -> list: """The areas of a company, in their order."""
    def all(self, company) -> list: """Its demands, in their order, with drafts."""


class Words(Protocol):
    def find(self, typed, texts) -> dict: """Of {id: [texts]}, those that have all the words typed, the best first: {id: [each text in pieces, where the odd ones are the words found]}."""


@dataclasses.dataclass(frozen=True)
class Found:
    """A demand in a list. `title` and `where` in pieces, with the words found in the odd ones. `where`: another of its sentences, if the words are not in the title."""
    demand: Demand
    title: list
    where: list | None = None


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

    def one(self, company, id, day):
        """The demand and the one that replaces it, if there is one. (None, None): there is no such demand, or it is only a draft."""
        every = {d.id: d for d in self.readable(company, day)}
        demand = every.get(id)
        return demand, demand and every.get(demand.replaced_by)

    @staticmethod
    def _texts(demand, day):
        text = demand.shown(day).text
        return [text.title, text.asks, text.applies_when, text.why, demand.area.name]      # the area goes last: its name is already over the demand
