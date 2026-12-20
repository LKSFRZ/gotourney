"""Players typed into players.csv by hand (only a name or an EGD PIN) are completed from the EGD."""
import re

import pytest
from typer.testing import CliRunner

from gotourney import workflow
from gotourney.cli import app
from gotourney.completion import NOT_IN_EGD, apply, plan
from gotourney.egd import EGDPlayer, PlayerIndex
from gotourney.models import Player
from gotourney.table import read_table, write_table
from gotourney.players import columns, load_players, save_players
from gotourney.rank import Rank

EGD = [
    EGDPlayer("11111111", "Becker", "Anna", "DE", "Ber", "2d", 2213, 40, "T260301A"),
    EGDPlayer("22222222", "Becker", "Bernd", "DE", "Ham", "5k", 1590, 12, "T250901B"),
    EGDPlayer("33333333", "Müller", "Jonas", "DE", "Leip", "1k", 2010, 7, "T260101C"),
    EGDPlayer("44444444", "Schmidt", "Lena", "AT", "Wien", "12k", 905, 3, "T241010D"),
]
INDEX = PlayerIndex(EGD)
FIELDS = ["Fee paid", "Age group"]


def hand(**kw) -> Player:
    p = Player(0, kw.pop("surname", ""), kw.pop("first_name", ""), kw.pop("rank", None), kw.pop("gor", None),
               pin=kw.pop("pin", ""), rounds={1, 2, 3})
    for k, v in kw.items():
        setattr(p, k, v)
    return p


def actions(rows, registered=(), choices=None, index=INDEX):
    return [(rp.action, rp.message) for rp in plan(list(enumerate(rows, 2)), list(registered), index, None, choices)]


def test_plan_decides_per_row():
    registered = [Player(1, "Müller", "Jonas", Rank.parse("1k"), 2010.0, pin="33333333")]
    rows = [hand(pin="44444444"),                              # PIN in the EGD
            hand(pin="33333333"),                              # PIN of a registered player
            hand(pin="99999999", surname="Neu", rank=Rank.parse("3k")),   # unknown PIN (typo?): confirm
            hand(pin="99999999"),                              # unknown PIN, nothing else
            hand(surname="becker", first_name="anna"),         # exactly one EGD player: offered, not taken
            hand(surname="Becker"),                            # several -> choose
            hand(surname="Zzyzx", rank=Rank.parse("12k")),     # not in the EGD (misspelt?): confirm
            hand(surname="Zzyzx"),                             # not in the EGD, no rank
            hand(first_name="Anna")]                           # no surname, no PIN
    assert actions(rows, registered) == [
        ("egd", ""), ("duplicate", "ID 1 Müller Jonas"), ("choose", "pin_unknown"), ("missing", "pin_unknown"),
        ("choose", "confirm"), ("choose", ""), ("choose", "no_match"), ("missing", "not_in_egd_no_rank"),
        ("missing", "no_name")]
    # confirmed as "not in the EGD", both become players without EGD data
    assert actions([rows[2], rows[6]], registered, choices={2: NOT_IN_EGD, 3: NOT_IN_EGD}) == [
        ("local", ""), ("local", "")]


def test_a_single_name_match_is_preselected_unless_the_typed_data_disagrees():
    def offer(p):
        rp = plan([(2, p)], [], INDEX)[0]
        return rp.action, rp.message, rp.preselect, [c.pin for c in rp.candidates][:1]
    assert offer(hand(surname="Becker", first_name="Anna")) == ("choose", "confirm", "11111111", ["11111111"])
    assert offer(hand(surname="Becker", first_name="Anna", country="de", club="ber", rank=Rank.parse("1d"))) == (
        "choose", "confirm", "11111111", ["11111111"])
    for other in (dict(country="NL"), dict(club="Pots"), dict(rank=Rank.parse("5k"))):
        assert offer(hand(surname="Becker", first_name="Anna", **other))[1:3] == ("", "")   # nothing preselected


