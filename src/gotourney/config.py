"""Tournament settings, stored in ``tournament.toml`` in the tournament directory."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path

CONFIG_FILE = "tournament.toml"

ACCEPTED_KOMI_EVEN = (6.5, 7.0, 7.5)

TEMPLATE = """\
# Settings for one tournament. Edit by hand as needed.

[tournament]                 # EGD metadata, written to the .h9 header
code    = ""                 # TC - left empty, assigned by the EGD after upload
name    = "{name}"           # EV
place   = ""                 # PC, e.g. "DE, Schwerin"
dates   = []                 # DT, e.g. ["2026-09-26", "2026-09-27"]
class   = "A"                # CL
time    = 60                 # TM, main thinking time in minutes (per player)
comment = ""                 # CM, e.g. "(submitted by ...)"
{rounds_line}

[game]
rules        = "japanese"     # "japanese", "chinese" or "aga"
time_system  = "byoyomi"      # after the main time: "sudden_death", "byoyomi", "canadian" or "fischer"
byoyomi_periods  = 5          # byoyomi: number of periods ...
byoyomi_seconds  = 30         # ... of this many seconds each
canadian_stones  = 15         # canadian: this many stones ...
canadian_minutes = 5          # ... in this many minutes
fischer_seconds  = 20         # fischer: seconds added per move ...
fischer_max      = 0          # ... with at most this many minutes on the clock (0 = no limit)

[output]
language = "{language}"            # language of the PDFs (pairing, award ceremony): en, de, fr or custom
translation_file = "translation.toml"   # texts for language = "custom" (example: German)
club_name = ""               # organising club, printed next to the logo (logo.png or logo.jpg in this folder)
# Columns of standings.pdf, in this order: "place", "name", "rank", "country", "club",
# "tgor" (with the change since the start), "start" (starting TGoR), "wins", "performance",
# "rounds" (the results of each round; in free play each player's games), or an additional field
standings_columns = ["place", "name", "rank", "country", "club", "tgor", "rounds"]

[rating]
k_factor = 3.0               # multiplies the EGD 'con' factor (bonus term is not used)
top_bar  = "3d"              # starting TGoR is capped here: a rank ("3d" = 2300) or a GoR number; "none" = no bar

[handicap]
reduction     = 0            # "full minus N": written as HA[h<reduction>]; h0 = full, h9 = no handicap
floor         = "20k"        # for the handicap, lower ratings count as this: a rank or a GoR number; "none" = no floor
komi_even     = 6.5          # accepted standards: 6.5, 7, 7.5 (Chinese rules)
komi_handicap = 0.5

[pairing]
random_seed  = 12345         # colour choice and random tie-breaks
pair_by      = "tgor"        # what "closest opponent" means: "tgor" = current TGoR difference,
                             # "start" = difference of the start TGoR (GoR capped at the top bar)

# Pairing rules: each rule makes some pairs more expensive (or impossible) for the pairing.
#   field  = a player column: "Club", "Country", "Rank" or an additional field (e.g. "Age group")
#   type   = "avoid_same"    same value: pair counts as `points` more TGoR difference
#            "prefer_same"   different values: pair counts as `points` more TGoR difference
#            "forbid_same"   same value: never paired automatically
#            "require_same"  different values: never paired automatically
#   values = optional: these values form one group and count as the same value; values outside
#            the group count together as "the rest" (e.g. all children vs. everybody else)
#   groups = optional, instead of values: several groups, e.g. [["U7", "U11"], ["U15", "U19"]]
# An empty cell never counts as "same" for avoid_same / forbid_same (e.g. players without club),
# and with values / groups these rules only apply inside a group.
# Delete or comment out a rule to switch it off.

[[pairing.rules]]
field  = "Club"
type   = "avoid_same"
points = 150

