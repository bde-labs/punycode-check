import os
import random
import unittest

from punycode_check import codec
from tests.rfc_samples import SAMPLE_I_ENCODED, SAMPLES, code_points

PACKAGE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                       "punycode_check")
UPPERCASE_SAMPLES = ("D", "J", "K", "L", "M", "N", "P")

# (input, failure name, character offset), from RFC 3492 Section 6.2.
FAILURES = [
    ("-frx", "bad-digit", 0),
    ("-", "bad-digit", 0),
    ("ab\u00e9-bcd", "nonbasic-before-delimiter", 2),
    ("abc-d\u00fc", "bad-digit", 5),
    ("td", "truncated", 2),
    ("ff", "truncated", 2),
    ("uy17k", "out-of-range", 4),
    ("ib9b", "surrogate", 3),
    ("zy0c", "surrogate", 3),
    ("a" + "9" * 1023, "out-of-range", 6),
]

# (input, decoded code points).
DECODED = [
    ("tda", [0xFC]),
    ("TDA", [0xFC]),
    ("abc-", [0x61, 0x62, 0x63]),
    ("a-b-", [0x61, 0x2D, 0x62]),
    ("", []),
    ("dn32g", [0x10FFFF]),
]


class SampleTests(unittest.TestCase):
    def test_samples_decode(self) -> None:
        self.assertEqual(len(SAMPLES), 19)
        for letter, hex_text, printed in SAMPLES:
            with self.subTest(sample=letter):
                self.assertEqual(codec.decode(printed), code_points(hex_text))

    def test_samples_encode(self) -> None:
        exact = 0
        for letter, hex_text, printed in SAMPLES:
            with self.subTest(sample=letter):
                encoded = codec.encode(code_points(hex_text))
                if letter == "I":
                    self.assertEqual(encoded, SAMPLE_I_ENCODED)
                    self.assertNotEqual(encoded, printed)
                    self.assertEqual(encoded, printed.lower())
                else:
                    self.assertEqual(encoded, printed)
                    exact += 1
        self.assertEqual(exact, 18)

    def test_uppercase_basic_copied(self) -> None:
        rows = {letter: (hex_text, printed) for letter, hex_text, printed in SAMPLES}
        for letter in UPPERCASE_SAMPLES:
            with self.subTest(sample=letter):
                hex_text, printed = rows[letter]
                basic = "".join(chr(c) for c in code_points(hex_text) if c < 0x80)
                self.assertNotEqual(basic, basic.lower())
                self.assertTrue(codec.encode(code_points(hex_text)).startswith(basic + "-"))
                self.assertTrue(printed.startswith(basic + "-"))

    def test_library_encoder_agrees(self) -> None:
        for letter, hex_text, printed in SAMPLES:
            if letter == "I":
                continue
            with self.subTest(sample=letter):
                text = "".join(chr(c) for c in code_points(hex_text))
                self.assertEqual(text.encode("puny" + "code").decode("ascii"), printed)


class DecodeTests(unittest.TestCase):
    def test_decode_failures(self) -> None:
        for text, name, offset in FAILURES:
            with self.subTest(text=text[:12]):
                with self.assertRaises(codec.PunyError) as caught:
                    codec.decode(text)
                self.assertEqual((caught.exception.code, caught.exception.offset),
                                 (name, offset))

    def test_decode_vectors(self) -> None:
        for text, expected in DECODED:
            with self.subTest(text=text):
                self.assertEqual(codec.decode(text), expected)

    def test_surrogates_allowed_by_rfc(self) -> None:
        self.assertEqual(codec.decode("ib9b", allow_surrogates=True), [0xD800])
        self.assertEqual(codec.decode("zy0c", allow_surrogates=True), [0xDFFF])
        self.assertEqual(codec.encode([0xD800]), "ib9b")

    def test_puny_error_is_not_value_error(self) -> None:
        self.assertFalse(issubclass(codec.PunyError, ValueError))


class PropertyTests(unittest.TestCase):
    def test_roundtrip_fuzz(self) -> None:
        rng = random.Random(3492)
        pools = [(0x20, 0x7E), (0xA0, 0x2FF), (0x3040, 0x30FF), (0xAC00, 0xD7A3),
                 (0xE000, 0xFFFD), (0x10000, 0x10FFFF)]
        for _ in range(3000):
            cps = []
            for _ in range(rng.randint(0, 12)):
                low, high = rng.choice(pools)
                cps.append(rng.randint(low, high))
            encoded = codec.encode(cps)
            self.assertTrue(all(ord(c) < 0x80 for c in encoded))
            self.assertEqual(codec.decode(encoded), cps)

    def test_strict_decode_is_unique(self) -> None:
        rng = random.Random(1)
        alphabet = "abcdefghijklmnopqrstuvwxyz0123456789-"
        accepted = 0
        for _ in range(20000):
            text = "".join(rng.choice(alphabet) for _ in range(rng.randint(1, 12)))
            try:
                cps = codec.decode(text)
            except codec.PunyError:
                continue
            accepted += 1
            self.assertEqual(codec.encode(cps), text)
        self.assertGreater(accepted, 5000)

    def test_no_library_codec(self) -> None:
        banned = ('"punycode"', "'punycode'", '"idna"', "'idna'", "codecs", "encodings")
        for name in sorted(os.listdir(PACKAGE)):
            if not name.endswith(".py"):
                continue
            with open(os.path.join(PACKAGE, name), encoding="utf-8") as handle:
                source = handle.read()
            for word in banned:
                with self.subTest(file=name, word=word):
                    self.assertNotIn(word, source)


if __name__ == "__main__":
    unittest.main()
