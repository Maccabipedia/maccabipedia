"""Parse the IVA's DataProject site (iva-web.dataproject.com) — the official box scores.

The site is English-only. It has two pages we read:

- ``CompetitionMatches.aspx?ID=<competition>&PID=<phase>`` — every match of the competition,
  each in a block whose element ids share a ``RADLIST_Legs_ctrlX_RADLIST_Matches_ctrlY``
  prefix, linking to its ``MatchStatistics.aspx?mID=<match id>``.
- ``MatchStatistics.aspx?mID=<match id>&...`` — set scores, referees, and per team the coach
  and a box score. The box score repeats: section ``_0`` is the whole match, ``_1``..``_5`` one
  set each. Its rows carry bare, repeated ids (``PlayerName``, ``Set1``...), so rows are tied to
  their team by document order, after the ``TeamName_<Home|Guest>_<section>`` header.

Names come in IVA's ``SURNAME Given`` form; translating them is the caller's job.
"""
import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

import requests
from bs4 import BeautifulSoup

BASE_URL = "https://iva-web.dataproject.com"

_MATCH_BLOCK_RE = re.compile(r"(RADLIST_Legs_ctrl\d+_RADLIST_Matches_ctrl\d+)_(\w+)$")
_MATCH_ID_RE = re.compile(r"mID=(\d+)")
_TEAM_HEADER_RE = re.compile(r"RP_MatchStats_TeamName_(Home|Guest)_(\d+)$")
_COACH_RE = re.compile(r"RP_MatchStats_Coach_(Home|Guest)_(\d+)$")
_LIBERO_SUFFIX = " (L)"
_WHOLE_MATCH_SECTION = "0"


@dataclass
class IvaMatchSummary:
    """One row of the competition's match list."""
    match_id: int
    date: datetime
    home_team: str
    guest_team: str
    home_sets: Optional[int]
    guest_sets: Optional[int]
    venue: str

    @property
    def is_played(self) -> bool:
        return bool(self.home_sets or self.guest_sets)

    def statistics_url(self, competition_id: int, phase_id: int) -> str:
        return (f"{BASE_URL}/MatchStatistics.aspx?mID={self.match_id}"
                f"&ID={competition_id}&PID={phase_id}&type=LegList")


@dataclass
class IvaPlayer:
    number: Optional[int]
    name: str  # as IVA writes it: "SURNAME Given", libero marker removed
    is_libero: bool
    played: bool  # took the court in at least one set
    points: Optional[int]  # IVA's total points; None when IVA shows "-"


@dataclass
class IvaTeamBox:
    team: str
    coach: Optional[str] = None
    players: list[IvaPlayer] = field(default_factory=list)


@dataclass
class IvaMatch:
    home: IvaTeamBox
    guest: IvaTeamBox
    set_scores: list[tuple[int, int]]  # (home, guest) per set played
    referees: list[str]  # first referee first
    spectators: Optional[int] = None

    @property
    def has_box_score(self) -> bool:
        return bool(self.home.players or self.guest.players)


def _int_or_none(text: str) -> Optional[int]:
    text = text.strip()
    return int(text) if text.isdigit() else None


def parse_competition_matches(html: str) -> list[IvaMatchSummary]:
    soup = BeautifulSoup(html, "lxml")
    blocks: dict[str, dict[str, str]] = {}
    for element in soup.find_all(id=True):
        match = _MATCH_BLOCK_RE.search(element["id"])
        if not match:
            continue
        key, field_name = match.groups()
        fields = blocks.setdefault(key, {})
        value = element.get("value", "") if element.name == "input" else element.get_text(" ", strip=True)
        if value and field_name not in fields:
            fields[field_name] = value
        if "mID" not in fields:
            for clickable in [element, *element.find_all(onclick=True)]:
                match_id = _MATCH_ID_RE.search(str(clickable.get("onclick", "")))
                if match_id:
                    fields["mID"] = match_id.group(1)
                    break

    summaries = []
    for fields in blocks.values():
        if "mID" not in fields or "HF_MatchDatetime" not in fields:
            continue
        summaries.append(IvaMatchSummary(
            match_id=int(fields["mID"]),
            date=datetime.strptime(fields["HF_MatchDatetime"], "%d/%m/%Y - %H:%M"),
            # The small-screen labels are always there; the wide ones change id with styling
            home_team=fields["Label6"],
            guest_team=fields["Label7"],
            home_sets=_int_or_none(fields.get("HF_WonSetHome", "")),
            guest_sets=_int_or_none(fields.get("HF_WonSetGuest", "")),
            venue=fields.get("LB_Palasport", ""),
        ))
    return sorted(summaries, key=lambda s: s.date)


