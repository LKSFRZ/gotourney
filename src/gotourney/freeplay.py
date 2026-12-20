"""Free play: players pair themselves and play as many games as they like.

The record is ``games.csv``: one row per game, in the order the games started. Results are entered
like in a round file (an ``x`` in White win / Draw / Black win; ``x!`` / ``!`` for forfeits); a game
without a result is still running. ``looking.csv`` lists the players who have asked the director for
a game.

Rounds are not stored but made from the games (``derive_rounds``): each game goes into the round
after the latest round of either player. So every player has at most one game per round, the games
of a player keep their order, and the rest of the program (TGoR, standings, wall list, .h9) works
on these rounds exactly as in the round format.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from pathlib import Path

from .models import Game, ResultError
from .rounds import BLACK_STONE, MARKS, WHITE_STONE, RoundGames, _int, parse_marks
from .table import TableError, number, read_table, require_columns, write_table

GAMES_FILE = "games.csv"
LOOKING_FILE = "looking.csv"

COLUMNS = ["Game", "Started", "Round", "White ID", "White TGoR", "White", "White win", "Draw",
           "Black win", "Black", "Black TGoR", "Black ID", "Handicap", "Komi"]
REQUIRED = ["White ID", "Black ID", "White win", "Draw", "Black win"]
LOOKING_COLUMNS = ["ID", "Name", "Since"]


@dataclass
class FreeGame:
    number: int                    # game number: the order in which the games started
    started: str                   # "2027-01-08 14:05" (as entered; for reading only)
    game: Game                     # board = game number


@dataclass
class GameLog:
    games: list[FreeGame]
    path: Path
    missing_handicap: set[int] = field(default_factory=set)    # game numbers with an empty cell
    missing_komi: set[int] = field(default_factory=set)

    @property
    def running(self) -> list[FreeGame]:
        return [g for g in self.games if g.game.result is None]


def games_file(directory: Path) -> Path:
    return Path(directory) / GAMES_FILE


def load_games(directory: Path, default_komi: float = 6.5) -> GameLog:
    """Read games.csv (an empty log if there is none yet)."""
    path = games_file(directory)
    if not path.exists():
        return GameLog([], path)
    sheet = read_table(path)
    require_columns(sheet, path, REQUIRED)
    games: list[FreeGame] = []
    missing_h: set[int] = set()
    missing_k: set[int] = set()
    errors: list[str] = []
    seen: dict[int, int] = {}
    for row in sheet.rows:
        where = f"{path.name}, row {row.line}"
        try:
            white = _int(row.text("White ID"), "White ID", where)
            black = _int(row.text("Black ID"), "Black ID", where)
            if white is None and black is None:
                continue                      # e.g. a row with only notes
            if white is None or black is None:
                raise TableError(f"{where}: give the IDs of both players (White ID and Black ID)")
            if white == black:
                raise TableError(f"{where}: player {white} cannot play against themselves")
            handicap = _int(row.text("Handicap"), "Handicap", where)
            if handicap is not None and not 0 <= handicap <= 9:
                raise TableError(f"{where}: handicap must be between 0 and 9")
            komi_text = row.text("Komi")
            try:
                komi = number(komi_text) if komi_text else None
            except ValueError:
                raise TableError(f"{where}: komi {komi_text!r} is not a number") from None
            try:
                result = parse_marks(row.get("White win"), row.get("Draw"), row.get("Black win"))
            except ResultError as e:
                raise TableError(f"{where}: {e}") from None
            no = _int(row.text("Game"), "Game", where)
            if no is not None:
                if no < 1:
                    raise TableError(f"{where}: game number must be at least 1")
                if no in seen:
                    raise TableError(f"{where}: game {no} is already in row {seen[no]}")
                seen[no] = row.line
            games.append(FreeGame(no or 0, row.text("Started"), Game(
                board=0, white=white, black=black, handicap=handicap or 0,
                komi=komi if komi is not None else default_komi, result=result, finalized=True)))
            if handicap is None:
                missing_h.add(id(games[-1]))
            if komi is None:
                missing_k.add(id(games[-1]))
        except TableError as e:
            errors.append(str(e))
    if errors:
        raise TableError("\n".join(errors))
    # rows without a game number (typed by hand) come after the numbered games, in the order of the rows
    numbered = sorted((g for g in games if g.number), key=lambda g: g.number)
    unnumbered = [g for g in games if not g.number]
    n = max((g.number for g in numbered), default=0)
    for g in unnumbered:
        n += 1
        g.number = n
    ordered = numbered + unnumbered
    for g in ordered:
        g.game.board = g.number
    return GameLog(ordered, path, {g.number for g in ordered if id(g) in missing_h},
                   {g.number for g in ordered if id(g) in missing_k})


def save_games(directory: Path, games: list[FreeGame], labels: dict[int, str],
               ratings: dict[int, dict[int, float]] | None = None) -> Path:
    """Write games.csv. ``labels`` = player ID -> 'rank name'; ``ratings`` = game number ->
    {player ID: TGoR at the start of the game} (for reading only)."""
    path = games_file(directory)
    rounds = round_numbers(games)
    rows = []
    for fg in games:
        g = fg.game
        w_mark, d_mark, b_mark = MARKS[g.result] if g.result else ("", "", "")
        tgor = (ratings or {}).get(fg.number, {})
        rows.append([
            fg.number, fg.started, rounds[fg.number],
            g.white, round(tgor[g.white]) if g.white in tgor else None, f"{WHITE_STONE} {labels.get(g.white, '?')}",
            w_mark, d_mark, b_mark,
            f"{BLACK_STONE} {labels.get(g.black, '?')}", round(tgor[g.black]) if g.black in tgor else None, g.black,
            g.handicap, g.komi,
        ])
    write_table(path, COLUMNS, rows)
    return path


def round_numbers(games: list[FreeGame]) -> dict[int, int]:
    """Game number -> round: the round after the latest round of either player."""
    last: dict[int, int] = {}
    result = {}
    for fg in games:
        g = fg.game
        r = max(last.get(g.white, 0), last.get(g.black, 0)) + 1
        last[g.white] = last[g.black] = r
        result[fg.number] = r
    return result


def derive_rounds(log: GameLog) -> dict[int, RoundGames]:
    """The rounds made from the games (see the module docstring)."""
    numbers = round_numbers(log.games)
    rounds: dict[int, RoundGames] = {}
    for fg in log.games:
        r = numbers[fg.number]
        rg = rounds.setdefault(r, RoundGames(r, [], log.path))
        rg.games.append(fg.game)
    return rounds


def now_text() -> str:
    return dt.datetime.now().strftime("%Y-%m-%d %H:%M")


# ---------------------------------------------------------------- players looking for a game

@dataclass
class Looking:
    player: int
    since: str


def looking_file(directory: Path) -> Path:
    return Path(directory) / LOOKING_FILE


def load_looking(directory: Path) -> list[Looking]:
    """The players who asked the director for a game, in the order they came."""
    path = looking_file(directory)
    if not path.exists():
        return []
    sheet = read_table(path)
    require_columns(sheet, path, ["ID"])
    result, seen, errors = [], set(), []
    for row in sheet.rows:
        where = f"{path.name}, row {row.line}"
        try:
            pid = _int(row.text("ID"), "ID", where)
        except TableError as e:
            errors.append(str(e))
            continue
        if pid is None or pid in seen:
            continue
        seen.add(pid)
        result.append(Looking(pid, row.text("Since")))
    if errors:
        raise TableError("\n".join(errors))
    return result


def save_looking(directory: Path, looking: list[Looking], labels: dict[int, str]) -> Path:
    path = looking_file(directory)
    write_table(path, LOOKING_COLUMNS, [[x.player, labels.get(x.player, "?"), x.since] for x in looking])
    return path

