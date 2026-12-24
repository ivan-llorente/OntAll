"""Counting working days, and saying a day to a person."""
import datetime


def later(day, n):
    """That many working days after a day. Without holidays: each country has its own, and nobody has written them."""
    while n:
        day += datetime.timedelta(1)
        n -= day.weekday() < 5
    return day


def in_words(day, today):
    far = (day - today).days
    return "today" if not far else "tomorrow" if far == 1 else f"{day.day} {day:%B}" + (f" {day.year}" if day.year != today.year else "")
