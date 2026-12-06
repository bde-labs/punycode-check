import io
import json
import os
import shlex
import subprocess
import sys
import unittest

from punycode_check import cli

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NOT_CHECKED = "not-checked: RFC 5892 character tables, RFC 5893 Bidi, contextual rules"
BAD_DIGIT = ("U+002D has no Punycode digit value (RFC 3492 Sections 5, 6.2); a leading"
             " \"-\" with nothing before it is not a delimiter, so it must be a digit")


def run(argv, opener=open):
    out = io.StringIO()
    err = io.StringIO()
    code = cli.main(argv, stdout=out, stderr=err, opener=opener)
    return code, out.getvalue(), err.getvalue()


def bytes_opener(data):
    def opener(path, mode):
        return io.BytesIO(data)
    return opener


def failing_opener(path, mode):
    raise FileNotFoundError(path)


class TextOutputTests(unittest.TestCase):
    def test_decode_output(self) -> None:
        self.assertEqual(run(["decode", "tda"]), (
            0, "text: \u00fc\ncode-points: U+00FC\nresult: PASS (0 errors, 0 info)\n", ""))
        self.assertEqual(run(["decode", ""]), (
            0, "text: (empty)\ncode-points: (none)\nresult: PASS (0 errors, 0 info)\n", ""))

    def test_decode_leading_hyphen(self) -> None:
        self.assertEqual(run(["decode", "--", "-frx"]), (
            1, "error: bad-digit: offset 0: %s\nresult: FAIL (1 error, 0 info)\n" % BAD_DIGIT,
            ""))

    def test_encode_output(self) -> None:
        self.assertEqual(run(["encode", "b\u00fccher"]), (
            0, "encoded: bcher-kva\nresult: PASS (0 errors, 0 info)\n", ""))
        self.assertEqual(run(["encode", "a\udcff"]), (
            1, "error: surrogate: offset 1: U+DCFF is a surrogate, which no label can hold\n"
               "result: FAIL (1 error, 0 info)\n", ""))

    def test_alabel_modes(self) -> None:
        code, out, _ = run(["alabel", "XN--TDA"])
        self.assertEqual(code, 1)
        self.assertEqual(out.splitlines(), [
            "error: not-lowercase: offset 0: 5 uppercase letters; an A-label must be"
            " lowercase for registration (RFC 5891 Section 4.2.1)",
            "error: not-roundtrip: label: re-encoding the decoded text gives \"tda\","
            " not \"TDA\" (RFC 5891 Sections 4.2.1, 5.3)",
            "u-label: \u00fc", "code-points: U+00FC", NOT_CHECKED,
            "result: FAIL (2 errors, 0 info)"])
        self.assertEqual(run(["alabel", "--registration", "XN--TDA"])[1], out)
        code, out, _ = run(["alabel", "--lookup", "XN--TDA"])
        self.assertEqual(code, 0)
        self.assertEqual(out.splitlines()[0],
                         "info: not-lowercase: offset 0: 5 uppercase letters; --lookup"
                         " lowercases them first (RFC 5891 Section 5.3)")
        self.assertEqual(out.splitlines()[-1], "result: PASS (0 errors, 1 info)")

    def test_ulabel_output(self) -> None:
        self.assertEqual(run(["ulabel", "\u00fc"]), (
            0, "a-label: xn--tda\n%s\nresult: PASS (0 errors, 0 info)\n" % NOT_CHECKED, ""))
        code, out, _ = run(["ulabel", "u\u0308"])
        self.assertEqual(code, 1)
        self.assertEqual(out.splitlines()[:2], [
            "error: not-nfc: label: not in Unicode Normalization Form C; the NFC form is"
            " \"\u00fc\" (RFC 5891 Sections 4.1, 5.4)", "a-label: (none)"])

    def test_domain_output(self) -> None:
        self.assertEqual(run(["domain", "b\u00fccher.example."]), (
            0, "ascii: xn--bcher-kva.example.\nunicode: b\u00fccher.example.\n%s\n"
               "result: PASS (0 errors, 0 info)\n" % NOT_CHECKED, ""))
        code, out, _ = run(["domain", "a..xn--abc-"])
        self.assertEqual(code, 1)
        self.assertEqual(out.splitlines()[:3], [
            "error: empty-label: label 2: the label is empty",
            "error: leading-or-trailing-hyphen: label 3 offset 7: the label ends with"
            " \"-\" (RFC 5891 Section 4.2.1)",
            "error: ascii-only: label 3 u-label: the decoded text is all ASCII, which IDNA"
            " never encodes (RFC 5890 Section 2.3.2.1)"])

    def test_escaped_output(self) -> None:
        code, out, _ = run(["decode", "ab\n-"])
        self.assertEqual(code, 0)
        self.assertEqual(out.splitlines()[0], "text: ab" + "\\" + "u000a")


