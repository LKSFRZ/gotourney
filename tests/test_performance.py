import pytest

from gotourney.models import Game, Result
from gotourney.rating import expected_score
from gotourney.rounds import save_round
from gotourney.table import read_table
from gotourney.tournament import Tournament
from gotourney.wall import write_standings


def play(d, r, games):
    t = Tournament.load(d)
    save_round(d / f"round_{r}.csv", games, {pid: p.name for pid, p in t.players.items()}, t.rating_before(r))


def test_performance_is_wins_minus_expected_wins(make_tournament):
    d = make_tournament([(2000,), (2000,), (1800,), (1550,), (1500,), (1000,)], rounds=2)
    # even game between equals; 2 stones to the 1550 player; a forfeit (does not count)
    play(d, 1, [Game(1, 1, 2, 0, 6.5, Result.WHITE_WINS), Game(2, 3, 4, 2, 0.5, Result.BLACK_WINS),
                Game(3, 5, 6, 0, 6.5, Result.WHITE_WINS_FORFEIT)])
    t = Tournament.load(d)
    assert t.performance(1) == pytest.approx(0.5) and t.performance(2) == pytest.approx(-0.5)
    se_black = expected_score(1550, 1800, 2, 0)
    assert t.performance(4) == pytest.approx(1 - se_black)
    assert t.performance(3) == pytest.approx(-(1 - se_black))
    assert t.performance(5) == 0 and t.performance(6) == 0             # forfeit: as if not played


def test_performance_uses_the_real_gor_not_the_top_bar_or_tgor(make_tournament):
    # 2600 starts at the bar (2300) and plays even games; the expectation uses his real GoR
    d = make_tournament([(2600,), (2300,), (2000,), (1990,)], rounds=2)
    play(d, 1, [Game(1, 1, 2, 0, 6.5, Result.WHITE_WINS), Game(2, 3, 4, 0, 6.5, Result.BLACK_WINS)])
    play(d, 2, [Game(1, 2, 1, 0, 6.5, Result.WHITE_WINS), Game(2, 4, 3, 0, 6.5, Result.WHITE_WINS)])
    t = Tournament.load(d)
    assert t.start[1] == 2300
    se = expected_score(2600, 2300)
    assert se > 0.8
    assert t.performance(1) == pytest.approx((1 - se) + (0 - se))
    # round 2 uses the GoR again, not the TGoR after round 1
    assert t.performance(4) == pytest.approx(2 - 2 * expected_score(1990, 2000))


def test_performance_after_a_round_and_in_standings(make_tournament):
    d = make_tournament([(2000,), (1990,)], rounds=2)
    play(d, 1, [Game(1, 1, 2, 0, 6.5, Result.WHITE_WINS)])
    play(d, 2, [Game(1, 2, 1, 0, 6.5, Result.WHITE_WINS)])
    t = Tournament.load(d)
    assert t.performance(1, after_round=1) == pytest.approx(1 - expected_score(2000, 1990))
    assert t.performance(1) == pytest.approx(1 - 2 * expected_score(2000, 1990))
    write_standings(t, 2)
    rows = {r.text("ID"): r for r in read_table(d / "standings.csv").rows}
    assert float(rows["1"].text("Performance")) == pytest.approx(round(t.performance(1), 2))
