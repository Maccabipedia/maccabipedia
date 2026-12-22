import pytest

from maccabipediabot.maintenance.sources.names import same_number, same_person


@pytest.mark.parametrize("theirs, ours", [
    ("מישאלוף", "משה מישאלוב"), ("ל. ז'אן", "ליאור ג'אן"), ("ס. אבו-סיים", "סאלם אבו סיאם"), ("מ'במבה", "אמיל אמבמבה"),
    ("גיורגי שמיטרדזה", "גיורגי דמיטרדזה"), ("ד. יווריץ'", "דראגוסלב יבריץ'"), ("ייני", "שרן ייני"), ("א. נימני", "אבי נמני"),
])
def test_same_person(theirs, ours):
    assert same_person(theirs, ours)


@pytest.mark.parametrize("theirs, ours", [
    ("לירן כהן", "תמיר כהן"), ("ת. כהן", "לירן כהן"), ("אבי סטרול", "אורן זיתוני"), ("", "אבי נמני"), ("בנטו", "ברוך דגו"),
])
def test_other_person(theirs, ours):
    assert not same_person(theirs, ours)


@pytest.mark.parametrize("theirs, ours, same", [
    ("16,500", "16472", True), ("16,472", "16472", True), ("10,000", "12500", False), ("9,000", "13,000", False),
    ("16,471", "16472", False), ("", "5", False),
])
def test_same_number(theirs, ours, same):
    assert same_number(theirs, ours) is same