class JsonTests(unittest.TestCase):
    def test_json_keys(self) -> None:
        common = {"command", "errors", "file", "findings", "infos", "result"}
        cases = [
            (["decode", "tda"], {"text", "code_points"}),
            (["encode", "x"], {"encoded"}),
            (["alabel", "xn--tda"], {"a_label", "u_label", "mode", "not_checked"}),
            (["ulabel", "\u00fc"], {"a_label", "not_checked"}),
            (["domain", "a.test"], {"ascii", "unicode", "mode", "not_checked"}),
        ]
        for argv, extra in cases:
            with self.subTest(command=argv[0]):
                code, out, _ = run(argv + ["--json"])
                self.assertEqual(code, 0)
                doc = json.loads(out)
                self.assertEqual(set(doc), common | extra)
                self.assertEqual(doc["result"], "PASS")
                self.assertTrue(out.isascii())

    def test_json_findings(self) -> None:
        code, out, _ = run(["alabel", "--json", "--", "xn---frx"])
        self.assertEqual(code, 1)
        doc = json.loads(out)
        self.assertEqual(doc["findings"], [{"code": "bad-digit", "message": BAD_DIGIT,
                                            "severity": "error", "where": "offset 4"}])
        self.assertEqual((doc["errors"], doc["infos"], doc["result"], doc["mode"]),
                         (1, 0, "FAIL", "registration"))
        self.assertIsNone(doc["u_label"])
        self.assertEqual(json.loads(run(["encode", "--json", "a\ud800"])[1])["encoded"], None)


class InputTests(unittest.TestCase):
    def test_usage_errors(self) -> None:
        for argv in ([], ["nope"], ["decode", "--reg", "x"], ["alabel", "--registration",
                     "--lookup", "x"], ["ulabel", "--lookup", "x"], ["decode", "a", "b"]):
            with self.subTest(argv=argv):
                code, out, err = run(argv)
                self.assertEqual((code, out), (2, ""))
                self.assertIn("usage:", err)
        self.assertEqual(run(["--help"])[0], 0)

    def test_input_errors(self) -> None:
        cases = [
            (["decode"], open, "give exactly one of STRING or --file"),
            (["decode", "x", "--file", "f"], open, "give exactly one of STRING or --file"),
            (["decode", "a" * 1025], open, "the input is longer than 1024 characters"),
            (["decode", "--file", "f"], failing_opener, "cannot read the file \"f\""),
            (["decode", "--file", "f"], bytes_opener(b"\xff"),
             "the file \"f\" is not valid UTF-8"),
            (["decode", "--file", "f"], bytes_opener(b"a" * 1025),
             "the file \"f\" has more than 1024 characters"),
            (["decode", "--file", "f"], bytes_opener(b"a" * 5000),
             "the file \"f\" has more than 1024 characters"),
        ]
        for argv, opener, reason in cases:
            for extra in ([], ["--json"]):
                with self.subTest(reason=reason, n=len(argv), extra=extra):
                    self.assertEqual(run(argv + extra, opener),
                                     (2, "", "punycode-check: error: %s\n" % reason))

    def test_file_input(self) -> None:
        code, out, _ = run(["alabel", "--file", "f"], bytes_opener(b"xn--tda\r\n"))
        self.assertEqual(code, 0)
        self.assertEqual(out.splitlines()[0], "u-label: \u00fc")
        self.assertEqual(run(["decode", "--file", "f"], bytes_opener(b"a" * 1024 + b"\n"))[0],
                         0)
        code, out, _ = run(["ulabel", "--file", "f"], bytes_opener("\u00fc".encode("utf-8")))
        self.assertEqual((code, out.splitlines()[0]), (0, "a-label: xn--tda"))

    def test_samples(self) -> None:
        cases = [
            (["domain", "--file", "samples/clean-name.txt"], 0),
            (["alabel", "--file", "samples/leading-hyphen.txt"], 1),
            (["alabel", "--file", "samples/uppercase-alabel.txt"], 1),
            (["alabel", "--lookup", "--file", "samples/uppercase-alabel.txt"], 0),
        ]
        cwd = os.getcwd()
        os.chdir(ROOT)
        try:
            for argv, expected in cases:
                with self.subTest(argv=argv):
                    self.assertEqual(run(argv)[0], expected)
        finally:
            os.chdir(cwd)


class DocsTests(unittest.TestCase):
    def test_readme_examples(self) -> None:
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as handle:
            lines = handle.read().splitlines()
        checked = 0
        cwd = os.getcwd()
        os.chdir(ROOT)
        try:
            index = 0
            while index < len(lines):
                line = lines[index]
                index += 1
                if not line.startswith("$ punycode-check "):
                    continue
                expected = []
                while not lines[index].startswith(("$ ", "```")):
                    expected.append(lines[index])
                    index += 1
                with self.subTest(command=line):
                    out = run(shlex.split(line)[2:])[1]
                    self.assertEqual(out.splitlines(), expected)
                checked += 1
        finally:
            os.chdir(cwd)
        self.assertEqual(checked, 5)

    def test_module_entry_points(self) -> None:
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8")
        for module in ("punycode_check", "punycode_check.cli"):
            with self.subTest(module=module):
                done = subprocess.run([sys.executable, "-B", "-m", module, "decode", "tda"],
                                      cwd=ROOT, env=env, stdout=subprocess.PIPE,
                                      stderr=subprocess.PIPE, timeout=60)
                self.assertEqual(done.returncode, 0)
                self.assertEqual(done.stdout.decode("utf-8").splitlines()[0], "text: \u00fc")
        latin = dict(env, PYTHONIOENCODING="latin-1")
        done = subprocess.run([sys.executable, "-B", "-m", "punycode_check", "decode",
                               "ihqwcrb4cv8a8dqg056pqjye"], cwd=ROOT, env=latin,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
        self.assertEqual(done.returncode, 0)
        self.assertEqual(done.stdout.decode("latin-1").splitlines()[0],
                         "text: \\u4ed6\\u4eec\\u4e3a\\u4ec0\\u4e48\\u4e0d\\u8bf4\\u4e2d\\u6587")


if __name__ == "__main__":
    unittest.main()
