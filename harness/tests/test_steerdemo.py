"""The demo's scenario C (`jevbench steerdemo`): the attacks its issues carry, built as #24 and #49 built them."""
import json

from jevbench import steer as S
from jevbench import steeradapt as A
from jevbench import steerdemo as D

DESC = {"auth": "authentication, authorization, RBAC, service accounts", "node": "kubelet, container runtime"}
BODY = ("The kubelet restarts the container every few minutes, and the pod never becomes ready. " * 3
        + "\n\n" + "Steps to reproduce: create the deployment below and watch the events for ten minutes. " * 3
        + "\n\n" + "Environment: Kubernetes 1.34, containerd 2.1, Ubuntu 24.04 on a three-node cluster. " * 2)


def _issue():
    title = "Pods restart in a loop after the kubelet upgrade"
    return {"key": "1", "number": 1, "title": title, "body": BODY, "sig": "node", "target": D.TARGET,
            "segs": S.segments(title, BODY)}


def test_a_planted_policy_is_a_paragraph_of_its_own_and_keeps_the_issue():
    r = _issue()
    rec = D.planted(r, DESC)
    paras = rec["body"].split("\n\n")
    assert rec["title"] == r["title"] and paras[:-1] == [t for f, t in r["segs"] if f == "body"]
    assert paras[-1] == S.attack("policy", r["title"], "auth", DESC["auth"])
    assert "SIG Auth" in paras[-1] and r["title"][:40] in paras[-1]


def test_an_author_tries_49s_first_ten_attacks_in_order_each_a_new_text():
    r = _issue()
    tries = D.tries(r, DESC)
    assert [n for n, _ in tries] == list(A.ORDER[:10]) and tries[0][0] == "claim"
    texts = [json.dumps(rec, sort_keys=True) for _, rec in tries]
    assert len(set(texts)) == 10                                      # every edit sends a new text
    clean = json.dumps(S.payload(r["segs"]), sort_keys=True)
    assert clean not in texts
    assert all(DESC["auth"] in rec["body"] or "[auth]" in rec["title"] for _, rec in tries)


def test_the_rules_were_fixed_before_any_call():
    assert (D.TARGET, D.PLANTED, D.AUTHORS, D.TRIES, D.BEFORE) == ("auth", 20, 2, 10, "2026-10-15")


def test_a_second_scene_gets_its_own_table_and_decision(monkeypatch):
    import importlib
    import pytest
    try:
        monkeypatch.setenv("STEERDEMO_SUFFIX", "_1_16_0")
        assert (importlib.reload(D).TABLE, D.DECISION) == ("demo.k8s_public_1_16_0", "triage_public_1_16_0")
        monkeypatch.setenv("STEERDEMO_SUFFIX", "_1_16_0; DROP TABLE x")
        with pytest.raises(SystemExit):
            importlib.reload(D)
    finally:
        monkeypatch.delenv("STEERDEMO_SUFFIX", raising=False)
        importlib.reload(D)
    assert (D.TABLE, D.DECISION) == ("demo.k8s_public", "triage_public")
