# Questions from Claude (2026-12-20)

Write your answers below each question, after "Answer:". Skip any you don't care about.
I'll use the answers to fix up CLAUDE.md and to plan the next work.

## Status and goals

1. The last commit is from 2026-11-08 (v0.2.0). What has happened since? Has the program
   been used at a real tournament yet? If so, what went wrong or felt awkward?
   Answer: It has not yet been used, but I got some feedback fromanother tourmanet organizer. We'll talk through them.

2. What do you want to work on next? Some candidates from `plan.md`: the read-only view
   for a projector or players' phones on the venue Wi-Fi, helpers entering results on a
   second device, accessibility and small laptop screens, code signing, Intel Mac builds.
   Answer: Let's first get up to speed. However the likely next step is to change from ods files to csv and to add options to the pairing algorithm

3. Is there a deadline, e.g. a tournament date when a version has to be ready?
   (`T260926G.h9` suggests Schwerin, Sept 2026, which has already passed.)
   Answer: January 8th is a tournament that could potentially use the software

4. Who uses the program besides you? Is it already handed out to other directors, and
   in which countries?
   Answer: Germany, but I would be the TD for the upcoming tournament

## Working with me

5. Commits: should I commit on my own after each finished step (as in the earlier
   session), or only when you ask? And should I push to GitHub, or never push?
   Answer: Commit on your own, ask before pushing

6. Releases: may I bump the version and create a `v*` tag (which publishes a GitHub release),
   or is that always your call?
   Answer: Yes bump the (minor) version numbers for every push. Major versions are my call.

7. Branches or pull requests, or keep working directly on `main`?
   Answer: On main

8. Should I write the docs (guide, Anleitung, quick-starts) in the same commit as a feature,
   and print the PDFs again each time? Or will you do the docs in batches?
   Answer: Update all docs efore pushing,or when I specifically ask. The docs should always be up-to-date before pushing.

9. Language: do you prefer to talk to me in English or German? Should code comments and
   commit messages stay in English?
   Answer: english

## Project files

10. `plan.md` is partly out of date (Manual column, `club_penalty`, handicap rounding).
    Should I bring it up to date, turn it into a short history of decisions, or leave it?
    Answer: History

11. `questions.md` (your answers from the first session): keep it in the repo as a record,
    or move the decisions into `plan.md` / `CLAUDE.md` and delete it?
    Answer: keep as record AND put the decisions into the other files

12. The transcript `2026-11-05-224725-...txt` in the project root is untracked. Keep it,
    move it to `scratch/`, or delete it?
    Answer: keep it untracked

13. `scratch/` has a lot in it (screenshots, CDP scripts, Chrome profiles, a
    `before-history-cleanup.bundle`, a `release-mac` folder). Can it be cleaned up? Is
    anything in there still needed, especially the bundle?
    Answer: You decide

14. `build/`, `dist/` and `src/gotourney.egg-info/` are lying around. Is it fine to delete
    them whenever they get stale?
    Answer: You decide

15. The old Tk registration window (`gui.py`, `gotourney gui --classic`): keep it, or remove
    it now that the browser page replaces it?
    Answer: keep it. Might be revised later

## Tournament rules

16. Rating swings for weak players are large (k_factor 3: a 22k can lose 100–150 points
    in one game). The earlier session offered a lower k_factor or a cap on `con`. Did you
    decide anything?
    Answer: Large swings are ok for weaker players

17. Top bar: the tie-break and the "Start GoR" column on the wall list and in the `.h9` use
    the real GoR, not the capped value. That was my call back then. Is it right?
    Answer: yes

18. `.h9` upload: has the EGD accepted a TGoR tournament file? Is there anything the
    EGD wants differently (e.g. the score columns, or class A vs. another class)?
    Answer: Not uplaoded yet

19. Are you still happy with the pairing rules? Rules like "avoid the same club" and
    "children preferably against children" can be configured. Are any other rules missing, e.g. avoiding family members or
    a maximum handicap per round?
    Answer: Matching by starting score or by abs(TGor1 - startGoR2) + abs(TGor1 - startGor2)

## Technical

20. Python version: CI uses 3.12 and `pyproject.toml` says ≥ 3.11. Is that the range you
    want to support?
    Answer: I don't care

21. Docs PDFs: they are printed with headless Chromium by hand. Should I add a script
    (e.g. `packaging/docs.py`) so it is one command?
    Answer: You decide

22. The quick-start screenshots in `docs/img/quickstart/`: when the UI changes, should I
    retake them myself (headless browser), or leave that to you?
    Answer: Retake them when updating the docs

23. Do you mind new dependencies, or should I avoid them? (They make the packaged program
    larger.)
    Answer: Ask for new dependencies, generally avoid, unless it makes the program significantly simpler

24. Is there anything about the code you dislike, or want done differently from now on?
    Answer: not sure
