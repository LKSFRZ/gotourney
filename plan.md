# gotourney: history of decisions

This file records **what was decided, when and why**. It does not describe how the program
works today. For that, see the code and tests, `CLAUDE.md` and the guides (`docs/guide.html`).
The original questions and answers are kept in `questions.md` (Q0–Q43, Nov 2026) and
`questions_claude.md` (Dec 2026). "Q12" below means question 12 in `questions.md`.

Superseded decisions are ~~struck through~~, followed by what replaced them.

## Tournament format (source: `tournament rules.txt`, Nov 2026)

- Every player has a tournament rating **TGoR** that starts at their EGD GoR. After each round,
  TGoR is updated with the EGD rules but a higher k-factor. Pairing goes by TGoR difference,
  with no rematches and a configurable penalty for players from the same club. The winner has
  the highest TGoR. Any handicap may be played, and full handicap is the default.
- It is not a McMahon tournament, so there are no MMS columns anywhere (Q18).

## Rating

- Current 2021 EGD formula, with `con` multiplied by `k_factor` and **no bonus term** (Q1, Q2).
  Handicap enters as in the EGD system: H stones count as 100·(H − 0.5) points. Komi does
  not enter the formula (Q9, Q43). The formula was checked against the `skillratings` EGF
  implementation, because the EGD calculator blocks automated access.
- All games of a round are rated from the TGoR values before the round, and everyone is
  updated together (Q3).
- Full precision internally, rounded only for display (Q17, Q22).
- Starting value is the current EGD GoR on registration day (Q5). Players without a GoR start
  at their declared rank: 1k = 2000, 1d = 2100, 100 points per rank (Q4). The director may
  overwrite the GoR column and gets a warning when action is needed (Q23): last EGD tournament
  more than 5 years ago, or rank and GoR more than 300 points apart (Q39).
- **Top bar** (2026-11-05): starting TGoR = min(GoR, bar). The default is 3d = 2300, and "none"
  switches it off. The tie-break and the "Start GoR" column on the wall list and in the `.h9`
  use the **real** GoR (confirmed Dec 2026).
- Large rating swings for weak players at k_factor 3 are accepted (Dec 2026).
- Skipped rounds (joker, absent) and forfeits leave TGoR unchanged (Q13, Q16).

## Handicap and komi

- Full handicap by default, set per game in the round file. Players may agree on another
  handicap, which is then entered by hand. "Full minus N" is a setting, and the handicap is
  capped at 9 (Q8).
- Rounding of the TGoR difference: ~~nearest 100 (Q6)~~, then ~~halves round down (Q24)~~,
  now **always rounded down**: one stone per full 100 points (2026-11-07).
- **Handicap floor** (2026-11-07): for the handicap, ratings below 20k count as 20k. This is a
  setting, and "none" switches it off.
- Two komi settings, one for even games and one for handicap games (Q7, Q25). Handicap 1
  means the weaker player takes black with no stones and komi 0.5 (Q26). With "full minus N",
  a result of 1 stone stays a handicap-1 game (Q27).
- `.h9` header `HA[h<reduction>]`: ~~the implicit handicap never exceeds 9 − reduction~~, and a
  per-game handicap overrides it (Q41).
- **Reduce first, then cap** (2026-12-20, user's decision after a test tournament where a 24k got only
  7 stones against a 2k in an h2 tournament): the default handicap is `min(full − reduction, 9)`, so
  large differences still get 9 stones. Supersedes the Q41 rule "never exceeds 9 − reduction". The
  `.h9` writes every game's handicap explicitly, so the header only describes the setting.

## Pairing

- Minimise the **sum of squares** of `|ΔTGoR| + penalties` with blossom matching (Q10).
- Same-club penalty added to the TGoR difference (Q11). ~~One `club_penalty` setting~~
  became **configurable pairing rules** (`[[pairing.rules]]`: avoid_same, prefer_same,
  forbid_same, require_same, with values or groups) together with extra player fields with
  dropdowns, e.g. "children preferably against children" (2026-11-07).
- Rematches are forbidden for the algorithm, but the director may pair them by hand (Q12).
  Forfeited games count as played (Q40).
- Odd rounds: players marked as joker may sit out, and there may be several (Q13, Q28). The
  joker with the most games played sits out. If tied, random with a stored seed (Q38). With no
  joker available, the director is asked to nominate one (Q30). Jokers get a TGoR and appear
  on the wall list and in the `.h9` (Q29).
- Colours in even games are balanced across rounds, counting only even games (Q14, Q31).
- Board 1 has the highest TGoR (Q15).
- Hand pairings are made before the automatic pairing, which only pairs the rest (Q37).
  ~~A "Manual" column~~ became **finalized boards** plus `gotourney start` and latecomers
  paired after the start (2026-11-07). Old files with "Manual" are still read.
