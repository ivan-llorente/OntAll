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
    where, holidays = zone(company.folder, market), Holidays(market)
    if not where:
        return {"open": None}
    today = now.astimezone(where).date()
    for n in range(AHEAD):
        day = today + datetime.timedelta(n)
        mine = [x for x in hours if check.DAYS[day.weekday()] in x["days"]]
        if any(not x.get("holidays") for x in mine) and not holidays.known(day):
            return {"open": None}
        spans = sorted((check.minutes(x["from"]), check.minutes(x["to"])) for x in mine if x.get("holidays") or day not in holidays)
        for begin, end in ((_moment(day, a, where), _moment(day, b, where)) for a, b in spans):
            if begin <= now < end:
                return {"open": True, "always": False, "until": end, "zone": where.key}
            if now < begin:
                return {"open": False, "always": False, "opens": begin, "days": n, "zone": where.key}
    return {"open": None}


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
