from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


@dataclass
class VolleyballGame:
    date: datetime
    fixture: str
    opponent: str
    home_game: bool
    competition: str
    season: str
    stadium: Optional[str] = None
    maccabi_result: Optional[int] = None
    opponent_result: Optional[int] = None
    # From the box score (iva_dataproject.py), when there is one. Empty means unknown.
    maccabi_coach: str = ''
    opponent_coach: str = ''
    referee: str = ''
    referee_helpers: str = ''
    crowd: Optional[int] = None
    set_scores: list[tuple[int, int]] = field(default_factory=list)  # (maccabi, opponent) per set
    maccabi_players: list[str] = field(default_factory=list)  # wiki entries: name::number::points[::לא-שיחק]
    opponent_players: list[str] = field(default_factory=list)

    @property
    def home_team(self):
        if self.home_game:
            return 'מכבי תל אביב'

        return self.opponent

    @property
    def away_team(self):
        if self.home_game:
            return self.opponent

        return 'מכבי תל אביב'

    @property
    def home_away(self) -> str:
        return 'בית' if self.home_game else 'חוץ'
