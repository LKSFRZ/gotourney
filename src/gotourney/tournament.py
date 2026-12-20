"""The state of a tournament, computed from players.csv and all round files."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from .config import Config, load_config
from .models import Game, Player
from .table import TableError
from .players import load_players, starting_rating
from .rating import RatedGame, expected_score, rate_round
from .rounds import RoundGames, load_round, round_file


class TournamentError(Exception):
    pass


@dataclass
class PlayedGame:
    """One game from the point of view of one player."""

    round: int
    board: int
    opponent: int
    colour: str               # "w" or "b"
    handicap: int
    score: float | None       # 1, 0.5, 0; None = forfeit or no result yet
    forfeit: bool
    has_result: bool

    @property
    def counts_as_played(self) -> bool:
        """Was the game actually played (and rated)?"""
        return self.has_result and not self.forfeit


@dataclass
class Tournament:
    directory: Path
    cfg: Config
    players: dict[int, Player]
    rounds: dict[int, RoundGames]
    start: dict[int, float]                         # starting TGoR (GoR capped at the top bar)
    ratings: list[dict[int, float]]                 # ratings[r] = TGoR after round r (ratings[0] = start)
    start_gor: dict[int, float] = field(default_factory=dict)   # real starting GoR (not capped)
    extra_fields: list[str] = field(default_factory=list)       # additional player data fields
    history: dict[int, list[PlayedGame]] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    unfinished: int = 0                             # rows of players.csv entered by hand (ID not saved yet)
    unrated: list[Player] = field(default_factory=list)   # no rank and no GoR yet: cannot be paired
    game_log: "GameLog | None" = None               # free play: games.csv (the rounds are made from it)

    # ------------------------------------------------------------ loading

    @classmethod
    def load(cls, directory: Path, cfg: Config | None = None,
             names_allowed_in_round: int | None = None) -> "Tournament":
        """Load the tournament. Boards with names instead of IDs are only allowed in the round
        given by ``names_allowed_in_round`` (the round being paired); elsewhere they are an error."""
        directory = Path(directory)
        cfg = cfg or load_config(directory)
        pl = load_players(directory, cfg.round_columns, cfg.registration.extra_fields)
        players = {p.id: p for p in pl.players}
        warnings = list(pl.warnings)
        errors = []
        start_gor = {}
        unrated = []
        for p in players.values():
            try:
                start_gor[p.id] = starting_rating(p)
            except ValueError:
                unrated.append(p)                   # e.g. typed into players.csv by hand, rank still missing
        bar = cfg.rating.top_bar
        start = {pid: (min(g, bar) if bar is not None else g) for pid, g in start_gor.items()}
        rounds: dict[int, RoundGames] = {}
        game_log = None
        if cfg.free:
            from .freeplay import derive_rounds, load_games
            try:
                game_log = load_games(directory, cfg.handicap.komi_even)
                rounds = derive_rounds(game_log)
            except TableError as e:
                errors.append(str(e))
            cfg.tournament.rounds = len(rounds)       # in free play the rounds are made from the games
        for r in range(1, (0 if cfg.free else cfg.tournament.rounds) + 1):
            if not round_file(directory, r).exists():
                continue
            try:
                rounds[r] = load_round(directory, r, cfg.handicap.komi_even)
            except TableError as e:
                errors.append(str(e))
        for r, rg in rounds.items():
            if rg.unresolved and r != names_allowed_in_round:
                rows = ", ".join(str(u.line) for u in rg.unresolved)
                errors.append(f"{rg.path.name}, row(s) {rows}: players given by name, not ID. "
                              f"Run 'gotourney pair {r}' to look them up.")
            what = "game" if cfg.free else "board"
            for g in rg.games:
                for pid in g.players():
                    if pid not in players:
                        errors.append(f"{rg.path.name}, {what} {g.board}: unknown player ID {pid}")
                    elif pid not in start_gor:
                        errors.append(f"{rg.path.name}, {what} {g.board}: player {pid} ({players[pid].name}) "
                                      f"has neither GoR nor rank")
        # players without a rating take no part until their rank is entered (they are listed in ``unrated``)
        for p in unrated:
            players.pop(p.id, None)
        if errors:
            raise TournamentError("\n".join(errors))
        existing = sorted(rounds)
        if existing and existing != list(range(1, existing[-1] + 1)):
            missing = sorted(set(range(1, existing[-1] + 1)) - set(existing))
            raise TournamentError(f"round file(s) missing for round(s) {', '.join(map(str, missing))}")
        t = cls(directory, cfg, players, rounds, start, [dict(start)], start_gor=start_gor,
                extra_fields=pl.extra_fields, warnings=warnings, unfinished=len(pl.unfinished), unrated=unrated,
                game_log=game_log)
        t._compute()
        return t

    def _compute(self) -> None:
        self.history = {pid: [] for pid in self.players}
        ratings = dict(self.start)
        for r in sorted(self.rounds):
            rg = self.rounds[r]
            rated = []
            missing = 0
            for g in rg.games:
                for pid in g.players():
                    if not self.cfg.free and not self.players[pid].plays(r):
                        self.warnings.append(f"round {r}, board {g.board}: {self.name(pid)} is not "
                                             f"registered for round {r}")
                self._add_history(r, g)
                if g.result is None:
                    missing += 1
                elif g.result.white_score is not None:
                    rated.append(RatedGame(g.white, g.black, g.handicap, g.result.white_score))
            if missing and not self.cfg.free:          # in free play: games still running
                self.warnings.append(f"round {r}: {missing} result(s) missing")
            ratings = rate_round(ratings, rated, self.cfg.rating.k_factor)
            self.ratings.append(dict(ratings))

    def _add_history(self, r: int, g: Game) -> None:
        has = g.result is not None
        forfeit = has and g.result.is_forfeit
        ws = g.result.white_score if has else None      # None for forfeits
        self.history[g.white].append(PlayedGame(
            r, g.board, g.black, "w", g.handicap, ws, forfeit, has))
        self.history[g.black].append(PlayedGame(
            r, g.board, g.white, "b", g.handicap, None if ws is None else 1.0 - ws, forfeit, has))

    # ------------------------------------------------------------ queries

    def name(self, pid: int) -> str:
        p = self.players.get(pid)
        return f"{p.name} (ID {pid})" if p else f"ID {pid}"

    def running_games(self) -> list[int]:
        """Free play: the numbers of the games without a result (always empty in the round format)."""
        return [fg.number for fg in self.game_log.running] if self.game_log else []

    @property
    def last_round(self) -> int:
        return max(self.rounds, default=0)

    def rating_before(self, r: int) -> dict[int, float]:
        """TGoR before round r (= after round r-1)."""
        if r - 1 >= len(self.ratings):
            raise TournamentError(f"round {r - 1} has not been played yet")
        return self.ratings[r - 1]

    def final_ratings(self) -> dict[int, float]:
        return self.ratings[-1]

    def played_pairs(self, before_round: int | None = None) -> set[frozenset[int]]:
        """Pairs that already met (forfeits included)."""
        pairs = set()
        for r, rg in self.rounds.items():
            if before_round is not None and r >= before_round:
                continue
            for g in rg.games:
                pairs.add(frozenset(g.players()))
        return pairs

    def colour_balance(self, pid: int, before_round: int) -> int:
        """Whites minus blacks in even games actually played before the given round."""
        return sum((1 if h.colour == "w" else -1) for h in self.history[pid]
                   if h.round < before_round and h.handicap == 0 and h.counts_as_played)

    def games_played(self, pid: int, before_round: int) -> int:
        return sum(1 for h in self.history[pid] if h.round < before_round and h.counts_as_played)

    def wins(self, pid: int) -> float:
        return sum(h.score for h in self.history[pid] if h.counts_as_played and h.score is not None)

    def performance(self, pid: int, after_round: int | None = None) -> float:
        """Wins minus expected wins, over the games actually played (up to ``after_round``).

        The expected result of a game comes from both players' real starting GoR (the GoR column,
        not capped at the top bar) and the handicap played, with the EGD formula. So it measures
        results against the players' established strength: neither the top bar nor the luck of
        earlier rounds changes the expectation.
        """
        last = self.last_round if after_round is None else after_round
        total = 0.0
        for h in self.history[pid]:
            if h.round > last or not h.counts_as_played or h.score is None:
                continue
            mine, theirs = self.start_gor[pid], self.start_gor[h.opponent]
            received, given = (h.handicap, 0) if h.colour == "b" else (0, h.handicap)
            total += h.score - expected_score(mine, theirs, received, given)
        return total
