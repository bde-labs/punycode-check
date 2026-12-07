from typing import NamedTuple, Optional, Tuple
import unicodedata
from . import codec

LDH = 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-'
PREFIX = 'xn--'
NOT_CHECKED = 'RFC 5892 character tables, RFC 5893 Bidi, contextual rules'


class Finding(NamedTuple):
    severity: str
    code: str
    where: str
    message: str


class LabelReport(NamedTuple):
    findings: Tuple[Finding, ...]
    a_label: Optional[str]
    u_label: Optional[str]


class DomainReport(NamedTuple):
    findings: Tuple[Finding, ...]
    ascii_name: Optional[str]
    unicode_name: Optional[str]


def show(text):
    return ''.join('\\\\' if c == '\\' else c if c.isprintable() else
                   ('\\u%04x' % ord(c) if ord(c) <= 0xffff else '\\U%08x' % ord(c)) for c in text)


def plural(n, word):
    return '%d %s%s' % (n, word, '' if n == 1 else 's')


def char_name(ch):
    return 'U+%04X' % ord(ch)


def ascii_lower(text):
    return ''.join(chr(ord(c) + 32) if 'A' <= c <= 'Z' else c for c in text)


def has_prefix(label):
    return ascii_lower(label[:4]) == PREFIX


def is_ascii(text):
    return all(ord(c) < 128 for c in text)


def octets(text):
    return len(text.encode('utf-8', 'surrogatepass'))


def count(findings, severity):
    return sum(f.severity == severity for f in findings)


def ordered(findings):
    return tuple(f for f in findings if f.severity == 'error') + tuple(f for f in findings if f.severity == 'info')


def decode_finding(err, text, shift):
    code = err.code
    if code == 'bad-digit':
        message = char_name(text[err.offset]) + ' has no Punycode digit value (RFC 3492 Sections 5, 6.2)'
        if err.offset == 0 and text[0] == '-':
            message += '; a leading "-" with nothing before it is not a delimiter, so it must be a digit'
    elif code == 'nonbasic-before-delimiter':
        message = char_name(text[err.offset]) + ' comes before the last "-", where only basic code points may appear (RFC 3492 Section 6.2)'
    elif code == 'truncated':
        message = 'the input ends inside a variable-length integer (RFC 3492 Section 6.2)'
    elif code == 'out-of-range':
        message = 'the decoded code point is above U+10FFFF (RFC 3492 Section 6.2)'
    else:
        message = 'the decoded code point is a surrogate (U+D800 to U+DFFF); RFC 3492 allows it, but this tool rejects it because no label can hold it'
    return Finding('error', code, 'offset %d' % (err.offset + shift), message)


def surrogate_finding(text):
    for i, c in enumerate(text):
        if codec.is_surrogate(ord(c)):
            return Finding('error', 'surrogate', 'offset %d' % i, char_name(c) + ' is a surrogate, which no label can hold')
    return None


def unicode_rules(text, where):
    findings = []
    def add(code, message):
        findings.append(Finding('error', code, where, message))
    nfc = unicodedata.normalize('NFC', text)
    if nfc != text:
        add('not-nfc', 'not in Unicode Normalization Form C; the NFC form is "%s" (RFC 5891 Sections 4.1, 5.4)' % show(nfc))
    if text[2:4] == '--':
        add('hyphen-34', '"--" in positions 3 and 4 (RFC 5891 Section 4.2.3.1)')
    if text.startswith('-') or text.endswith('-'):
        add('leading-or-trailing-hyphen', 'starts or ends with "-" (RFC 5891 Section 4.2.3.1)')
    cat = unicodedata.category(text[0])
    if cat.startswith('M'):
        add('leading-combining-mark', 'starts with %s, a combining mark (category %s) (RFC 5891 Section 4.2.3.2)' % (char_name(text[0]), cat))
    return findings


def non_ldh(text, only_ascii=False):
    bad = [i for i, c in enumerate(text) if c not in LDH and (not only_ascii or ord(c) < 128)]
    if not bad:
        return None
    msg = plural(len(bad), 'character') + ' outside ASCII letters, digits and "-"'
    msg += '; the A-label keeps ASCII characters as they are (RFC 5890 Section 2.3.1)' if only_ascii else ' (RFC 5890 Section 2.3.1)'
    return Finding('error', 'non-ldh', 'offset %d' % bad[0], msg)


def check_ulabel(text):
    findings = []
    if not text:
        return LabelReport((Finding('error', 'empty-label', 'label', 'the label is empty'),), None, text)
    surrogate = surrogate_finding(text)
    if surrogate:
        return LabelReport((surrogate,), None, text)
    if is_ascii(text):
        findings.append(Finding('error', 'ascii-only', 'label', 'every character is ASCII, so this is not a U-label (RFC 5890 Section 2.3.2.1)'))
    bad = non_ldh(text, True)
    if bad:
        findings.append(bad)
    upper = [i for i, c in enumerate(text) if 'A' <= c <= 'Z']
    if upper:
        findings.append(Finding('error', 'not-lowercase', 'offset %d' % upper[0], plural(len(upper), 'uppercase letter') + '; the A-label keeps ASCII letters as they are, and an A-label must be lowercase (RFC 5891 Section 4.2.1)'))
    findings.extend(unicode_rules(text, 'label'))
    a = PREFIX + codec.encode(map(ord, text))
    if octets(a) > 63:
        findings.append(Finding('error', 'label-too-long', 'label', 'the A-label has %d octets; a label holds at most 63 (RFC 5890 Section 2.3.1)' % octets(a)))
    return LabelReport(ordered(findings), a if not findings else None, text)


