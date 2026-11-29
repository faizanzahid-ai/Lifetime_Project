"""Module E, radio logs: phrase search, report comparison, compact transmission."""
from ..core import OK, InvalidInput, Result
from ..heap import MinHeap


# ---------------------------------------------------------------- phrase search
def kmp(text, pattern):
    """PRIMARY.  Knuth-Morris-Pratt: every start position, overlaps included, O(n + m)."""
    if not pattern:
        raise InvalidInput("empty phrase")
    m = len(pattern)
    fail, k, prep = [0] * m, 0, 0
    for i in range(1, m):
        while True:
            prep += 1
            if pattern[i] == pattern[k]:
                k += 1
                break
            if k == 0:
                break
            k = fail[k - 1]
        fail[i] = k
    hits, k, comps = [], 0, 0
    for i, ch in enumerate(text):
        while True:
            comps += 1
            if ch == pattern[k]:
                k += 1
                break
            if k == 0:
                break
            k = fail[k - 1]
        if k == m:
            hits.append(i - m + 1)
            k = fail[k - 1]                    # keep the longest border: overlaps are found
    return Result(OK, len(hits), {"positions": hits}, {"char_comparisons": comps},
                  {"char_comparisons": prep, "table_entries": m})


def naive_search(text, pattern):
    """BASELINE.  Try every start position, O(nm) worst case."""
    if not pattern:
        raise InvalidInput("empty phrase")
    n, m, comps, hits = len(text), len(pattern), 0, []
    for s in range(n - m + 1):
        j = 0
        while j < m:
            comps += 1
            if text[s + j] != pattern[j]:
                break
            j += 1
        if j == m:
            hits.append(s)
    return Result(OK, len(hits), {"positions": hits}, {"char_comparisons": comps})


# ---------------------------------------------------------------- report comparison
def wagner_fischer(a, b):
    """PRIMARY.  Minimum edit distance with an edit script, O(|a||b|) time and memory."""
    n, m = len(a), len(b)
    D = [list(range(m + 1))]
    for i in range(1, n + 1):
        prev, ai = D[-1], a[i - 1]
        cur = [i] * (m + 1)
        for j in range(1, m + 1):
            if ai == b[j - 1]:
                cur[j] = prev[j - 1]
            else:
                x, y, z = prev[j - 1], prev[j], cur[j - 1]
                if y < x:
                    x = y
                cur[j] = (z if z < x else x) + 1
        D.append(cur)
    script, i, j = [], n, m
    while i or j:
        if i and j and a[i - 1] == b[j - 1]:
            i, j = i - 1, j - 1
        elif i and j and D[i][j] == D[i - 1][j - 1] + 1:
            script.append(("replace", i - 1, b[j - 1]))
            i, j = i - 1, j - 1
        elif i and D[i][j] == D[i - 1][j] + 1:
            script.append(("delete", i - 1, ""))
            i -= 1
        else:
            script.append(("insert", i, b[j - 1]))
            j -= 1
    script.reverse()                           # positions refer to report_a, left to right
    return Result(OK, D[n][m], {"script": script}, {"cells": n * m})


def positional_edit(a, b):
    """BASELINE.  Rule of thumb: compare position by position, then fix the tail, O(n)."""
    k = min(len(a), len(b))
    script = [("replace", i, b[i]) for i in range(k) if a[i] != b[i]]
    script += [("delete", i, "") for i in range(k, len(a))]
    script += [("insert", len(a), ch) for ch in b[k:]]
    return Result(OK, len(script), {"script": script}, {"char_comparisons": k})


def apply_script(a, script):
    """Run an edit script on report_a (used by the output checks)."""
    out, i = [], 0
    for op, pos, ch in script:
        if pos < i or pos > len(a) or (op != "insert" and pos >= len(a)):
            raise InvalidInput("edit script position out of order")
        out.append(a[i:pos])
        i = pos
        if op in ("replace", "insert"):
            out.append(ch)
        if op in ("replace", "delete"):
            i += 1
    out.append(a[i:])
    return "".join(out)


# ---------------------------------------------------------------- compact transmission
def huffman(text):
    """PRIMARY.  Huffman code, O(n + s log s) for s distinct symbols.  One symbol gets the code '0'."""
    if not text:
        raise InvalidInput("empty log")
    freq = {}
    for ch in text:
        freq[ch] = freq.get(ch, 0) + 1
    heap = MinHeap()
    for k, ch in enumerate(sorted(freq)):      # tie rule: creation number
        heap.push((freq[ch], k, ch))
    k = len(freq)
    if k == 1:
        codes = {text[0]: "0"}
    else:
        while len(heap) > 1:
            x, y = heap.pop(), heap.pop()
            heap.push((x[0] + y[0], k, (x[2], y[2])))
            k += 1
        codes, stack = {}, [(heap.pop()[2], "")]
        while stack:
            node, code = stack.pop()
            if isinstance(node, str):
                codes[node] = code
            else:
                stack.append((node[0], code + "0"))
                stack.append((node[1], code + "1"))
    bits = sum(freq[c] * len(codes[c]) for c in freq)
    return Result(OK, bits, {"codes": codes},
                  {"comparisons": heap.comparisons, "moves": heap.moves}, {"symbols_counted": len(text)})


def fixed_code(text):
    """BASELINE.  Fixed-length code over the symbols that occur."""
    if not text:
        raise InvalidInput("empty log")
    symbols = sorted(set(text))
    width = max(1, (len(symbols) - 1).bit_length())
    codes = {c: format(i, f"0{width}b") for i, c in enumerate(symbols)}
    return Result(OK, width * len(text), {"codes": codes}, {"symbols_counted": len(text)})


def encode(text, codes):
    return "".join(codes[c] for c in text)


def decode(bits, codes):
    inv, out, cur = {v: k for k, v in codes.items()}, [], ""
    for b in bits:
        cur += b
        if cur in inv:
            out.append(inv[cur])
            cur = ""
    if cur:
        raise InvalidInput("bit string ends inside a code word")
    return "".join(out)