def test_choices_and_missing_egd_list():
    rows = [hand(surname="Becker"), hand(surname="Becker", rank=Rank.parse("9k")), hand(surname="Becker")]
    assert actions(rows, choices={2: "22222222", 3: NOT_IN_EGD, 4: NOT_IN_EGD}) == [
        ("egd", ""), ("local", ""), ("missing", "no_rank")]
    # without the EGD list nobody is silently taken as "not in the EGD"
    assert actions([hand(surname="Becker", first_name="Anna", rank=Rank.parse("2d"))], index=None) == [
        ("choose", "egd_unavailable")]


def test_apply_fills_only_empty_cells_and_uses_the_egd_spelling():
    registered = [Player(4, "X", "Y", Rank.parse("1k"), 2000.0)]
    typed = hand(surname="becker", first_name="anna", rank=Rank.parse("1d"), club="Pots")
    plans = plan([(2, typed), (3, hand(surname="Zzyzx", rank=Rank.parse("12k")))], registered, INDEX,
                 choices={2: "11111111", 3: NOT_IN_EGD})
    done, left = apply(plans, registered, fill_gor=True)
    a, z = done[0].player, done[1].player
    assert (a.id, a.surname, a.first_name, a.pin, a.country) == (5, "Becker", "Anna", "11111111", "DE")
    assert str(a.rank) == "1d" and a.club == "Pots"                   # typed values are kept
    assert (a.gor, a.egd_gor, a.egd_last_tournament) == (2213.0, 2213.0, "T260301A")
    assert "name Becker Anna" in done[0].changes and "GoR 2213" in done[0].changes
    assert (z.id, z.gor, z.pin) == (6, 900.0, "") and not left


# ---------------------------------------------------------------- players.csv

def write_hand_rows(d, rows, rounds=3):
    """Append rows (dicts column -> value, no ID) to players.csv like a director in LibreOffice."""
    pl = load_players(d, rounds, FIELDS)
    cols = columns(rounds, FIELDS)
    titles = cols
    save_players(d, pl.players, rounds, FIELDS)
    old = [[r.get(t) for t in titles] for r in read_table(d / "players.csv").rows]
    write_table(d / "players.csv", cols, old + [[row.get(t) for t in titles] for row in rows])


def test_rows_without_id_are_players_at_once(make_tournament):
    d = make_tournament([(2000,), (1990,)], rounds=3)
    write_hand_rows(d, [{"Surname": "Becker"}, {"EGD PIN": "44444444", "R2": "-", "Fee paid": "yes"}])
    pl = load_players(d, 3, FIELDS)
    assert [p.id for p in pl.players] == [1, 2, 3, 4]                 # new IDs after the highest, in row order
    assert [(line, p.id) for line, p in pl.unfinished] == [(4, 3), (5, 4)]
    assert pl.unfinished[0][1].rounds == {1, 2, 3}                    # empty round cells: plays
    assert pl.unfinished[1][1].rounds == {1, 3}                       # "-" means: not this round
    # completing one player in the form saves its ID; the other row stays "entered by hand"
    workflow.save_player(d, workflow.PlayerData(surname="Becker", first_name="Hans", rank="7k",
                                                rounds={1, 2, 3}), 3)
    pl = load_players(d, 3, FIELDS)
    assert [p.id for p in pl.players] == [1, 2, 3, 4] and [p.id for _, p in pl.unfinished] == [4]
    assert pl.by_id()[3].name == "Becker Hans"
    # removing a row entered by hand works like for any player
    workflow.remove_player(d, 4)
    assert [p.id for p in load_players(d, 3, FIELDS).players] == [1, 2, 3]