def check_alabel(label, lookup=False):
    findings = []
    def report(a=None, u=None):
        return LabelReport(ordered(findings), a if not count(findings, 'error') else None, u)
    if not has_prefix(label):
        findings.append(Finding('error', 'missing-prefix', 'label', 'an A-label starts with "xn--" in any case (RFC 5890 Section 2.3.1)'))
        return report()
    upper = [i for i, c in enumerate(label) if 'A' <= c <= 'Z']
    if upper:
        message = plural(len(upper), 'uppercase letter') + ('; --lookup lowercases them first (RFC 5891 Section 5.3)' if lookup else '; an A-label must be lowercase for registration (RFC 5891 Section 4.2.1)')
        findings.append(Finding('info' if lookup else 'error', 'not-lowercase', 'offset %d' % upper[0], message))
    work = ascii_lower(label) if lookup else label
    payload = work[4:]
    if not payload:
        findings.append(Finding('error', 'empty-payload', 'label', 'nothing follows "xn--" (RFC 5890 Section 2.3.1)'))
        return report()
    bad = non_ldh(label)
    if bad:
        findings.append(bad)
    if label.endswith('-'):
        findings.append(Finding('error', 'leading-or-trailing-hyphen', 'offset %d' % (len(label)-1), 'the label ends with "-" (RFC 5891 Section 4.2.1)'))
    if octets(label) > 63:
        findings.append(Finding('error', 'label-too-long', 'label', '%d octets; a label holds at most 63, so the part after "xn--" holds at most 59 (RFC 5890 Section 2.3.1)' % octets(label)))
    if bad:
        return report()
    try:
        points = codec.decode(payload)
    except codec.PunyError as err:
        findings.append(decode_finding(err, payload, 4))
        return report()
    text = ''.join(map(chr, points))
    again = codec.encode(points)
    if again != payload:
        findings.append(Finding('error', 'not-roundtrip', 'label', 're-encoding the decoded text gives "%s", not "%s" (RFC 5891 Sections 4.2.1, 5.3)' % (again, payload)))
    if is_ascii(text):
        findings.append(Finding('error', 'ascii-only', 'u-label', 'the decoded text is all ASCII, which IDNA never encodes (RFC 5890 Section 2.3.2.1)'))
    if text:
        findings.extend(unicode_rules(text, 'u-label'))
    return report(work, text)


def check_domain(name, lookup=False):
    final_dot = name.endswith('.')
    parts = (name[:-1] if final_dot else name).split('.')
    findings, ascii_parts, unicode_parts = [], [], []
    for k, label in enumerate(parts, 1):
        tag = 'label %d' % k
        fs = []
        a = u = label
        if not label:
            fs.append(Finding('error', 'empty-label', 'label', 'the label is empty'))
        elif is_ascii(label) and has_prefix(label):
            report = check_alabel(label, lookup)
            fs.extend(report.findings)
            a = ascii_lower(label) if lookup else label
            u = report.u_label if report.u_label is not None else label
        elif is_ascii(label):
            bad = non_ldh(label)
            if bad:
                fs.append(bad)
            if label.startswith('-') or label.endswith('-'):
                fs.append(Finding('error', 'leading-or-trailing-hyphen', 'label', 'starts or ends with "-" (RFC 5890 Section 2.3.1)'))
            if label[2:4] == '--':
                fs.append(Finding('error', 'hyphen-34', 'label', '"--" in positions 3 and 4 is reserved for prefixes such as "xn--" (RFC 5890 Section 2.3.1)'))
            if octets(label) > 63:
                fs.append(Finding('error', 'label-too-long', 'label', '%d octets; a label holds at most 63 (RFC 5890 Section 2.3.1)' % octets(label)))
        else:
            report = check_ulabel(label)
            fs.extend(report.findings)
            a = PREFIX + codec.encode(map(ord, label))
        findings.extend(Finding(f.severity, f.code, tag if f.where == 'label' else tag + ' ' + f.where, f.message) for f in fs)
        ascii_parts.append(a)
        unicode_parts.append(u)
    ascii_name = '.'.join(ascii_parts)
    if len(ascii_name) > 253:
        findings.append(Finding('error', 'name-too-long', 'name', '%d octets in ASCII form without the final dot; a name holds at most 253 (RFC 1034 Section 3.1)' % len(ascii_name)))
    if count(findings, 'error'):
        return DomainReport(ordered(findings), None, None)
    suffix = '.' if final_dot else ''
    return DomainReport(ordered(findings), ascii_name + suffix, '.'.join(unicode_parts) + suffix)