- **Pairing options** (Dec 2026): setting `pairing.pair_by`, per tournament, changeable between
  rounds: `tgor` (default) = |ΔTGoR|; `start` = difference of the start TGoR. Handicap, colours
  and board order always follow the current TGoR. ~~Start value = real GoR~~ → **start TGoR,
  capped at the top bar**.
- ~~`cross` = ((TGoR_A − Start_B)² + (TGoR_B − Start_A)²)/2~~ (the user's idea: a group winner should
  meet someone actually stronger). **Dropped** after analysis: it equals pairing by (Start + TGoR)/2
  plus a penalty when both players moved the same way, so it keeps the leaders apart; with equal
  players every pair costs the same (arbitrary pairing, 0–3 unbeaten players instead of exactly one);
  and it pairs a riser with a stronger player who has fallen, a weak test. Simulation
  (scratch/sim_modes.py): in 3 rounds only a third of its unbeaten players met one stronger
  opponent; in 5 rounds it behaved like `tgor`. Accepted instead: in short tournaments a group
  winner under `tgor` may not meet anyone stronger, but the rating limits what that is worth
  (3/3 against equals at 2000 ends at ~2087, below 2/3 at 2100).

## Results, standings and the wall list

- Results: jigo counts ½, and forfeits count as not played (Q16, Q42). ~~Typed results
  (`1-0`, `0-1`)~~ became **`x` marks** in White win / Draw / Black win columns (2026-11-05).
- Tie-break: lower starting GoR, then random (Q17).
- An editable `wall_list.ods` is written, and the `.h9` is generated from it (Q34). The `.h9`
  uses the EGD format of `T260926G.h9` without MMS. The score columns are
  `Wins StartGoR FinalTGoR` (Q32). Forfeits are written as `0=` (Q33), and players without a
  PIN get an empty `|` field (Q36). The header metadata comes from settings, and TC stays
  empty because the EGD assigns it (Q35).
- The EGD upload matters (Q19). As of Dec 2026, no `.h9` has been uploaded yet.

