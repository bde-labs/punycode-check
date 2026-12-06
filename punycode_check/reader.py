import json

MAX_CHARS = 1024


class InputError(Exception):
    def __init__(self, reason):
        self.reason = reason
        super().__init__(reason)


def string_text(text):
    if len(text) > MAX_CHARS:
        raise InputError('the input is longer than 1024 characters')
    return text


def read_file(path, opener=open):
    shown = json.dumps(path)
    try:
        with opener(path, 'rb') as handle:
            data = handle.read(MAX_CHARS * 4 + 3)
    except (OSError, ValueError):
        raise InputError('cannot read the file ' + shown)
    too_long = 'the file %s has more than 1024 characters' % shown
    if len(data) > MAX_CHARS * 4 + 2:
        raise InputError(too_long)
    if data.endswith(b'\r\n'):
        data = data[:-2]
    elif data.endswith(b'\n'):
        data = data[:-1]
    try:
        text = data.decode('utf-8')
    except UnicodeDecodeError:
        raise InputError('the file %s is not valid UTF-8' % shown)
    if len(text) > MAX_CHARS:
        raise InputError(too_long)
    return text
