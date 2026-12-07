import unittest

from punycode_check import labels
from tests.rfc_samples import SAMPLES

SAMPLE = {letter: printed for letter, _, printed in SAMPLES}
E = "error"
I = "info"

# (label, lookup, [(severity, code, where)], a_label, u_label)
ALABELS = [
    ("xn--tda", False, [], "xn--tda", "\u00fc"),
    ("XN--TDA", False, [(E, "not-lowercase", "offset 0"), (E, "not-roundtrip", "label")],
     None, "\u00fc"),
    ("XN--TDA", True, [(I, "not-lowercase", "offset 0")], "xn--tda", "\u00fc"),
    ("xn--abc-", False, [(E, "leading-or-trailing-hyphen", "offset 7"),
                         (E, "ascii-only", "u-label")], None, "abc"),
    ("xn---frx", False, [(E, "bad-digit", "offset 4")], None, None),
    ("xn--ab\u00e9-bcd", False, [(E, "non-ldh", "offset 6")], None, None),
    ("xn--td", False, [(E, "truncated", "offset 6")], None, None),
    ("xn--uy17k", False, [(E, "out-of-range", "offset 8")], None, None),
    ("xn--ib9b", False, [(E, "surrogate", "offset 7")], None, None),
    ("xn--", False, [(E, "empty-payload", "label")], None, None),
    ("XN--", True, [(E, "empty-payload", "label"), (I, "not-lowercase", "offset 0")],
     None, None),
    ("tda", False, [(E, "missing-prefix", "label")], None, None),
    ("xn-tda", False, [(E, "missing-prefix", "label")], None, None),
    ("xn--" + SAMPLE["S"], False, [(E, "non-ldh", "offset 5"),
                                   (E, "leading-or-trailing-hyphen", "offset 15")], None, None),
    ("xn--" + SAMPLE["H"], False, [(E, "label-too-long", "label")], None,
     "\uc138\uacc4\uc758\ubaa8\ub4e0\uc0ac\ub78c\ub4e4\uc774\ud55c\uad6d\uc5b4\ub97c"
     "\uc774\ud574\ud55c\ub2e4\uba74\uc5bc\ub9c8\ub098\uc88b\uc744\uae4c"),
    ("xn--" + SAMPLE["D"], False, [(E, "not-lowercase", "offset 4")], None,
     "Pro\u010dprost\u011bnemluv\u00ed\u010desky"),
    ("xn--" + SAMPLE["D"], True, [(I, "not-lowercase", "offset 4")],
     "xn--proprostnemluvesky-uyb24dma41a", "pro\u010dprost\u011bnemluv\u00ed\u010desky"),
    ("xn--" + SAMPLE["J"], False, [(E, "not-lowercase", "offset 4")], None,
     "Porqu\u00e9nopuedensimplementehablarenEspa\u00f1ol"),
    ("xn--u-ccb", False, [(E, "not-nfc", "u-label")], None, "u\u0308"),
    ("xn--ab--c-ova", False, [(E, "hyphen-34", "u-label")], None, "ab--c\u00fc"),
    ("xn----eha", False, [(E, "leading-or-trailing-hyphen", "u-label")], None, "-\u00fc"),
    ("xn--a-wbb", False, [(E, "leading-combining-mark", "u-label")], None, "\u0301a"),
]

# (text, [(severity, code, where)], a_label)
ULABELS = [
    ("\u00fc", [], "xn--tda"),
    ("b\u00fccher", [], "xn--bcher-kva"),
    ("u\u0308", [(E, "not-nfc", "label")], None),
    ("ab--c\u00fc", [(E, "hyphen-34", "label")], None),
    ("-\u00fc", [(E, "leading-or-trailing-hyphen", "label")], None),
    ("\u00fc-", [(E, "leading-or-trailing-hyphen", "label")], None),
    ("\u0301a", [(E, "leading-combining-mark", "label")], None),
    ("abc", [(E, "ascii-only", "label")], None),
    ("a b.\u00fc", [(E, "non-ldh", "offset 1")], None),
    ("Ab\u00fc", [(E, "not-lowercase", "offset 0")], None),
    ("\u00dcb", [], "xn--b-jfa"),
    ("", [(E, "empty-label", "label")], None),
    ("a\ud800", [(E, "surrogate", "offset 1")], None),
    ("\u00fc" * 60, [(E, "label-too-long", "label")], None),
    ("\u00fc" + "a" * 55, [], "xn--" + "a" * 55 + "-oxf"),
    ("\u00fc" + "a" * 56, [(E, "label-too-long", "label")], None),
]

