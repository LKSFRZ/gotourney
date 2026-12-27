# gotourney

Command line tools for running a Go tournament with **tournament ratings (TGoR)** instead of
McMahon scores. Every player starts at their EGD GoR, capped at a configurable top bar. After each
round all ratings are updated with the EGD formula, using a higher k-factor. Pairings minimise the
TGoR difference (blossom algorithm), with full handicap by default. The winner is the player with
the highest final TGoR.

The tools read and write simple table files (`.csv`, opened by a double-click in LibreOffice or Excel),
so every step can be checked and edited by hand. Features:

- **Registration** in one editable table of all players: an EGD search that autocompletes from the EGD player
  list (works offline) adds new lines, every field can be changed in place, any column can be sorted, and one
  button saves everything. You can record extra data per player, as free text or with dropdowns.
- **Pairing**, with boards you fix yourself ("finalized"), latecomers paired after the round has started, jokers for odd rounds and configurable pairing rules (avoid
  same club, children preferably against children, …). The closest opponent can be chosen by current TGoR
  (default) or by start TGoR. Each round also gets two printable pairing
  PDFs: one by board, one with all players sorted by surname.
- **Results** are entered as `x` marks in the round file. Standings are written as `.csv` and as a
  printable cross table PDF (columns chosen in the settings; rounds still to come show ✓ registered or ✘ not
  registered, so players can spot mistakes before the next pairing). The `.csv` and the standings page also show each player's **performance**: wins minus expected wins,
  with the expectation from both players' real GoR and the handicap played.
