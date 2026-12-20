# CLAUDE.md

**gotourney** runs Go tournaments in the TGoR format. Every player has a tournament rating
(TGoR) that starts at their EGD GoR, capped at a "top bar". After each round, TGoR is updated
with the 2021 EGD formula, with `con` multiplied by `k_factor` and no bonus term. Pairings
minimise TGoR differences (blossom matching, no rematches), with full handicap by default. The
winner is the player with the highest final TGoR. This is not a McMahon tournament, so there
are no MMS columns anywhere (a McMahon mode was ruled out). A second format, **free play**
(`tournament.format = "free"`, for side tournaments), has no paired rounds: players pair themselves
and the rounds are derived from the game log (`freeplay.py`).

The rules come from `tournament rules.txt` and the answers in `questions.md` and
`questions_claude.md`. `plan.md` is a **history of decisions** (what was decided, when, why,
and what superseded it). Add new decisions there. Users are tournament directors in Germany,
often non-technical, who run the packaged program without supervision.

## Status (Dec 2026)

v1.0.0 hasn't been used at a real tournament yet. The first likely use is on 2027-01-08, with
the user as TD. Feedback from another organizer is being worked through (Klub wording, country
and club in the standings, the switch from `.ods` to `.csv` and the pairing options
(`pairing.pair_by`, without the dropped `cross` mode) are done). Added since: the performance
metric (wins minus expected wins from the real GoR), decimal points in all PDFs, and the players
page as one editable, sortable table (EGD search and "Add player" add new lines; one save button).
v1.0.0 is the first major release. Free play (Dec 2026) is meant for a side tournament at the
January event.

## How to work here

- Commit on your own after each finished step, on `main`. **Ask before pushing.**
- Before every push:
  - Bring all docs up to date: `docs/guide.html`, `docs/guide_de.html`, both quick-starts, the
    printed PDFs, the README, and the quick-start screenshots in `docs/img/quickstart/` if the
    UI changed.
  - Bump the **minor** version in both `src/gotourney/__init__.py` and `pyproject.toml`.
    Major versions are the user's call.
- Ask before adding a dependency. Avoid them unless one makes the program much simpler, since
  they also make the packaged program larger.
- Talk to the user in English.

## Commands

```sh
.venv/bin/pytest -q                       # ~380 tests, ~20 s; must stay green on Linux, Windows, macOS
.venv/bin/gotourney --help                # command line (src/gotourney/cli.py, typer)
.venv/bin/gotourney web -d <folder>       # web interface on 127.0.0.1:8765
.venv/bin/python packaging/build.py       # PyInstaller program -> dist/ (only for this OS)
```

CI (`.github/workflows/build.yml`) runs the tests on all three systems and builds the programs
on every push. A `v*` tag also creates a GitHub release. The version is in both
`src/gotourney/__init__.py` and `pyproject.toml`.

## Architecture (`src/gotourney/`)

- **Files are the only record.** A tournament is a folder containing `tournament.toml`,
  `players.csv`, `round_<r>.csv`, generated `standings.*`, `wall_list.csv`, `<name>.h9`, PDFs
  and `backups/`. There is no database or hidden state. Everything is recomputed from the files
  on every load (`tournament.py: Tournament.load` → `_compute`). Directors may edit any `.csv` in
  LibreOffice or Excel between steps, so parsing must tolerate hand edits and errors must name the
  file and row.
- **CSV format** (`table.py`): written with `;`, UTF-8 with BOM and a decimal point (`6.5`) in every
  language (the user's decision). Reading accepts `;`/`,`/tab, UTF-8 or
  Windows-1252, and `6,5` or `6.5`: always parse numbers with `table.number`. One table per
  file. Nothing may live only in the file that the program needs back, except what the director
  enters (e.g. the sitting-out joker is recomputed by `workflow.joker_sitting_out`). `.ods` is not
  supported any more.
- **Before writing**, refuse if the file is open elsewhere: LibreOffice's lock file
  `.~lock.<name>#`, or Excel's file lock on Windows (`workflow.is_open_elsewhere`,
  `check_writable`). Writes are atomic. Steps that can't be undone make a zip backup
  first (`workflow.backup`, keeps the newest 30).
