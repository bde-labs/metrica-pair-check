"""Tests for metrica_pair_check. Every match is built in memory from invented numbers."""
import io
import json
import os
import unittest
from typing import Dict, List, Tuple

from metrica_pair_check.cli import FOOTER, USAGE, main
from metrica_pair_check.model import MAX_SHOWN
from metrica_pair_check.read import InputError

RATE = 25
HOME = [("Player1", "1", 0.2, 0.8, 0.5), ("Player9", "9", 0.3, 0.7, 0.4)]
AWAY = [("Player5", "5", 0.75, 0.25, 0.5), ("Player6", "6", 0.65, 0.35, 0.6)]
HEADER = ("Team,Type,Subtype,Period,Start Frame,Start Time [s],End Frame,End Time [s],"
          "From,To,Start X,Start Y,End X,End Y")

CLEAN = """\
home.csv - rate info: 25 frames per second, read from frame 1 at 0.04 s
home.csv - players info: 2 players in the header; frames with more than 11 players with positions: 0
home.csv - outside info: numeric position cells outside 0 to 1: 0
home.csv - direction info: mean x of the first player column "Player1": period 1 0.200, period 2 0.800
away.csv - players info: 2 players in the header; frames with more than 11 players with positions: 0
away.csv - outside info: numeric position cells outside 0 to 1: 0
away.csv - direction info: mean x of the first player column "Player5": period 1 0.750, period 2 0.250
events.csv - events info: 6 event rows; 6 start positions and 3 end positions compared with tracking
events.csv - outside info: numeric position cells outside 0 to 1: 1
result errors=0 warnings=0 infos=9
"""


def period(frame: int) -> int:
    return 1 if frame <= 5 else 2


def stamp(frame: int) -> str:
    return "%.2f" % (frame / RATE)


def tracking(team: str, players: List[Tuple[str, str, float, float, float]]) -> List[str]:
    """Three header lines, then frames 1 to 10 (line 3 + frame); period 2 from frame 6."""
    top, jerseys, third = ["", "", ""], ["", "", ""], ["Period", "Frame", "Time [s]"]
    for name, jersey, _, _, _ in players:
        top += [team, ""]
        jerseys += [jersey, ""]
        third += [name, ""]
    top += ["", ""]
    jerseys += ["", ""]
    third += ["Ball", ""]
    lines = [",".join(top), ",".join(jerseys), ",".join(third)]
    for frame in range(1, 11):
        cells = [str(period(frame)), str(frame), stamp(frame)]
        for _, _, x1, x2, y in players:
            cells += ["%.2f" % (x1 if period(frame) == 1 else x2), "%.2f" % y]
        lines.append(",".join(cells + ["0.50", "0.50"]))
    return lines


def event(team: str, kind: str, sub: str, start: int, end: int, who: str, to: str,
          points: Tuple[str, str, str, str]) -> str:
    return ",".join([team, kind, sub, str(period(start)), str(start), stamp(start), str(end),
                     stamp(end), who, to] + list(points))


def events() -> List[str]:
    """Six events on lines 2 to 7."""
    return [
        HEADER,
        event("Home", "PASS", "", 1, 3, "Player1", "Player9", ("0.20", "0.50", "0.30", "0.40")),
        event("Home", "PASS", "", 3, 5, "Player9", "Player1", ("0.30", "0.40", "0.20", "0.50")),
        event("Away", "RECOVERY", "INTERCEPTION", 5, 5, "Player5", "",
              ("0.75", "0.50", "NaN", "NaN")),
        event("Away", "PASS", "", 6, 8, "Player5", "Player6", ("0.25", "0.50", "0.35", "0.60")),
        event("Home", "BALL LOST", "", 8, 9, "Player9", "", ("0.70", "0.40", "1.02", "0.40")),
        event("Away", "SHOT", "ON TARGET-GOAL", 10, 10, "Player6", "",
              ("0.35", "0.60", "NaN", "NaN")),
    ]


