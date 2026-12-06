from dataclasses import dataclass
from typing import Dict, List, Tuple

MAX_SHOWN = 10

@dataclass(frozen=True)
class Finding:
    file: str
    line: str
    check_id: str
    severity: str
    message: str

class Report:
    def __init__(self):
        self.findings: List[Finding] = []
        self.not_shown: Dict[Tuple[str, str, str], int] = {}
        self.counts: Dict[str, int] = {'error': 0, 'warning': 0, 'info': 0}
        self._shown: Dict[Tuple[str, str], int] = {}

    def add(self, file, line, check_id, severity, message):
        self.counts[severity] += 1
        key = (file, check_id)
        if self._shown.get(key, 0) < MAX_SHOWN:
            self.findings.append(Finding(file, str(line), check_id, severity, message))
            self._shown[key] = self._shown.get(key, 0) + 1
        else:
            omitted = (file, check_id, severity)
            self.not_shown[omitted] = self.not_shown.get(omitted, 0) + 1

    @property
    def has_error(self):
        return self.counts['error'] > 0