- **`workflow.py`** is the shared layer that both the CLI and the web call. It raises
  `Problem(code, message, data)` and asks questions through a `Resolver` callback. Each
  interface turns these into its own texts. Put new logic here, not in `cli.py` or
  `web/__init__.py`.
- **Core modules:** `rating.py` (formula), `pairing.py` (networkx `max_weight_matching`,
  configurable pairing rules), `rounds.py` (round files; results are `x` marks in the White
  win / Draw / Black win columns; boards can be "finalized"), `players.py`, `rank.py`,
  `config.py` (dataclasses + `TEMPLATE` with comments; `settings.py` writes with `tomlkit` so
  comments survive), `wall.py` (wall list + `.h9`), `printing.py` / `awards.py` / `summary.py`
  (reportlab PDFs, bundled DejaVu fonts), `egd.py` (EGD API + cached `allworld_lp.zip` in
  `~/.cache/gotourney/`), `clubs.py` (`data/clubs.csv`, can be overridden per folder),
  `hints.py` / `completion.py` (next-step hints, completing hand-typed players from the EGD),
  `freeplay.py` (free play: `games.csv`, `looking.csv`, rounds derived from the games; in free play
  `Tournament.load` sets `cfg.tournament.rounds` to the derived count and `cfg.round_columns` is 0).
- **Web:** `web/__init__.py` is the Flask app (served by waitress) with Jinja templates in
  `web/templates/`. It is server-rendered and has no JS build step. UI texts are in
  `web/texts.py`, in English and German. Add every new text in both languages.
- **PDF texts:** `i18n.py` (en/de/fr + custom `translation.toml`). `test_i18n` checks that every
  language has every key.
- **Program:** `app.py` (`gotourney-app`) opens a small Tk launcher window and starts the web
  server. With arguments it acts as the CLI. `gui.py` is the old Tk registration window, still
  reachable with `gotourney gui --classic`.

## Conventions

- TGoR is kept at full precision and rounded only for display. All games of a round are rated
  from the TGoR values before the round. Forfeits count as not played, but they still block
  rematches.
- Handicap is `floor(|ΔTGoR| / 100)` minus `reduction`, then capped at 9, using the handicap floor
  (default 20k). A handicap entered per game in the round file always wins.
- The web texts must never send the user to the command line or to file columns
  (`test_web.py` enforces this). Browser-only directors must be able to do everything.
- Write user-facing text (docs, UI, messages, commit messages) in plain, short English, and in
  German where both exist. Commit messages are one plain sentence in the style of
  `git log`, with no prefixes.
- Read and write files with `encoding="utf-8"` (Windows CI depends on this).
- Docs PDFs are printed from the HTML with headless Chromium (see the README's "Development"
  section). `Guide.pdf` and `Anleitung.pdf` go in the root, and the quick-start PDFs go in
  `src/gotourney/data/docs/`. Screenshots can be taken with headless Chromium over CDP:
  `scratch/cdp_*.py` are earlier helper scripts.

## Housekeeping

- Keep scratch files, screenshots and experiments in `scratch/` (gitignored). Don't write
  outside the project folder.
- `TestTournier/` and `SimTurnier/` are the user's test tournaments, and `T260926G.h9` contains
  real data. All three are gitignored: never stage them. Stage files by name, never with
  `git add -A`.
- `build/`, `dist/` and `src/gotourney.egg-info/` are build output. Delete them when stale.
- Keep `questions.md` and the transcript `2026-11-05-224725-...txt` (untracked, leave it so)
  as records. Keep `scratch/before-history-cleanup.bundle` too.