# Example (off): children (U7, U11, U15) preferably play other children
# [[pairing.rules]]
# field  = "Age group"
# type   = "prefer_same"
# points = 200
# values = ["U7", "U11", "U15"]
#
# Example (off): younger and older children kept apart from each other and from adults
# [[pairing.rules]]
# field  = "Age group"
# type   = "prefer_same"
# points = 200
# groups = [["U7", "U11"], ["U15", "U19"]]

[registration]
gor_outdated_years = 5       # warn if a player's last EGD tournament is older than this
rank_gor_tolerance = 300     # warn if declared rank and GoR differ by more than this
extra_fields = ["Fee paid", "Age group"]    # additional player data (columns in players.csv)

# Fields with a list of values get a dropdown in the registration window and only accept
# these values; additional fields not listed here are free text.
[registration.field_values]
"Fee paid"  = ["yes", "no"]
"Age group" = ["U7", "U11", "U15", "U19", "Ü50"]

# Award ceremony: 'gotourney awards' writes awards.pdf with one slide per prize winner,
# in the order of the prizes below. Prize types:
#   "place"          places = [3, 2, 1]               players on these final places
#   "wins"           min_wins = 4                     everybody with at least this many wins (jigo = 1/2)
#   "best_in_group"  field = "Age group", values = [...] (one group) or groups = [[...], [...]]
#                    (one prize per group), count = 1  best placed player(s) of the group
#   "rating_gain"    count = 1                        biggest TGoR gain (final - start)
#   "performance"    count = 1                        best performance: wins minus expected wins
# Optional for every prize:
#   title     = slide heading; placeholders {{place}} {{ordinal}} {{wins}} {{games}} {{group}} {{n}}
#               (without a title, a default in the output language is used)
#   exclusive = true    skip players who already got an earlier prize
#   min_games = 3       only players with at least this many games played (for "place": the
#                       places are counted among these players only)
[awards]
title_slide = true           # first slide with tournament name, place and dates

