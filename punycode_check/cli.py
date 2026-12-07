import argparse
import contextlib
import json
import sys
from . import codec, labels, reader

PROG = 'punycode-check'
COMMANDS = ('decode', 'encode', 'alabel', 'ulabel', 'domain')


def shown(value):
    return '(none)' if value is None else '(empty)' if value == '' else labels.show(value)


def code_points(text):
    return ' '.join(labels.char_name(c) for c in text) or '(none)'


def main(argv=None, stdout=None, stderr=None, opener=open):
    if stdout is None:
        if hasattr(sys.stdout, 'reconfigure'):
            sys.stdout.reconfigure(errors='backslashreplace')
        stdout = sys.stdout
    if stderr is None:
        stderr = sys.stderr
    parser = argparse.ArgumentParser(prog=PROG, allow_abbrev=False)
    subs = parser.add_subparsers(dest='command', required=True)
    for command in COMMANDS:
        sub = subs.add_parser(command, allow_abbrev=False)
        sub.add_argument('text', nargs='?', metavar='STRING')
        sub.add_argument('--file', metavar='FILE')
        sub.add_argument('--json', action='store_true')
        if command in ('alabel', 'domain'):
            group = sub.add_mutually_exclusive_group()
            group.add_argument('--registration', action='store_true')
            group.add_argument('--lookup', action='store_true')
    try:
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            args = parser.parse_args(argv)
    except SystemExit as exc:
        return 0 if exc.code == 0 else 2
    try:
        if (args.text is None) == (args.file is None):
            raise reader.InputError('give exactly one of STRING or --file')
        text = reader.read_file(args.file, opener) if args.file is not None else reader.string_text(args.text)
    except reader.InputError as exc:
        print('%s: error: %s' % (PROG, exc.reason), file=stderr)
        return 2
    findings, lines, extra = [], [], {}
    command = args.command
    if command == 'decode':
        decoded = points = None
        try:
            decoded = ''.join(map(chr, codec.decode(text)))
            points = code_points(decoded)
            lines.extend(['text: ' + shown(decoded), 'code-points: ' + points])
        except codec.PunyError as exc:
            findings.append(labels.decode_finding(exc, text, 0))
        extra.update(text=decoded, code_points=points)
    elif command == 'encode':
        encoded = None
        error = labels.surrogate_finding(text)
        if error:
            findings.append(error)
        else:
            encoded = codec.encode(map(ord, text))
            lines.append('encoded: ' + shown(encoded))
        extra['encoded'] = encoded
    elif command == 'alabel':
        report = labels.check_alabel(text, args.lookup)
        findings.extend(report.findings)
        lines.append('u-label: ' + shown(report.u_label))
        if report.u_label is not None:
            lines.append('code-points: ' + code_points(report.u_label))
        extra.update(a_label=report.a_label, u_label=report.u_label, mode='lookup' if args.lookup else 'registration', not_checked=labels.NOT_CHECKED)
    elif command == 'ulabel':
        report = labels.check_ulabel(text)
        findings.extend(report.findings)
        lines.append('a-label: ' + shown(report.a_label))
        extra.update(a_label=report.a_label, not_checked=labels.NOT_CHECKED)
    else:
        report = labels.check_domain(text, args.lookup)
        findings.extend(report.findings)
        lines.extend(['ascii: ' + shown(report.ascii_name), 'unicode: ' + shown(report.unicode_name)])
        extra.update(ascii=report.ascii_name, unicode=report.unicode_name, mode='lookup' if args.lookup else 'registration', not_checked=labels.NOT_CHECKED)
    if command in ('alabel', 'ulabel', 'domain'):
        lines.append('not-checked: ' + labels.NOT_CHECKED)
    errors = labels.count(findings, 'error')
    infos = labels.count(findings, 'info')
    result = 'FAIL' if errors else 'PASS'
    if args.json:
        doc = dict(command=command, errors=errors, file=args.file, findings=[f._asdict() for f in findings], infos=infos, result=result)
        doc.update(extra)
        print(json.dumps(doc, sort_keys=True, ensure_ascii=True, indent=2), file=stdout)
    else:
        for finding in findings:
            print('%s: %s: %s: %s' % finding, file=stdout)
        for line in lines:
            print(line, file=stdout)
        print('result: %s (%s, %d info)' % (result, labels.plural(errors, 'error'), infos), file=stdout)
    return 1 if errors else 0


if __name__ == '__main__':
    sys.exit(main())
