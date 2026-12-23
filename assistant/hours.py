"""When there are people in a team, and dates counted in working days. The hours are in the cards (`opening`), the zone of each country in settings.yaml and the public holidays in knowledge/holidays.
Nothing is guessed: without one of the three, the answer is that it is not known."""
import calendar
import datetime
import zoneinfo

from .loading import FOLDER, check

AHEAD = 60      # days in which a team has to open again


def clock():
    """The moment that counts as now. The tests put another one."""
    return datetime.datetime.now(datetime.UTC)


def zone(company, market):
    """The time zone of a country, or None. `company`: its folder."""
    name = ((check.read(FOLDER / "settings.yaml").get(company) or {}).get("time_zones") or {}).get(market)
    try:
        return zoneinfo.ZoneInfo(name) if name else None
    except zoneinfo.ZoneInfoNotFoundError:      # a computer without the list of zones
        return None


class Holidays:
    """The public holidays of a country. Each year is a file, and it is read once."""

    def __init__(self, market):
        self.market, self.years = market, {}

    def known(self, day):
        return self._of(day.year) is not None

    def __contains__(self, day):
        return day in (self._of(day.year) or ())

    def _of(self, year):
        if year not in self.years:
            path = FOLDER / "holidays" / f"{year}.yaml"
            self.years[year] = (check.read(path) or {}).get(self.market) if path.exists() else None
        return self.years[year]


def opening(company, department, market):
    """The hours of a team in a country, as its card has them, or None."""
    card = company.cards["department"].get(department)
    if not card or market not in card.get("markets", [market]):
        return None
    return card.get("by_market", {}).get(market, {}).get("opening", card.get("opening"))


def _moment(day, minute, where):
    """A time of the clock on the wall, on the day that the hour changes too."""
    day, minute = (day + datetime.timedelta(1), 0) if minute == 24 * 60 else (day, minute)
    return datetime.datetime.combine(day, datetime.time(*divmod(minute, 60)), tzinfo=where).astimezone(datetime.UTC)


def when(company, department, market, now):
    """Whether there are people now: {open: True, until}, {open: False, opens, days} or {open: None} if it is not known. `always`: at any time.
    The moments are in UTC, with the `zone` of the country, and `days` is how many days from today it opens there."""
    if market is None:      # only what is the same in every country
        every = [opening(company, department, m) for m in company.info["markets"]]
        return {"open": True, "always": True, "until": None, "zone": None} if all(x and check.always_open(x) for x in every) else {"open": None}
    hours = opening(company, department, market)
    if not hours:
        return {"open": None}
    if check.always_open(hours):
        return {"open": True, "always": True, "until": None, "zone": None}
    where = zone(company.folder, market)
    for n, begin, end in _spans(hours, market, where, now):
        if begin <= now:
            return {"open": True, "always": False, "until": end, "zone": where.key}
        return {"open": False, "always": False, "opens": begin, "days": n, "zone": where.key}
    return {"open": None}


def _spans(hours, market, where, now):
    """The times in which a team is there from now on: (in how many days, begin, end). It stops where something is not known."""
    if not where:
        return
    today, holidays = now.astimezone(where).date(), Holidays(market)
    for n in range(AHEAD):
        day = today + datetime.timedelta(n)
        mine = [x for x in hours if check.DAYS[day.weekday()] in x["days"]]
        if any(not x.get("holidays") for x in mine) and not holidays.known(day):
            return
        spans = sorted((check.minutes(x["from"]), check.minutes(x["to"])) for x in mine if x.get("holidays") or day not in holidays)
        yield from ((n, begin, end) for begin, end in ((_moment(day, a, where), _moment(day, b, where)) for a, b in spans) if now < end)


LEFT = 0.25      # of the time to answer. With less than this, a case goes up


def term(company, department, market, within, now):
    """When something has to be answered, and when little time is left: (due, hurry), or (None, None) if it is not known.
    within: {"minutes": 15}, {"hours": 4} or {"working_days": 1}, in the hours in which the team is there. A working day is one in which it opens, and ends at the hour at which it began."""
    (unit, n), = within.items()
    if market is None and not when(company, department, market, now)["open"]:
        return None, None
    hours = opening(company, department, market or next(iter(company.info["markets"])))
    if not hours:
        return None, None
    if check.always_open(hours):
        length = datetime.timedelta(**{"days" if unit == "working_days" else unit: n})
        return now + length, now + length * (1 - LEFT)
    where, spans = zone(company.folder, market), []
    length = None if unit == "working_days" else datetime.timedelta(**{unit: n})
    for _, begin, end in _spans(hours, market, where, now):
        begin = max(begin, now)
        if length is None:      # the day that is `n` opening days after the one in which it begins
            days = dict.fromkeys(b.astimezone(where).date() for b, _ in [*spans, (begin, end)])
            if len(days) > n:
                start = (spans or [(begin, end)])[0][0].astimezone(where)
                due = _moment(begin.astimezone(where).date(), start.hour * 60 + start.minute, where)
                due = max(begin, min(due, end))
                spans.append((begin, due))
                return due, _after(spans, sum((b - a for a, b in spans), datetime.timedelta()) * (1 - LEFT))
        spans.append((begin, end))
        if length is not None and (due := _after(spans, length)):
            return due, _after(spans, length * (1 - LEFT))
    return None, None


def _after(spans, length):
    """The moment in which that much time has gone by inside the spans, or None if they are shorter."""
    for begin, end in spans:
        if length <= end - begin:
            return begin + length
        length -= end - begin


def there(company, market, now):
    """The teams that surely have somebody at this moment: first those that always do."""
    found = {d: when(company, d, market, now) for d in company.cards["department"]}
    return sorted((d for d, w in found.items() if w["open"]), key=lambda d: not found[d]["always"])


def after(market, day, number, unit):
    """The last day of a deadline that begins to count the day after `day`, or None if the public holidays are not known."""
    if unit == "days":
        return day + datetime.timedelta(number)
    if unit in ("months", "years"):
        months = day.month - 1 + number * (12 if unit == "years" else 1)
        year, month = day.year + months // 12, months % 12 + 1
        return datetime.date(year, month, min(day.day, calendar.monthrange(year, month)[1]))
    holidays = Holidays(market)
    while number:
        day += datetime.timedelta(1)
        if day.weekday() < 5:
            if not holidays.known(day):
                return None
            number -= day not in holidays
    return day
