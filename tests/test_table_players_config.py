import pytest
from typer.testing import CliRunner

from gotourney.cli import app
from gotourney.config import ConfigError, load_config, parse_config
from gotourney.models import Player
from gotourney.table import TableError, number, read_table, write_table
from gotourney.players import load_players, save_players, starting_rating
from gotourney.rank import Rank


def test_table_roundtrip(tmp_path):
    path = tmp_path / "t.csv"
    write_table(path, ["A", "B", "C"],
                [[1, "two  spaces", None], ["x", 2.5, "multi\nline; with separator"], [None, None, None], [6.0, True, False]])
    raw = path.read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf")                      # BOM: Excel reads it as UTF-8
    assert raw.decode("utf-8-sig").splitlines()[0] == "A;B;C"
    sheet = read_table(path)
    assert sheet.header == ["A", "B", "C"]
    assert len(sheet.rows) == 3
    assert sheet.rows[0].get("a") == "1" and sheet.rows[0].text("A") == "1"
    assert sheet.rows[0].text("B") == "two  spaces" and sheet.rows[0].get("C") is None
    assert sheet.rows[1].text("B") == "2.5"                       # decimal point in every language
    assert number(sheet.rows[1].text("B")) == 2.5 and number("2.5") == 2.5
    assert sheet.rows[1].text("C") == "multi\nline; with separator"
    assert sheet.rows[1].line == 3
    assert (sheet.rows[2].text("A"), sheet.rows[2].text("B"), sheet.rows[2].text("C")) == ("6", "x", "")


@pytest.mark.parametrize("data", [
    "A,B\r\n1,Müller\r\n".encode("utf-8"),                     # comma separated (e.g. LibreOffice default)
    "A\tB\n1\tMüller\n".encode("utf-8"),                         # tab separated
    "A;B\r\n1;Müller\r\n".encode("cp1252"),                       # "CSV" saved by Excel on Windows
    "\ufeffA;B\r\n1;Müller\r\n\r\n;\r\n".encode("utf-8"),        # BOM, empty rows at the end
])
def test_table_reads_files_saved_by_other_programs(tmp_path, data):
    path = tmp_path / "t.csv"
    path.write_bytes(data)
    sheet = read_table(path)
    assert sheet.header == ["A", "B"]
    assert [(r.text("A"), r.text("B")) for r in sheet.rows] == [("1", "Müller")]


def test_table_missing_file(tmp_path):
    with pytest.raises(TableError):
        read_table(tmp_path / "nope.csv")


def sample_players():
    return [
        Player(1, "Maekawa", "Kaku", Rank.parse("6d"), 2543, pin="20633162", country="DE",
               club="K", rounds={1, 2, 3}),
        Player(2, "Doe", "John", Rank.parse("5k"), None, joker=True, rounds={2}),
    ]


def test_players_roundtrip(tmp_path):
    save_players(tmp_path, sample_players(), rounds=3)
    loaded = load_players(tmp_path, rounds=3)
    assert loaded.warnings == []
    a, b = loaded.players
    assert (a.id, a.name, str(a.rank), a.gor, a.pin, a.club, a.rounds, a.joker) == \
        (1, "Maekawa Kaku", "6d", 2543, "20633162", "K", {1, 2, 3}, False)
    assert b.gor is None and b.joker and b.rounds == {2}
    assert starting_rating(a) == 2543
    assert starting_rating(b) == 1600


def test_players_errors_name_the_row(tmp_path):
    from gotourney.players import columns
    write_table(tmp_path / "players.csv", columns(2),
                [[1, "A", "a", "3k", ""], [1, "B", "b", "xx", ""]])
    with pytest.raises(TableError) as e:
        load_players(tmp_path, rounds=2)
    assert "row 3" in str(e.value)


def test_config_validation():
    with pytest.raises(ConfigError):
        parse_config({"handicap": {"komi_even": 5.5}})
    with pytest.raises(ConfigError):
        parse_config({"handicap": {"reduction": 10}})
    cfg = parse_config({"tournament": {"class": "B", "rounds": 4}})
    assert cfg.tournament.klass == "B" and cfg.tournament.rounds == 4


def test_cli_init(tmp_path):
    runner = CliRunner()
    target = tmp_path / "cup"
    result = runner.invoke(app, ["init", str(target), "--name", "Test Cup"])
    assert result.exit_code == 0, result.output
    cfg = load_config(target)
    assert cfg.tournament.name == "Test Cup"
    assert load_players(target, cfg.tournament.rounds).players == []
    again = runner.invoke(app, ["init", str(target)])
    assert again.exit_code == 1