class Match:
    def __init__(self) -> None:
        self.files: Dict[str, List[str]] = {
            "home.csv": tracking("Home", HOME),
            "away.csv": tracking("Away", AWAY),
            "events.csv": events(),
        }

    def set(self, name: str, line: int, column: int, value: str) -> None:
        """Replace one cell; line and column count from 1."""
        cells = self.files[name][line - 1].split(",")
        cells[column - 1] = value
        self.files[name][line - 1] = ",".join(cells)

    def run(self, with_events: bool = True, json_out: bool = False,
            ending: str = "\n") -> Tuple[int, str, str]:
        data = {name: (ending.join(lines) + ending).encode("ascii") if lines else b""
                for name, lines in self.files.items()}
        argv = ["--json"] if json_out else []
        argv += ["--home", "home.csv", "--away", "away.csv"]
        if with_events:
            argv += ["--events", "events.csv"]
        out, err = io.StringIO(), io.StringIO()
        code = main(argv, out, err, opener=lambda path: io.BytesIO(data[path]))
        return code, out.getvalue(), err.getvalue()


def problems(out: str) -> List[str]:
    """Finding lines that are not info, without the result line and the footer."""
    lines = out.splitlines()[:-2]
    return [line for line in lines if " info: " not in line]


def line_of(out: str, start: str) -> str:
    return next(line for line in out.splitlines() if line.startswith(start))


