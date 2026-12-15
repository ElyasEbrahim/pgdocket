"""`jevbench load-github --table` builds SQL from the table name, so a name that isn't a plain schema.table is refused
before anything is read or run."""
import pytest

from jevbench import demo


@pytest.mark.parametrize("table", ["k8s_fresh", "demo.K8s", "demo.k8s; DROP TABLE x", 'demo."x"', "a.b.c"])
def test_a_table_name_that_is_not_schema_dot_name_is_refused(table):
    with pytest.raises(ValueError):
        demo.load_github("no-such-file.jsonl", table)


def test_the_label_columns_keep_a_single_label_only():
    assert demo._single(["sig/node", "kind/bug"], "sig/") == "node"
    assert demo._single(["sig/node", "sig/apps"], "sig/") is None and demo._single([], "sig/") is None
