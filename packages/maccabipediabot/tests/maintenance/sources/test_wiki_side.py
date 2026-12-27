"""The wiki side of the source checker: what counts as already there, missing or different."""
import pytest

from maccabipediabot.maintenance.sources import wiki_side as tool

BEITAR = 'משחק:30-01-2005 מכבי תל אביב נגד בית"ר ירושלים - ליגת העל'
FOOTBALL = """{{קטלוג משחקים
|תאריך המשחק=30-01-2005
|שעת המשחק=
|תוצאת משחק מכבי=1
|תוצאת משחק יריבה=0
|שופט ראשי=מאיר לוי
|כמות קהל=13,000
|תקציר וידאו=https://www.youtube.com/watch?v=FLsSQB6_vk8
|כתבה1=[https://web.archive.org/web/20050209231347/http://www.hamaccabi.com:80/sikor.asp?ID=1261 סיקור המשחק]
|אירועי שחקנים=
גל ניר::אין-מספר::הרכב-שוער::0::מכבי
,סאלם אבו סיאם::אין-מספר::הרכב::0::מכבי
,ליאור ג'אן::אין-מספר::הרכב::0::מכבי

,אורן זיתוני::אין-מספר::כרטיס צהוב::0::מכבי
,תמיר כהן::אין-מספר::כרטיס צהוב::33::מכבי
,ברוך דגו::אין-מספר::מוחלף::0::מכבי
,יקיר שינה::אין-מספר::מחליף::0::מכבי
,אנדראס פרוחננקובס::אין-מספר::גול-רגל::29::מכבי
}}"""
BASKET = "כדורסל:01-11-1968 מכבי תל אביב נגד הפועל ירושלים - הליגה הלאומית"
BASKETBALL = """{{משחק כדורסל
|נקודות מכבי חצי1=52
|נקודות מכבי חצי2=46
|נקודות יריבה חצי1=23
|נקודות יריבה חצי2=39
|תוצאת משחק מכבי=98
|תוצאת משחק יריבה=62
|שחקנים מכבי={{אירועי שחקן סל |שם=אלי קורן |נק=60}}, {{אירועי שחקן סל |שם=חיים שטרקמן |נק=38}}
|שחקנים יריבה={{אירועי שחקן סל |שם=איציק נוימן |נק=62}}
}}"""
LINK = "https://web.archive.org/web/2006/http://hamaccabi.com/sikor.asp?ID=9"


def field(name, value, claim="", title=BEITAR, text=FOOTBALL):
    finding = {"kind": "field", "game_page": title, "field": name, "site_value": value, "wiki_value": claim}
    return finding, tool.compare(finding, tool.Page(title, text))


@pytest.mark.parametrize("name, value, status", [
    ("card", "אורן זיתוני - צהוב", tool.ALREADY),
    ("card", "א. זיתוני", tool.ALREADY),
    ("card", "פבריציו בנטו - צהוב", tool.MISSING),
    ("card", "לירן כהן - צהוב", tool.CANNOT_TELL),  # another Cohen has the card
    ("card", "אורן זיתוני - אדום", tool.DIFFERS),
    ("scorer", "פרוחננקובס - דקה 29", tool.ALREADY),
    ("goal minute", "פרוחננקובס - 30", tool.ALREADY),  # one off is skipped
    ("goal minute", "פרוחננקובס - 32", tool.DIFFERS),
    ("substitution", "שינה / דגו", tool.ALREADY),
    ("substitution", "שינה / דגו - 91", tool.PARTLY),
    ("substitution", "שינה / זיתוני", tool.DIFFERS),
    ("substitution", "יקיר שינה-ברוך דגו", tool.ALREADY),
    ("substitution", "דגו -> שינה", tool.ALREADY),
    ("lineup", "ג. ניר, ס. אבו-סיאם, ל. ז'אן", tool.ALREADY),
    ("lineup", "ג. ניר, ט. בן חיים", tool.DIFFERS),
    ("Crowd", "13,000", tool.ALREADY),
    ("Crowd", "12,900", tool.ALREADY),  # rounded
    ("Crowd", "9,000", tool.DIFFERS),
    ("Hour", "20:40", tool.MISSING),
    ("Refs", "מאיר לוי", tool.ALREADY),
    ("Refs", "אסף קינן", tool.DIFFERS),
    ("date", "2005-01-30", tool.ALREADY),
    ("date", "31/01/2005", tool.DIFFERS),
    ("card", "אורן זיתוני, יקיר שינה - צהוב", tool.DIFFERS),  # the second name counts too
    ("card", "אייל כהן - צהוב", tool.CANNOT_TELL),  # the page has another Cohen
    ("goal minute", "פרוחננקובס 29, 30", tool.DIFFERS),  # two goals, the page has one
    ("card", "Oren Zitoni", tool.CANNOT_TELL),
    ("whole page", "two games", tool.CANNOT_TELL),
])
def test_football_field(name, value, status):
    assert field(name, value)[1].status == status


