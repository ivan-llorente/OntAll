"""What the company asks of the work that is built: a demand, its versions, and whether it holds on a day. Only the rules: it knows neither the database nor the web."""
import dataclasses
import datetime

RECENT = datetime.timedelta(7)      # for how long the list says that a demand has changed


class Refused(ValueError):
    """What somebody wants to keep breaks a rule of the demands."""


@dataclasses.dataclass(frozen=True)
class Area:
    """Who answers for a demand. `ask`: the person to ask, or None if nobody has been named."""
    id: str
    name: str
    ask: str | None = None


@dataclasses.dataclass(frozen=True)
class Text:
    """What a demand says. `since`: the first day on which it applies."""
    title: str
    asks: str
    why: str
    applies_when: str
    since: datetime.date


@dataclasses.dataclass(frozen=True)
class Version:
    number: int
    text: Text
    written: datetime.date
    draft: bool = False
    approved_by: str | None = None
    approved: datetime.date | None = None


@dataclasses.dataclass(frozen=True)
class Demand:
    id: str
    area: Area
    versions: tuple[Version, ...] = ()      # in their order
    retired_on: datetime.date | None = None
    replaced_by: str | None = None

    @property
    def published(self):
        return [v for v in self.versions if not v.draft]

    def shown(self, day):
        """The version to read on a day: the last one that applies, or the first one to come if none does yet. None: there are only drafts, so for whoever reads there is no such demand."""
        began = [v for v in self.published if v.text.since <= day]
        return began[-1] if began else next(iter(self.published), None)

    def coming(self, day):
        """A later version that already has its day, while the one shown still applies."""
        now = self.shown(day)
        return next((v for v in self.published if now and v.number > now.number and v.text.since > day), None)

    def retired(self, day):
        return self.retired_on is not None and self.retired_on <= day

    def standing(self, day):
        """How it stands: "retired", "coming" (it has a day to begin) or "in_force". Whether somebody has approved it is another fact, and it is said apart."""
        return "retired" if self.retired(day) else "coming" if self.shown(day).text.since > day else "in_force"

    def changed(self, day):
        """The day on which what it says changed, if it was a few days ago. The first version is no change."""
        now = self.shown(day)
        on = max(now.text.since, now.written)
        return on if now is not self.published[0] and day - RECENT <= on <= day else None

    def rewritten(self, text, draft, day):
        """The version to keep when a file says this, or None if it says the same as before. What somebody has approved does not change from a file."""
        last = self.versions[-1] if self.versions else None
        if last and (last.text, last.draft) == (text, draft):
            return None
        if any(v.approved_by for v in self.versions):
            raise Refused(f"{self.id}: somebody has approved it, so a file cannot change it")
        number = 1 if not last else last.number if last.draft else last.number + 1      # a draft is written over. What is published stays
        return Version(number, text, day, draft)


def check(demands):
    """What is wrong in some demands that somebody wants to keep together."""
    every = {d.id: d for d in demands}
    for d in demands:
        if d.retired_on and not d.published:
            raise Refused(f"{d.id}: a draft cannot be retired")
        if d.replaced_by and (d.replaced_by == d.id or not d.retired_on):
            raise Refused(f"{d.id}: only a retired demand is replaced, and by another one")
        if d.replaced_by and not (d.replaced_by in every and every[d.replaced_by].published):
            raise Refused(f"{d.id}: {d.replaced_by}, which replaces it, is not a published demand")
