"""Free play: games.csv, rounds made from the games, TGoR and prizes."""
import pytest

from gotourney.awards import compute_awards
from gotourney.config import load_config, write_template
from gotourney.freeplay import (FreeGame, Looking, load_games, load_looking, round_numbers, save_games,
                                save_looking)
from gotourney.models import Game, Player, Result
from gotourney.players import save_players
from gotourney.rank import Rank
from gotourney.rating import RatedGame, rate_round
from gotourney.table import TableError, read_table, write_table
from gotourney.tournament import Tournament, TournamentError
from gotourney.wall import h9_text, read_wall_list, write_wall_list

W, B = Result.WHITE_WINS, Result.BLACK_WINS


@pytest.fixture
def free(tmp_path):
    """A free play tournament with players of the given GoRs."""
    def make(gors, **prize):
        write_template(tmp_path, "Side", language="en", format="free")
        if prize:
            toml = tmp_path / "tournament.toml"
            text = toml.read_text(encoding="utf-8")
            toml.write_text(text.replace("min_games = 3", f"min_games = {prize['min_games']}"), encoding="utf-8")
        ps = [Player(i, f"P{i}", "X", Rank.from_gor(g), float(g)) for i, g in enumerate(gors, start=1)]
        save_players(tmp_path, ps, 0, [])
        return tmp_path
    return make


def games(*specs):
    """(white, black, result) -> FreeGame list numbered 1, 2, ..."""
    return [FreeGame(n, "2027-01-08 10:00", Game(n, w, b, 0, 6.5, res, True))
            for n, (w, b, res) in enumerate(specs, start=1)]


def labels(n):
    return {i: f"P{i}" for i in range(1, n + 1)}


def test_the_template_and_settings_of_free_play(free):
    d = free([2000, 1900])
    cfg = load_config(d)
    assert cfg.free and cfg.round_columns == 0
    assert [(p.type, p.min_games) for p in cfg.awards.prizes] == [("best_in_group", 3), ("place", 3)]
    assert not any(c.startswith("R1") for c in read_table(d / "players.csv").header)
    other = d / "rounds"
    other.mkdir()
    write_template(other, "Main", 5)
    cfg = load_config(other)
    assert not cfg.free and cfg.round_columns == 5 and cfg.awards.prizes[0].type == "wins"


def test_each_game_goes_into_the_round_after_the_latest_round_of_either_player():
    log = games((1, 2, W), (3, 4, W), (1, 3, W), (2, 4, B), (1, 2, None), (5, 6, W), (6, 3, W))
    assert round_numbers(log) == {1: 1, 2: 1, 3: 2, 4: 2, 5: 3, 6: 1, 7: 3}


def test_tgor_is_computed_game_by_game_and_running_games_are_not_rated(free):
    d = free([2000, 1900, 1800, 1700])
    save_games(d, games((1, 2, W), (3, 4, B), (1, 3, W), (2, 4, None)), labels(4))
    t = Tournament.load(d)
    assert t.cfg.tournament.rounds == 2 and t.last_round == 2
    assert [len(t.rounds[r].games) for r in (1, 2)] == [2, 2]
    k = t.cfg.rating.k_factor
    after1 = rate_round(dict(t.start), [RatedGame(1, 2, 0, 1.0), RatedGame(3, 4, 0, 0.0)], k)
    after2 = rate_round(after1, [RatedGame(1, 3, 0, 1.0)], k)
    assert t.final_ratings() == pytest.approx(after2)
    assert t.warnings == []                                   # a running game is no warning
    assert len(load_games(d).running) == 1