class TrackingTests(unittest.TestCase):
    def test_clean_match_only_info(self) -> None:
        code, out, err = Match().run()
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(out, CLEAN + FOOTER + "\n")
        self.assertEqual(FOOTER, "not checked: whether the files are right about the match;"
                         " how well anyone played; jersey numbers against player names; speeds;"
                         " the meaning of event types and subtypes. Metrica Sports' files and"
                         " documentation win.")

    def test_frame_gap(self) -> None:
        match = Match()
        for name in ("home.csv", "away.csv"):
            del match.files[name][6]
        code, out, _ = match.run()
        self.assertEqual(code, 1)
        self.assertEqual(problems(out), [
            "home.csv 7 frame-gap error: frame 5 follows frame 3; expected 4",
            "away.csv 7 frame-gap error: frame 5 follows frame 3; expected 4",
        ])

    def test_time(self) -> None:
        match = Match()
        for name in ("home.csv", "away.csv"):
            match.set(name, 6, 3, "0.13")
        code, out, _ = match.run()
        self.assertEqual(code, 1)
        self.assertEqual(problems(out), [
            "home.csv 6 time error: time 0.13 is not frame 3 / 25 = 0.12",
            "away.csv 6 time error: time 0.13 is not frame 3 / 25 = 0.12",
        ])

    def test_rate_error(self) -> None:
        match = Match()
        for name in ("home.csv", "away.csv"):
            match.set(name, 4, 3, "0")
        code, out, _ = match.run()
        self.assertEqual(code, 1)
        self.assertEqual(problems(out), [
            "home.csv 4 rate error: frame 1 at 0 s does not give a whole number of frames"
            " per second from 1 to 1000",
        ])
        self.assertNotIn(" rate info: ", out)

    def test_nan_pair(self) -> None:
        match = Match()
        match.set("home.csv", 5, 6, "NaN")
        code, out, _ = match.run()
        self.assertEqual(code, 1)
        self.assertEqual(problems(out), [
            "home.csv 5 nan-pair error: Player9 has x NaN and y 0.40",
        ])
        match = Match()
        for name in ("home.csv", "away.csv"):
            match.set(name, 6, 9, "NaN")
        code, out, _ = match.run()
        self.assertEqual(problems(out), [
            "home.csv 6 nan-pair error: Ball has x 0.50 and y NaN",
            "away.csv 6 nan-pair error: Ball has x 0.50 and y NaN",
        ])

    def test_home_away_columns(self) -> None:
        match = Match()
        match.set("away.csv", 10, 8, "0.51")
        code, out, _ = match.run()
        self.assertEqual(code, 1)
        self.assertEqual(problems(out), [
            "home.csv 10 home-away error: Ball x differ from the away file on the same line",
        ])
        match = Match()
        match.set("away.csv", 10, 1, "1")
        match.set("away.csv", 10, 3, "0.29")
        code, out, _ = match.run()
        self.assertEqual(problems(out), [
            "away.csv 10 time error: time 0.29 is not frame 7 / 25 = 0.28",
            "home.csv 10 home-away error: Period, Time [s] differ from the away file on the"
            " same line",
        ])

    def test_home_away_row_count(self) -> None:
        match = Match()
        del match.files["away.csv"][-1]
        code, out, _ = match.run(with_events=False)
        self.assertEqual(code, 1)
        self.assertEqual(problems(out), [
            "home.csv - home-away error: the home file has 10 data rows and the away file has 9",
        ])
        self.assertNotIn("events.csv", out)
        match = Match()
        match.files["home.csv"] = match.files["home.csv"][:3]
        code, out, _ = match.run(with_events=False)
        self.assertEqual(problems(out), [
            "home.csv - home-away error: the home file has 0 data rows and the away file has 10",
            "home.csv - layout error: the file has no data rows",
        ])
        self.assertIn('home.csv - direction info: mean x of the first player column "Player1":'
                      " period 1 none, period 2 none\n", out)
        self.assertNotIn(" rate info: ", out)

    def test_header_layout(self) -> None:
        cases = [
            ("home.csv", 1, 4, "Away", 'home.csv 1 layout error: column 4 is "Away"; expected "Home"'),
            ("home.csv", 2, 4, "A1",
             'home.csv 2 layout error: column 4 is "A1"; expected a jersey number'),
            ("home.csv", 3, 1, "period",
             "home.csv 3 layout error: line 3 must start with Period, Frame, Time [s]"),
            ("away.csv", 3, 6, "Player5",
             'away.csv 3 layout error: column 6: player name "Player5" appears twice'),
            ("away.csv", 3, 8, "Bal", "away.csv 3 layout error: line 3 must end with Ball and an"
             " empty cell"),
            ("home.csv", 3, 4, "Player-1", 'home.csv 3 layout error: column 4: "Player-1" is not'
             " a player name followed by an empty cell"),
            ("home.csv", 2, 5, "7", 'home.csv 2 layout error: column 5 is "7"; expected an empty'
             " cell"),
        ]
        for name, line, column, value, expected in cases:
            with self.subTest(expected=expected):
                match = Match()
                match.set(name, line, column, value)
                code, out, _ = match.run()
                self.assertEqual(code, 1)
                self.assertEqual(out, expected + "\nresult errors=1 warnings=0 infos=0\n"
                                 + FOOTER + "\n")
        for line, text, expected in (
            (3, "Period,Frame,Time [s],Ball,", "home.csv 3 layout error: line 3 has 5 cells;"
             " expected 3, then 2 per player, then 2 for the ball"),
            (1, ",,,Home,,Home,,,,", "home.csv 1 layout error: line 1 has 10 cells; line 3 has 9"),
        ):
            with self.subTest(expected=expected):
                match = Match()
                match.files["home.csv"][line - 1] = text
                code, out, _ = match.run()
                self.assertEqual(problems(out), [expected])
        match = Match()
        match.files["home.csv"] = match.files["home.csv"][:2]
        code, out, _ = match.run()
        self.assertEqual(problems(out), [
            "home.csv - layout error: the file ends before the three header rows",
        ])

    def test_row_layout(self) -> None:
        cases = [
            (None, "", "home.csv 13 layout error: 10 cells; expected 9"),
            (4, "abc", 'home.csv 13 layout error: column 4 (Player1 x): "abc" is neither a'
             " number nor NaN"),
            (4, "1e-3", 'home.csv 13 layout error: column 4 (Player1 x): "1e-3" is neither a'
             " number nor NaN"),
            (9, '"0.5"', 'home.csv 13 layout error: column 9 (Ball y): "\\"0.5\\"" is neither a'
             " number nor NaN"),
            (1, "0", 'home.csv 13 layout error: column 1 (Period): "0" is not a period from 1 to 9'),
            (2, "0", 'home.csv 13 layout error: column 2 (Frame): "0" is not a frame number of'
             " at least 1"),
            (3, "-0.40", 'home.csv 13 layout error: column 3 (Time [s]): "-0.40" is not a time in'
             " seconds"),
        ]
        for column, value, expected in cases:
            with self.subTest(expected=expected):
                match = Match()
                if column is None:
                    match.files["home.csv"][12] += ",0.50"
                else:
                    match.set("home.csv", 13, column, value)
                code, out, _ = match.run()
                self.assertEqual(code, 1)
                self.assertEqual(problems(out), [expected])

    def test_players_crowded(self) -> None:
        for count, expected in ((11, "frames with more than 11 players with positions: 0"),
                                (12, "frames with more than 11 players with positions: 10,"
                                     " first frame 1")):
            with self.subTest(count=count):
                extra = [("Player%d" % n, str(n), 0.4, 0.6, 0.1) for n in range(20, 20 + count - 2)]
                match = Match()
                match.files["home.csv"] = tracking("Home", HOME + extra)
                code, out, _ = match.run()
                self.assertEqual(code, 0)
                self.assertEqual(problems(out), [])
                self.assertEqual(line_of(out, "home.csv - players info: "),
                                 "home.csv - players info: %d players in the header; %s"
                                 % (count, expected))

    def test_ball_label(self) -> None:
        match = Match()
        match.set("away.csv", 1, 8, "Away")
        code, out, _ = match.run()
        self.assertEqual(code, 0)
        self.assertEqual(problems(out), [])
        self.assertIn('away.csv - ball-label info: line 1 has "Away" above the Ball x column;'
                      " read as the ball\n", out)
        match = Match()
        match.set("home.csv", 1, 8, "Away")
        code, out, _ = match.run()
        self.assertEqual(problems(out), [
            'home.csv 1 layout error: column 8 is "Away"; expected an empty cell',
        ])

    def test_name_style(self) -> None:
        match = Match()
        match.set("home.csv", 3, 6, "Player 9")
        match.set("events.csv", 2, 10, "Player 9")
        match.set("events.csv", 3, 9, "Player 9")
        match.set("events.csv", 6, 9, "Player 9")
        code, out, _ = match.run()
        self.assertEqual(code, 0)
        self.assertEqual(problems(out), [])
        self.assertIn('home.csv - name-style info: player name "Player 9" does not match'
                      " Player<digits>; names are compared exactly\n", out)

    def test_outside_and_direction(self) -> None:
        match = Match()
        match.set("home.csv", 4, 5, "-0.01")
        for line in range(9, 14):
            match.set("away.csv", line, 4, "0.75")
        code, out, _ = match.run(with_events=False)
        self.assertEqual(code, 0)
        self.assertEqual(problems(out), [
            "away.csv - direction-not-flipped warning: the first player column is on the same"
            " side of 0.5 in periods 1 and 2",
        ])
        self.assertIn("home.csv - outside info: numeric position cells outside 0 to 1: 1\n", out)
        self.assertIn('away.csv - direction info: mean x of the first player column "Player5":'
                      " period 1 0.750, period 2 0.750\n", out)


