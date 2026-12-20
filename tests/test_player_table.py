"""The editable table of registered players (web) and workflow.save_player_table."""
import re

import pytest

from gotourney import workflow
from gotourney.players import load_players
from tests.test_web import client_for, page, post


def players(d):
    return {p.id: p for p in load_players(d, 3, ["Fee paid", "Age group"]).players}


def row(p, **changes):
    data = dict(surname=p.surname, first_name=p.first_name, rank=str(p.rank or ""),
                gor=f"{p.gor:g}", pin=p.pin, country=p.country, club=p.club, joker=p.joker,
                rounds=set(p.rounds), notes=p.notes, extra=dict(p.extra))
    data.update(changes)
    return workflow.PlayerData(**data)


def test_save_player_table_changes_several_players(make_tournament):
    d = make_tournament([(2000, "HH"), (1800,), (1500,)])
    ps = players(d)
    changed, _ = workflow.save_player_table(d, {
        1: row(ps[1], club="B", notes="late", rounds={1, 2}),
        3: row(ps[3], gor="1550", extra={"Age group": "u11", "Fee paid": "yes"})})
    assert sorted(p.id for p in changed) == [1, 3]
    ps = players(d)
    assert ps[1].club == "B" and ps[1].notes == "late" and ps[1].rounds == {1, 2}
    assert ps[3].gor == 1550 and ps[3].extra == {"Age group": "U11", "Fee paid": "yes"}   # dropdown spelling
    assert ps[2].surname == "P2"


def test_save_player_table_is_all_or_nothing(make_tournament):
    d = make_tournament([(2000,), (1800,)])
    ps = players(d)
    before = (d / "players.csv").read_bytes()
    with pytest.raises(workflow.Problem) as e:
        workflow.save_player_table(d, {1: row(ps[1], club="B"), 2: row(ps[2], gor="abc")})
    assert e.value.code == "table_invalid" and list(e.value.data["errors"]) == [2]
    assert (d / "players.csv").read_bytes() == before


def test_player_table_page(make_tournament):
    d = make_tournament([(2000, "HH"), (1800,), (1500,)])
    app, c = client_for(d)
    html = page(c.get("/players"))
    assert 'id="player-table"' in html and 'name="p2_surname"' in html and 'name="p3_round_2"' in html
    assert 'name="p1_extra_1"' in html                       # extra fields are columns too
    assert html.count('data-sort=') >= 12                    # every column can be sorted
    stamp = re.search(r'name="stamp" value="([^"]*)"', html).group(1)
    form = {k: v for k, v in re.findall(r'name="(p2_[a-z_0-9]+)" value="([^"]*)"', html)}
    form.update({"p2_club": "M", "p2_round_1": "on", "p2_round_3": "on", "p2_joker": "on"})
    r = post(c, app, "/players/table", stamp=stamp, changed="2", **form)
    assert "Saved 1 changed player(s)" in page(r)
    p2 = players(d)[2]
    assert p2.club == "M" and p2.rounds == {1, 3} and p2.joker and p2.surname == "P2"


def test_player_table_nothing_changed_and_errors(make_tournament):
    d = make_tournament([(2000,), (1800,)])
    app, c = client_for(d)
    html = page(c.get("/players"))
    stamp = re.search(r'name="stamp" value="([^"]*)"', html).group(1)
    assert "Nothing was changed" in page(post(c, app, "/players/table", stamp=stamp, changed=""))
    r = post(c, app, "/players/table", stamp=stamp, changed="1", p1_surname="", p1_gor="2000")
    assert r.status_code == 422 and "Nothing was saved: 1 row(s)" in page(r)
    assert "surname is required" in page(r) and 'data-start-changed="true"' in page(r)
    assert players(d)[1].surname == "P1"


def test_player_table_notices_changes_made_elsewhere(make_tournament):
    d = make_tournament([(2000,), (1800,)])
    app, c = client_for(d)
    html = page(c.get("/players"))
    stamp = re.search(r'name="stamp" value="([^"]*)"', html).group(1)
    workflow.save_player_table(d, {2: row(players(d)[2], notes="changed elsewhere")})
    r = post(c, app, "/players/table", stamp=stamp, changed="1", p1_surname="Neu", p1_gor="2000",
             p1_round_1="on", p1_round_2="on", p1_round_3="on")
    assert r.status_code == 409 and "changed elsewhere in the meantime" in page(r)
    assert 'value="Neu"' in page(r)                           # the change is shown again
    assert players(d)[1].surname == "P1" and players(d)[2].notes == "changed elsewhere"


def test_german_player_table(make_tournament):
    d = make_tournament([(2000,)])
    app, c = client_for(d)
    c.get("/lang/de")
    html = page(c.get("/players"))
    assert "Änderungen speichern" in html and "Letztes EGD-Turnier" in html