def test_a_false_the_wiki_lacks_it_claim_on_a_page_with_a_quote_is_flagged():
    finding, verdict = field("card", "אורן זיתוני - צהוב", claim="0 cards on wiki")
    assert tool.claim_is_false(finding, verdict)
    finding, verdict = field("Hour", "20:40", claim="—")
    assert not tool.claim_is_false(finding, verdict)


@pytest.mark.parametrize("value, status, says", [
    ("98:62", tool.ALREADY, ""),
    ("98:63", tool.DIFFERS, "add up to the page's score"),
    ("62:98", tool.CANNOT_TELL, "other way round"),
    ("98", tool.CANNOT_TELL, "not one score"),
])
def test_score(value, status, says):
    verdict = field("score", value, title=BASKET, text=BASKETBALL)[1]
    assert verdict.status == status and says in verdict.why


def test_a_score_the_page_itself_contradicts_is_not_called_settled():
    text = BASKETBALL.replace("חצי2=39", "חצי2=40")
    assert "do not settle" in field("score", "98:63", title=BASKET, text=text)[1].why


@pytest.mark.parametrize("url, status", [
    ("http://hamaccabi.com/sikor.asp?ID=1261", tool.ALREADY),
    ("https://web.archive.org/web/2011/http://www.hamaccabi.com/sikor.asp?ID=1261", tool.ALREADY),
    (LINK, tool.DIFFERS),  # a second article from one site
    ("https://www.one.co.il/1", tool.MISSING),
])
def test_article_link(url, status):
    finding = {"kind": "article_link", "game_page": BEITAR, "wikitext": f"|כתבהN=[{url} סיקור]"}
    assert tool.compare(finding, tool.Page(BEITAR, FOOTBALL)).status == status


def test_no_page_is_never_missing():
    assert tool.compare({"kind": "field", "field": "Crowd", "site_value": "1"}, None).status == tool.NO_PAGE


def test_page_sources_are_its_clips_videos_and_articles():
    page = tool.Page(BEITAR, FOOTBALL, clips=["קובץ:clip.jpg"])
    assert [s[:20] for s in page.sources()] == ["קובץ:clip.jpg", "https://www.youtube.", "https://web.archive."]


def test_missing_game_is_looked_for_a_day_away_too(monkeypatch):
    found = {"30-01-2005": [BEITAR]}
    monkeypatch.setattr(tool, "_games_on", lambda sport, day: found.get(f"{day:%d-%m-%Y}", []))
    game = {"sport": "כדורגל", "opponent": 'בית"ר ירושלים'}
    assert tool.missing_game({**game, "date": "2005-01-30"}).status == tool.ALREADY
    assert tool.missing_game({**game, "date": "2005-01-31"}).status == tool.CANNOT_TELL
    assert tool.missing_game({**game, "date": "2005-01-30", "opponent": "הפועל חיפה"}).status == tool.CANNOT_TELL
    assert tool.missing_game({**game, "date": "2005-02-05"}).status == tool.MISSING
    assert tool.missing_game({**game, "date": "January 2005"}).status == tool.CANNOT_TELL


