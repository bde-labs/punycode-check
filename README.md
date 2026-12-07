# punycode-check

Check that an `xn--` label or a domain name uses the one strict Punycode spelling, because a lenient decoder can read two different strings as the same name.

[![Checks](https://github.com/bde-labs/punycode-check/actions/workflows/checks.yml/badge.svg)](https://github.com/bde-labs/punycode-check/actions/workflows/checks.yml)
![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue)
![Zero dependencies](https://img.shields.io/badge/dependencies-0-brightgreen)
![License: MIT](https://img.shields.io/badge/license-MIT-green)

For example, on 2026-12-06 Python 3.12.3 decoded `b'-frx'.decode('punycode')` to U+70E7, the same text that `frx` encodes.
RFC 3492 Section 6.2 says `-frx` must fail: with nothing before it, the leading `-` is not a delimiter, and `-` has no digit value.
The same Python left `b'XN--TDA'.decode('idna')` undecoded, while RFC 5891 Section 5.3 reads the `xn--` prefix in any case.
No test depends on these Python results.

## Quickstart

```sh
uvx --from git+https://github.com/bde-labs/punycode-check punycode-check alabel xn--tda
pipx install git+https://github.com/bde-labs/punycode-check
python3 -B -m punycode_check domain --file samples/clean-name.txt
```

```text
$ punycode-check alabel --file samples/leading-hyphen.txt
error: bad-digit: offset 4: U+002D has no Punycode digit value (RFC 3492 Sections 5, 6.2); a leading "-" with nothing before it is not a delimiter, so it must be a digit
u-label: (none)
not-checked: RFC 5892 character tables, RFC 5893 Bidi, contextual rules
result: FAIL (1 error, 0 info)
$ punycode-check decode -- -frx
error: bad-digit: offset 0: U+002D has no Punycode digit value (RFC 3492 Sections 5, 6.2); a leading "-" with nothing before it is not a delimiter, so it must be a digit
result: FAIL (1 error, 0 info)
$ punycode-check encode bcher
encoded: bcher-
result: PASS (0 errors, 0 info)
$ punycode-check domain --json --file samples/clean-name.txt
{
  "ascii": "xn--bcher-kva.example",
  "command": "domain",
  "errors": 0,
  "file": "samples/clean-name.txt",
  "findings": [],
  "infos": 0,
  "mode": "registration",
  "not_checked": "RFC 5892 character tables, RFC 5893 Bidi, contextual rules",
  "result": "PASS",
  "unicode": "b\u00fccher.example"
}
```

An uppercase A-label is an error for registration and only info for lookup:

```text
$ punycode-check alabel --lookup --file samples/uppercase-alabel.txt --json
{
  "a_label": "xn--tda",
  "command": "alabel",
  "errors": 0,
  "file": "samples/uppercase-alabel.txt",
  "findings": [
    {
      "code": "not-lowercase",
      "message": "5 uppercase letters; --lookup lowercases them first (RFC 5891 Section 5.3)",
      "severity": "info",
      "where": "offset 0"
    }
  ],
  "infos": 1,
  "mode": "lookup",
  "not_checked": "RFC 5892 character tables, RFC 5893 Bidi, contextual rules",
  "result": "PASS",
  "u_label": "\u00fc"
}
```

## Usage

```text
punycode-check decode [STRING | --file FILE] [--json]
punycode-check encode [STRING | --file FILE] [--json]
punycode-check alabel [--registration | --lookup] [STRING | --file FILE] [--json]
punycode-check ulabel [STRING | --file FILE] [--json]
punycode-check domain [--registration | --lookup] [STRING | --file FILE] [--json]
```

- `decode` reads raw Punycode (no `xn--` prefix) and prints the text and its code points. `encode` prints the Punycode of the text.
- `alabel` checks one `xn--` label, `ulabel` checks one Unicode label and prints its A-label, and `domain` splits a name on ASCII `.` only and checks each label by its kind.
- `--registration` (the default) makes uppercase in an A-label an error. `--lookup` lowercases the A-label first and reports the uppercase as info.
- Give exactly one of `STRING` or `--file FILE`. Put `--` before a string that starts with `-`. `--file` reads UTF-8 and drops one final LF or CRLF. Input is at most 1,024 characters.
- Offsets count characters from 0. In `domain` output, `label 2 offset 4` means the fifth character of the second label.
- Exit codes: `0` no errors, `1` at least one error, `2` usage or input error.

## What it checks

- **Codec (RFC 3492 Sections 6.1 to 6.3):** a hand-written decoder and encoder. It never calls a library codec. Decode failures are `bad-digit`, `nonbasic-before-delimiter`, `truncated` and `out-of-range` (above U+10FFFF), each with an offset. `surrogate` (U+D800 to U+DFFF) is a rule of this tool, not of RFC 3492: no label can hold a surrogate.
- **RFC samples (Section 7.1):** all 19 samples decode to their printed code points. 18 of 19 encode to the printed string. For sample I the encoder gives `b1abfaaepdrnnbgefbadotcwatmq2g4l` with a lowercase `d`, as erratum 3026 (Held for Document Update) says. The uppercase letters in samples D, J, K, L, M, N and P are literal basic code points, so erratum 9167 (Rejected) was wrong to call the `P` in sample D a typo.
- **A-labels (RFC 5890 Section 2.3.1, RFC 5891 Sections 4.2.1 and 5.3):** `missing-prefix`, `empty-payload`, `non-ldh`, `leading-or-trailing-hyphen`, `label-too-long` (over 63 octets), `not-lowercase`, the decode failures, `not-roundtrip`, `ascii-only`, and the U-label rules on the decoded text.
- **U-labels (RFC 5891 Sections 4.2.3.1, 4.2.3.2 and 5.4):** `not-nfc` (with the NFC form), `hyphen-34`, `leading-or-trailing-hyphen`, `leading-combining-mark`, `ascii-only`, `surrogate` and `label-too-long` for the A-label.
- **Domain names:** `empty-label` (one final dot is allowed), plain ASCII labels against the LDH rules (`hyphen-34` marks a reserved label), and `name-too-long` (over 253 octets in ASCII form without the final dot).

## Scope and non-goals

- This tool checks encoding rules. It does not say whether a name is safe, real, or a look-alike of another name.
- Not checked: the RFC 5892 character tables (PVALID, CONTEXTJ, CONTEXTO), RFC 5893 Bidi rules, contextual rules, UTS 46 mapping, IDNA2003, and mixed-script or confusable detection. Every label command prints this as a `not-checked` line.
- Labels are checked as host names. Labels such as `_dmarc` or `*` fail `non-ldh`.
- Text output on a terminal that cannot show a character prints a backslash escape instead.
- `domain` splits on ASCII `.` only. Other dots such as U+3002 stay inside a label, as they do before UTS 46 mapping.
- NFC and combining-mark results come from the `unicodedata` module of the Python that runs the tool.
- No DNS lookups, no registry queries and no network access.

## Contributing

Issues, new fixtures and pull requests are welcome, especially reports of how other decoders treat `-frx` and an uppercase `XN--` prefix. Please keep fixtures to the RFC 3492 samples or made-up names under `.example` or `.test`, never a real name from mail or logs. Run `bash check` before you open a pull request. It needs only Python 3.9 or newer.