def test_the_standings_wall_list_and_h9_use_the_rounds_made_from_the_games(free):
    d = free([2000, 1900, 1800, 1700])
    save_games(d, games((1, 2, W), (3, 4, B), (1, 3, W), (2, 4, W), (1, 2, B)), labels(4))
    t = Tournament.load(d)
    write_wall_list(t)
    wall = read_table(d / "wall_list.csv")
    assert [c for c in wall.header if c[:1] == "R" and c[1:].isdigit()] == ["R1", "R2", "R3"]
    rows = {r.text("Surname"): r for r in wall.rows}
    assert rows["P3"].text("R3") == "0="                     # no game in round 3
    lines, _ = read_wall_list(d)
    h9 = h9_text(load_config(d), lines)
    assert [len(ln.results) for ln in lines] == [3, 3, 3, 3] and "P3 X" in h9


def test_place_prizes_count_only_players_with_enough_games(free):
    d = free([2400, 2000, 1900, 1800], min_games=2)
    # player 1 is the strongest but plays only one game
    save_games(d, games((1, 2, W), (2, 3, W), (3, 4, W), (2, 4, W), (3, 2, B)), labels(4))
    t = Tournament.load(d)
    played = {pid: sum(h.counts_as_played for h in t.history[pid]) for pid in t.players}
    assert played == {1: 1, 2: 4, 3: 3, 4: 2}
    awards, _ = compute_awards(t)
    places = {a.place: a.player for a in awards}
    eligible = [p for p in sorted(t.players, key=lambda p: -t.final_ratings()[p]) if played[p] >= 2]
    assert places == {1: eligible[0], 2: eligible[1], 3: eligible[2]}
    assert 1 not in places.values()


def test_games_csv_keeps_the_order_and_names_mistakes(free):
    d = free([2000, 1900, 1800])
    path = d / "games.csv"
    cols = ["Game", "White ID", "Black ID", "White win", "Draw", "Black win", "Handicap", "Komi"]
    write_table(path, cols, [[2, 1, 3, "", "", "x", 0, 6.5], [None, 2, 3, "", "", "", None, None],
                             [1, 1, 2, "x", "", "", 0, 6.5]])
    log = load_games(d)
    assert [(g.number, g.game.white, g.game.black) for g in log.games] == [(1, 1, 2), (2, 1, 3), (3, 2, 3)]
    assert log.missing_handicap == {3} and [g.number for g in log.running] == [3]
    write_table(path, cols, [[1, 1, 2, "x", "", "", 0, 6.5], [1, 2, None, "", "", "", 0, 6.5],
                             [1, 3, 1, "", "", "", 0, 6.5]])
    with pytest.raises(TableError) as e:
        load_games(d)
    assert "games.csv, row 3: give the IDs of both players" in str(e.value)
    assert "games.csv, row 4: game 1 is already in row 2" in str(e.value)
    write_table(path, cols, [[1, 1, 9, "x", "", "", 0, 6.5]])
    with pytest.raises(TournamentError, match="games.csv, game 1: unknown player ID 9"):
        Tournament.load(d)


def test_the_looking_list_is_kept_in_a_file(free):
    d = free([2000, 1900, 1800])
    assert load_looking(d) == []
    save_looking(d, [Looking(3, "10:05"), Looking(1, "10:07")], labels(3))
    assert load_looking(d) == [Looking(3, "10:05"), Looking(1, "10:07")]


# ---------------------------------------------------------------- the workflow

from gotourney import workflow  # noqa: E402


