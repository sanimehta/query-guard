from collections import Counter
from itertools import permutations


def canon_val(v):
    if v is None:
        return '<NULL>'
    if isinstance(v, bool):
        return str(int(v))
    if isinstance(v, (int, float)):
        f = round(float(v), 4)
        return str(int(f)) if f.is_integer() else format(f, '.4f')
    if isinstance(v, bytes):
        v = v.decode('utf-8', errors='replace')
    return str(v).strip()


def canon_rows(rows):
    return [tuple(canon_val(x) for x in r) for r in rows]


def _same(a, b, ordered):
    return a == b if ordered else Counter(a) == Counter(b)


def compare(gen, gold, ordered):
    # gen and gold are lists of tuples from canon_rows
    gen = [tuple(r) for r in gen]
    gold = [tuple(r) for r in gold]
    if not gen and not gold:
        return 'exact_empty'
    if _same(gen, gold, ordered):
        return 'exact'
    if gen and gold and len(gen[0]) == len(gold[0]) and len(gen[0]) <= 6:
        n = len(gen[0])
        ident = tuple(range(n))
        for perm in permutations(range(n)):
            if perm == ident:
                continue
            g2 = [tuple(r[i] for i in perm) for r in gen]
            if _same(g2, gold, ordered):
                return 'col_perm'
    return 'mismatch'


CORRECT_TYPES = {'exact', 'exact_empty', 'col_perm'}
