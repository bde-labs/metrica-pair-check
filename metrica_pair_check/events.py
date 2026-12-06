import math
from . import rules as r

def prepare(source):
    from .read import rows
    file, lines = source
    data = list(rows(file, lines))
    if not data:
        return data, ('-', 'the file is empty'), set()
    if tuple(data[0][1]) != r.EVENT_HEADER:
        return data, (1, 'line 1 is not the header ' + ','.join(r.EVENT_HEADER)), set()
    frames = set()
    for _, cells in data[1:]:
        if len(cells) == 14:
            for i in (4, 6):
                if r.matches(r.EVENT_FRAME, cells[i]):
                    frames.add(int(cells[i]))
    return data, None, frames

def check(file, data, problem, home, away, rate, report):
    def add(line, check_id, severity, message):
        report.add(file, line, check_id, severity, message)
    if problem:
        add(problem[0], 'layout', 'error', problem[1])
        return
    good = outside = 0
    compared = [0, 0]
    previous = None
    patterns = [r.TEAM, r.EVENT_WORD, r.EVENT_WORD, r.PERIOD, r.EVENT_FRAME, r.TIME, r.EVENT_FRAME, r.TIME, r.NAME, r.NAME]
    kinds = ['a team (Home or Away)', 'an event type', 'an event subtype', 'a period from 1 to 9', 'a frame number', 'a time in seconds', 'a frame number', 'a time in seconds', 'a player name', 'a player name', 'a number or NaN', 'a number or NaN', 'a number or NaN', 'a number or NaN']
    for line, c in data[1:]:
        if len(c) != 14:
            add(line, 'layout', 'error', '%d cells; expected 14' % len(c))
            continue
        bad = None
        for i, value in enumerate(c):
            if i in (2, 8, 9) and value == '':
                valid = True
            elif i in (8, 9):
                valid = r.name(value)
            elif i >= 10:
                valid = r.position(value)
            else:
                valid = r.matches(patterns[i], value)
            if not valid:
                bad = i
                break
        if bad is not None:
            add(line, 'layout', 'error', 'column %d (%s): %s is not %s' % (bad + 1, r.EVENT_HEADER[bad], r.show(c[bad]), kinds[bad]))
            continue
        good += 1
        team = home if c[0] == 'Home' else away
        start, end = int(c[4]), int(c[6])
        for i in (10, 12):
            if (c[i] == r.NAN) != (c[i+1] == r.NAN):
                add(line, 'nan-pair', 'error', '%s %s and %s %s: one is NaN' % (r.EVENT_HEADER[i], c[i], r.EVENT_HEADER[i+1], c[i+1]))
        outside += sum(1 for v in c[10:] if v != r.NAN and not 0 <= float(v) <= 1)
        if rate:
            for label, frame, idx in (('Start', start, 5), ('End', end, 7)):
                if abs(float(c[idx]) - frame / rate) > r.TIME_TOLERANCE:
                    add(line, 'time', 'error', '%s Time [s] %s is not %s Frame %d / %d = %s' % (label, c[idx], label, frame, rate, r.num(frame / rate)))
        if previous is not None and start < previous[0]:
            add(line, 'order', 'error', 'Start Frame %d is lower than %d on line %d' % (start, previous[0], previous[1]))
        previous = (start, line)
        end_ok = end >= start
        if not end_ok:
            add(line, 'end-before-start', 'warning', 'End Frame %d is lower than Start Frame %d; the end frame is not checked' % (end, start))
        pairs = [('Start', start), ('End', end)] if end_ok else [('Start', start)]
        for label, frame in pairs:
            if frame not in team.periods:
                span = 'frames %d to %d' % (min(team.periods), max(team.periods)) if team.periods else 'no frames'
                add(line, 'frame-range', 'error', '%s Frame %d is not a frame of the %s tracking file (%s)' % (label, frame, c[0], span))
        for label, frame in pairs:
            if frame in team.periods and int(c[3]) != team.periods[frame]:
                add(line, 'period', 'error', 'Period %s but the %s tracking file has period %d on %s Frame %d' % (c[3], c[0], team.periods[frame], label, frame))
        for idx, label in ((8, 'From'), (9, 'To')):
            if c[idx] and c[idx] not in team.names:
                add(line, 'name-unknown', 'error', '%s %s is not a player in the %s tracking file' % (label, r.show(c[idx]), c[0]))
        for index, (label, frame, ni, ci) in enumerate((('Start', start, 8, 10), ('End', end, 9, 12))):
            if index == 1 and not end_ok:
                continue
            name = c[ni]
            if not name or name not in team.names or r.NAN in c[ci:ci+2] or frame not in team.kept:
                continue
            compared[index] += 1
            pos = 3 + 2 * team.names.index(name)
            x, y = team.kept[frame][pos:pos+2]
            actor = 'From' if index == 0 else 'To'
            if r.NAN in (x, y):
                add(line, 'player-absent', 'error', '%s %s has no tracked position on %s Frame %d' % (actor, name, label, frame))
            else:
                gap = math.hypot(float(x) - float(c[ci]), float(y) - float(c[ci+1]))
                if gap > r.PAIR_TOLERANCE:
                    add(line, label.lower() + '-mismatch', 'error', '%s %s is at (%s, %s) on %s Frame %d; the event says (%s, %s), %.5f apart' % (actor, name, x, y, label, frame, c[ci], c[ci+1], gap))
    add('-', 'events', 'info', '%d event rows; %d start positions and %d end positions compared with tracking' % (good, compared[0], compared[1]))
    add('-', 'outside', 'info', 'numeric position cells outside 0 to 1: %d' % outside)
