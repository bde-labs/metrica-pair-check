from typing import Iterable, Optional, Tuple
from . import events as event_checks, rules
from .model import Report
from .read import rows
from .tracking import Tracking

Source = Tuple[str, Iterable[bytes]]

def check_match(home: Source, away: Source, events: Optional[Source] = None) -> Report:
    report = Report()
    data, problem, frames = event_checks.prepare(events) if events else ([], None, set())
    h = Tracking(home[0], 'Home', iter(rows(*home)), report, frames)
    a = Tracking(away[0], 'Away', iter(rows(*away)), report, frames)
    h_ok = h.header()
    a_ok = a.header()
    if not h_ok or not a_ok:
        return report
    rate = None
    rate_attempted = False
    rate_origin = None
    while True:
        hr, ar = next(h.rows, None), next(a.rows, None)
        if hr is None and ar is None:
            break
        hc = h.parse(hr) if hr else None
        if hc is not None:
            if not rate_attempted:
                rate_attempted = True
                frame, t = int(hc[1]), float(hc[2])
                candidate = round(frame / t) if t > 0 else 0
                if 1 <= candidate <= rules.MAX_RATE and abs(t - frame / candidate) <= rules.TIME_TOLERANCE:
                    rate = candidate
                    rate_origin = (frame, hc[2])
                else:
                    h.add(hr[0], 'rate', 'error', 'frame %d at %s s does not give a whole number of frames per second from 1 to 1000' % (frame, hc[2]))
            h.process(hr[0], hc, rate)
        ac = a.parse(ar) if ar else None
        if ac is not None:
            a.process(ar[0], ac, rate)
        if hc is not None and ac is not None:
            names = [name for name, x, y in zip(('Period', 'Frame', 'Time [s]', 'Ball x', 'Ball y'), hc[:3] + hc[-2:], ac[:3] + ac[-2:]) if x != y]
            if names:
                h.add(hr[0], 'home-away', 'error', '%s differ from the away file on the same line' % ', '.join(names))
    if h.count != a.count:
        h.add('-', 'home-away', 'error', 'the home file has %d data rows and the away file has %d' % (h.count, a.count))
    if rate:
        h.add('-', 'rate', 'info', '%d frames per second, read from frame %d at %s s' % (rate, rate_origin[0], rate_origin[1]))
    h.summary()
    a.summary()
    if events:
        event_checks.check(events[0], data, problem, h, a, rate, report)
    return report
