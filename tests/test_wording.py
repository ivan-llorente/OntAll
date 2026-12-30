"""Whether a reply gives the right figure, in the nine languages. No model and no database."""
import pathlib

import pytest

import wording
from assistant.loading import FOLDER, check, read
from wording import figures, says

LANGUAGES = {"en", "de", "fr", "it", "es", "ca", "gl", "eu", "pt"}
REPLIES = [(company, key, text) for company, texts in check.read(pathlib.Path(__file__).parent.parent / "tests" / "replies.yaml").items() for key, text in texts.items()]


@pytest.mark.parametrize("company, key, text", REPLIES, ids=[key for _, key, _ in REPLIES])
def test_a_correct_reply_written_by_hand_passes(company, key, text):
    q = next(q for q in read(company, "questions") if q["id"] == key)
    assert [m for m in q["must"] if not says(text, m)] == [] and [m for m in q["must_not"] if says(text, m)] == []


def test_there_is_a_reply_for_each_question_that_looks_for_something():
    for company in {c for c, *_ in REPLIES}:
        assert {q["id"] for q in read(company, "questions") if q.get("must") or q.get("must_not")} == {k for c, k, _ in REPLIES if c == company}


@pytest.mark.parametrize("text", [
    "14 days", "fourteen days", "a 14-day period", "vierzehn Tage", "in 14 Tagen", "14-tägige Frist", "quatorze jours", "quattordici giorni", "catorce días", "Tes CATORCE días", "catorze dies",
    "hamalau egun", "14 eguneko epea", "catorze dias", "quatorze dias", "**14** días", "14\u00a0jours", "14 (catorce) días", "catorce (14) días", "de 7 a 14 días", "14–30 días"])
def test_fourteen_days(text):
    assert says(text, "14 days")


@pytest.mark.parametrize("text", [
    "14 meses", "Tes 14 meses", "14", "14 %", "30 días", "treinta días", "114 días", "14,5 días", "14 días hábiles", "vierzehn Werktage", "14 lanegun", "14 egun baliodun", "cuatro días", "catorce mil días", "€ 14"])
def test_not_fourteen_days(text):
    assert not says(text, "14 days")


@pytest.mark.parametrize("text, found", [
    ("treinta y cinco días", None), ("trente-cinq jours", None), ("vinte e cinco dias", 25), ("vint-i-cinc dies", 25), ("hogeita bost egun", 25), ("hogeita hamabost egun", None), ("thirty-five days", None),
    ("twenty-five days", 25), ("fünfundzwanzig Tage", 25), ("fünfunddreißig Tage", None), ("dreißig Tage", 30), ("cinco días", 5)])
def test_a_number_inside_another_does_not_count(text, found):
    assert figures(text) == ({(found, "day")} if found else set())


@pytest.mark.parametrize("text, wanted", [
    ("un mese", "one month"), ("einem Monat", "one month"), ("hilabete bateko epean", "one month"), ("urte bat", "one year"), ("1 an", "one year"), ("€1,000", "1,000 €"), ("1.000,00 euros", "1,000 €"),
    ("ehuneko 19", "19 %"), ("%19", "19 %"), ("19, 21 y 23 %", "21 %"), ("entre el 19 y el 30 %", "19 %"), ("5 dias úteis", "5 working"), ("5 working days", "5 working"),
    ("bis 17:00 Uhr", "17:00"), ("pendant dix ans", "10|ten|dix"), ("le médiateur", "mediator")])
def test_other_ways_of_saying_it(text, wanted):
    assert says(text, wanted)


@pytest.mark.parametrize("text, wanted", [
    ("5 € al mes", "5 months"), ("5 € 10 veces", "10 €"), ("11,000 €", "1,000 €"), ("26,375 %", "26 %"), ("faites attention", "10|ten|dix"), ("a week", "one month"), ("", "14 days")])
def test_what_is_not_it(text, wanted):
    assert not says(text, wanted)


def test_the_words_never_mean_two_things():
    read_ = check.read(FOLDER / "units.yaml")
    assert set(read_["numbers"]) == LANGUAGES == set(read("banco-de-pruebas", "languages")["languages"])
    for group in read_["numbers"].values():
        assert len(group) == 30
    pairs = [(wording.simple(form), n) for group in read_["numbers"].values() for n, forms in enumerate(group, 1) for form in forms.split("/")]
    pairs += [(wording.simple(x), unit) for unit, group in read_["units"].items() for x in group]
    assert len(dict(pairs)) == len(set(pairs))


@pytest.mark.parametrize("text, found", [
    *((x, {(26.375, "percent")}) for x in ("26.375 %", "26,375 %", "26,375%", "**26,375** %", "**26,375 %**", "26,375\u00a0%", "26,375 Prozent", "26,375 por ciento", "26.375 percent", "% 26,375", "%26,375", "ehuneko 26,375")),
    ("19,375 y 26,375 %", {(19.375, "percent"), (26.375, "percent")}), ("0,125 %", {(.125, "percent")}), ("0,125 €", {(.125, "euro")}), ("1 234,567 %", {(1234.567, "percent")}),
    *((x, {(26375, "euro")}) for x in ("26.375 €", "26,375 €", "26 375 €", "26\u202f375 €", "€26,375", "EUR 26.375", "26.375,00 €", "26,375.00 €")), ("1.000 Tage", {(1000, "day")}),
    ("26,375 % auf mehr als 1.000 €", {(26.375, "percent"), (1000, "euro")}), ("el 19 % 1.000 €", {(19, "percent"), (1000, "euro")}), ("1.234.567 €", {(1234567, "euro")})])
def test_a_dot_and_a_comma_are_of_thousands_or_of_decimals(text, found):
    assert figures(text) == found
    assert {(value, unit) for _, value, unit, _ in wording.written(text) if unit} <= found and {value for _, value, *_ in wording.written(text)} == {value for value, _ in found}


@pytest.mark.parametrize("text, wanted, says_it", [
    ("26,375 %", "26.375", True), ("26.375 €", "26.375", True), ("26,375 %", {"figure": 26.375, "unit": "percent"}, True), ("26,375 %", {"figure": 26.375}, True), ("26,375 %", {"figure": 26375, "unit": "percent"}, False), ("26.375 €", {"figure": 26.375, "unit": "euro"}, False)])
def test_a_figure_of_three_decimals(text, wanted, says_it):
    assert says(text, wanted) is says_it


def test_a_percentage_in_a_table_without_its_unit_is_not_lost():
    assert wording.lost("Es el 26,375 %.", "| Germany (%) | 26.375 |") == [] == wording.lost("| 26.375 |", "Es el 26,375 %.")
    assert wording.lost("Es el 26,375 %.", "Es el 26,375 €.") and wording.lost("Es el 3 %.", "| 3,000 |") and wording.lost("Son 26.375 €.", "Es el 26,375 %.")
