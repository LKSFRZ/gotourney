import pytest

from gotourney.models import Game, Result
from gotourney.pairing import (PairingError, default_handicap, full_handicap, pair_cost, pair_difference,
                               pair_round)
from gotourney.rounds import load_round, save_round
from gotourney.tournament import Tournament


@pytest.mark.parametrize("diff, stones", [(0, 0), (50, 0), (99.9, 0), (100, 1), (150, 1), (199, 1),
                                          (200, 2), (299, 2), (899, 8), (900, 9), (2000, 20), (-151, 1)])
def test_full_handicap_always_rounds_down(diff, stones):
    assert full_handicap(diff) == stones


def test_default_handicap_reduction_and_cap():
    assert default_handicap(2000, 0) == 9
    assert default_handicap(2000, 2) == 7
    assert default_handicap(251, 1) == 1      # stays a handicap-1 game
    assert default_handicap(199, 1) == 0
    assert default_handicap(40, 3) == 0


def test_pair_cost():
    assert pair_cost(100) == 100 ** 2
    assert pair_cost(100, 150) == 250 ** 2


def test_pair_difference():
    # A started at 2000 and is now 2100, B started at 2100 and is now 2000
    assert pair_difference("tgor", 2100, 2000, 2000, 2100) == 100
    assert pair_difference("start", 2100, 2000, 2000, 2100) == 100
    assert pair_difference("cross", 2100, 2000, 2000, 2100) == 0
    # cross: ((TGoR_A - GoR_B)^2 + (TGoR_B - GoR_A)^2) / 2, squared by pair_cost
    assert pair_cost(pair_difference("cross", 2050, 1900, 2000, 2000)) == pytest.approx((50 ** 2 + 100 ** 2) / 2)
    # round 1 (TGoR = GoR): all three are the same
    assert {pair_difference(m, 2000, 1880, 2000, 1880) for m in ("tgor", "start", "cross")} == {120}


def write_results(t, r, games, results):
    for g, res in zip(games, results):
        g.result = res
    names = {pid: p.name for pid, p in t.players.items()}
    save_round(t.directory / f"round_{r}.csv", games, names, t.rating_before(r))


def test_pairs_neighbours_and_board_order(make_tournament):
    d = make_tournament([(2000,), (1990,), (1500,), (1480,), (1000,), (1010,)])
    t = Tournament.load(d)
    res = pair_round(t, 1)
    pairs = [frozenset(g.players()) for g in res.games]
    assert pairs == [frozenset({1, 2}), frozenset({3, 4}), frozenset({5, 6})]
    assert [g.board for g in res.games] == [1, 2, 3]
    assert all(g.handicap == 0 and g.komi == 6.5 for g in res.games)


def test_club_penalty_avoids_same_club(make_tournament):
    d = make_tournament([(2000, "HH"), (1990, "HH"), (1950, "B"), (1940, "SN")])
    pairs = {frozenset(g.players()) for g in pair_round(Tournament.load(d), 1).games}
    assert frozenset({1, 2}) not in pairs
    d2 = make_tournament([(2000, "HH"), (1990, "HH"), (1950, "B"), (1940, "SN")],
                         points=0)
    pairs2 = {frozenset(g.players()) for g in pair_round(Tournament.load(d2), 1).games}
    assert frozenset({1, 2}) in pairs2


def test_squared_cost_prefers_two_medium_differences(make_tournament):
    # linear cost would be indifferent; squares avoid the 300-point pair
    d = make_tournament([(2300,), (2100,), (2000,), (1800,)])
    pairs = {frozenset(g.players()) for g in pair_round(Tournament.load(d), 1).games}
    assert pairs == {frozenset({1, 2}), frozenset({3, 4})}


def test_handicap_and_colours(make_tournament):
    d = make_tournament([(2300,), (2000,)], komi_handicap=0.5)
    g = pair_round(Tournament.load(d), 1).games[0]
    assert (g.white, g.black, g.handicap, g.komi) == (1, 2, 3, 0.5)


