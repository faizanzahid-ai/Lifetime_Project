"""Module I, nearest sites (closest pair) and checksums (long multiplication)."""
from ..core import OK, InvalidInput, Result
from ..ordering import merge_sort

BASE, WIDTH = 10_000, 4                        # one limb = 4 decimal digits
CUTOFF = 24                                    # limbs; below this Karatsuba uses the schoolbook method


def closest_pair(sites):
    """PRIMARY.  Divide and conquer, O(n log n).  Ties broken by (smaller site, larger site)."""
    if len(sites) < 2:
        raise InvalidInput("closest pair needs at least two sites")
    pts, prep = merge_sort([(x, y, i) for i, (x, y) in enumerate(sites)], lambda a, b: a < b)
    dist = 0
    best = (float("inf"), -1, -1)

    def test(a, b):
        nonlocal dist, best
        dist += 1
        d = (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2
        key = (d, a[2], b[2]) if a[2] < b[2] else (d, b[2], a[2])
        if key < best:
            best = key

    def solve(lo, hi):                         # returns pts[lo:hi] ordered by y
        if hi - lo == 1:
            return pts[lo:hi]
        mid = (lo + hi) // 2
        xm = pts[mid][0]
        L, R = solve(lo, mid), solve(mid, hi)
        out, i, j = [], 0, 0
        while i < len(L) and j < len(R):
            if R[j][1] < L[i][1]:
                out.append(R[j])
                j += 1
            else:
                out.append(L[i])
                i += 1
        out += L[i:]
        out += R[j:]
        strip = [p for p in out if (p[0] - xm) ** 2 <= best[0]]
        for i, p in enumerate(strip):
            for j in range(i + 1, len(strip)):
                if (strip[j][1] - p[1]) ** 2 > best[0]:   # equal distances stay: exact tie rule
                    break
                test(p, strip[j])
        return out

    solve(0, len(pts))
    return Result(OK, best[0], {"pair": best[1:]}, {"distances": dist}, prep)


def closest_pair_naive(sites):
    """BASELINE.  All pairs, O(n^2)."""
    n = len(sites)
    if n < 2:
        raise InvalidInput("closest pair needs at least two sites")
    best = (float("inf"), -1, -1)
    for i in range(n):
        xi, yi = sites[i]
        for j in range(i + 1, n):
            x, y = sites[j]
            d = (xi - x) * (xi - x) + (yi - y) * (yi - y)
            if d < best[0]:
                best = (d, i, j)
    return Result(OK, best[0], {"pair": best[1:]}, {"distances": n * (n - 1) // 2})


# ---------------------------------------------------------------- long multiplication
def serial_numbers(crates):
    """The two checksum numbers: serials of the first and of the second half of the crates, concatenated."""
    k = len(crates) // 2
    return ("".join(str(c[5]) for c in crates[:k]) or "0",
            "".join(str(c[5]) for c in crates[k:]) or "0")


def _limbs(s):
    if not s or not (s.isascii() and s.isdigit()):
        raise InvalidInput("a checksum number must be a non-empty string of decimal digits")
    return [int(s[max(0, i - WIDTH):i]) for i in range(len(s), 0, -WIDTH)]   # little endian


def _text(a):
    i = len(a) - 1
    while i > 0 and a[i] == 0:
        i -= 1
    return str(a[i]) + "".join(str(a[j]).zfill(WIDTH) for j in range(i - 1, -1, -1))


def _school(a, b, ops):
    out = [0] * (len(a) + len(b))
    for i, x in enumerate(a):
        carry = 0
        for j, y in enumerate(b):
            t = out[i + j] + x * y + carry
            carry = t // BASE
            out[i + j] = t - carry * BASE
        out[i + len(b)] += carry
    ops[0] += len(a) * len(b)
    return out


def _add(a, b):
    if len(a) < len(b):
        a, b = b, a
    out, carry = [], 0
    for i, x in enumerate(a):
        t = x + carry + (b[i] if i < len(b) else 0)
        carry = t >= BASE
        out.append(t - BASE if carry else t)
    if carry:
        out.append(1)
    return out


def _sub_into(a, b):                           # a -= b, requires a >= b
    borrow = 0
    for i in range(len(a)):
        if i >= len(b) and not borrow:
            break
        t = a[i] - borrow - (b[i] if i < len(b) else 0)
        borrow = t < 0
        a[i] = t + BASE if borrow else t


def _add_at(out, a, k):
    carry, i = 0, 0
    while (i < len(a) or carry) and i + k < len(out):   # beyond the product a has only zeros
        t = out[i + k] + carry + (a[i] if i < len(a) else 0)
        carry = t >= BASE
        out[i + k] = t - BASE if carry else t
        i += 1


def _kara(a, b, ops):
    n = len(a)                                 # equal lengths
    if n <= CUTOFF:
        return _school(a, b, ops)
    h = n // 2
    a0, a1, b0, b1 = a[:h], a[h:], b[:h], b[h:]
    z0, z2 = _kara(a0, b0, ops), _kara(a1, b1, ops)
    sa, sb = _add(a0, a1), _add(b0, b1)
    m = max(len(sa), len(sb))
    z1 = _kara(sa + [0] * (m - len(sa)), sb + [0] * (m - len(sb)), ops)
    _sub_into(z1, z0)
    _sub_into(z1, z2)
    out = z0 + z2
    _add_at(out, z1, h)
    return out


def karatsuba(x, y):
    """PRIMARY.  Karatsuba on base-10000 limbs, O(d^1.585)."""
    a, b = _limbs(x), _limbs(y)
    n = max(len(a), len(b))
    ops = [0]
    out = _kara(a + [0] * (n - len(a)), b + [0] * (n - len(b)), ops)
    return Result(OK, _text(out), {"digits": len(x) + len(y)}, {"limb_products": ops[0]})


def schoolbook(x, y):
    """BASELINE.  Long multiplication, O(d^2)."""
    ops = [0]
    out = _school(_limbs(x), _limbs(y), ops)
    return Result(OK, _text(out), {"digits": len(x) + len(y)}, {"limb_products": ops[0]})