class EventTests(unittest.TestCase):
    def test_events_header(self) -> None:
        match = Match()
        match.files["events.csv"][0] = HEADER.replace("Start X", "StartX")
        code, out, _ = match.run()
        self.assertEqual(code, 1)
        self.assertEqual(problems(out), ["events.csv 1 layout error: line 1 is not the header "
                                         + HEADER])
        self.assertNotIn("events.csv - ", out)
        match.files["events.csv"] = []
        code, out, _ = match.run()
        self.assertEqual(problems(out), ["events.csv - layout error: the file is empty"])

    def test_events_row_layout(self) -> None:
        cases = [
            (1, "home", 'column 1 (Team): "home" is not a team (Home or Away)'),
            (2, "pass", 'column 2 (Type): "pass" is not an event type'),
            (3, "ON-", 'column 3 (Subtype): "ON-" is not an event subtype'),
            (4, "0", 'column 4 (Period): "0" is not a period from 1 to 9'),
            (5, "01", 'column 5 (Start Frame): "01" is not a frame number'),
            (8, "0.1.2", 'column 8 (End Time [s]): "0.1.2" is not a time in seconds'),
            (9, "Player-1", 'column 9 (From): "Player-1" is not a player name'),
            (11, "abc", 'column 11 (Start X): "abc" is not a number or NaN'),
            (None, "", "13 cells; expected 14"),
        ]
        for column, value, message in cases:
            with self.subTest(message=message):
                match = Match()
                if column is None:
                    match.files["events.csv"][1] = match.files["events.csv"][1].rsplit(",", 1)[0]
                else:
                    match.set("events.csv", 2, column, value)
                code, out, _ = match.run()
                self.assertEqual(code, 1)
                self.assertEqual(problems(out), ["events.csv 2 layout error: " + message])
                self.assertIn("events.csv - events info: 5 event rows;", out)

    def test_events_time(self) -> None:
        match = Match()
        match.set("events.csv", 3, 6, "0.13")
        code, out, _ = match.run()
        self.assertEqual(code, 1)
        self.assertEqual(problems(out), [
            "events.csv 3 time error: Start Time [s] 0.13 is not Start Frame 3 / 25 = 0.12",
        ])
        match = Match()
        match.set("events.csv", 3, 8, "0.30")
        code, out, _ = match.run()
        self.assertEqual(problems(out), [
            "events.csv 3 time error: End Time [s] 0.30 is not End Frame 5 / 25 = 0.2",
        ])

    def test_events_order(self) -> None:
        match = Match()
        rows = match.files["events.csv"]
        rows[2], rows[3] = rows[3], rows[2]
        code, out, _ = match.run()
        self.assertEqual(code, 1)
        self.assertEqual(problems(out), [
            "events.csv 4 order error: Start Frame 3 is lower than 5 on line 3",
        ])
        match = Match()
        match.set("events.csv", 4, 5, "2")
        match.set("events.csv", 4, 6, "0.08")
        code, out, _ = match.run()
        self.assertEqual(problems(out), [
            "events.csv 4 order error: Start Frame 2 is lower than 3 on line 3",
        ])

    def test_period(self) -> None:
        match = Match()
        match.set("events.csv", 2, 4, "2")
        code, out, _ = match.run()
        self.assertEqual(code, 1)
        self.assertEqual(problems(out), [
            "events.csv 2 period error: Period 2 but the Home tracking file has period 1 on"
            " Start Frame 1",
            "events.csv 2 period error: Period 2 but the Home tracking file has period 1 on"
            " End Frame 3",
        ])

    def test_frame_range(self) -> None:
        match = Match()
        for column, value in ((5, "11"), (6, "0.44"), (7, "11"), (8, "0.44")):
            match.set("events.csv", 7, column, value)
        code, out, _ = match.run()
        self.assertEqual(code, 1)
        self.assertEqual(problems(out), [
            "events.csv 7 frame-range error: Start Frame 11 is not a frame of the Away tracking"
            " file (frames 1 to 10)",
            "events.csv 7 frame-range error: End Frame 11 is not a frame of the Away tracking"
            " file (frames 1 to 10)",
        ])

    def test_end_before_start(self) -> None:
        match = Match()
        match.set("events.csv", 2, 7, "0")
        match.set("events.csv", 2, 8, "0")
        code, out, _ = match.run()
        self.assertEqual(code, 0)
        self.assertEqual(problems(out), [
            "events.csv 2 end-before-start warning: End Frame 0 is lower than Start Frame 1;"
            " the end frame is not checked",
        ])
        self.assertIn("events.csv - events info: 6 event rows; 6 start positions and 2 end"
                      " positions compared with tracking\n", out)

    def test_name_unknown(self) -> None:
        match = Match()
        match.set("events.csv", 3, 9, "Player 9")
        code, out, _ = match.run()
        self.assertEqual(code, 1)
        self.assertEqual(problems(out), [
            'events.csv 3 name-unknown error: From "Player 9" is not a player in the Home'
            " tracking file",
        ])
        match = Match()
        match.set("events.csv", 2, 10, "Player 9")
        code, out, _ = match.run()
        self.assertEqual(problems(out), [
            'events.csv 2 name-unknown error: To "Player 9" is not a player in the Home'
            " tracking file",
        ])
        self.assertIn("6 start positions and 2 end positions compared", out)

    def test_start_mismatch(self) -> None:
        for value, expected in (
            ("0.22", ["events.csv 2 start-mismatch error: From Player1 is at (0.20, 0.50) on"
                      " Start Frame 1; the event says (0.22, 0.50), 0.02000 apart"]),
            ("0.208", ["events.csv 2 start-mismatch error: From Player1 is at (0.20, 0.50) on"
                       " Start Frame 1; the event says (0.208, 0.50), 0.00800 apart"]),
            ("0.207", []),
        ):
            with self.subTest(value=value):
                match = Match()
                match.set("events.csv", 2, 11, value)
                code, out, _ = match.run()
                self.assertEqual(code, 1 if expected else 0)
                self.assertEqual(problems(out), expected)

    def test_end_mismatch(self) -> None:
        match = Match()
        match.set("events.csv", 2, 14, "0.43")
        code, out, _ = match.run()
        self.assertEqual(code, 1)
        self.assertEqual(problems(out), [
            "events.csv 2 end-mismatch error: To Player9 is at (0.30, 0.40) on End Frame 3;"
            " the event says (0.30, 0.43), 0.03000 apart",
        ])

    def test_player_absent(self) -> None:
        match = Match()
        match.set("home.csv", 4, 4, "NaN")
        match.set("home.csv", 4, 5, "NaN")
        code, out, _ = match.run()
        self.assertEqual(code, 1)
        self.assertEqual(problems(out), [
            "events.csv 2 player-absent error: From Player1 has no tracked position on"
            " Start Frame 1",
        ])
        match = Match()
        match.set("home.csv", 6, 6, "NaN")
        match.set("home.csv", 6, 7, "NaN")
        code, out, _ = match.run()
        self.assertEqual(problems(out), [
            "events.csv 2 player-absent error: To Player9 has no tracked position on End Frame 3",
            "events.csv 3 player-absent error: From Player9 has no tracked position on"
            " Start Frame 3",
        ])

    def test_events_nan_pair(self) -> None:
        match = Match()
        match.set("events.csv", 2, 12, "NaN")
        code, out, _ = match.run()
        self.assertEqual(code, 1)
        self.assertEqual(problems(out), [
            "events.csv 2 nan-pair error: Start X 0.20 and Start Y NaN: one is NaN",
        ])
        self.assertIn("events.csv - events info: 6 event rows; 5 start positions and 3 end"
                      " positions compared with tracking\n", out)