def test_no_rematch_and_colour_balance(make_tournament):
    d = make_tournament([(2000,), (1995,), (1990,), (1985,)])
    t = Tournament.load(d)
    r1 = pair_round(t, 1)
    write_results(t, 1, r1.games, [Result.WHITE_WINS, Result.BLACK_WINS])
    t = Tournament.load(d)
    r2 = pair_round(t, 2)
    old = {frozenset(g.players()) for g in r1.games}
    assert not old & {frozenset(g.players()) for g in r2.games}
    whites_r1 = {g.white for g in r1.games}
    for g in r2.games:          # every pair has one former white and one former black
        assert g.black in whites_r1 and g.white not in whites_r1


def test_odd_number_needs_joker(make_tournament):
    d = make_tournament([(2000,), (1990,), (1980,)])
    with pytest.raises(PairingError, match="joker"):
        pair_round(Tournament.load(d), 1)


def test_joker_with_most_games_sits_out(make_tournament):
    # round 1: 4 players (3 and 4 are jokers, 5 does not play); round 2: 5 players
    d = make_tournament([(2000,), (1990,), (1980, None, True), (1970, None, True),
                         (1960, None, True, [2])], rounds=2)
    t = Tournament.load(d)
    r1 = pair_round(t, 1)
    assert r1.sitting_out[0][0] == 5
    write_results(t, 1, r1.games, [Result.WHITE_WINS, Result.WHITE_WINS])
    t = Tournament.load(d)
    r2 = pair_round(t, 2)
    joker = [pid for pid, reason in r2.sitting_out if "joker" in reason]
    assert len(joker) == 1 and joker[0] in (3, 4)      # 5 has played no game yet


def test_impossible_without_rematch(make_tournament):
    d = make_tournament([(2000,), (1990,)], rounds=2)
    t = Tournament.load(d)
    r1 = pair_round(t, 1)
    write_results(t, 1, r1.games, [Result.WHITE_WINS])
    with pytest.raises(PairingError, match="no complete pairing"):
        pair_round(Tournament.load(d), 2)


def test_previous_round_must_be_complete(make_tournament):
    d = make_tournament([(2000,), (1990,), (1980,), (1970,)])
    t = Tournament.load(d)
    r1 = pair_round(t, 1)
    write_results(t, 1, r1.games, [Result.WHITE_WINS, None])
    with pytest.raises(PairingError, match="not complete"):
        pair_round(Tournament.load(d), 2)


def test_manual_boards_are_kept(make_tournament):
    d = make_tournament([(2000,), (1990,), (1980,), (1970,), (1500,), (1490,)])
    t = Tournament.load(d)
    manual = [Game(0, 1, 6, 0, 6.5, finalized=True)]
    res = pair_round(t, 1, manual)
    pairs = {frozenset(g.players()) for g in res.games}
    assert frozenset({1, 6}) in pairs and len(res.games) == 3
    assert res.games[0].finalized            # board 1: highest TGoR


# ---------------------------------------------------------------- handicap floor

def test_handicap_floor_setting():
    from gotourney.config import ConfigError, parse_config
    assert parse_config({}).handicap.floor == 100                     # default: 20k
    assert parse_config({"handicap": {"floor": "15k"}}).handicap.floor == 600
    assert parse_config({"handicap": {"floor": -250}}).handicap.floor == -250
    assert parse_config({"handicap": {"floor": "none"}}).handicap.floor is None
    with pytest.raises(ConfigError, match="handicap.floor"):
        parse_config({"handicap": {"floor": "beginner"}})