- **Performance** (Dec 2026): wins minus expected wins over the games played (forfeits excluded).
  ~~Expectation from the TGoR before each round~~ → **from both players' real starting GoR** (GoR
  column, not capped) and the handicap played, so neither the top bar nor earlier rounds' luck
  change it (user's decision). Shown on the standings page ("Perf." / "Leist.") and in
  `standings.csv`; prize type `performance` (its slide shows the value). Not a tie-break, not a
  ranking.

- **Decimal point in all printouts** (Dec 2026): the award slides and the one-page system summary
  use a decimal point in every language, like the CSV files (user's decision; before, German and
  French PDFs used a comma).

- **Editable players table** (Dec 2026, user's test before 1.0.0): the players page shows all
  fields of every registered player in a table that is edited in place and sortable by any
  column, with **one save button for the whole table** (user's choice over saving each cell).
  Only changed rows are sent and saved; all are checked first, and if one is wrong nothing is
  saved (`workflow.save_player_table`). A players.csv changed elsewhere meanwhile (mtime/size
  stamp) is refused, with the changes shown again. ~~The single-player form stays~~ →
  **form removed** (user: superfluous). ~~The table's first line is the new player, with the
  EGD autocomplete~~ → (user: no saving after each player) **an EGD search field and an "Add player"
  button above the table**: choosing a player adds a filled-in line, the button an empty one; any
  number of new lines are saved together with the changed rows (IDs in the order added). Removing: ✕ per row, only for players in no
  round. The "replace another person" guard applies to table rows.

## Files and interfaces

- Python command line tools, with ~~LibreOffice `.ods` files~~ **CSV files** (Dec 2026) as the only
  record. Every file can be edited by hand between steps (first session, Q21).
- **CSV instead of `.ods`** (Dec 2026, feedback from another organizer: simpler, also opens in
  Excel): `;` as separator, UTF-8 with BOM, decimal point regardless of language (user's decision).
  Reading is tolerant of either separator, encoding and decimal mark. `.ods` support was dropped
  completely, since no real tournament had used it. The extra sheets were dropped too ("Not
  playing" and "Participants" in round files, "TGoR history" in the wall list). The sitting-out
  joker is now recomputed, and the TGoR history is in `standings.csv`. The lock check also
  covers Excel on Windows.
- **Registration in the standings** (2026-12-20, user's request): the standings PDF always has a column
  for every round; rounds still to come show ✓ (registered) or ✘ (not registered, bold on a grey cell), so players can
  spot a forgotten registration change on the posted standings before the next round is paired.
- **Columns of the standings PDF** (2026-12-20, user's request): `output.standings_columns` lists them in
  order (place, name, rank, country, club, tgor, start, wins, performance, rounds, or an additional
  field). The default is the former fixed set. Also on the Settings page (tick and order with arrows); a
  removed additional field drops out of the list when the settings are saved.
- Printouts (2026-11-05/07): pairing PDF by board and alphabetical, standings cross table,
  award ceremony slides with prizes and full club names, and a one-page summary of the system.
  They come in English, German or French, or a custom language from a translation file.
- **Web interface** (decided 2026-11-07): directors run a whole tournament without
  supervision and without the terminal. It runs locally on `127.0.0.1` and is used next to
  LibreOffice (files are read fresh, lock files are respected, writes are atomic, changes are
  saved at once). It is in German and English. The CLI stays and shares the `workflow.py`
  layer. Built in phases W0–W6 on 2026-11-07, with Flask + waitress and server-rendered pages.
  Automatic backups are made before steps that can't be undone.
- **Packaged program** (W6, 2026-11-07): PyInstaller builds for Windows, macOS (Apple
  Silicon) and Linux, built by GitHub Actions, with a release for each `v*` tag. A small Tk
  launcher opens the browser. The programs are not signed. v0.2.0 was released on
  2026-11-08 under the MIT license.
- The Tk registration window (`gotourney gui --classic`) is kept for now and may be revised
  (Dec 2026).
- **Players typed into players.csv by hand are never matched silently** (2026-12-20, user's
  request). Before, a name with first name that matched exactly one EGD player was taken as that
  player, and a name with a rank that the EGD search did not find at all was registered as "not
  in the EGD" - a namesake or a misspelling could slip through. Now every name row needs the
  director's choice: a single exact match is preselected (web) or the default answer (CLI), but
  not when the typed country, club or rank (more than 3 grades apart) disagrees. A name with no
  similar EGD player, or a PIN not in the EGD, needs "not in the EGD" confirmed. A PIN in the EGD
  is still taken directly. `players complete --yes` takes only the single exact matches.

## Later / optional

- Read-only view for a projector and players' phones on the venue network.
- Helpers entering results on a second device.
- Accessibility and small laptop screens. Code signing. Intel Mac builds.
- **Ideas for running the tournament more safely** (2026-12-20, saved for later, nothing decided):
  - Copy players from another tournament (e.g. the main tournament's players into a side tournament).
  - Warn before a player's rank or GoR is changed once games have been played: the starting TGoR
    changes, so every TGoR and the standings already posted change too.
  - Before "Start round", compare the pairing with the registration and ask if they differ
    (paired but not registered, registered but not paired). In a started round, show a player who
    is on a board but not registered on the Overview and the round page (today only the command
    line says so), with a button to release the board and pair again.
  - Restore a backup in the browser (backing up the current state first, so a restore can be undone).
  - A second backup folder, e.g. on a USB stick, written automatically after each step, in case the
    laptop fails.
  - Certificates for prize winners (PDF with name, place, tournament and date).
  - More statistics in the summary (e.g. the biggest upset, the longest winning streak).
- **Ideas to make the program easier to reach** (2026-12-20, saved for later, nothing decided):
  - Publish results online, read-only: an export or upload of standings and pairings as a simple
    web page (club website or a free static host).
  - Venue view on the local network (see the read-only view above): pairings, standings and the
    free-play looking list on phones and a projector, without internet.
  - Import online pre-registrations (form exports, EGD registration lists), completed from the EGD.
  - A built-in demo tournament ("Try it" on the start page).
  - An update notice in the start window (off unless wanted: it contacts GitHub).
  - A check of the web pages for screen readers, keyboard use, contrast and small screens.
  - More UI languages (the PDFs already have French).
  - **Public hosting** as the main way to run a tournament was discussed and not recommended:
    it needs accounts, server storage instead of editable files, GDPR obligations for player data
    (some players are minors), someone to run the server, and internet at the venue, where the
    program works offline today. The read-only publishing and the venue view cover most of the
    benefit.
- **No McMahon mode** (2026-12-20, user's decision): established free McMahon programs exist, and
  gotourney's point is TGoR.
- **Free play format** (2026-12-20, wanted as a side tournament at the January 2027 event; last
  year's was run in OpenGotha with as many rounds as needed to fit all games). No rounds to pair;
  players come to the TD when they are looking for a game, play anyone and play as many games as
  they like. Decisions:
  - Same `tournament.toml`, `tournament.format = "free"` (default `"rounds"`); `tournament.rounds`
    is ignored. All other sections apply unchanged. The format is chosen when the tournament is
    created.
  - The record is `games.csv`, one row per game in starting order (game number, start time,
    players, handicap, komi, result marks). Running games have no result yet. `looking.csv` lists the
    players who have asked the TD for a game; a player leaves it when a game starts.
  - Rounds are derived, not stored: each game goes into the round after the latest round of either
    player, so every player has at most one game per round and keeps the order of their games.
    TGoR is then computed exactly as in the round format, and standings, wall list and `.h9` work
    unchanged. Before each game, a player's TGoR is the one after all of their earlier games, which
    is what the handicap at the start is computed from (stored per game).
  - Ranking by TGoR. Prizes get `min_games` (also usable in the round format); place prizes count
    only players with enough games. Rematches are allowed but never suggested.
  - The program suggests opponents (blossom matching over the looking players, no rematches,
    pairing rules apply), but the players decide.
  - players.csv has no R columns in this format.
