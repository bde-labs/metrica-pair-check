import json
import sys
from .checks import check_match
from .read import InputError

USAGE = 'usage: python3 -B -m metrica_pair_check [--json] --home HOME.csv --away AWAY.csv [--events EVENTS.csv]'
FOOTER = "not checked: whether the files are right about the match; how well anyone played; jersey numbers against player names; speeds; the meaning of event types and subtypes. Metrica Sports' files and documentation win."

def open_file(path):
    try:
        return open(path, 'rb')
    except OSError:
        raise InputError(path, 'cannot read the file')

def render(report):
    lines = ['%s %s %s %s: %s' % (f.file, f.line, f.check_id, f.severity, f.message) for f in report.findings]
    lines += ['%s - %s %s: %d more not shown' % (file, check, severity, count) for (file, check, severity), count in report.not_shown.items()]
    lines.append('result errors=%d warnings=%d infos=%d' % (report.counts['error'], report.counts['warning'], report.counts['info']))
    lines.append(FOOTER)
    return '\n'.join(lines) + '\n'

def to_json(files, report):
    return {'files': files,
            'findings': [{'file': f.file, 'line': f.line, 'check': f.check_id, 'severity': f.severity, 'message': f.message} for f in report.findings],
            'not_shown': [{'file': file, 'check': check, 'severity': severity, 'count': count} for (file, check, severity), count in report.not_shown.items()],
            'errors': report.counts['error'], 'warnings': report.counts['warning'], 'infos': report.counts['info'], 'not_checked': FOOTER}

def main(argv, stdout, stderr, opener=open_file):
    files = {'home': None, 'away': None, 'events': None}
    json_output = False
    problem = None
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg == '--json':
            if json_output:
                problem = '--json given twice'
                break
            json_output = True
        elif arg in ('--home', '--away', '--events'):
            key = arg[2:]
            if files[key] is not None:
                problem = arg + ' given twice'
                break
            if i + 1 == len(argv):
                problem = arg + ' needs a file name'
                break
            i += 1
            files[key] = argv[i]
        else:
            problem = 'unexpected argument ' + arg
            break
        i += 1
    if problem is None:
        if files['home'] is None:
            problem = '--home is required'
        elif files['away'] is None:
            problem = '--away is required'
    if problem:
        stderr.write('error: %s\n%s\n' % (problem, USAGE))
        return 2
    opened = []
    try:
        for key in ('home', 'away', 'events'):
            if files[key] is not None:
                opened.append((files[key], opener(files[key])))
        report = check_match(opened[0], opened[1], opened[2] if len(opened) == 3 else None)
    except InputError as exc:
        stderr.write('%s: input error: %s\n' % (exc.file, exc.message))
        return 2
    finally:
        for _, stream in opened:
            stream.close()
    stdout.write(json.dumps(to_json(files, report), indent=2) + '\n' if json_output else render(report))
    return 1 if report.has_error else 0


def main_cli():
    """Console-script entry point: run main() on the process arguments."""
    return main(sys.argv[1:], sys.stdout, sys.stderr)