@pytest.mark.parametrize("floor, a, b, stones", [
    ("20k", -400, 100, 0),       # 25k vs 20k: both count as 20k -> even
    ("20k", -400, 600, 5),       # 25k vs 15k: like 20k vs 15k
    ("20k", -400, -900, 0),      # both below the floor
    ("20k", 2000, 1700, 3),      # above the floor: unchanged
    ("none", -400, 100, 5),      # no floor
    ("15k", 100, 900, 3),        # another floor: 20k counts as 15k
])
def test_handicap_for_uses_the_floor(floor, a, b, stones):
    from gotourney.config import parse_config
    from gotourney.pairing import handicap_for
    cfg = parse_config({"handicap": {"floor": floor}})
    assert handicap_for(cfg, a, b) == stones == handicap_for(cfg, b, a)


@pytest.mark.parametrize("floor, stones", [('"20k"', 0), ('"none"', 5)])
def test_pairing_applies_the_floor(make_tournament, floor, stones):
    d = make_tournament([(-400,), (100,)], rounds=1, floor=floor)
    games = pair_round(Tournament.load(d), 1).games
    assert len(games) == 1 and games[0].handicap == stones
    if stones:
        assert games[0].white == 2                                 # the stronger player takes white


def _matchings(players):
    if not players:
        yield []
        return
    a, rest = players[0], players[1:]
    for i, b in enumerate(rest):
        for m in _matchings(rest[:i] + rest[i + 1:]):
            yield [(a, b)] + m


@pytest.mark.parametrize("pair_by", ["tgor", "start", "cross"])
def test_pair_by_minimises_its_own_cost(make_tournament, pair_by):
    d = make_tournament([(2000,), (1960,), (1900,), (1850,), (1800,), (1700,)], rounds=2,
                        k_factor=6, pair_by=f'"{pair_by}"')
    t = Tournament.load(d)
    games = pair_round(t, 1).games
    # upsets: the weaker player of each board wins, so TGoR and GoR order differ in round 2
    write_results(t, 1, games, [Result.BLACK_WINS if t.start[g.white] > t.start[g.black] else Result.WHITE_WINS
                                for g in games])
    t = Tournament.load(d)
    res = pair_round(t, 2)
    played = t.played_pairs(before_round=2)
    tgor = t.rating_before(2)

    def cost(m):
        return sum(pair_cost(pair_difference(pair_by, tgor[a], tgor[b], t.start[a], t.start[b]))
                   for a, b in m)
    best = min(cost(m) for m in _matchings(sorted(t.players)) if all(frozenset(p) not in played for p in m))
    assert res.total_cost == pytest.approx(best)


def test_pair_by_changes_the_pairing(make_tournament):
    def round_2(pair_by):
        d = make_tournament([(2000,), (1960,), (1900,), (1850,), (1800,), (1700,)], rounds=2,
                            k_factor=6, pair_by=f'"{pair_by}"')
        t = Tournament.load(d)
        games = pair_round(t, 1).games
        write_results(t, 1, games, [Result.BLACK_WINS if t.start[g.white] > t.start[g.black]
                                    else Result.WHITE_WINS for g in games])
        return {frozenset(g.players()) for g in pair_round(Tournament.load(d), 2).games}
    assert len({frozenset(round_2(m)) for m in ("tgor", "start", "cross")}) >= 2


def test_pair_by_setting_is_checked(make_tournament):
    from gotourney.config import ConfigError
    d = make_tournament([(2000,), (1900,)], pair_by='"elo"')
    with pytest.raises(ConfigError, match="pair_by"):
        Tournament.load(d)


@pytest.mark.parametrize("pair_by", ["start", "cross"])
def test_start_value_is_capped_at_the_top_bar(make_tournament, pair_by):
    # 2543 starts at the bar (2300): in round 1 every mode sees him 3 points from the 2297 player
    d = make_tournament([(2543,), (2297,), (2000,), (1990,)], pair_by=f'"{pair_by}"')
    t = Tournament.load(d)
    assert t.start[1] == 2300 and t.start_gor[1] == 2543
    res = pair_round(t, 1)
    assert {frozenset(g.players()) for g in res.games} == {frozenset({1, 2}), frozenset({3, 4})}
    assert res.total_cost == pytest.approx(3 ** 2 + 10 ** 2)
