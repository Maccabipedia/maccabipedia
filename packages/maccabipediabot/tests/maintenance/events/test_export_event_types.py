from pathlib import Path

import pytest

from maccabipediabot.maintenance.events.export_event_types import (
    END_MARKER,
    START_MARKER,
    TemplateShapeError,
    parse_event_rows,
    render_table,
    replace_between_markers,
)

# Source of תבנית:קטלוג משחקים/הזנת אירועי משחק לטבלת אירועי משחק, rev 204106.
TEMPLATE = (Path(__file__).parent / "fixtures" / "store_events_template.wiki").read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def parsed():
    rows, unknown_category = parse_event_rows(TEMPLATE)
    return {row.typed: row for row in rows}, unknown_category


@pytest.mark.parametrize("typed, event_type, sub_type", [
    ("גול-רגל", "3", "31"),
    ("גול-עצמי", "3", "33"),
    ("גול-חופשית", "3", "34"),        # fall-through key shares בעיטה חופשית's value
    ("גול-בעיטה חופשית", "3", "34"),
    ("גול-קרן", "3", "38"),
    ("בישול-נגיחה", "4", "47"),
    ("הרכב-שוער", "1", "111"),
    ("ספסל-שוער", "2", "211"),
    ("מחליף", "5", ""),
    ("כרטיס צהוב-ראשון", "7", "74"),
    ("כרטיס צהוב-שני", "7", "72"),
    ("כרטיס אדום", "7", "73"),         # subtype set directly, with no nested switch
    ("פנדל-החמצה", "8", "82"),
    ("קפטן", "9", ""),
    ("מבוטל-גול_עצמי", "13", "133"),
])
def test_accepted_strings(parsed, typed, event_type, sub_type):
    rows, _ = parsed
    assert (rows[typed].event_type, rows[typed].sub_type) == (event_type, sub_type)


def test_defaults(parsed):
    rows, unknown_category = parsed
    assert rows["גול"].sub_type == "30" and not rows["גול"].tracking_category
    assert rows["גול-<other>"].tracking_category == "שחקנים עם תיוג שער לא חוקי"
    assert rows["בישול-<other>"].tracking_category == "שחקנים עם תיוג בישול לא חוקי"
    assert rows["כרטיס צהוב / כרטיס צהוב-<other>"].sub_type == "71"
    assert rows["פנדל / פנדל-<other>"].sub_type == ""
    assert rows["הרכב / הרכב-<other>"].sub_type == ""
    assert unknown_category == "משחקים המכילים אירוע לא תקין"


def test_penalty_strings_store_a_second_event(parsed):
    rows, _ = parsed
    assert rows["גול-פנדל"].also_stores == "8 / 81"
    assert rows["בישול-סחיטת פנדל"].also_stores == "8 / 84"
    assert rows["גול-רגל"].also_stores == ""


def test_render_names_each_number(parsed):
    rows, unknown_category = parse_event_rows(TEMPLATE)
    table = render_table(rows, unknown_category, {"33": "גול עצמי", "type:5": "החליף"})
    assert "| `גול-עצמי` | 3 | 33 | גול עצמי |" in table
    assert "| `מחליף` | 5 | – | החליף |" in table
    assert table.startswith(START_MARKER) and table.endswith(END_MARKER)


@pytest.mark.parametrize("broken, message", [
    (TEMPLATE.replace("{{#בחר: {{#arrayindex: פירוק לתת אירוע|0}}", "{{#בחר: {{#arrayindex: X|0}}"),
     "main event switch not found"),
    (TEMPLATE.replace("{{#arrayindex: שכפול אירועים |2}}", "{{#arrayindex: X |2}}"),
     "duplicate-event switch not found"),
    (TEMPLATE.replace("|מחליף={{#vardefine: סוג אירוע", "|מחליף={{#vardefine: X"),
     "no event type set for 'מחליף'"),
    (TEMPLATE.replace("|עצמי={{#vardefine: תת אירוע", "|עצמי={{#vardefine: X"),
     "no subtype set for גול-עצמי"),
    (TEMPLATE.replace("|גול-פנדל={{#vardefine: סוג אירוע משוכפל", "|גול-פנדלX={{#vardefine: סוג אירוע משוכפל"),
     "match no accepted string"),
    (TEMPLATE.replace("[[קטגוריה: משחקים המכילים אירוע לא תקין", "[[X"),
     "no default tracking category"),
])
def test_refuses_a_changed_template(broken, message):
    assert broken != TEMPLATE
    with pytest.raises(TemplateShapeError, match=message):
        parse_event_rows(broken)


def test_replace_between_markers():
    doc = f"before\n{START_MARKER}\nold\n{END_MARKER}\nafter"
    assert replace_between_markers(doc, f"{START_MARKER}\nnew\n{END_MARKER}") == \
        f"before\n{START_MARKER}\nnew\n{END_MARKER}\nafter"
    with pytest.raises(ValueError, match="markers"):
        replace_between_markers("no markers here", "x")
