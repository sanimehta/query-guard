import sqlite3
import sqlglot
from sqlglot import exp

SETOPS = tuple(getattr(exp, n) for n in ('Union', 'Intersect', 'Except') if hasattr(exp, n))
CMPS = tuple(getattr(exp, n) for n in ('EQ', 'NEQ', 'GT', 'GTE', 'LT', 'LTE') if hasattr(exp, n))

STRUCT_COLS = ['parse_ok', 'n_joins', 'n_tables', 'n_selects', 'n_subqueries', 'max_depth',
               'n_aggs', 'n_setops', 'has_groupby', 'has_having', 'has_orderby', 'has_limit',
               'has_distinct', 'n_and', 'n_or', 'n_like', 'n_cmp', 'n_select_cols', 'sql_len']
SCHEMA_COLS = ['n_bad_tables', 'n_bad_cols', 'n_ambiguous_cols', 'n_joins_off_fk', 'n_cross_joins']
PLAN_COLS = ['explain_failed', 'plan_steps', 'plan_scans', 'plan_searches', 'plan_temp_btree']
RESULT_COLS = ['has_error', 'timed_out', 'is_empty', 'row_count', 'col_count', 'null_rate']
GROUPS = {'structure': STRUCT_COLS, 'schema': SCHEMA_COLS, 'plan': PLAN_COLS, 'result': RESULT_COLS}
TIER_A = STRUCT_COLS + SCHEMA_COLS + PLAN_COLS
TIER_B = TIER_A + RESULT_COLS
ALL_COLS = TIER_B


def load_schema(conn):
    # returns ({table: {columns}}, {frozenset of two (table, column) pairs that form a foreign key})
    tables, fks = {}, set()
    names = [r[0] for r in conn.execute('''SELECT name FROM sqlite_master WHERE type = 'table' ''')]
    for t in names:
        tables[t.lower()] = {r[0].lower() for r in
                             conn.execute('SELECT name FROM pragma_table_info(?)', (t,))}
        for r in conn.execute('SELECT * FROM pragma_foreign_key_list(?)', (t,)):
            # columns: id, seq, table, from, to, on_update, on_delete, match
            if r[2] and r[3] and r[4]:
                fks.add(frozenset({(t.lower(), r[3].lower()), (r[2].lower(), r[4].lower())}))
    return tables, fks


def select_depth(node, d=0):
    best = d
    for child in node.iter_expressions():
        nd = d + 1 if isinstance(child, exp.Select) else d
        best = max(best, select_depth(child, nd))
    return best


def structure_feats(tree, sql):
    f = {
        'parse_ok': 1,
        'n_joins': len(list(tree.find_all(exp.Join))),
        'n_tables': len({t.name.lower() for t in tree.find_all(exp.Table)}),
        'n_selects': len(list(tree.find_all(exp.Select))),
        'n_subqueries': len(list(tree.find_all(exp.Subquery))),
        'max_depth': select_depth(tree),
        'n_aggs': len(list(tree.find_all(exp.AggFunc))),
        'n_setops': len(list(tree.find_all(*SETOPS))),
        'has_groupby': int(tree.find(exp.Group) is not None),
        'has_having': int(tree.find(exp.Having) is not None),
        'has_orderby': int(tree.find(exp.Order) is not None),
        'has_limit': int(tree.find(exp.Limit) is not None),
        'has_distinct': int(tree.find(exp.Distinct) is not None),
        'n_and': len(list(tree.find_all(exp.And))),
        'n_or': len(list(tree.find_all(exp.Or))),
        'n_like': len(list(tree.find_all(exp.Like))),
        'n_cmp': len(list(tree.find_all(*CMPS))),
        'sql_len': len(sql),
    }
    try:
        f['n_select_cols'] = len(tree.selects)
    except Exception:
        f['n_select_cols'] = 0
    return f


def schema_feats(tree, tables, fks):
    f = {c: 0 for c in SCHEMA_COLS}
    cte_names = {c.alias_or_name.lower() for c in tree.find_all(exp.CTE)}
    sub_aliases = {s.alias.lower() for s in tree.find_all(exp.Subquery) if s.alias}
    out_aliases = {a.alias.lower() for a in tree.find_all(exp.Alias) if a.alias}
    alias = {}   # alias or table name -> real table name
    for t in tree.find_all(exp.Table):
        name = t.name.lower()
        if name in cte_names:
            continue
        if name not in tables:
            f['n_bad_tables'] += 1
            continue
        alias[(t.alias_or_name or name).lower()] = name
        alias[name] = name
    used = set(alias.values())
    for col in tree.find_all(exp.Column):
        if getattr(col, 'is_star', False):
            continue
        cname = col.name.lower()
        q = col.table.lower() if col.table else ''
        if q:
            if q in alias:
                if cname not in tables[alias[q]]:
                    f['n_bad_cols'] += 1
            elif q not in cte_names and q not in sub_aliases:
                f['n_bad_cols'] += 1
        else:
            if cname in out_aliases:
                continue
            holders = [t for t in used if cname in tables[t]]
            if len(holders) > 1:
                f['n_ambiguous_cols'] += 1
            elif not holders and not cte_names and not sub_aliases:
                f['n_bad_cols'] += 1
    for j in tree.find_all(exp.Join):
        on, using = j.args.get('on'), j.args.get('using')
        if on is None and using is None:
            f['n_cross_joins'] += 1   # includes comma joins (FROM a, b)
            continue
        if on is not None:
            for eq in on.find_all(exp.EQ):
                l, r = eq.left, eq.right
                if isinstance(l, exp.Column) and isinstance(r, exp.Column):
                    lt = alias.get(l.table.lower()) if l.table else None
                    rt = alias.get(r.table.lower()) if r.table else None
                    if lt and rt and lt != rt:
                        key = frozenset({(lt, l.name.lower()), (rt, r.name.lower())})
                        if key not in fks:
                            f['n_joins_off_fk'] += 1
    return f


def plan_feats(conn, sql):
    f = {c: 0 for c in PLAN_COLS}
    try:
        rows = conn.execute('EXPLAIN QUERY PLAN ' + sql).fetchall()
    except sqlite3.Error:
        f['explain_failed'] = 1
        return f
    details = [str(r[3]) for r in rows]
    f['plan_steps'] = len(details)
    f['plan_scans'] = sum(d.startswith('SCAN') for d in details)
    f['plan_searches'] = sum(d.startswith('SEARCH') for d in details)
    f['plan_temp_btree'] = sum('TEMP B-TREE' in d for d in details)
    return f


def featurize_pre(conn, sql, schema=None):
    # Tier A: needs only the schema (the connection), never any table data
    tables, fks = schema or load_schema(conn)
    try:
        tree = sqlglot.parse_one(sql, read='sqlite')
        f = structure_feats(tree, sql)
        f.update(schema_feats(tree, tables, fks))
    except Exception:
        f = {c: 0 for c in STRUCT_COLS + SCHEMA_COLS}   # parse_ok stays 0
        f['sql_len'] = len(sql)
    f.update(plan_feats(conn, sql))
    return f


def result_feats(error, timed_out, row_count, col_count, null_rate):
    # Tier B extras: need the query to have been executed
    return {'has_error': int(error is not None), 'timed_out': int(bool(timed_out)),
            'is_empty': int(error is None and (row_count or 0) == 0),
            'row_count': row_count or 0, 'col_count': col_count or 0,
            'null_rate': null_rate or 0.0}