class CliTests(unittest.TestCase):
    def test_not_shown_cap(self) -> None:
        match = Match()
        for line in range(4, 10):
            match.set("home.csv", line, 4, "NaN")
            match.set("home.csv", line, 6, "NaN")
        code, out, _ = match.run(with_events=False)
        self.assertEqual(code, 1)
        shown = [line for line in out.splitlines() if " nan-pair error: Player" in line]
        self.assertEqual(len(shown), MAX_SHOWN)
        self.assertEqual(MAX_SHOWN, 10)
        self.assertIn("home.csv - nan-pair error: 2 more not shown\n", out)
        self.assertIn("result errors=12 warnings=0 infos=7\n", out)

    def test_usage_errors(self) -> None:
        self.assertEqual(USAGE, "usage: python3 -B -m metrica_pair_check [--json] --home HOME.csv"
                         " --away AWAY.csv [--events EVENTS.csv]")
        cases = [
            ([], "--home is required"),
            (["--home", "h.csv"], "--away is required"),
            (["--json", "--json"], "--json given twice"),
            (["--home", "a.csv", "--home", "b.csv"], "--home given twice"),
            (["--away", "a.csv", "--events"], "--events needs a file name"),
            (["x.csv"], "unexpected argument x.csv"),
            (["--help"], "unexpected argument --help"),
            (["--away", "a.csv", "--json", "--json", "--bogus"], "--json given twice"),
        ]
        for argv, problem in cases:
            with self.subTest(argv=argv):
                out, err = io.StringIO(), io.StringIO()
                code = main(argv, out, err, opener=lambda path: io.BytesIO(b""))
                self.assertEqual(code, 2)
                self.assertEqual(out.getvalue(), "")
                self.assertEqual(err.getvalue(), "error: %s\n%s\n" % (problem, USAGE))

    def test_input_errors(self) -> None:
        match = Match()
        match.files["home.csv"][1] += "é"
        data = "\n".join(match.files["home.csv"]).encode("latin-1")
        out, err = io.StringIO(), io.StringIO()

        def opener(path: str) -> io.BytesIO:
            if path == "away.csv":
                raise InputError(path, "cannot read the file")
            return io.BytesIO(data)

        code = main(["--home", "home.csv", "--away", "home.csv"], out, err, opener=opener)
        self.assertEqual((code, out.getvalue()), (2, ""))
        self.assertEqual(err.getvalue(), "home.csv: input error: line 2 is not ASCII\n")
        out, err = io.StringIO(), io.StringIO()
        code = main(["--home", "home.csv", "--away", "away.csv"], out, err, opener=opener)
        self.assertEqual((code, out.getvalue()), (2, ""))
        self.assertEqual(err.getvalue(), "away.csv: input error: cannot read the file\n")
        class Broken:
            def __iter__(self) -> "Broken":
                return self

            def __next__(self) -> bytes:
                raise OSError("device gone")

            def close(self) -> None:
                pass

        good = Match()
        files = {"home.csv": "\n".join(good.files["home.csv"]).encode("ascii"),
                 "events.csv": "\n".join(good.files["events.csv"] + ["é"]).encode("latin-1")}
        for argv, expected in (
            (["--home", "home.csv", "--away", "broken.csv"],
             "broken.csv: input error: cannot read the file\n"),
            (["--home", "home.csv", "--away", "home.csv", "--events", "events.csv"],
             "events.csv: input error: line 8 is not ASCII\n"),
        ):
            with self.subTest(expected=expected):
                out, err = io.StringIO(), io.StringIO()
                code = main(argv, out, err, opener=lambda path: Broken() if path == "broken.csv"
                            else io.BytesIO(files[path]))
                self.assertEqual((code, out.getvalue(), err.getvalue()), (2, "", expected))
        missing = os.path.join(os.path.dirname(os.path.abspath(__file__)), "no-such-file.csv")
        out, err = io.StringIO(), io.StringIO()
        code = main(["--home", missing, "--away", missing], out, err)
        self.assertEqual((code, out.getvalue()), (2, ""))
        self.assertEqual(err.getvalue(), missing + ": input error: cannot read the file\n")

    def test_json_output(self) -> None:
        code, out, _ = Match().run(json_out=True)
        self.assertEqual(code, 0)
        doc = json.loads(out)
        self.assertEqual(list(doc), ["files", "findings", "not_shown", "errors", "warnings",
                                     "infos", "not_checked"])
        self.assertEqual(doc["files"], {"home": "home.csv", "away": "away.csv",
                                        "events": "events.csv"})
        self.assertEqual(doc["findings"][0], {
            "file": "home.csv", "line": "-", "check": "rate", "severity": "info",
            "message": "25 frames per second, read from frame 1 at 0.04 s"})
        self.assertEqual(len(doc["findings"]), 9)
        self.assertEqual((doc["errors"], doc["warnings"], doc["infos"]), (0, 0, 9))
        self.assertEqual((doc["not_shown"], doc["not_checked"]), ([], FOOTER))
        match = Match()
        for line in range(4, 10):
            match.set("home.csv", line, 4, "NaN")
            match.set("home.csv", line, 6, "NaN")
        code, out, _ = match.run(with_events=False, json_out=True)
        doc = json.loads(out)
        self.assertEqual(code, 1)
        self.assertIsNone(doc["files"]["events"])
        self.assertEqual(doc["not_shown"], [
            {"file": "home.csv", "check": "nan-pair", "severity": "error", "count": 2}])
        self.assertEqual(doc["errors"], 12)

    def test_crlf_lines(self) -> None:
        code, out, _ = Match().run(ending="\r\n")
        self.assertEqual((code, out), (0, CLEAN + FOOTER + "\n"))
        match = Match()
        match.set("home.csv", 13, 4, "0.80\r")
        code, out, _ = match.run()
        self.assertEqual(problems(out), [
            'home.csv 13 layout error: column 4 (Player1 x): "0.80\\r" is neither a number'
            " nor NaN",
        ])


if __name__ == "__main__":
    unittest.main()
