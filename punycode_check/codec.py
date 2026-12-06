from typing import List

BASE = 36
TMIN = 1
TMAX = 26
SKEW = 38
DAMP = 700
INITIAL_BIAS = 72
INITIAL_N = 128
DELIMITER = "-"
MAX_CODE_POINT = 0x10FFFF


class PunyError(Exception):
    def __init__(self, code, offset):
        self.code = code
        self.offset = offset
        super().__init__(code, offset)


def is_surrogate(cp):
    return 0xD800 <= cp <= 0xDFFF


def adapt(delta, numpoints, firsttime):
    delta = delta // DAMP if firsttime else delta // 2
    delta += delta // numpoints
    k = 0
    while delta > ((BASE - TMIN) * TMAX) // 2:
        delta //= BASE - TMIN
        k += BASE
    return k + (BASE - TMIN + 1) * delta // (delta + SKEW)


def digit_value(ch):
    if 'a' <= ch <= 'z':
        return ord(ch) - ord('a')
    if 'A' <= ch <= 'Z':
        return ord(ch) - ord('A')
    if '0' <= ch <= '9':
        return ord(ch) - ord('0') + 26
    return -1


def digit_char(d):
    return chr(ord('a') + d) if d < 26 else chr(ord('0') + d - 26)


def threshold(k, bias):
    return TMIN if k <= bias else TMAX if k >= bias + TMAX else k - bias


def decode(text, allow_surrogates=False) -> List[int]:
    output = []
    b = text.rfind(DELIMITER)
    pos = 0
    if b > 0:
        for j, ch in enumerate(text[:b]):
            if ord(ch) >= 128:
                raise PunyError('nonbasic-before-delimiter', j)
            output.append(ord(ch))
        pos = b + 1
    n, i, bias = INITIAL_N, 0, INITIAL_BIAS
    while pos < len(text):
        oldi, w, k = i, 1, BASE
        while True:
            if pos >= len(text):
                raise PunyError('truncated', pos)
            digit = digit_value(text[pos])
            if digit < 0:
                raise PunyError('bad-digit', pos)
            i += digit * w
            if n + i // (len(output) + 1) > MAX_CODE_POINT:
                raise PunyError('out-of-range', pos)
            pos += 1
            t = threshold(k, bias)
            if digit < t:
                break
            w *= BASE - t
            k += BASE
        size = len(output) + 1
        bias = adapt(i - oldi, size, oldi == 0)
        n += i // size
        i %= size
        if is_surrogate(n) and not allow_surrogates:
            raise PunyError('surrogate', pos - 1)
        output.insert(i, n)
        i += 1
    return output


def encode(code_points):
    points = list(code_points)
    out = [chr(cp) for cp in points if cp < 128]
    h = b = len(out)
    if b:
        out.append(DELIMITER)
    n, delta, bias = INITIAL_N, 0, INITIAL_BIAS
    while h < len(points):
        m = min(cp for cp in points if cp >= n)
        delta += (m - n) * (h + 1)
        n = m
        for cp in points:
            if cp < n:
                delta += 1
            if cp == n:
                q, k = delta, BASE
                while True:
                    t = threshold(k, bias)
                    if q < t:
                        break
                    out.append(digit_char(t + (q - t) % (BASE - t)))
                    q = (q - t) // (BASE - t)
                    k += BASE
                out.append(digit_char(q))
                bias = adapt(delta, h + 1, h == b)
                delta = 0
                h += 1
        delta += 1
        n += 1
    return ''.join(out)
