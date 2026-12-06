from src.compare import compare, canon_rows, canon_val


def c(rows):
    return canon_rows(rows)


def test_unordered_ignores_row_order():
    assert compare(c([(1, 'a'), (2, 'b')]), c([(2, 'b'), (1, 'a')]), False) == 'exact'


def test_ordered_respects_row_order():
    assert compare(c([(1, 'a'), (2, 'b')]), c([(2, 'b'), (1, 'a')]), True) == 'mismatch'


def test_float_rounding_and_int_equivalence():
    assert compare(c([(1.00004,)]), c([(1,)]), False) == 'exact'
    assert compare(c([(3.0,)]), c([(3,)]), False) == 'exact'


def test_column_permutation():
    assert compare(c([('a', 1)]), c([(1, 'a')]), False) == 'col_perm'


def test_extra_column_is_wrong():
    assert compare(c([(1, 'a')]), c([(1,)]), False) == 'mismatch'


def test_duplicates_matter():
    assert compare(c([(1,), (1,)]), c([(1,)]), False) == 'mismatch'


def test_both_empty():
    assert compare([], [], False) == 'exact_empty'


def test_null_is_distinct_from_string():
    assert canon_val(None) != canon_val('None')