def test_players_without_rank_are_shown_and_paired_once_they_have_one(make_tournament):
    d = make_tournament([(2000,)], rounds=2)
    write_hand_rows(d, [{"Surname": "Weber", "First name": "Lena", "Rank": "3k"}, {"Surname": "Becker"}])
    t = workflow.load(d)                                              # a missing rank does not break anything
    assert sorted(t.players) == [1, 2] and [p.name for p in t.unrated] == ["Becker"]
    assert workflow.status(t).unrated == ["Becker"]
    with pytest.raises(workflow.Problem) as e:
        workflow.pair(d, 1)
    assert e.value.code == "players_unrated" and e.value.data["names"] == ["Becker"]
    workflow.save_player(d, workflow.PlayerData(surname="Becker", first_name="", rank="5k", rounds={1, 2}), 3)
    workflow.save_player(d, workflow.PlayerData(surname="Neu", first_name="", rank="5k", rounds={1, 2}))
    out = workflow.pair(d, 1)
    paired = {out.tournament.players[pid].name for g in out.games for pid in g.players()}
    assert paired == {"P1 X", "Weber Lena", "Becker", "Neu"}
    pl = load_players(d, 2, FIELDS)
    assert not pl.unfinished                                          # the IDs are in players.csv now
    assert {p.id for p in pl.players} == {pid for g in out.games for pid in g.players()}


def test_pairing_saves_the_ids_of_rows_entered_by_hand(make_tournament):
    d = make_tournament([(2000,), (1990,)], rounds=2)
    write_hand_rows(d, [{"Surname": "Weber", "First name": "Lena", "Rank": "3k"},
                        {"Surname": "Klein", "Rank": "4k"}])
    out = workflow.pair(d, 1)
    assert sorted(pid for g in out.games for pid in g.players()) == [1, 2, 3, 4]
    pl = load_players(d, 2, FIELDS)
    assert not pl.unfinished and pl.by_id()[3].name == "Weber Lena" and pl.by_id()[4].name == "Klein"


def test_completion_from_the_egd_keeps_the_ids(make_tournament):
    d = make_tournament([(2000,), (1990,)], rounds=3)
    write_hand_rows(d, [{"EGD PIN": "44444444", "Fee paid": "yes"}, {"Surname": "Becker"}])
    out = workflow.complete_players(d, INDEX)
    assert [(c.player.id, c.player.name) for c in out.completed] == [(3, "Schmidt Lena")]
    assert [rp.line for rp in out.left] == [5]
    assert any("before_completing_players" in p.name for p in (d / "backups").iterdir())
    pl = load_players(d, 3, FIELDS)
    lena = pl.by_id()[3]
    assert (str(lena.rank), lena.gor, lena.club, lena.extra) == ("12k", 905.0, "Wien", {"Fee paid": "yes"})
    assert [p.name for _, p in pl.unfinished] == ["Becker"]           # still waiting for a choice
    workflow.complete_players(d, INDEX, {5: "11111111"})
    pl = load_players(d, 3, FIELDS)
    assert not pl.unfinished and pl.by_id()[4].name == "Becker Anna"


# ---------------------------------------------------------------- web and command line

def test_web_lists_the_rows_and_completes_them(make_tournament):
    from tests.test_web import client_for, page, post
    d = make_tournament([(2000,), (1990,)], rounds=3)
    write_hand_rows(d, [{"Surname": "Becker"}, {"EGD PIN": "33333333"}, {"Surname": "Zzyzx"}])
    application, c = client_for(d)
    application.config["EGD"].index = INDEX
    application.config["EGD_FETCH"] = lambda pin: next(p for p in EGD if p.pin == pin)
    assert "Rank missing for: Becker, ID 4, Zzyzx" in page(c.get("/dashboard"))
    html = page(c.get("/players"))
    assert html.count("from players.csv</span>") == 3 and html.count("rank missing</span>") == 3   # in the list
    assert "Players typed into players.csv: please check (2)" in html and 'name="choice_4"' in html
    assert "Müller Jonas" in html and "PIN 33333333" in html
    html = page(post(c, application, "/players/complete", choice_4="22222222"))
    messages = re.findall(r'<p class="msg [^"]*">([^<]*)</p>', html)
    assert any(m.startswith("Completed Becker Bernd (ID 3): PIN 22222222") for m in messages), messages
    assert any(m.startswith("Completed Müller Jonas (ID 4)") and "EGD GoR 2010," in m for m in messages), messages
    assert "please check" not in html
    assert html.count("rank missing</span>") == 1                     # Zzyzx: to be completed in the table