{first_prize}
[[awards.prizes]]
type   = "best_in_group"
field  = "Age group"
values = ["U7", "U11", "U15"]
title  = "{best_child}"
{min_games_line}
[[awards.prizes]]
type   = "place"
places = [3, 2, 1]
{min_games_line}"""

FORMATS = ("rounds", "free")
STANDINGS_COLUMNS = ("place", "name", "rank", "country", "club", "tgor", "start", "wins", "performance", "rounds")
DEFAULT_STANDINGS_COLUMNS = ("place", "name", "rank", "country", "club", "tgor", "rounds")
ROUNDS_LINE = ("rounds  = {rounds}                 # number of rounds; R1..Rn columns in players.csv follow this\n"
               "format  = \"rounds\"           # \"rounds\": paired rounds; \"free\": free play (cannot be changed later)")
FREE_LINE = ("format  = \"free\"             # free play: players pair themselves, rounds are made from the games\n"
             "                             # (cannot be changed later)")
WINS_PRIZE = """[[awards.prizes]]
type     = "wins"
min_wins = {rounds}
"""
FREE_MIN_GAMES = "min_games = 3\n"

PRIZE_TYPES = ("place", "wins", "best_in_group", "rating_gain", "performance")
PRIZE_PLACEHOLDERS = ("place", "ordinal", "wins", "games", "group", "n")

RULE_TYPES = ("avoid_same", "prefer_same", "forbid_same", "require_same")
PAIR_BY = ("tgor", "start")
RULE_BUILTIN_FIELDS = ("Club", "Country", "Rank")
DEFAULT_CLUB_PENALTY = 150.0


class ConfigError(Exception):
    pass


GAME_RULES = ("japanese", "chinese", "aga")
TIME_SYSTEMS = ("sudden_death", "byoyomi", "canadian", "fischer")
USUAL_KOMI = {"japanese": 6.5, "chinese": 7.5, "aga": 7.5}


@dataclass
class GameSettings:
    rules: str | None = None            # one of GAME_RULES; None = not stated
    time_system: str | None = None      # one of TIME_SYSTEMS; None = not stated
    byoyomi_periods: int = 5
    byoyomi_seconds: int = 30
    canadian_stones: int = 15
    canadian_minutes: int = 5
    fischer_seconds: int = 20
    fischer_max: int = 0                # minutes; 0 = no limit


@dataclass
class TournamentInfo:
    code: str = ""
    name: str = ""
    place: str = ""
    dates: list[str] = field(default_factory=list)
    klass: str = "A"
    time: int = 60
    comment: str = ""
    rounds: int = 5
    format: str = "rounds"                      # one of FORMATS


DEFAULT_TOP_BAR = 2300.0     # 3 dan
DEFAULT_HANDICAP_FLOOR = 100.0   # 20 kyu


@dataclass
class RatingSettings:
    k_factor: float = 3.0
    top_bar: float | None = DEFAULT_TOP_BAR     # cap for the starting TGoR; None = no bar


@dataclass
class HandicapSettings:
    reduction: int = 0
    floor: float | None = DEFAULT_HANDICAP_FLOOR   # for the handicap, lower ratings count as this; None = no floor
    komi_even: float = 6.5
    komi_handicap: float = 0.5


@dataclass
class PairingRule:
    field: str
    type: str                  # one of RULE_TYPES
    points: float = 0.0        # for avoid_same / prefer_same
    values: list[str] = field(default_factory=list)          # one group (shorthand)
    groups: list[list[str]] = field(default_factory=list)    # several groups

    @property
    def all_groups(self) -> list[list[str]]:
        """The groups of values; empty = every value is its own group."""
        return self.groups or ([self.values] if self.values else [])

    @property
    def hard(self) -> bool:
        return self.type in ("forbid_same", "require_same")

    def describe(self) -> str:
        text = f"{self.field}: {self.type.replace('_', ' ')}"
        if not self.hard:
            text += f" ({self.points:g} points)"
        groups = self.all_groups
        if groups:
            text += " for " + " / ".join("{" + ", ".join(g) + "}" for g in groups)
        return text


def default_rules() -> list[PairingRule]:
    return [PairingRule("Club", "avoid_same", DEFAULT_CLUB_PENALTY)]


@dataclass
class PairingSettings:
    random_seed: int = 12345
    pair_by: str = "tgor"              # one of PAIR_BY: what the pairing minimises (see pairing.pair_difference)
    rules: list[PairingRule] = field(default_factory=default_rules)


@dataclass
class RegistrationSettings:
    gor_outdated_years: int = 5
    rank_gor_tolerance: int = 300
    extra_fields: list[str] = field(default_factory=list)      # only what tournament.toml lists
    field_values: dict[str, list[str]] = field(default_factory=dict)

    def values_for(self, name: str) -> list[str] | None:
        """Allowed values (dropdown) of an additional field, or None for free text."""
        key = name.strip().lower()
        return next((v for k, v in self.field_values.items() if k.strip().lower() == key), None)


@dataclass
class Prize:
    type: str                                   # one of PRIZE_TYPES
    title: str = ""                             # "" = default title in the output language
    places: list[int] = field(default_factory=list)
    min_wins: float = 0.0
    min_games: int = 0                          # only players with at least this many games played
    group_field: str = ""                       # TOML key: field
    values: list[str] = field(default_factory=list)
    groups: list[list[str]] = field(default_factory=list)
    count: int = 1
    exclusive: bool = False

    @property
    def all_groups(self) -> list[list[str]]:
        return self.groups or ([self.values] if self.values else [])


def default_prizes(rounds: int, extra_fields=(), free: bool = False) -> list[Prize]:
    """Prizes used when [awards] has none; the age group prize only if that field exists."""
    prizes = [] if free else [Prize("wins", min_wins=float(rounds))]
    if "age group" in {f.strip().lower() for f in extra_fields}:
        prizes.append(Prize("best_in_group", group_field="Age group", values=["U7", "U11", "U15"]))
    return prizes + [Prize("place", places=[3, 2, 1], min_games=3 if free else 0)]


@dataclass
class AwardSettings:
    title_slide: bool = True
    prizes: list[Prize] = field(default_factory=list)


@dataclass
class OutputSettings:
    language: str = "en"                        # en, de, fr or custom
    translation_file: str = "translation.toml"
    standings_columns: list[str] = field(default_factory=lambda: list(DEFAULT_STANDINGS_COLUMNS))
    club_name: str = ""                         # organising club, printed next to the logo


@dataclass
class Config:
    tournament: TournamentInfo = field(default_factory=TournamentInfo)
    rating: RatingSettings = field(default_factory=RatingSettings)
    handicap: HandicapSettings = field(default_factory=HandicapSettings)
    pairing: PairingSettings = field(default_factory=PairingSettings)
    registration: RegistrationSettings = field(default_factory=RegistrationSettings)
    awards: AwardSettings = field(default_factory=AwardSettings)
    output: OutputSettings = field(default_factory=OutputSettings)
    game: GameSettings = field(default_factory=GameSettings)

    @property
    def free(self) -> bool:
        """Free play: players pair themselves; the rounds are made from the games (see freeplay.py)."""
        return self.tournament.format == "free"

    @property
    def round_columns(self) -> int:
        """The number of R1..Rn columns in players.csv (none in free play)."""
        return 0 if self.free else self.tournament.rounds


def _get(section: dict, key: str, typ, default, where: str):
    if key not in section:
        return default
    value = section[key]
    try:
        if typ is float and isinstance(value, (int, float)) and not isinstance(value, bool):
            return float(value)
        if typ is int and isinstance(value, int) and not isinstance(value, bool):
            return value
        if typ is str and isinstance(value, str):
            return value
        if typ is list and isinstance(value, list):
            return [str(v) for v in value]
    except (TypeError, ValueError):
        pass
    raise ConfigError(f"{where}.{key}: expected {typ.__name__}, got {value!r}")


def _rating_value(value, where: str, example: str) -> float | None:
    """A rating given as rank or number: '3d' -> 2300, 2350 -> 2350, 'none' / '' / false -> None."""
    from .rank import Rank, RankError
    if value is None or value is False or (isinstance(value, str) and value.strip().lower() in ("", "none", "no", "off")):
        return None
    if isinstance(value, bool):
        raise ConfigError(f"{where}: expected a rank like \"{example}\", a GoR number or \"none\"")
    if isinstance(value, (int, float)):
        return float(value)
    try:
        return float(Rank.parse(str(value)).to_gor())
    except RankError:
        try:
            return float(str(value).strip())
        except ValueError:
            raise ConfigError(f"{where}: {value!r} is not a rank (e.g. \"{example}\"), a GoR number or \"none\"") from None


def _top_bar(value) -> float | None:
    return _rating_value(value, "rating.top_bar", "3d")


def _rules(p: dict) -> list[PairingRule]:
    raw = p.get("rules")
    if raw is None:
        # no rules configured: the club rule (older files: with their club_penalty)
        return [PairingRule("Club", "avoid_same", _get(p, "club_penalty", float, DEFAULT_CLUB_PENALTY, "pairing"))]
    if "club_penalty" in p:
        raise ConfigError("pairing.club_penalty cannot be combined with [[pairing.rules]]; "
                          "set the points of the Club rule instead")
    if not isinstance(raw, list):
        raise ConfigError("pairing.rules: write each rule as a [[pairing.rules]] table")
    rules = []
    for i, r in enumerate(raw, start=1):
        where = f"pairing.rules (rule {i})"
        if not isinstance(r, dict):
            raise ConfigError(f"{where}: expected a table")
        unknown = set(r) - {"field", "type", "points", "values", "groups"}
        if unknown:
            raise ConfigError(f"{where}: unknown key(s) {', '.join(sorted(unknown))}")
        name = _get(r, "field", str, "", where).strip()
        if not name:
            raise ConfigError(f"{where}: 'field' is missing")
        typ = _get(r, "type", str, "", where).strip().lower()
        if typ not in RULE_TYPES:
            raise ConfigError(f"{where}: type must be one of {', '.join(RULE_TYPES)}")
        points = _get(r, "points", float, None, where)
        if typ in ("avoid_same", "prefer_same"):
            if points is None:
                raise ConfigError(f"{where}: {typ} needs 'points'")
            if points < 0:
                raise ConfigError(f"{where}: points must not be negative")
        values = [v.strip() for v in _get(r, "values", list, [], where) if v.strip()]
        groups = _groups(r.get("groups", []), where)
        if values and groups:
            raise ConfigError(f"{where}: use either 'values' (one group) or 'groups', not both")
        seen_values: set[str] = set()
        for g in groups or [values]:
            for v in g:
                if v.casefold() in seen_values:
                    raise ConfigError(f"{where}: value {v!r} appears in more than one group")
                seen_values.add(v.casefold())
        rules.append(PairingRule(name, typ, points or 0.0, values, groups))
    return rules


def _groups(raw, where: str) -> list[list[str]]:
    if not isinstance(raw, list) or not all(isinstance(g, list) for g in raw):
        raise ConfigError(f"{where}: groups must be a list of lists, e.g. [[\"U7\", \"U11\"], [\"U15\"]]")
    groups = []
    for g in raw:
        vals = [str(v).strip() for v in g if str(v).strip()]
        if not vals:
            raise ConfigError(f"{where}: groups must not contain an empty group")
        groups.append(vals)
    return groups


def _awards(a: dict, rounds: int, extra_fields=(), free: bool = False) -> AwardSettings:
    if not isinstance(a, dict):
        raise ConfigError("awards: expected a table [awards]")
    unknown = set(a) - {"title_slide", "prizes"}
    if unknown:
        raise ConfigError(f"awards: unknown key(s) {', '.join(sorted(unknown))}")
    title_slide = a.get("title_slide", True)
    if not isinstance(title_slide, bool):
        raise ConfigError("awards.title_slide: expected true or false")
    raw = a.get("prizes")
    if raw is None:
        return AwardSettings(title_slide, default_prizes(rounds, extra_fields, free))
    if not isinstance(raw, list):
        raise ConfigError("awards.prizes: write each prize as an [[awards.prizes]] table")
    prizes = []
    for i, p in enumerate(raw, start=1):
        where = f"awards.prizes (prize {i})"
        if not isinstance(p, dict):
            raise ConfigError(f"{where}: expected a table")
        unknown = set(p) - {"type", "title", "places", "min_wins", "min_games", "field", "values", "groups",
                            "count", "exclusive"}
        if unknown:
            raise ConfigError(f"{where}: unknown key(s) {', '.join(sorted(unknown))}")
        typ = _get(p, "type", str, "", where).strip().lower()
        if typ not in PRIZE_TYPES:
            raise ConfigError(f"{where}: type must be one of {', '.join(PRIZE_TYPES)}")
        title = _get(p, "title", str, "", where)
        try:
            title.format(**{k: "x" for k in PRIZE_PLACEHOLDERS})
        except (KeyError, IndexError, ValueError) as e:
            raise ConfigError(f"{where}: title {title!r} has an unknown placeholder ({e}); "
                              f"use {', '.join('{' + k + '}' for k in PRIZE_PLACEHOLDERS)}") from None
        prize = Prize(typ, title, exclusive=bool(p.get("exclusive", False)))
        count = p.get("count", 1)
        if not isinstance(count, int) or isinstance(count, bool) or count < 1:
            raise ConfigError(f"{where}: count must be a whole number of at least 1")
        prize.count = count
        min_games = p.get("min_games", 0)
        if not isinstance(min_games, int) or isinstance(min_games, bool) or min_games < 0:
            raise ConfigError(f"{where}: min_games must be a whole number (0 = no minimum)")
        prize.min_games = min_games
        if typ == "place":
            places = p.get("places")
            if (not isinstance(places, list) or not places
                    or not all(isinstance(x, int) and not isinstance(x, bool) and x >= 1 for x in places)):
                raise ConfigError(f"{where}: 'places' must be a list of places, e.g. [3, 2, 1]")
            prize.places = places
        elif typ == "wins":
            mw = _get(p, "min_wins", float, None, where)
            if mw is None or mw <= 0:
                raise ConfigError(f"{where}: 'min_wins' (a positive number) is required")
            prize.min_wins = mw
        elif typ == "best_in_group":
            prize.group_field = _get(p, "field", str, "", where).strip()
            if not prize.group_field:
                raise ConfigError(f"{where}: 'field' is required, e.g. \"Age group\"")
            prize.values = [v.strip() for v in _get(p, "values", list, [], where) if v.strip()]
            prize.groups = _groups(p.get("groups", []), where)
            if bool(prize.values) == bool(prize.groups):
                raise ConfigError(f"{where}: give either 'values' (one group) or 'groups'")
        prizes.append(prize)
    return AwardSettings(title_slide, prizes)


def _output(o: dict) -> OutputSettings:
    from .i18n import LANGUAGES, normalize_language
    if not isinstance(o, dict):
        raise ConfigError("output: expected a table [output]")
    raw = _get(o, "language", str, "en", "output")
    lang = normalize_language(raw)
    if lang is None:
        raise ConfigError(f"output.language: {raw!r} is not supported (use {', '.join(LANGUAGES)})")
    file = _get(o, "translation_file", str, "translation.toml", "output").strip() or "translation.toml"
    columns = [c.strip() for c in _get(o, "standings_columns", list, list(DEFAULT_STANDINGS_COLUMNS), "output")
               if c.strip()]
    if not columns:
        raise ConfigError("output.standings_columns: give at least one column, e.g. [\"place\", \"name\", \"tgor\"]")
    return OutputSettings(lang, file, columns, _get(o, "club_name", str, "", "output").strip())


def _field_values(g: dict) -> dict[str, list[str]]:
    raw = g.get("field_values", {})
    if not isinstance(raw, dict):
        raise ConfigError("registration.field_values: expected a table like \"Fee paid\" = [\"yes\", \"no\"]")
    result = {}
    for name, values in raw.items():
        vals = [v.strip() for v in _get(raw, name, list, [], "registration.field_values")]
        if not vals or any(not v for v in vals):
            raise ConfigError(f"registration.field_values.{name}: give a list of non-empty values")
        if len({v.lower() for v in vals}) != len(vals):
            raise ConfigError(f"registration.field_values.{name}: a value is listed twice")
        result[name.strip()] = vals
    return result


def parse_config(data: dict) -> Config:
    t = data.get("tournament", {})
    r = data.get("rating", {})
    h = data.get("handicap", {})
    p = data.get("pairing", {})
    g = data.get("registration", {})
    extra_fields = [f.strip() for f in _get(g, "extra_fields", list, [], "registration")]
    cfg = Config(
        tournament=TournamentInfo(
            code=_get(t, "code", str, "", "tournament"),
            name=_get(t, "name", str, "", "tournament"),
            place=_get(t, "place", str, "", "tournament"),
            dates=_get(t, "dates", list, [], "tournament"),
            klass=_get(t, "class", str, "A", "tournament"),
            time=_get(t, "time", int, 60, "tournament"),
            comment=_get(t, "comment", str, "", "tournament"),
            rounds=_get(t, "rounds", int, 5, "tournament"),
            format=_format(t),
        ),
        rating=RatingSettings(k_factor=_get(r, "k_factor", float, 3.0, "rating"),
                              top_bar=_top_bar(r.get("top_bar", DEFAULT_TOP_BAR))),
        handicap=HandicapSettings(
            reduction=_get(h, "reduction", int, 0, "handicap"),
            floor=_rating_value(h.get("floor", DEFAULT_HANDICAP_FLOOR), "handicap.floor", "20k"),
            komi_even=_get(h, "komi_even", float, 6.5, "handicap"),
            komi_handicap=_get(h, "komi_handicap", float, 0.5, "handicap"),
        ),
        pairing=PairingSettings(
            random_seed=_get(p, "random_seed", int, 12345, "pairing"),
            pair_by=_pair_by(p),
            rules=_rules(p),
        ),
        registration=RegistrationSettings(
            gor_outdated_years=_get(g, "gor_outdated_years", int, 5, "registration"),
            rank_gor_tolerance=_get(g, "rank_gor_tolerance", int, 300, "registration"),
            extra_fields=extra_fields,
            field_values=_field_values(g),
        ),
        awards=_awards(data.get("awards", {}), _get(t, "rounds", int, 5, "tournament"), extra_fields,
                       _format(t) == "free"),
        output=_output(data.get("output", {})),
        game=_game(data.get("game", {})),
    )
    _validate(cfg)
    return cfg


def _format(t: dict) -> str:
    value = _get(t, "format", str, "rounds", "tournament").strip().lower()
    if value not in FORMATS:
        raise ConfigError(f"tournament.format must be one of {', '.join(FORMATS)}")
    return value


def _pair_by(p: dict) -> str:
    value = _get(p, "pair_by", str, "tgor", "pairing").strip().lower()
    if value not in PAIR_BY:
        raise ConfigError(f"pairing.pair_by: {value!r} is not one of {', '.join(PAIR_BY)}")
    return value


def _game(g: dict) -> GameSettings:
    if not isinstance(g, dict):
        raise ConfigError("game: expected a table [game]")
    unknown = set(g) - {"rules", "time_system", "byoyomi_periods", "byoyomi_seconds", "canadian_stones",
                        "canadian_minutes", "fischer_seconds", "fischer_max"}
    if unknown:
        raise ConfigError(f"game: unknown key(s) {', '.join(sorted(unknown))}")

    def choice(key, allowed):
        value = _get(g, key, str, "", "game").strip().lower().replace("-", "_").replace(" ", "_")
        if value in ("", "none"):
            return None
        if value not in allowed:
            raise ConfigError(f"game.{key}: {value!r} is not one of {', '.join(allowed)}")
        return value

    def count(key, default, minimum=1):
        value = _get(g, key, int, default, "game")
        if value < minimum:
            raise ConfigError(f"game.{key} must be at least {minimum}")
        return value

    return GameSettings(rules=choice("rules", GAME_RULES), time_system=choice("time_system", TIME_SYSTEMS),
                        byoyomi_periods=count("byoyomi_periods", 5), byoyomi_seconds=count("byoyomi_seconds", 30),
                        canadian_stones=count("canadian_stones", 15), canadian_minutes=count("canadian_minutes", 5),
                        fischer_seconds=count("fischer_seconds", 20), fischer_max=count("fischer_max", 0, 0))


def _validate(cfg: Config) -> None:
    if cfg.tournament.rounds < 1 and not cfg.free:
        raise ConfigError("tournament.rounds must be at least 1")
    if not 0 <= cfg.handicap.reduction <= 9:
        raise ConfigError("handicap.reduction must be between 0 and 9")
    if cfg.handicap.komi_even not in ACCEPTED_KOMI_EVEN:
        raise ConfigError(
            f"handicap.komi_even must be one of {', '.join(map(str, ACCEPTED_KOMI_EVEN))}"
        )
    if cfg.rating.k_factor <= 0:
        raise ConfigError("rating.k_factor must be positive")
    from .players import is_builtin_column
    for rule in cfg.pairing.rules:
        builtin = next((b for b in RULE_BUILTIN_FIELDS if b.lower() == rule.field.lower()), None)
        if builtin:
            rule.field = builtin
        elif is_builtin_column(rule.field):
            raise ConfigError(f"pairing.rules: field {rule.field!r} cannot be used in a rule "
                              f"(use {', '.join(RULE_BUILTIN_FIELDS)} or an additional field)")
    seen = set()
    for name in cfg.registration.extra_fields:
        if not name:
            raise ConfigError("registration.extra_fields: field names must not be empty")
        if is_builtin_column(name):
            raise ConfigError(f"registration.extra_fields: {name!r} is already a standard column")
        if name.lower() in seen:
            raise ConfigError(f"registration.extra_fields: {name!r} is listed twice")
        seen.add(name.lower())
    for name in cfg.registration.field_values:
        if name.lower() not in seen:
            raise ConfigError(f"registration.field_values: {name!r} is not in registration.extra_fields")
    # standings columns: the built-in names (any case) or an additional field (written as in extra_fields)
    extra = {f.lower(): f for f in cfg.registration.extra_fields}
    columns = []
    for c in cfg.output.standings_columns:
        name = c.lower() if c.lower() in STANDINGS_COLUMNS else extra.get(c.lower())
        if name is None:
            raise ConfigError(f"output.standings_columns: {c!r} is not a column; use "
                              f"{', '.join(STANDINGS_COLUMNS)} or an additional field")
        if name in columns:
            raise ConfigError(f"output.standings_columns: {c!r} is listed twice")
        columns.append(name)
    cfg.output.standings_columns = columns


def unknown_field_uses(cfg: Config) -> list[str]:
    """Pairing rules and prizes that use a field which is neither standard nor an additional field."""
    known = {f.lower() for f in RULE_BUILTIN_FIELDS} | {f.lower() for f in cfg.registration.extra_fields}
    problems = []
    for i, rule in enumerate(cfg.pairing.rules, 1):
        if rule.field.lower() not in known:
            problems.append(f"pairing rule {i} uses the field {rule.field!r}, which is not an additional "
                            f"player field. Add the field again or remove the rule.")
    for i, prize in enumerate(cfg.awards.prizes, 1):
        if prize.type == "best_in_group" and prize.group_field.lower() not in known:
            problems.append(f"prize {i} uses the field {prize.group_field!r}, which is not an additional "
                            f"player field. Add the field again or remove the prize.")
    return problems


def load_config(directory: Path) -> Config:
    path = Path(directory) / CONFIG_FILE
    if not path.exists():
        raise ConfigError(f"{path} not found. Run 'gotourney init' first.")
    try:
        with path.open("rb") as f:
            data = tomllib.load(f)
    except tomllib.TOMLDecodeError as e:
        raise ConfigError(f"{path}: {e}") from e
    try:
        return parse_config(data)
    except ConfigError as e:
        raise ConfigError(f"{path}: {e}") from e


def write_template(directory: Path, name: str, rounds: int = 5, language: str = "en",
                   format: str = "rounds") -> Path:
    from .i18n import TEXTS, normalize_language
    if format not in FORMATS:
        raise ConfigError(f"format must be one of {', '.join(FORMATS)}")
    free = format == "free"
    if rounds < 1 and not free:
        raise ConfigError("the number of rounds must be at least 1")
    lang = normalize_language(language)
    if lang not in TEXTS:
        raise ConfigError(f"language {language!r} is not supported here (use en, de or fr)")
    path = Path(directory) / CONFIG_FILE
    path.write_text(TEMPLATE.format(name=name.replace('"', "'"), language=lang,
                                    rounds_line=FREE_LINE if free else ROUNDS_LINE.format(rounds=rounds),
                                    first_prize="" if free else WINS_PRIZE.format(rounds=rounds),
                                    min_games_line=FREE_MIN_GAMES if free else "",
                                    best_child=TEXTS[lang]["example_best_child"]), encoding="utf-8")
    return path