def test_new_source():
    listed = "* [https://web.archive.org/web/2005/http://www.hamaccabi.com/ המכבי]\n* [https://www.youtube.com/@one ONE]"
    assert tool.new_source({"url": "http://hamaccabi.com"}, listed).status == tool.ALREADY
    assert tool.new_source({"url": "https://youtube.com/@two"}, listed).status == tool.CANNOT_TELL
    assert tool.new_source({"url": "https://new.example"}, listed).status == tool.MISSING


@pytest.mark.parametrize("value, main, assistants, status, now", [
    ("אסף קינן", "מאיר לוי", "אסף קינן, דן כץ", tool.DIFFERS, "מאיר לוי"),
    ("מאיר לוי, דן כץ", "מאיר לוי", "אסף קינן, דן כץ", tool.ALREADY, "מאיר לוי"),
    ("מאיר לוי, רן שור", "מאיר לוי", "אסף קינן", tool.DIFFERS, "מאיר לוי"),
    ("מאיר לוי", "", "אסף קינן", tool.MISSING, ""),
])
def test_the_main_referee_is_not_an_assistant(value, main, assistants, status, now):
    text = FOOTBALL.replace("|שופט ראשי=מאיר לוי", f"|שופט ראשי={main}\n|עוזרי שופט={assistants}")
    verdict = field("Refs", value, text=text)[1]
    assert (verdict.status, verdict.wiki_now) == (status, now)


def test_a_page_with_an_unknown_template_is_not_an_empty_page():
    assert field("Crowd", "5,000", text="{{תבנית אחרת|כמות קהל=7000}}")[1].status == tool.CANNOT_TELL


TWO = FOOTBALL.replace("כרטיס צהוב::0", "כרטיס צהוב::10").replace("}}", ",ברוך דגו::1::כרטיס אדום::70::מכבי\n,ברוך דגו::1::גול-רגל::60::מכבי\n}}")


@pytest.mark.parametrize("name, value, status", [
    ("scorer", "פרוחננקובס 60, ברוך דגו 29", tool.CANNOT_TELL),  # the page has them the other way round
    ("card", "אורן זיתוני אדום, ברוך דגו צהוב", tool.CANNOT_TELL),
    ("card", "אורן זיתוני, ברוך דגו - אדום", tool.DIFFERS),
    ("scorer", "פרוחננקובס, ברוך דגו", tool.ALREADY),
])
def test_one_player_does_not_answer_for_another(name, value, status):
    assert field(name, value, text=TWO)[1].status == status


def test_both_players_of_a_change_have_its_minute():
    text = FOOTBALL.replace("מוחלף::0", "מוחלף::75").replace("מחליף::0", "מחליף::88")
    assert field("substitution", "שינה / דגו - 88", text=text)[1].status == tool.DIFFERS


@pytest.mark.parametrize("value, as_is", [("מאיר לוי", True), ("רן ויסמן", False), ("לוי וכץ", False), ("מאיר לוי ודן כץ", False), ("מאיר לוי, דן כץ", False)])
def test_only_one_name_goes_in_the_main_referee_field(value, as_is):
    assert bool(tool.template_field({"field": "Refs", "site_value": value})) is as_is


@pytest.mark.parametrize("value", ["רן ויסמן, דן כץ", "רן ויסמן ודן כץ", "רן ויסמן"])
def test_a_surname_that_starts_with_vav_is_one_name(value):
    text = FOOTBALL.replace("|שופט ראשי=מאיר לוי", "|שופט ראשי=רן ויסמן\n|עוזרי שופט=דן כץ")
    assert field("Refs", value, text=text)[1].status == tool.ALREADY


def test_a_book_in_a_slot_takes_it():
    slots = "".join(f"|כתבה{n}=[https://site{n}.co/a כתבה]\n" for n in range(1, 10)) + "|כתבה10=ספר (ספר), עמ' 5\n"
    page = tool.Page("משחק:x", "{{קטלוג משחקים\n" + slots + "}}")
    assert (len(page.articles()), page.slots_taken()) == (9, 10)
    verdict = tool._article({"wikitext": "[https://new.co/a כתבה]"}, page)
    assert verdict.status == tool.DIFFERS and "slots are taken" in verdict.why
