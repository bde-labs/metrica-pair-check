# metrica-pair-check

Check that a football match's Metrica-format home tracking, away tracking and events CSV files agree with each other, frame by frame.

[![Checks](https://github.com/bde-labs/metrica-pair-check/actions/workflows/checks.yml/badge.svg)](https://github.com/bde-labs/metrica-pair-check/actions/workflows/checks.yml) ![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue) ![Zero Dependencies](https://img.shields.io/badge/dependencies-none-brightgreen) ![MIT License](https://img.shields.io/badge/license-MIT-green)

An offline checker for one saved football match in the Metrica Sports public
sample format: a home tracking CSV, an away tracking CSV and, if you have it,
the events CSV. It tests whether the files agree with each other.

Engineering demo. It checks that the files agree with each other, not whether
they are right about the match, and it says nothing about how well anyone
played. Metrica Sports' files and documentation win. The file format is
Metrica Sports' public sample data format; this project is not made by or
linked to Metrica Sports.

## Quickstart

Run directly with `uvx` or install with `pipx` (Python 3.9+, zero dependencies):

```sh
# Run without installing
uvx --from git+https://github.com/bde-labs/metrica-pair-check metrica-pair-check --home HOME.csv --away AWAY.csv --events EVENTS.csv

# Or install as a CLI command
pipx install git+https://github.com/bde-labs/metrica-pair-check
metrica-pair-check --json --home HOME.csv --away AWAY.csv

# Or clone the repository and run the module on bundled samples
git clone https://github.com/bde-labs/metrica-pair-check.git && cd metrica-pair-check
python3 -B -m metrica_pair_check --home samples/home.csv --away samples/away.csv --events samples/events.csv
python3 -B -m metrica_pair_check --home samples/home-gap.csv --away samples/away.csv
bash check
```

Example output for `python3 -B -m metrica_pair_check --home samples/home-gap.csv --away samples/away.csv` (exit status 1; the clean `samples/home.csv` set reports `result errors=0 warnings=0 infos=9` and exits 0):

```text
samples/home-gap.csv 7 frame-gap error: frame 5 follows frame 3; expected 4
samples/home-gap.csv 7 home-away error: Frame, Time [s] differ from the away file on the same line
...
samples/home-gap.csv - home-away error: the home file has 9 data rows and the away file has 10
...
result errors=8 warnings=0 infos=7
```

## Run

    python3 -B -m metrica_pair_check [--json] --home HOME.csv --away AWAY.csv [--events EVENTS.csv]

The tool only reads the files you give it, one line at a time. It never opens
a network connection and never writes a file.

Output: one line per finding, `<file> <line> <check-id> <severity>: <message>`
(`<line>` counts from 1; `-` when a finding is about the whole file), then a
`result` line and a `not checked:` line. At most 10 findings of one check are
shown for each file; the rest are counted in a `more not shown` line and in
the result line. `--json` prints the same as one JSON object.

Exit codes: 0 no error finding, 1 at least one error, 2 a usage error or a
file that cannot be read (it cannot be opened, or a line is not ASCII).

## Checks

Tracking files:

- `layout`: the three header rows (team above each player, jersey number,
  then `Period`, `Frame`, `Time [s]`, two columns per player and two for the
  ball), the number of cells on each row, and each cell: a number, `NaN`, or
  an empty header cell. Anything else is an error, never a guess.
- `rate`: the frame rate is read from the first home row (frame 1 at 0.04 s
  is 25 frames per second), never assumed.
- `frame-gap`, `time`: frames rise by exactly 1, and `Time [s]` equals the
  frame divided by the rate, within 0.0005 s.
- `nan-pair`: an x without its y, or a y without its x.
- `home-away`: the period, frame, time and ball columns must be the same in
  both files, and both files must have the same number of rows.
- `players`, `ball-label`, `name-style`, `outside`, `direction`: information
  lines. Frames with more than 11 players with positions, a team word above
  the ball column, a name not written `Player<digits>` (names are compared
  exactly, spaces included), position cells outside 0 to 1 (allowed: players
  and the ball leave the pitch), and the mean x of the first player column in
  periods 1 and 2. `direction-not-flipped` is a warning when that column stays
  on the same side of the pitch after half time.

Events file:

- `layout`: the header row and each cell.
- `time`, `order`: start and end times equal the frame divided by the rate,
  and start frames never go down.
- `end-before-start`: a warning; that row's end frame is not checked further.
- `frame-range`, `period`: each frame exists in the team's tracking file and
  has the event's period there.
- `name-unknown`: `From` and `To` name a player of the event's team.
- `player-absent`, `start-mismatch`, `end-mismatch`: the `From` player is at
  `Start X, Start Y` on the start frame, and the `To` player is at
  `End X, End Y` on the end frame, within 0.0075. The ball is never used.
- `events`, `outside`: information lines with the number of rows and
  positions compared, and event position cells outside 0 to 1.

## Test

    bash check

The tests build tiny made-up matches in memory (ten frames, two players per
team, six events) with invented numbers. `samples/` holds the same invented match
written to disk, plus `home-gap.csv` with one frame removed. No Metrica file is included.

## Contributing

Bug reports and new invented match edge cases are welcome. Open an issue at https://github.com/bde-labs/metrica-pair-check/issues or start a conversation at https://github.com/bde-labs/metrica-pair-check/discussions. Run `bash check` before you send a pull request.
