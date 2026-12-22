from pathlib import Path

import pytest

from maccabipediabot.common.maccabistats_player_event import (
    maccabistats_events_to_maccabipedia_events,
    maccabistats_sub_events_to_maccabipedia_events,
)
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
    ("מחליף / מחליף-<other>", "5", ""),
    ("כרטיס צהוב-ראשון", "7", "74"),
    ("כרטיס צהוב-שני", "7", "72"),
    ("כרטיס אדום / כרטיס אדום-<other>", "7", "73"),  # subtype set directly, with no nested switch
    ("פנדל-החמצה", "8", "82"),
    ("קפטן / קפטן-<other>", "9", ""),
    ("נבדל / נבדל-<other>", "20", ""),
    ("הכרעה-החטאה", "12", "122"),
    ("גול-חזה", "3", "39"),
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


def test_render_table():
    table = render_table(*parse_event_rows(TEMPLATE))
    assert "| `גול-עצמי` | 3 | 33 |  |" in table
    assert "| `גול-פנדל` | 3 | 35 | also stores a second event, 8 / 81 |" in table
    assert "| `מחליף` / `מחליף-<other>` | 5 | – |  |" in table
    assert "| `גול-<other>` | 3 | 30 | **invalid**, page lands in `קטגוריה:שחקנים עם תיוג שער לא חוקי` |" in table
    assert table.startswith(START_MARKER) and table.endswith(END_MARKER)


@pytest.mark.parametrize("broken, message", [
    (TEMPLATE.replace("{{#בחר: {{#arrayindex: פירוק לתת אירוע|0}}", "{{#בחר: {{#arrayindex: X|0}}"),
     "no switch on .*פירוק לתת אירוע"),
    (TEMPLATE.replace("{{#arrayindex: שכפול אירועים |2}}", "{{#arrayindex: X |2}}"),
     "no switch on .*שכפול אירועים"),
    (TEMPLATE.replace("|מחליף={{#vardefine: סוג אירוע", "|מחליף={{#vardefine: X"),
     "מחליף does not set סוג אירוע"),
    (TEMPLATE.replace("|עצמי={{#vardefine: תת אירוע", "|עצמי={{#vardefine: X"),
     "גול-עצמי does not set תת אירוע"),
    (TEMPLATE.replace("|גול-פנדל={{#vardefine: סוג אירוע משוכפל", "|גול-פנדלX={{#vardefine: סוג אירוע משוכפל"),
     "גול-פנדל: the second-event trigger"),
    (TEMPLATE.replace("|גול-פנדל={{#vardefine", "|X={{#vardefine: סוג אירוע משוכפל |8}}{{#vardefine: תת אירוע משוכפל |81}}\n|גול-פנדל={{#vardefine"),
     "match no accepted string"),
    (TEMPLATE.replace("[[קטגוריה: משחקים המכילים אירוע לא תקין", "[[X"),
     "no default tracking category"),
    (TEMPLATE.replace("|קפטן={{#vardefine: סוג אירוע {{#var: לולאת הזנת אירועים}} |9}}",
                      "|קפטן={{#vardefine: סוג אירוע {{#var: לולאת הזנת אירועים}} |X}}"),
     "not a number"),
    (TEMPLATE.replace("|111}}\n                }}", "|111}} |X }}"),
     "not a plain"),
    (TEMPLATE.replace("|133}}\n                }}", "|133}}\n |X }}"),
     "no value after them"),
    (TEMPLATE.replace('{{#שווה: {{#arrayindex: פירוק לתת אירוע |1}} |שוער',
                      '{{#ifeq: {{#arrayindex: פירוק לתת אירוע |1}} |שוער', 1),
     'unknown functions.*#ifeq'),
    (TEMPLATE.replace('|#ברירת מחדל={{#vardefine: תת אירוע {{#var: לולאת הזנת אירועים}} |30}}',
                      '|#default={{#vardefine: תת אירוע {{#var: לולאת הזנת אירועים}} |30}}', 1),
     'unknown special switch keys'),
    (TEMPLATE.replace('|חזה={{#vardefine: תת אירוע {{#var: לולאת הזנת אירועים}} |39}}',
                      '|חזה={{#vardefine: תת אירוע {{#var: לולאת הזנת אירועים}} |39}}[[קטגוריה: X]]', 1),
     'גול-חזה sets a tracking category'),
    (TEMPLATE.replace('|נבדל={{#vardefine: סוג אירוע {{#var: לולאת הזנת אירועים}} |20}}',
                      '|נבדל={{#vardefine: סוג אירוע {{#var: לולאת הזנת אירועים}} |20}}[[קטגוריה: X]]', 1),
     'נבדל sets a tracking category'),
    (TEMPLATE.replace('{{#תנאי: {{#arrayindex: פירוק לתת אירוע |1}}| [[קטגוריה: שחקנים עם תיוג שער לא חוקי|{{#var: מפתח מיון}}]] }}',
                      '[[קטגוריה: שחקנים עם תיוג שער לא חוקי|{{#var: מפתח מיון}}]]', 1),
     'not limited to a typed subtype'),
    (TEMPLATE.replace('|פנדל={{#vardefine: סוג אירוע {{#var: לולאת הזנת אירועים}} |8}}',
                      '|פנדל={{#vardefine: סוג אירוע {{#var: לולאת הזנת אירועים}} |8}}{{#vardefine: תת אירוע {{#var: לולאת הזנת אירועים}} |80}}', 1),
     'פנדל sets a subtype outside'),
    (TEMPLATE.replace('{{#vardefine: תת אירוע {{#var: לולאת הזנת אירועים}} |35}}{{#arraydefine: שכפול אירועים |{{#arrayprint: אירוע מוזן}} }}',
                      '{{#vardefine: תת אירוע {{#var: לולאת הזנת אירועים}} |35}}', 1),
     'גול-פנדל: the second-event trigger'),
    (TEMPLATE.replace('|נגיחה={{#vardefine: תת אירוע {{#var: לולאת הזנת אירועים}} |32}}',
                      '|רגל={{#vardefine: תת אירוע {{#var: לולאת הזנת אירועים}} |32}}', 1),
     'appears twice'),
], ids=["main switch gone", "second-event switch gone", "no event type", "no subtype", "second-event key renamed", "second-event key unknown",
        "no default category", "type not a number", "if-equal with an else", "key with no value",
        "english ifeq", "english default", "category on a subtype", "category on a main type",
        "unconditional category", "subtype before the switch", "second-event trigger gone", "duplicate key"])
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


def test_wiki_accepts_every_string_the_bot_writes():
    rows, _ = parse_event_rows(TEMPLATE)
    accepted = {typed for row in rows if not row.tracking_category for typed in row.typed.split(" / ")}
    written = set(maccabistats_events_to_maccabipedia_events.values())
    written |= {f"גול-{sub}" for sub in maccabistats_sub_events_to_maccabipedia_events.values() if sub}
    assert written - accepted == set()
