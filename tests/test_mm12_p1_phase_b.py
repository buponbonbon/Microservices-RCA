"""Offline synthetic and public receipt checks. Never open private payloads."""
from fractions import Fraction
import hashlib
import json

import numpy as np
import pytest

from scripts.audits import mm12_p1_phase_b_features as f
from scripts.audits.mm12_p1_phase_b_data import TRACE, GROUP, SEEDS
from scripts.audits.mm12_p1_phase_b_io import DESIGN, OUT, SCREEN, TASKS, sha, paths
from scripts.audits.mm12_p1_phase_b_model import decide, quantile, calibrate, fit
from scripts.audits.mm12_p1_phase_b_retry import RETRY, SNAPSHOT, project
from scripts.audits.mm12_p1_phase_b_run import RESULTS, OOF, profile, public_decision
from scripts.audits.mm12_p1_phase_b_stats import (
    gate, scenario, curve, enough, bootstrap, matched_report,
)


def test_path_and_projection():
    with pytest.raises(ValueError):
        paths("../unexpected")
    d = json.loads(RETRY.read_bytes())
    p = d["projection"]
    assert set(d["fresh"]).isdisjoint(d["cached"])
    assert d["downloaded_bytes"] == sum(SCREEN["inventory"]["task_bytes"][t] for t in d["fresh"])
    assert p == project(d, p["elapsed_time_already_spent_in_current_run"])
    assert p["phase_a_modeling_and_aggregation_seconds_unmeasured"] == 900
    assert p["passed"] and not project(d, 2701)["passed"]
    assert sha((SNAPSHOT/OUT.name).read_bytes()) == "034b9c5d3c606e0d9f39d75c7473a49272850eaf55e690dc5ed2908137aec8c0"
    assert sha((SNAPSHOT/RESULTS.name).read_bytes()) == "da2fdfb7e71b5584c6e519da00170c8021200212eed80e22b9a072631b0f00ae"


def test_integrity_receipts():
    doc = json.loads(OUT.read_bytes())
    assert set(doc["cases"]) == set(TASKS)
    count = 0
    for t, case in doc["cases"].items():
        assert len(case["io_ns"]) == 30 and all(x > 0 for x in case["io_ns"])
        assert case["redaction"]["unsafe_fields"] == case["redaction"]["retained_free_text_fields"] == 0
        assert len(case["files"]) == 7
        for name, r in case["files"].items():
            m = SCREEN["files"][f"RCA100/cases/{t}/{name}"]
            assert len(bytes.fromhex(r["sha256"])) == 32
            assert r["bytes"] == m["rawSize"] and r["git_oid"] == m["oid"]
            if m["storedExternally"]:
                body = ("version https://git-lfs.github.com/spec/v1\noid sha256:"
                        f"{r['sha256']}\nsize {r['bytes']}\n").encode()
                assert hashlib.sha1(b"blob %d\0" % len(body)+body).hexdigest() == r["git_oid"]
                assert r["rows"] >= 0
            else:
                assert r["verified_by"] == "GIT_BLOB_OID"
            count += 1
    assert count == 539


@pytest.mark.parametrize("probs,score,threshold,reason", [
    ([.8,.2], [1,1], (.3,.8,1), "RANK"),
    ([.8,.2], [1,1], (.1,.6,1), "EMPTY_SET"),
    ([.8,.2], [1,1], (.9,.6,1), "NOT_SINGLETON_TOP"),
    ([.5,.5], [1,1], (.6,.4,1), "TIED_TOP"),
    ([.8,.2], [np.nan,1], (.3,.6,1), "NOT_EVALUABLE"),
    ([.8,.2], [.5,1], (.3,.6,1), "LOW_EVIDENCE"),
    ([.8,.2], [1,1], (.3,.9,1), "LOW_PROBABILITY"),
    ([.8,.2], [1,1], (.3,None,None), "NO_CAL_TOP"),
])
def test_decision(probs, score, threshold, reason):
    row = decide(np.array(probs), np.array(score), threshold)
    assert row[-1] == reason
    assert (row[0] == 0) == (reason == "RANK")
    assert public_decision((reason, row[1], row[2], row[0], None))[0] == (
        "RANK" if reason == "RANK" else "ABSTAIN")


