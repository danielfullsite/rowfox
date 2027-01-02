import duckdb

def equal(a, b):
    # Build a typed relation of exact row identities and encoded row values.
    import json
    with duckdb.connect(":memory:") as con:
        for name, rows in (("left_rows", a), ("right_rows", b)):
            con.execute(f"CREATE TABLE {name}(key VARCHAR, value VARCHAR)")
            con.executemany(f"INSERT INTO {name} VALUES (?, ?)",
                            [(k, json.dumps(v, sort_keys=True, ensure_ascii=False)) for k, v in rows.items()])
        return not con.execute("""
          (SELECT * FROM left_rows EXCEPT ALL SELECT * FROM right_rows)
          UNION ALL
          (SELECT * FROM right_rows EXCEPT ALL SELECT * FROM left_rows)
        """).fetchall()
