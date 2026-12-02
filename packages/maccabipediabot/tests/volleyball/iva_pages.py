"""Small HTML pages shaped like IVA DataProject's, for the parser tests.

Only the ids and nesting the parser relies on are kept; the real pages are ~2 MB each.
"""
from typing import Optional


def player_row(number: Optional[int], name: str, sets: list[str], points: str) -> tuple:
    return number, name, sets, points


def _row_html(row: tuple) -> str:
    number, name, sets, points = row
    cells = [f'<td><span id="PlayerNumber">{"" if number is None else number}</span></td>',
             f'<td><span id="PlayerName">{name}</span></td>']
    cells += [f'<td><span id="Set{i}">{value}</span></td>' for i, value in enumerate(sets, start=1)]
    cells.append(f'<td><span id="PointsTot">{points}</span></td>')
    return f'<tr class="rgRow">{"".join(cells)}</tr>'


def team_section(side: str, section: int, team: str, coach: Optional[str], rows: list[tuple]) -> str:
    prefix = "ctl00_Content_Main_ctl17_RP_MatchStats"
    coach_html = f'<span id="{prefix}_Coach_{side}_{section}">(Coach: {coach})</span>' if coach else ""
    totals = _row_html((None, "TOTALS", [], "99"))
    return (f'<div><span id="{prefix}_TeamName_{side}_{section}">{team}</span>{coach_html}'
            f'<table><tbody>{"".join(_row_html(r) for r in rows)}{totals}</tbody></table></div>')


def match_page(home: str, guest: str, sets: str, referees: str, sections: str = "",
               spectators: Optional[int] = None) -> str:
    spectators_html = (f'<span id="Content_Main_LBL_Spectators">(Spectators: {spectators})</span>'
                       if spectators is not None else "")
    return (f'<html><body>'
            f'<span id="Content_Main_LB_Referees">{referees}</span>{spectators_html}'
            f'<span id="Content_Main_LBL_HomeTeam">{home}</span>'
            f'<span id="Content_Main_LBL_GuestTeam">{guest}</span>'
            f'<span id="Content_Main_LB_SetsPartials">{sets}</span>'
            f'{sections}</body></html>')


def list_block(leg: int, index: int, match_id: int, when: str, home: str, guest: str,
               home_sets: str, guest_sets: str, venue: str) -> str:
    prefix = f"ctl00_Content_Main_RADLIST_Legs_ctrl{leg}_RADLIST_Matches_ctrl{index}"
    link = f"javascript:window.location='MatchStatistics.aspx?mID={match_id}&ID=50&CID=117&PID=60&type=LegList';"
    return (f'<input type="hidden" id="{prefix}_HF_WonSetHome" value="{home_sets}"/>'
            f'<input type="hidden" id="{prefix}_HF_WonSetGuest" value="{guest_sets}"/>'
            f'<input type="hidden" id="{prefix}_HF_MatchDatetime" value="{when}"/>'
            f'<div id="{prefix}_MatchRow"><span id="{prefix}_LB_Palasport">{venue}</span>'
            f'<p onclick="{link}"><span id="{prefix}_Label6">{home}</span></p>'
            f'<p onclick="{link}"><span id="{prefix}_Label7">{guest}</span></p></div>')
