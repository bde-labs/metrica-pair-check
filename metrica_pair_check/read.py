class InputError(Exception):
    def __init__(self, file, message):
        super().__init__(message)
        self.file = file
        self.message = message

def rows(file, lines):
    try:
        for number, line in enumerate(lines, 1):
            if line.endswith(b'\n'):
                line = line[:-1]
            if line.endswith(b'\r'):
                line = line[:-1]
            try:
                text = line.decode('ascii')
            except UnicodeDecodeError:
                raise InputError(file, 'line %d is not ASCII' % number)
            yield number, text.split(',')
    except OSError:
        raise InputError(file, 'cannot read the file')