- **Wall list** and the **EGD result file** (`.h9`).
- **Award ceremony** slides (PDF), with configurable prizes (places, wins, best in a group, biggest TGoR
  gain, best performance). Club codes are shown as full club names,
  using the built-in `src/gotourney/data/clubs.csv` (from the
  [EGD club name list](https://info.go361.eu/wiki/EGD-Clubnamen) of the Karlsruher Go-Turnierhandbuch).
  A `clubs.csv` in the tournament folder can add or override clubs.
- **Free play** for side tournaments: no rounds, players choose their opponents and play as many games as
  they like. The director keeps a list of players looking for a game, the program suggests opponents, sets
  handicap and colours, and rates every game with TGoR. Prizes can require a minimum number of games.
- PDFs in English, German, French or a custom language, with your logo and club name if you like.

The full documentation is in [`Guide.pdf`](Guide.pdf) (English) and
[`Anleitung.pdf`](Anleitung.pdf) (German). Directors who use the program (not the command line) need only
the short quick-start guide: [`Quickstart.pdf`](src/gotourney/data/docs/Quickstart.pdf) /
[`Schnellstart.pdf`](src/gotourney/data/docs/Schnellstart.pdf).

## The program (no installation)

For tournament directors there is a ready-made program for **Windows**, **macOS** (Apple processor)
and **Linux**. It needs no Python.

**[⬇ Download the latest version](https://github.com/LKSFRZ/gotourney/releases/latest)**

Pick the archive for your system, unpack it and start
`GoTournament.exe` (Windows), `Go Tournament.app` (macOS) or `GoTournament/GoTournament` (Linux).
The program shows a small window and opens the web interface (see below) in the browser.
The quick-start guide is in the archive and behind *Help* in the menu.

The programs are not signed, so Windows and macOS warn on the first start; the quick-start guide
explains how to open them anyway.

The rest of this README is about installing the command line tools with Python.

## Installation (command line)

You need:

- **Python 3.11 or newer**, with Tkinter for the registration window;
- **LibreOffice** or Excel, to edit the `.csv` files (optional);
- **this project folder** on your computer.

The examples assume the folder is `TournamentOrgaTool` in your home folder.

### Linux

Ubuntu / Debian:

```sh
sudo apt install python3 python3-venv python3-tk libreoffice-calc
cd ~/TournamentOrgaTool
python3 -m venv .venv
.venv/bin/pip install -e .
source .venv/bin/activate
gotourney --help
```

Other distributions use other package names:

- Fedora: `sudo dnf install python3 python3-tkinter libreoffice-calc`
- Arch: `sudo pacman -S python tk libreoffice-fresh`

### macOS

1. **Python 3.12 or newer.** Install it from [python.org](https://www.python.org/downloads/); Tkinter is
   included. The `python3` that comes with Apple's developer tools is too old. With Homebrew instead:
   `brew install python@3.12 python-tk@3.12`.
2. **LibreOffice.** Install it from [libreoffice.org](https://www.libreoffice.org/), or with
   `brew install --cask libreoffice`.
3. **The tool.** In the *Terminal* app:

   ```sh
   cd ~/TournamentOrgaTool
   python3 -m venv .venv
   .venv/bin/pip install -e .
   source .venv/bin/activate
   gotourney --help
   ```


### Windows

1. **Python 3.12 or newer.** Install it from [python.org](https://www.python.org/downloads/). Tick
   **"Add python.exe to PATH"** in the installer, and keep *tcl/tk and IDLE* selected (the default).
2. **LibreOffice.** Install it from [libreoffice.org](https://www.libreoffice.org/).
3. **The tool.** In PowerShell:

   ```powershell
   cd $HOME\TournamentOrgaTool
   py -m venv .venv
   .venv\Scripts\pip install -e .
   .venv\Scripts\activate
   gotourney --help
   ```

   PowerShell may refuse to run `activate` ("running scripts is disabled"). Either run
   `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once, or call the tool without activating:
   `.venv\Scripts\gotourney --help`.

### After the installation

- **Every new terminal:** activate the environment again (`source .venv/bin/activate`; Windows:
  `.venv\Scripts\activate`). Or call the tool by its full path (`.venv/bin/gotourney`; Windows:
  `.venv\Scripts\gotourney`). With the environment active, `python -m gotourney` works too.
- **pipx:** `pipx install -e ~/TournamentOrgaTool` makes `gotourney` available in every terminal
  without activating anything.
- **EGD player list:** run `gotourney egd update` once to download it. It is cached in
  `~/.cache/gotourney`, so search keeps working at a venue without internet. It is downloaded again when
  the program needs it (web interface start, EGD search commands) and the cached copy is more than a day
  old – not in the background, and a running web interface keeps the list it started with.
- **Font:** the PDFs use the DejaVu font that comes with gotourney. To choose another font, set
  `GOTOURNEY_FONT` to a `.ttf` file. It must contain ○ and ●.
- **Updating:** replace the project folder with the new version and run `pip install -e .` again.
  Tournament folders are not affected.

## Quick start

```sh
gotourney init my_tournament --name "Spring Go Cup 2026" --rounds 5 --language en
cd my_tournament
# edit tournament.toml (place, dates, k-factor, top bar, pairing rules, prizes, ...)

gotourney gui                  # register players (EGD autocomplete)
gotourney players check

gotourney pair 1               # round_1.csv + printable round_1.pdf / round_1_alphabetical.pdf
gotourney start 1              # round begins: all boards finalized; 'pair 1' now only pairs latecomers
# enter the results in round_1.csv: x under "White win", "Draw" or "Black win"
gotourney results check 1
gotourney standings            # standings.csv and standings.pdf
gotourney pair 2               # ... and so on for every round

gotourney wall                 # final wall list (wall_list.csv)
gotourney h9                   # result file for the EGD
gotourney awards               # slides for the award ceremony (awards.pdf)
```

Every command accepts `--help`, and `-d <folder>` selects the tournament folder. After each step the
tool prints **Next steps**, so you always know what to do next (switch off with
`GOTOURNEY_NO_HINTS=1`).

## Web interface

```sh
gotourney web                  # opens the browser; or: gotourney web -d my_tournament
```

A local web page (only reachable from your own computer) that guides you through the whole
tournament, in English or German:

- **Overview** with the current phase and a button for the next step.
- **Players**: one editable, sortable table of all players, an EGD search with autocomplete and
  "Add player" for new lines, one save button; players typed into `players.csv` are completed from
  the EGD after you check them (`gotourney gui` opens this page directly).
- **Rounds**: pair, change the pairing before the start (fix boards, swap colours, set handicap,
  pair two players by hand, confirm players typed by name), start the round, pair latecomers, and
  **enter results by clicking**.
- **Games** (free play only): the list of players looking for a game with suggested opponents, starting
  games, running and finished games with their results.
- **Standings & documents**: standings, wall list, EGD file and award slides; list of backups.
- **Settings**: all settings of `tournament.toml` as a form (comments in the file are kept).
- **Tournament system**: the TGoR system explained for directors and players, with the values of the
  open tournament, example rating changes and a calculator for one game.
- **Help**: the documentation of the program (also linked: the quick-start PDF).

All data stays in the tournament folder, so LibreOffice or Excel can be used for the same files at any time;
the pages update themselves. Before every pairing and round start, the tournament files are saved
as a zip file in `backups/`.

## Development

```sh
.venv/bin/pip install -e '.[test]'     # Windows: .venv\Scripts\pip install -e ".[test]"
.venv/bin/pytest
```

The source code is in `src/gotourney/` and the tests are in `tests/`. The guides are generated from
`docs/guide.html`, `docs/guide_de.html`, `docs/quickstart.html` and `docs/quickstart_de.html`
(print them to PDF with Chromium: `chromium --headless --no-pdf-header-footer --print-to-pdf=Guide.pdf
docs/guide.html`). The quick-start PDFs belong in `src/gotourney/data/docs/`, because the program
shows them under *Help*.

### Building the program

```sh
.venv/bin/pip install -e '.[build]'    # PyInstaller and Pillow
.venv/bin/python packaging/build.py    # -> dist/GoTournament-<version>-<system>-<cpu>.(zip|tar.gz)
```

PyInstaller builds only for the system it runs on. The GitHub Actions workflow
`.github/workflows/build.yml` runs the tests and builds all three programs on every push; for a tag
like `v1.0.0` it also creates a release with the three archives. The program itself is
`gotourney-app` (`src/gotourney/app.py`): without arguments it starts the web interface with its
small window; with arguments it works like the `gotourney` command.

## License

MIT, see [LICENSE](LICENSE). The bundled DejaVu fonts have their own license
(`src/gotourney/data/fonts/LICENSE-DejaVu.txt`).
