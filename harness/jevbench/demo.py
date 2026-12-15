"""Load the Kubernetes issues (jevbench.ghissues output) into a table that looks like a user's own data.

demo.k8s_issues: one row per issue, with the human-applied routing label (`sig`, when exactly one sig/* label)
and type label (`kind`, when exactly one kind/* label). `docket check` points at it like any other table.
"""
import json
import re

from .db import connect

DDL = """
CREATE SCHEMA IF NOT EXISTS {schema};
DROP TABLE IF EXISTS {table};
CREATE TABLE {table} (
    number      int PRIMARY KEY,
    created_at  timestamptz NOT NULL,
    closed_at   timestamptz,
    state       text,
    title       text NOT NULL,
    body        text NOT NULL,
    labels      text[] NOT NULL,
    sig         text,          -- the single sig/* label, if exactly one
    kind        text           -- the single kind/* label, if exactly one
);
"""


def _single(labels, prefix):
    vals = [l[len(prefix):] for l in labels if l.startswith(prefix)]
    return vals[0] if len(vals) == 1 else None


def load_github(path, table="demo.k8s_issues"):
    """Load issues into `table` (schema.name; default demo.k8s_issues), replacing it."""
    from psycopg import sql
    if not re.fullmatch(r"[a-z_][a-z0-9_]*\.[a-z_][a-z0-9_]*", table):
        raise ValueError(f"{table}: give the table as schema.name, in lower case")
    schema, name = table.split(".")
    ident = sql.Identifier(schema, name)
    rows = [json.loads(line) for line in open(path)]
    with connect() as conn, conn.cursor() as cur:
        cur.execute(sql.SQL(DDL).format(schema=sql.Identifier(schema), table=ident))
        with cur.copy(sql.SQL("COPY {} (number, created_at, closed_at, state, title, body, labels, sig, kind) "
                              "FROM STDIN").format(ident)) as cp:
            for r in rows:
                cp.write_row((r["number"], r["created_at"], r["closed_at"], r["state"], r["title"], r["body"],
                              r["labels"], _single(r["labels"], "sig/"), _single(r["labels"], "kind/")))
        cur.execute(sql.SQL("ANALYZE {}").format(ident))
        cur.execute(sql.SQL("SELECT count(*), count(sig), count(kind) FROM {}").format(ident))
        total, with_sig, with_kind = cur.fetchone()
        conn.commit()
    return {"issues": total, "with_single_sig": with_sig, "with_single_kind": with_kind}