# (name, lookup, [(severity, code, where)], ascii, unicode)
DOMAINS = [
    ("b\u00fccher.example", False, [], "xn--bcher-kva.example", "b\u00fccher.example"),
    ("b\u00fccher.example.", False, [], "xn--bcher-kva.example.", "b\u00fccher.example."),
    ("xn--tda.test", False, [], "xn--tda.test", "\u00fc.test"),
    ("XN--TDA.test", False, [(E, "not-lowercase", "label 1 offset 0"),
                             (E, "not-roundtrip", "label 1")], None, None),
    ("XN--TDA.Test", True, [(I, "not-lowercase", "label 1 offset 0")],
     "xn--tda.Test", "\u00fc.Test"),
    ("", False, [(E, "empty-label", "label 1")], None, None),
    (".", False, [(E, "empty-label", "label 1")], None, None),
    ("a..b", False, [(E, "empty-label", "label 2")], None, None),
    ("a.b..", False, [(E, "empty-label", "label 3")], None, None),
    ("ab--c.x-.-y.a_b", False, [(E, "hyphen-34", "label 1"),
                                (E, "leading-or-trailing-hyphen", "label 2"),
                                (E, "leading-or-trailing-hyphen", "label 3"),
                                (E, "non-ldh", "label 4 offset 1")], None, None),
    ("a" * 64 + ".test", False, [(E, "label-too-long", "label 1")], None, None),
    ("u\u0308.test", False, [(E, "not-nfc", "label 1")], None, None),
    ("a\u3002b.test", False, [], "xn--ab-r13a.test", "a\u3002b.test"),
    (".".join(["a" * 63] * 3 + ["b" * 61]), False, [],
     ".".join(["a" * 63] * 3 + ["b" * 61]), ".".join(["a" * 63] * 3 + ["b" * 61])),
    (".".join(["a" * 63] * 3 + ["b" * 62]), False, [(E, "name-too-long", "name")], None, None),
    (".".join(["a" * 63] * 3 + ["b" * 61]) + ".", False, [],
     ".".join(["a" * 63] * 3 + ["b" * 61]) + ".", ".".join(["a" * 63] * 3 + ["b" * 61]) + "."),
    (".".join(["a" * 63] * 3 + ["\u00fc" + "a" * 55]), False, [(E, "name-too-long", "name")],
     None, None),
]


def triples(findings):
    return [(f.severity, f.code, f.where) for f in findings]


class LabelTests(unittest.TestCase):
    def test_alabel_table(self) -> None:
        for label, lookup, expected, a_label, u_label in ALABELS:
            with self.subTest(label=label, lookup=lookup):
                report = labels.check_alabel(label, lookup)
                self.assertEqual(triples(report.findings), expected)
                self.assertEqual(report.a_label, a_label)
                self.assertEqual(report.u_label, u_label)

    def test_ulabel_table(self) -> None:
        for text, expected, a_label in ULABELS:
            with self.subTest(text=text[:8]):
                report = labels.check_ulabel(text)
                self.assertEqual(triples(report.findings), expected)
                self.assertEqual(report.a_label, a_label)

    def test_domain_table(self) -> None:
        for name, lookup, expected, ascii_name, unicode_name in DOMAINS:
            with self.subTest(name=name[:20], lookup=lookup):
                report = labels.check_domain(name, lookup)
                self.assertEqual(triples(report.findings), expected)
                self.assertEqual(report.ascii_name, ascii_name)
                self.assertEqual(report.unicode_name, unicode_name)

    def test_errors_before_info(self) -> None:
        report = labels.check_alabel("XN--", lookup=True)
        self.assertEqual([f.severity for f in report.findings], [E, I])
        self.assertEqual(labels.count(report.findings, E), 1)

    def test_kelvin_sign_is_not_k(self) -> None:
        self.assertEqual(labels.ascii_lower("\u212aXN"), "\u212axn")
        self.assertFalse(labels.has_prefix("\u212an--tda"))

    def test_show_escapes(self) -> None:
        self.assertEqual(labels.show("\u00fc\\a\n\ud800\U000e0001"),
                         "\u00fc\\\\a" + "\\" + "u000a\\ud800\\U000e0001")


if __name__ == "__main__":
    unittest.main()
