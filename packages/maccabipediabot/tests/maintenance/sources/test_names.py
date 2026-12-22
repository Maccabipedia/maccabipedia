import pytest

from maccabipediabot.maintenance.sources.names import day_in, maybe_same_person, same_number, same_person, unescape_entities


@pytest.mark.parametrize("theirs, ours", [
    ("מישאלוף", "משה מישאלוב"), ("ל. ז'אן", "ליאור ג'אן"), ("ס. אבו-סיים", "סאלם אבו סיאם"), ("מ'במבה", "אמיל אמבמבה"),
    ("גיורגי שמיטרדזה", "גיורגי דמיטרדזה"), ("ד. יווריץ'", "דראגוסלב יבריץ'"), ("ייני", "שרן ייני"), ("א. נימני", "אבי נמני"),
    ("סהר", "בן סהר"), ("ב. סהר", "בן סהר"), ("ט. בן חיים", "טל בן חיים"), ("בן חיים", "טל בן-חיים"),
])
def test_same_person(theirs, ours):
    assert same_person(theirs, ours)


@pytest.mark.parametrize("theirs, ours", [
    ("לירן כהן", "תמיר כהן"), ("ת. כהן", "לירן כהן"), ("אבי סטרול", "אורן זיתוני"), ("", "אבי נמני"), ("אבי כהן", "אלי כהן"), ("יוסי כהן", "יעקב כהן"), ("לוי", "אלי ביטון"), ("א. לוי", "אלי ביטון"), ("בנטו", "ברוך דגו"),
    ("א. לוי", "אבי לוין"), ("אבי לוי", "אבי לוין"), ("אבי כהן", "אביב כהן"), ("בן סהר", "טל בן חיים"),
])
def test_other_person(theirs, ours):
    assert not same_person(theirs, ours)


@pytest.mark.parametrize("theirs, ours, same", [
    ("16,500", "16472", True), ("16,472", "16472", True), ("10,000", "12500", False), ("9,000", "13,000", False),
    ("16,471", "16472", False), ("", "5", False),
])
def test_same_number(theirs, ours, same):
    assert same_number(theirs, ours) is same


def test_a_shared_name_that_is_not_proof_is_left_to_a_person():
    assert maybe_same_person("מושיקו מישאלוף", "משה מישאלוב") and not same_person("מושיקו מישאלוף", "משה מישאלוב")
    assert not maybe_same_person("בנטו", "ברוך דגו")


def test_entities_go_and_addresses_stay():
    assert unescape_entities("בית&quot;ר &#039;") == "בית\"ר '"
    assert unescape_entities("a?id=1&section=2&current=3&region=4") == "a?id=1&section=2&current=3&region=4"


def test_a_day_that_is_not_a_date():
    assert day_in("1968-00-00") is None and day_in("30.1.2005") == day_in("2005-01-30")


@pytest.mark.parametrize("theirs, ours", [("א. לוי", "אבי לוין"), ("אבי כהן", "אביב כהן")])
def test_a_near_match_of_a_short_name_is_left_to_a_person(theirs, ours):
    assert maybe_same_person(theirs, ours)