def test_calibration_and_missing_values():
    assert quantile([(1, "A"), (2, "B"), (3, "B"), (4, "B")], Fraction(1,2)) == 1
    x = np.array([[2., np.nan, 3.], [1., np.nan, 3.]])
    m = fit([(x, 0)])
    assert m.use.tolist() == [True, False, False]
    p = m.probabilities(x)
    assert p[0] > p[1] and p.sum() == pytest.approx(1)
    assert calibrate(m, [((x, np.array([np.nan, 1.])), 0, "A")])[1:] == (None, None)


def toy():
    ml = np.full((3, 2, 3), np.nan)
    z = np.array([(0,0,0,1,0,1.), (1,1,0,1,1,4.),
                  (2,0,0,2,0,1.), (3,1,0,2,0,2.), (4,0,2,1,0,2.)], dtype=TRACE)
    return ml, z


def test_edges_without_target_join_and_mask_equivalence():
    ml, z = toy()
    clean = f.summarize(ml,z)
    x = f.aggregate(clean)
    assert x.score[1] == .5 and np.isnan(x.score[0])
    assert x.witness[1].tolist() == [1., 3., 1., 2.]
    remove = np.zeros((3, 2), bool)
    remove[0, 1] = True
    filtered = f.without_sources(clean, remove)
    direct = f.summarize(ml, z[~remove[z["u"],z["w"]]])
    for key in ("ml", "trace", "mapped", "edge"):
        np.testing.assert_equal(getattr(filtered, key), getattr(direct, key))
    assert np.isnan(f.aggregate(filtered).score[1])
    assert f.features(x, f.RAWMASK)[0].shape[1] == f.features(x, f.CONCAT)[0].shape[1]+6
    x.witness[1,2:] = np.nan
    assert np.isnan(f.features(x, f.SIB)[1][1]) and np.isfinite(f.features(x, f.BW)[1][1])


def test_interventions(monkeypatch):
    ml,z = toy()
    codes = {"a": 0, "b": 1, "c": 2}
    monkeypatch.setattr(f, "evaluator_roster", lambda t: codes)
    monkeypatch.setattr(f, "oracle", lambda k: ("service", ("test", "b")))
    clean = f.summarize(ml,z)
    mask, _ = f.nonroot("t", 17, {"t":None}, clean)
    assert not mask[1].any() and mask.sum() == 2
    masks = f.core_masks("t", 17, {"t":None}, clean)
    assert masks[f.CALLER].tolist() == [[True,True],[False,False],[True,True]]
    assert masks[f.ALERT].sum() == 1 and masks[f.ALERT][1,1]
    assert set(masks) == set(f.CORE)
    order = sorted(range(len(z)), key=lambda i: sha(f"17/t/{i}".encode()))
    for pair,r,a,b in f.c1_masks("t",17,z,3):
        assert a.sum() == b.sum() == r["structured_deleted"]
        assert set(np.flatnonzero(a)) == set(order[:int(b.sum())])
        if pair == f.PAIRS[1]:
            assert np.all(z["w"][b] == 1)
    assert f.matched(100,35) and f.matched(100,45)
    assert not f.matched(0,0) and not f.matched(100,34) and not f.matched(100,46)


def test_gate_priority_and_metrics():
    assert not enough(77,8) and enough(77,9)
    assert curve([False,True,False])["aurc"] == pytest.approx(1/3)
    assert gate(False,None,[None],False,None,None,None) == "HOLD_P1_COVERAGE"
    assert gate(True,.099,[0],True,None,None,None) == "NO_GO_ALGO_PIVOT_EMPIRICAL"
    assert gate(True,.10,[-.031],True,None,None,None) == "NO_GO_ALGO_PIVOT_EMPIRICAL"
    assert gate(True,.10,[-.03],False,None,None,None) == "NO_GO_ALGO_PIVOT_EMPIRICAL"
    assert gate(True,.10,[-.03],True,[0,1],1,1) == "HOLD_P1_UNCERTAIN"
    assert gate(True,.10,[-.03],True,[.1,1],-1,1) == "HOLD_P1_UNCERTAIN"
    assert gate(True,.10,[-.03],True,[.1,1],1,1) == "EXPLORATORY_PASS_REVIEW_FOR_P2"
    assert profile(list(range(1,101)))["p99_ms"] == 99/1e6