def _parse_player_row(row) -> Optional[IvaPlayer]:
    def cell(cell_id: str) -> str:
        span = row.find(id=cell_id)
        return span.get_text(" ", strip=True) if span else ""

    raw_name = cell("PlayerName")
    if not raw_name or raw_name == "TOTALS":
        return None
    is_libero = raw_name.endswith(_LIBERO_SUFFIX)
    name = raw_name[:-len(_LIBERO_SUFFIX)] if is_libero else raw_name
    played = any(cell(f"Set{n}") for n in range(1, 6))
    return IvaPlayer(number=_int_or_none(cell("PlayerNumber")), name=name.strip(),
                     is_libero=is_libero, played=played, points=_int_or_none(cell("PointsTot")))


def _parse_set_scores(soup) -> list[tuple[int, int]]:
    partials = soup.find(id="Content_Main_LB_SetsPartials")
    if partials is None:
        raise ValueError("Match page has no set scores (Content_Main_LB_SetsPartials)")
    scores = []
    for pair in partials.get_text(" ", strip=True).split():
        home, guest = pair.split("/")
        scores.append((int(home), int(guest)))
    return scores


def _parse_referees(soup) -> list[str]:
    referees = soup.find(id="Content_Main_LB_Referees")
    if referees is None:
        return []
    return [name.strip() for name in referees.get_text(" ", strip=True).split(" - ") if name.strip()]


def parse_match_statistics(html: str) -> IvaMatch:
    soup = BeautifulSoup(html, "lxml")
    teams: dict[str, IvaTeamBox] = {}
    current: Optional[IvaTeamBox] = None  # the whole-match team whose rows we are reading

    for element in soup.find_all(["span", "tr"]):
        element_id = element.get("id", "")
        header = _TEAM_HEADER_RE.search(element_id)
        if header:
            side, section = header.groups()
            if section == _WHOLE_MATCH_SECTION:
                current = teams.setdefault(side, IvaTeamBox(team=element.get_text(strip=True)))
            else:
                current = None
            continue
        coach = _COACH_RE.search(element_id)
        if coach and coach.group(2) == _WHOLE_MATCH_SECTION:
            text = element.get_text(strip=True)
            teams[coach.group(1)].coach = text.removeprefix("(Coach:").removesuffix(")").strip() or None
            continue
        if current is not None and element.name == "tr" and element.find(id="PlayerName"):
            player = _parse_player_row(element)
            if player:
                current.players.append(player)

    # Some matches never get a box score uploaded: the page then has only the header
    for side in ("Home", "Guest"):
        if side not in teams:
            name = soup.find(id=f"Content_Main_LBL_{side}Team")
            if name is None:
                raise ValueError(f"Match page has no {side} team name")
            teams[side] = IvaTeamBox(team=name.get_text(strip=True))

    return IvaMatch(home=teams["Home"], guest=teams["Guest"],
                    set_scores=_parse_set_scores(soup), referees=_parse_referees(soup),
                    spectators=_parse_spectators(soup))


def is_maccabi_tel_aviv(iva_team_name: str) -> bool:
    """IVA adds the sponsor ("Maccabi Yeadim Tel Aviv"), so match on what outlives it."""
    return iva_team_name.startswith("Maccabi") and "Tel Aviv" in iva_team_name


def fetch_html(url: str) -> str:
    response = requests.get(url, timeout=120, headers={"User-Agent": "Mozilla/5.0"})
    if response.status_code != 200 or "text/html" not in response.headers.get("Content-Type", ""):
        raise RuntimeError(f"IVA DataProject returned {response.status_code} "
                           f"({response.headers.get('Content-Type')}) for {url}: {response.text[:300]}")
    return response.text


def fetch_competition_matches(competition_id: int, phase_id: int) -> list[IvaMatchSummary]:
    return parse_competition_matches(
        fetch_html(f"{BASE_URL}/CompetitionMatches.aspx?ID={competition_id}&PID={phase_id}"))


def fetch_match(summary: IvaMatchSummary, competition_id: int, phase_id: int) -> IvaMatch:
    return parse_match_statistics(fetch_html(summary.statistics_url(competition_id, phase_id)))


def _parse_spectators(soup) -> Optional[int]:
    spectators = soup.find(id="Content_Main_LBL_Spectators")
    if spectators is None:
        return None
    digits = re.search(r"\d+", spectators.get_text())
    return int(digits.group()) if digits else None
