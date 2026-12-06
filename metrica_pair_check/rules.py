import json
import re

NUMBER = r'-?[0-9]{1,6}(?:\.[0-9]{1,9})?'
TIME = r'[0-9]{1,9}(?:\.[0-9]{1,9})?'
PERIOD = r'[1-9]'
FRAME = r'[1-9][0-9]{0,8}'
EVENT_FRAME = r'0|[1-9][0-9]{0,8}'
NAME = r'[A-Za-z0-9]{1,30}(?: [A-Za-z0-9]{1,30})*'
MAX_NAME = 30
JERSEY = r'[0-9]{1,3}'
TEAM = r'Home|Away'
EVENT_WORD = r'[A-Z]{1,30}(?:[ -][A-Z]{1,30})*'
NAME_STYLE = r'Player[0-9]+'
NAN = 'NaN'
TRACKING_START = ('Period', 'Frame', 'Time [s]')
EVENT_HEADER = ('Team', 'Type', 'Subtype', 'Period', 'Start Frame', 'Start Time [s]', 'End Frame', 'End Time [s]', 'From', 'To', 'Start X', 'Start Y', 'End X', 'End Y')
TIME_TOLERANCE = 0.0005
PAIR_TOLERANCE = 0.0075
MAX_RATE = 1000
MAX_PLAYERS_ON = 11

def matches(pattern, value):
    return re.fullmatch(pattern, value) is not None

def name(value):
    return len(value) <= MAX_NAME and matches(NAME, value)

def position(value):
    return value == NAN or matches(NUMBER, value)

def show(cell):
    return json.dumps(cell[:40])

def num(value):
    return ('%.4f' % value).rstrip('0').rstrip('.') or '0'