def test_oof_lock_and_replay():
    r = json.loads(RESULTS.read_bytes())
    d = json.loads(OOF.read_bytes())
    assert r["oof_sha256"] == sha(OOF.read_bytes())
    assert r["manifest_sha256"] == sha(OUT.read_bytes())
    assert len(r["thresholds"]) == 108
    assert all(set(v["thresholds"]) == set(f.CORE) for v in r["thresholds"])
    assert len(d["rows"]) == 77*3*11
    assert len(d["c1"]) == 77*3*2
    rows = {}
    for t, seed, s, mask, deleted, empty, values in d["rows"]:
        assert t in TASKS and seed in SEEDS and len(bytes.fromhex(mask)) == 32
        assert bool(empty) == (deleted == 0)
        assert len(values) == 6
        for branch,(action, reason, p, score, correct) in zip(f.BRANCHES, values):
            key = (t,seed,s,branch)
            assert key not in rows and action in ("RANK","ABSTAIN")
            if action == "RANK":
                assert reason is None and score is not None and type(correct) is bool
            else:
                assert reason and correct is None
            rows[key] = (reason or action,p,score,None,correct)
    assert len(rows) == 15246
    assert bootstrap(rows) == r["bootstrap"]
    severity = {(v["task_id"], v["seed"], v["pair"]):v for v in d["c1"]}
    for v in severity.values():
        assert v["random_deleted"] == v["structured_deleted"]
        assert (v["status"] == "MATCHED") == f.matched(v["N_span"], v["random_deleted"])
    p0 = set(DESIGN["p0_task_ids"])
    unexposed = {t for t in TASKS if p0.isdisjoint(DESIGN["groups"][GROUP[t]])}
    for name,ids in (("all",TASKS),("p0",p0),("unseen",set(TASKS)-p0),("unexposed",unexposed)):
        c = r["cohorts"][name]
        assert c["n"] == len(ids)
        for s in f.CORE+(f.NONROOT,):
            assert scenario(rows,ids,s) == c["scenarios"][s]
        for pair in f.PAIRS:
            assert matched_report(rows,severity,ids,pair) == c["c1"][pair]
    assert r["independent_confirmation"] == "HOLD_SAMPLE"
    assert r["resources"]["elapsed_through_statistics_s"] <= 3600
    assert r["resources"]["data_and_cache_bytes"] < 4700000000
    assert r["resources"]["peak_rss_bytes"] < 4000000000
    for phase in ("feature","ranking"):
        assert r["timing"]["overall"][phase]["n"] == len(rows)*30


def test_gate_replay_and_no_published_labels():
    r = json.loads(RESULTS.read_bytes())
    cohorts = r["cohorts"]
    scenarios = cohorts["all"]["scenarios"]
    k = min(scenarios[s]["k"] for s in (f.TARGET, f.RANDOM, f.CALLER))
    target = scenarios[f.TARGET]
    comparator = target["branches"][f.CONCAT]["aurc"]
    gain = target["D"]/comparator if comparator else (0 if comparator == 0 else None)
    reversals = [scenarios[s]["paired_ac_delta"] for s in (f.RANDOM, f.CALLER)]
    beats = target["branches"][f.BW]["correct_per_case"] > target["branches"][f.M]["correct_per_case"]
    assert r["gate_k"] == k and r["gain"] == gain and r["reversals"] == reversals
    assert r["gate_p1"] == gate(enough(77,k),gain,reversals,beats,r["bootstrap"]["ci95_D"],
                                cohorts["p0"]["scenarios"][f.TARGET]["D"],
                                cohorts["unseen"]["scenarios"][f.TARGET]["D"])
    assert r["hardware"]["affinity"] == [0]
    assert set(r["hardware"]["threads"].values()) == {1}
    assert r["timing"]["overall"]["io_decode"]["n"] == 77*30
    assert r["source_verification"]["SOURCE_DIGEST_UNAVAILABLE"] == 0
    assert r["redaction"]["unsafe_fields"] == r["redaction"]["retained_free_text_fields"] == 0
    for path in (RETRY, OUT, RESULTS, OOF):
        for key in ('"root_cause_entities"', '"alert_title"', '"entity_name"', '"raw_ground_truth"',
                    '"prompt_text"', '"serviceName"', '"attributes"', '"rank_local_index"'):
            assert key not in path.read_text()
