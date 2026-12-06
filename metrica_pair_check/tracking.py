from . import rules as r

class Tracking:
    def __init__(self, file, team, rows, report, frames):
        self.file, self.team, self.rows, self.report, self.frames = file, team, rows, report, frames
        self.count = 0
        self.previous = None
        self.periods = {}
        self.kept = {}
        self.outside = 0
        self.crowded = 0
        self.first_crowded = None
        self.sums = {1: [0.0, 0], 2: [0.0, 0]}
        self.names = []
        self.ball_label = False

    def add(self, line, check, severity, message):
        self.report.add(self.file, line, check, severity, message)

    def header(self):
        header = []
        for _ in range(3):
            row = next(self.rows, None)
            if row is None:
                self.add('-', 'layout', 'error', 'the file ends before the three header rows')
                return False
            header.append(row[1])
        a, b, c = header
        width = len(c)
        problem = None
        line = 3
        if tuple(c[:3]) != r.TRACKING_START:
            problem = 'line 3 must start with Period, Frame, Time [s]'
        elif width < 7 or width % 2 == 0:
            problem = 'line 3 has %d cells; expected 3, then 2 per player, then 2 for the ball' % width
        elif c[-2:] != ['Ball', '']:
            problem = 'line 3 must end with Ball and an empty cell'
        else:
            for i in range(3, width - 2, 2):
                if not r.name(c[i]) or c[i + 1] != '':
                    problem = 'column %d: %s is not a player name followed by an empty cell' % (i + 1, r.show(c[i]))
                    break
                if c[i] in self.names:
                    problem = 'column %d: player name %s appears twice' % (i + 1, r.show(c[i]))
                    break
                self.names.append(c[i])
        if problem is None:
            for n, row in ((1, a), (2, b)):
                if len(row) != width:
                    line, problem = n, 'line %d has %d cells; line 3 has %d' % (n, len(row), width)
                    break
        if problem is None:
            for i, cell in enumerate(a):
                player = i >= 3 and i < width - 2 and i % 2 == 1
                ball = i == width - 2
                if player and cell != self.team:
                    line, problem = 1, 'column %d is %s; expected %s' % (i + 1, r.show(cell), r.show(self.team))
                    break
                if not player and not (ball and cell == self.team) and cell != '':
                    line, problem = 1, 'column %d is %s; expected an empty cell' % (i + 1, r.show(cell))
                    break
            self.ball_label = a[-2] == self.team
        if problem is None:
            for i, cell in enumerate(b):
                player = i >= 3 and i < width - 2 and i % 2 == 1
                if player and not r.matches(r.JERSEY, cell):
                    line, problem = 2, 'column %d is %s; expected a jersey number' % (i + 1, r.show(cell))
                    break
                if not player and cell != '':
                    line, problem = 2, 'column %d is %s; expected an empty cell' % (i + 1, r.show(cell))
                    break
        if problem:
            self.add(line, 'layout', 'error', problem)
            return False
        self.width = width
        self.columns = list(r.TRACKING_START) + [n + axis for n in self.names for axis in (' x', ' y')] + ['Ball x', 'Ball y']
        return True

    def parse(self, row):
        line, cells = row
        self.count += 1
        if len(cells) != self.width:
            self.add(line, 'layout', 'error', '%d cells; expected %d' % (len(cells), self.width))
            return None
        kinds = [(r.PERIOD, 'a period from 1 to 9'), (r.FRAME, 'a frame number of at least 1'), (r.TIME, 'a time in seconds')]
        for i, (pattern, kind) in enumerate(kinds):
            if not r.matches(pattern, cells[i]):
                self.add(line, 'layout', 'error', 'column %d (%s): %s is not %s' % (i + 1, self.columns[i], r.show(cells[i]), kind))
                return None
        for i in range(3, self.width):
            if not r.position(cells[i]):
                self.add(line, 'layout', 'error', 'column %d (%s): %s is neither a number nor NaN' % (i + 1, self.columns[i], r.show(cells[i])))
                return None
        return cells

    def process(self, line, cells, rate):
        frame, period = int(cells[1]), int(cells[0])
        for i, label in enumerate(self.names + ['Ball']):
            x, y = cells[3 + 2*i:5 + 2*i]
            if (x == r.NAN) != (y == r.NAN):
                self.add(line, 'nan-pair', 'error', '%s has x %s and y %s' % (label, x, y))
        if self.previous is not None and frame != self.previous + 1:
            self.add(line, 'frame-gap', 'error', 'frame %d follows frame %d; expected %d' % (frame, self.previous, self.previous + 1))
        self.previous = frame
        if rate and abs(float(cells[2]) - frame / rate) > r.TIME_TOLERANCE:
            self.add(line, 'time', 'error', 'time %s is not frame %d / %d = %s' % (cells[2], frame, rate, r.num(frame / rate)))
        self.outside += sum(1 for v in cells[3:] if v != r.NAN and not 0 <= float(v) <= 1)
        players = sum(1 for i in range(3, self.width - 2, 2) if cells[i] != r.NAN and cells[i + 1] != r.NAN)
        if players > r.MAX_PLAYERS_ON:
            self.crowded += 1
            if self.first_crowded is None:
                self.first_crowded = frame
        if period in self.sums and cells[3] != r.NAN:
            self.sums[period][0] += float(cells[3])
            self.sums[period][1] += 1
        self.periods.setdefault(frame, period)
        if frame in self.frames and frame not in self.kept:
            self.kept[frame] = cells

    def summary(self):
        if self.count == 0:
            self.add('-', 'layout', 'error', 'the file has no data rows')
        msg = '%d players in the header; frames with more than 11 players with positions: %d' % (len(self.names), self.crowded)
        if self.crowded:
            msg += ', first frame %d' % self.first_crowded
        self.add('-', 'players', 'info', msg)
        if self.ball_label:
            self.add('-', 'ball-label', 'info', 'line 1 has %s above the Ball x column; read as the ball' % r.show(self.team))
        for name in self.names:
            if not r.matches(r.NAME_STYLE, name):
                self.add('-', 'name-style', 'info', 'player name %s does not match Player<digits>; names are compared exactly' % r.show(name))
        self.add('-', 'outside', 'info', 'numeric position cells outside 0 to 1: %d' % self.outside)
        means = [self.sums[p][0] / self.sums[p][1] if self.sums[p][1] else None for p in (1, 2)]
        formatted = ['%.3f' % x if x is not None else 'none' for x in means]
        self.add('-', 'direction', 'info', 'mean x of the first player column %s: period 1 %s, period 2 %s' % (r.show(self.names[0]), formatted[0], formatted[1]))
        if all(x is not None for x in means) and (means[0] - .5) * (means[1] - .5) > 0:
            self.add('-', 'direction-not-flipped', 'warning', 'the first player column is on the same side of 0.5 in periods 1 and 2')