def test_looking_starting_games_and_results(free):
    d = free([2300, 2000, 1950, 1500])
    for pid in (2, 1, 3, 2):                                  # 2 twice: keeps its place
        workflow.set_looking(d, pid)
    s = workflow.free_state(d)
    assert [x.player for x in s.looking] == [2, 1, 3]
    fg = workflow.start_free_game(d, 1, 3)
    # handicap from the current TGoR: 2300 vs 1950 -> 3 stones, the stronger player takes White
    assert (fg.number, fg.game.white, fg.game.black, fg.game.handicap, fg.game.komi) == (1, 1, 3, 3, 0.5)
    s = workflow.free_state(d)
    assert [x.player for x in s.looking] == [2] and s.playing == {1: 1, 3: 1}
    with pytest.raises(workflow.Problem) as e:
        workflow.set_looking(d, 1)
    assert e.value.code == "playing"
    with pytest.raises(workflow.Problem):
        workflow.start_free_game(d, 3, 2)
    fg2 = workflow.start_free_game(d, 2, 4)                  # players need not be on the list
    assert fg2.number == 2
    workflow.set_free_result(d, 1, "black")
    s = workflow.free_state(d)
    assert s.playing == {2: 2, 4: 2} and s.played[3] == 1 and s.ratings[3] > 1950
    row = read_table(d / "games.csv").rows[0]
    assert (row.text("Game"), row.text("Round"), row.text("White TGoR"), row.text("Black win")) == ("1", "1", "2300", "x")
    # the next game of player 3 uses the TGoR after game 1
    fg3 = workflow.start_free_game(d, 3, 1)
    assert fg3.game.handicap == int(abs(s.ratings[1] - s.ratings[3]) // 100)
    with pytest.raises(workflow.Problem) as e:
        workflow.delete_free_game(d, 1)
    assert e.value.code == "game_has_result"
    workflow.delete_free_game(d, 3)
    assert [g.number for g in workflow.free_state(d).games] == [1, 2]


def test_suggestions_avoid_rematches_and_prefer_close_ratings(free):
    d = free([2300, 2250, 1800, 1750, 1500])
    save_games(d, games((1, 2, W)), labels(5))
    for pid in (1, 2, 3, 4, 5):
        workflow.set_looking(d, pid)
    s = workflow.free_state(d)
    pairs = workflow.suggest_pairs(s)
    assert pairs == [(2, 3), (4, 5)]                          # 1-2 is a rematch; 1 is left over
    assert workflow.suggest_opponents(s, 1)[:2] == [3, 4]     # never 2 (already played)
    assert 2 not in workflow.suggest_opponents(s, 1)
    assert workflow.suggest_opponents(s, 3)[0] == 4


def test_free_play_functions_refuse_a_round_tournament(make_tournament):
    d = make_tournament([(2000,), (1900,)])
    with pytest.raises(workflow.Problem) as e:
        workflow.free_state(d)
    assert e.value.code == "not_free"


# ---------------------------------------------------------------- the web page

import re  # noqa: E402


def _web(d):
    from tests.test_web import client_for
    return client_for(d)


def _messages(html):
    return re.findall(r'<p class="msg [^"]*">([^<]*)</p>', html)


def test_creating_a_free_play_tournament_in_the_browser(tmp_path):
    from tests.test_web import client_for, page, post
    app, c = client_for()
    html = page(post(c, app, "/create", name="Side Event", rounds="5", language="en", format="free",
                     folder=str(tmp_path)))
    assert load_config(tmp_path / "Side Event").free
    assert "Register the players" in html and 'href="/free"' in html              # the Games page in the menu
    assert "Rounds" not in re.search(r'<p class="muted">\s*(.*?)</p>', html, re.S).group(1)


def test_the_games_page(free):
    from tests.test_web import page, post
    d = free([2300, 2000, 1950, 1500])
    app, c = _web(d)
    html = page(c.get("/free"))
    assert "Nobody is looking for a game." in html and "No game is running." in html
    for pid in (1, 2, 3):
        html = page(post(c, app, "/free/looking", player=str(pid), on="1"))
    assert "Looking for a game (3)" in html
    assert "vs 1k P3 X · H0" in html                         # P2's best suggestion (2000 vs 1950)
    assert "Suggested pairs for everyone on the list" in html
    html = page(post(c, app, "/free/start", a="2", b="3"))
    assert "Game 1 started: P2 X (White) – P3 X (Black), handicap 0, komi 6.5." in _messages(html) or \
        "Game 1 started: P3 X (White) – P2 X (Black), handicap 0, komi 6.5." in _messages(html)
    assert "Looking for a game (1)" in html and "Running games (1)" in html
    html = page(post(c, app, "/free/start", a="2", b="4"))
    assert "P2 X is still playing game 1. Enter its result first." in _messages(html)
    html = page(post(c, app, "/free/result", game="1", result="white"))
    assert "Running games (0)" in html and "Finished games (1)" in html
    html = page(post(c, app, "/free/start", a="2", b="3"))
    assert "P2 X and P3 X have played each other before." in _messages(html)
    html = page(post(c, app, "/free/delete", game="2"))
    assert "Game 2 deleted." in _messages(html)
    html = page(post(c, app, "/free/delete", game="1"))
    assert "Game 1 has a result. Clear the result first." in _messages(html)
    html = page(post(c, app, "/free/looking", player="1", on="0"))
    assert "Nobody is looking for a game." in html
    html = page(c.get("/dashboard"))
    assert "Free play is under way" in html and "1 games so far, 0 running" in html


def test_the_games_page_in_german_and_not_in_a_round_tournament(free, make_tournament):
    from tests.test_web import client_for, page, post
    d = free([2000, 1900])
    app, c = _web(d)
    c.set_cookie("lang", "de")
    html = page(post(c, app, "/free/start", a="1", b="2"))
    assert "Partie 1 begonnen" in " ".join(_messages(html)) and "Laufende Partien (1)" in html
    other = make_tournament([(2000,), (1900,)])
    app, c = client_for(other)
    assert c.get("/free").status_code == 302
    assert 'href="/free"' not in page(c.get("/dashboard"))


def test_summary_standings_title_and_end_documents_in_free_play(free):
    from gotourney.i18n import builtin
    from gotourney.summary import summary_sections
    from gotourney.wall import WallError
    d = free([2000, 1900, 1800])
    cfg = load_config(d)
    sections = dict(summary_sections(cfg, builtin("de")))
    assert "Eine Partie finden" in sections and "Auslosung" not in sections
    assert any("mindestens 3 Partien" in p for p in sections["Sieger"])
    assert not any("Joker" in p for ps in sections.values() for p in ps)
    save_games(d, games((1, 2, W), (2, 3, None)), labels(3))
    t = Tournament.load(d)
    with pytest.raises(WallError, match=r"game\(s\) 2 still running"):
        write_wall_list(t)
    with pytest.raises(workflow.Problem) as e:
        workflow.pair(d, 1)
    assert e.value.code == "free_no_rounds"


def test_the_settings_page_in_free_play(free):
    from tests.test_web import page, post
    d = free([2000, 1900])
    app, c = _web(d)
    html = page(c.get("/settings"))
    assert "Format: free play" in html and 'name="rounds" value="5"' in html and 'type="hidden" name="rounds"' in html
    assert 'name="pz_min_games_1" value="3"' in html
    version = re.search(r'name="version" value="([^"]+)"', html).group(1)
    form = {"version": version, "name": "Side", "class": "A", "time": "30", "rounds": "5", "language": "en",
            "translation_file": "translation.toml", "k_factor": "3", "top_bar": "3d", "reduction": "0",
            "floor": "20k", "komi_even": "6.5", "komi_handicap": "0.5", "random_seed": "1", "pair_by": "tgor",
            "gor_outdated_years": "5", "rank_gor_tolerance": "300",
            "pz_type_0": "place", "pz_places_0": "1", "pz_min_games_0": "4",
            "game_rules": "japanese", "time_system": "byoyomi", "byoyomi_periods": "5", "byoyomi_seconds": "30"}
    assert "Settings saved" in page(post(c, app, "/settings", **form))
    cfg = load_config(d)
    assert cfg.free and [(p.type, p.places, p.min_games) for p in cfg.awards.prizes] == [("place", [1], 4)]


def test_standings_pdf_in_free_play(free):
    d = free([2000, 1900, 1800, 1700])
    save_games(d, games((1, 2, W), (3, 4, B), (1, 3, W), (2, 4, None)), labels(4))
    out = workflow.make_standings(d)
    assert out.pdf and out.pdf.exists() and not out.pdf_error


def test_the_players_may_agree_on_another_handicap(free):
    from tests.test_web import page, post
    d = free([2300, 1950, 1800, 1700])
    fg = workflow.start_free_game(d, 3, 1, handicap=0)          # agreed: even game instead of 5 stones
    assert (fg.game.handicap, fg.game.komi) == (0, 6.5)
    fg = workflow.update_free_game(d, 1, handicap=2)             # changed while running: weaker takes black
    assert (fg.game.white, fg.game.black, fg.game.handicap, fg.game.komi) == (1, 3, 2, 0.5)
    fg = workflow.update_free_game(d, 1, swap=True)
    assert (fg.game.white, fg.game.black) == (3, 1)
    app, c = _web(d)
    html = page(c.get("/free"))
    assert 'action="/free/game"' in html and "automatic (from TGoR)" in html
    html = page(post(c, app, "/free/game", game="1", handicap="4"))
    assert "Game 1: handicap 4, komi 0.5." in _messages(html)
    html = page(post(c, app, "/free/start", a="2", b="4", handicap="1"))
    assert any(m.startswith("Game 2 started") and "handicap 1," in m for m in _messages(html))
    workflow.set_free_result(d, 1, "white")
    with pytest.raises(workflow.Problem) as e:
        workflow.update_free_game(d, 1, handicap=0)
    assert e.value.code == "game_has_result"
    assert workflow.free_state(d).games[0].game.handicap == 4


def test_standings_columns_can_be_chosen(make_tournament):
    from gotourney.config import ConfigError
    d = make_tournament([(2000,), (1900,)], standings_columns='["name", "Age group", "wins", "tgor"]')
    assert load_config(d).output.standings_columns == ["name", "Age group", "wins", "tgor"]
    assert workflow.make_standings(d).pdf.exists()
    toml = d / "tournament.toml"
    toml.write_text(toml.read_text(encoding="utf-8").replace('"Age group", "wins"', '"Age group", "colour"'), encoding="utf-8")
    with pytest.raises(ConfigError, match="'colour' is not a column"):
        load_config(d)


def test_standings_columns_on_the_settings_page(make_tournament):
    from tests.test_web import client_for, page, post
    d = make_tournament([(2000,), (1900,)], standings_columns='["place", "name", "Age group", "tgor"]')
    app, c = client_for(d)
    html = page(c.get("/settings"))
    names = re.findall(r'name="standings_col" value="([^"]+)"( checked)?', html)
    assert [n for n, on in names if on] == ["place", "name", "Age group", "tgor"]
    assert [n for n, on in names if not on][:2] == ["rank", "country"]
    version = re.search(r'name="version" value="([^"]+)"', html).group(1)
    form = {"version": version, "name": "Cup", "class": "A", "time": "60", "rounds": "3", "language": "en",
            "translation_file": "translation.toml", "k_factor": "3", "top_bar": "3d", "reduction": "0",
            "floor": "20k", "komi_even": "6.5", "komi_handicap": "0.5", "random_seed": "1", "pair_by": "tgor",
            "gor_outdated_years": "5", "rank_gor_tolerance": "300", "xf_name_0": "Fee paid",
            "game_rules": "japanese", "time_system": "byoyomi", "byoyomi_periods": "5", "byoyomi_seconds": "30"}
    data = {"csrf": app.config["CSRF"], **form,
            "standings_cols_shown": "1", "standings_col": ["tgor", "name", "Age group", "wins"]}         # Age group is removed as a field
    html = page(c.post("/settings", data=data, follow_redirects=True))
    assert "Settings saved" in html
    assert load_config(d).output.standings_columns == ["tgor", "name", "wins"]

