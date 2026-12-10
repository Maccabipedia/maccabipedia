"""Which wiki template and parameters hold a game's video links, per sport.

The sports differ more than they look:

* Football keeps its video links in the Cargo table ``Games_Videos``; ``Football_Games``
  has no video columns at all.
* Basketball and volleyball keep theirs on their own game tables.

Every sport stores two full-game and two highlights parameters in Cargo. The basketball
and volleyball templates also accept a third and fourth slot of each kind for DISPLAY,
but pass only the first two to Cargo, so only those two are listed here: a link in slot
three would render on the page and be invisible to every Cargo-driven tool.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class SportTemplate:
    """The game template of one sport and the video parameters it stores in Cargo."""
    sport: str
    hebrew_name: str
    template_name: str
    page_prefix: str
    full_game_params: tuple[str, ...]
    highlights_params: tuple[str, ...]

    @property
    def video_params(self) -> tuple[str, ...]:
        return self.full_game_params + self.highlights_params


FOOTBALL = SportTemplate(
    sport="football",
    hebrew_name="כדורגל",
    template_name="קטלוג משחקים",
    page_prefix="משחק:",
    full_game_params=("משחק מלא", "משחק מלא2"),
    highlights_params=("תקציר וידאו", "תקציר וידאו2"),
)

BASKETBALL = SportTemplate(
    sport="basketball",
    hebrew_name="כדורסל",
    template_name="משחק כדורסל",
    page_prefix="כדורסל:",
    full_game_params=("משחק מלא", "משחק מלא2"),
    highlights_params=("תקציר וידאו", "תקציר וידאו2"),
)

VOLLEYBALL = SportTemplate(
    sport="volleyball",
    hebrew_name="כדורעף",
    template_name="משחק כדורעף",
    page_prefix="כדורעף:",
    full_game_params=("משחק מלא", "משחק מלא2"),
    highlights_params=("תקציר וידאו", "תקציר וידאו2"),
)

SPORT_TEMPLATES: dict[str, SportTemplate] = {
    FOOTBALL.sport: FOOTBALL,
    BASKETBALL.sport: BASKETBALL,
    VOLLEYBALL.sport: VOLLEYBALL,
}


def sport_for_page(page_name: str) -> str | None:
    """Which sport a game page belongs to, judged by its namespace prefix."""
    for sport_template in SPORT_TEMPLATES.values():
        if page_name.startswith(sport_template.page_prefix):
            return sport_template.sport
    return None