def test_cli_complete_asks_for_a_choice(make_tournament):
    d = make_tournament([(2000,), (1990,)], rounds=3)
    write_hand_rows(d, [{"Surname": "Becker"}])
    import gotourney.egd as egd_module
    orig = egd_module.PlayerIndex.load
    egd_module.PlayerIndex.load = classmethod(lambda cls, directory=None, refresh=None: INDEX)
    try:
        r = CliRunner().invoke(app, ["players", "complete", "-d", str(d), "--offline"], input="1\n")
    finally:
        egd_module.PlayerIndex.load = orig
    assert r.exit_code == 0, r.output
    assert re.search(r"ID 3 Becker Anna: .*PIN 11111111", r.output)
    assert "1 player(s) completed, 0 row(s) left." in r.output


def test_web_asks_to_confirm_single_matches_and_unknown_names(make_tournament):
    from tests.test_web import client_for, page, post
    d = make_tournament([(2000,), (1990,)], rounds=3)
    write_hand_rows(d, [{"Surname": "Becker", "First name": "Anna"}, {"Surname": "Zzyzx", "Rank": "12k"},
                        {"EGD PIN": "99999999", "Surname": "Neu", "Rank": "3k"}])
    application, c = client_for(d)
    application.config["EGD"].index = INDEX
    application.config["EGD_FETCH"] = lambda pin: next((p for p in EGD if p.pin == pin), None)
    html = page(c.get("/players"))
    assert "please check (3)" in html
    assert "check that it is the same person" in html and '<option value="11111111" selected>' in html
    assert "No EGD player has a similar name" in html and "EGD PIN 99999999 is not in the EGD" in html
    # completing without a choice for the unknown ones: only the preselected match is taken
    html = page(post(c, application, "/players/complete", choice_4="11111111"))
    assert "Completed Becker Anna (ID 3)" in html and "please check (2)" in html
    html = page(post(c, application, "/players/complete", choice_5=NOT_IN_EGD, choice_6=NOT_IN_EGD))
    assert "Completed Zzyzx" in html and "Completed Neu" in html and "please check" not in html


def test_cli_offers_the_single_match_as_default_and_asks_to_confirm_unknown_names(make_tournament):
    d = make_tournament([(2000,), (1990,)], rounds=3)
    write_hand_rows(d, [{"Surname": "Becker", "First name": "Anna"}, {"Surname": "Zzyzx", "Rank": "12k"}])
    import gotourney.egd as egd_module
    orig = egd_module.PlayerIndex.load
    egd_module.PlayerIndex.load = classmethod(lambda cls, directory=None, refresh=None: INDEX)
    try:
        r = CliRunner().invoke(app, ["players", "complete", "-d", str(d), "--offline"], input="\n\n")
        assert r.exit_code == 0, r.output
        assert "is it the same person?" in r.output and "no EGD player has a similar name" in r.output
        assert re.search(r"ID 3 Becker Anna: .*PIN 11111111", r.output)           # Enter = the offered player
        assert "1 player(s) completed, 1 row(s) left." in r.output                # Zzyzx needs a confirmation
        r = CliRunner().invoke(app, ["players", "complete", "-d", str(d), "--offline"], input="0\n")
    finally:
        egd_module.PlayerIndex.load = orig
    assert "1 player(s) completed, 0 row(s) left." in r.output
