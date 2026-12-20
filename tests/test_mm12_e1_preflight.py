"""Offline checks of public metadata and pinned records only."""
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

import pytest

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs/research"
AUDIT = json.loads((DOC / "MM12_E1_CANDIDATE_AUDIT.json").read_bytes())
CANDIDATES = AUDIT["candidates"]
FROZEN = "6e9029f6fea786a35d33d4bca44b67e20973ff7b2e417cd7e9bfe5564f8abb52"
BLOCKED = "UNVERIFIED_PROXY_BLOCKED"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def canonical(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def test_integrity_and_baseline():
    body = AUDIT.copy()
    assert body.pop("sha256") == digest(canonical(body))
    assert body["base"] == "9b008bd3e951557220c7df380dbdcd602152eda2"
    assert digest(canonical(body["frozen_records"])) == FROZEN
    assert len(body["frozen_records"]) == 33
    for name, receipt in (body["frozen_records"] | body["historical_metadata"]).items():
        path = (ROOT / name).resolve()
        assert path == ROOT / name and path.relative_to(ROOT).parts[0] in {
            "docs", "scripts", "tests", "artifacts"
        }
        data = path.read_bytes()
        assert receipt == {"bytes": len(data), "sha256": digest(data)}
    v21 = DOC / "MM12_P1_PROTOCOL_V2.md"
    assert digest(v21.read_bytes()) == "fba49155dbc8c16ed6ccf9130e074d0e1f1ec680850c01306ef4a5c4e1244678"
    p1 = json.loads((DOC / "MM12_P1_RESULTS.json").read_bytes())
    assert p1["gate_p1"] == body["gate_p1"] == "HOLD_P1_COVERAGE"
    assert p1["independent_confirmation"] == body["independent_confirmation"] == "HOLD_SAMPLE"


def test_metadata_ledger_only():
    assert AUDIT["telemetry_bytes_downloaded"] == AUDIT["telemetry_requests"] == 0
    assert AUDIT["models_run"] == 0
    requests = AUDIT["requests"]
    assert {"ai_tree", "ai_gt", "ai_idx", "ai_sizes", "ai_md5", "ag_manifest"} <= requests.keys()
    for name, item in requests.items():
        url = urlsplit(item["url"])
        assert url.scheme == "https" and not url.username
        assert item["kind"] in {"manifest", "listing", "readme", "catalog_metadata",
                                "ground_truth", "index", "license"}
        assert not re.search(r"\.(zip|tar|gz|tgz|parquet|npy|npz|zst|csv)(/|$)", url.path, re.I)
        if "/raw/" in url.path:
            assert url.path.split("/")[-1] in {"README.md", "input.json", "groundtruth.jsonl", "checksums.md5"}
        if item["status"] == 200:
            assert 0 < item["bytes"] <= 3_000_000
            assert re.fullmatch("[0-9a-f]{64}", item["sha256"])
        else:
            assert item["status"] in {404, BLOCKED}
            assert item["bytes"] == item["sha256"] == "UNKNOWN"
        if name in {"zen_rca", "zen_ano", "hf_manifest"}:
            assert item["status"] == BLOCKED
    query = requests["ai_sizes"]["graphql_query"]
    assert "nodes { path oid size rawSize storedExternally }" in query
    assert "rawBlob" not in query and "rawTextBlob" not in query


@pytest.mark.parametrize("source", ["AIOps2025", "RCABench", "AnoMod"])
def test_eight_criteria(source):
    candidate = CANDIDATES[source]
    assert set(candidate["evidence"]) <= AUDIT["requests"].keys()
    c = candidate["criteria"]
    assert set(c) == {"provenance", "oracle", "groups", "targets", "windows",
                      "telemetry", "resources", "license"}
    assert all(c.values())
    assert {"cases", "pure_service", "pod", "node", "other"} <= c["oracle"].keys()
    assert {"service_counts", "majority_rate", "distinct_root_services",
            "distinct_fault_types"} <= c["targets"].keys()
    assert {"per_case_metrics", "per_case_logs", "per_case_traces", "unique_caller_callee",
            "same_case_span_pairing_without_label_leakage"} <= c["telemetry"].keys()
    assert {"explicit_normal", "explicit_fault", "alignment"} <= c["windows"].keys()
    assert c["license"]["identifier"] in {"CC-BY-NC-4.0", "CC-BY-4.0"}
    assert c["license"]["automated_benchmark_without_registration"] == "UNKNOWN"
    r = c["resources"]
    assert r["peak_ram"] == r["runtime"] == "NOT_MEASURED"
    assert r["campaign_subset_le_5GB"] == "UNKNOWN"
    assert r["full_disk_le_5GB"] == (False if r["archive_bytes"] > 5_000_000_000 else "UNKNOWN")


def test_aiops_labels_and_lfs_metadata():
    c = CANDIDATES["AIOps2025"]["criteria"]
    o = c["oracle"]
    assert o["declared_levels"] == {"service": 195, "pod": 123, "node": 82}
    assert o["pure_service"] + o["other"] == 195
    assert sum(o["network_faults"].values()) == o["other"] == 73
    assert sum(o["declared_levels"].values()) == o["cases"] == 400
    t = c["targets"]
    assert len(t["service_counts"]) == t["distinct_root_services"] == 10
    assert len(t["fault_type_counts"]) == t["distinct_fault_types"] == 11
    assert sum(t["service_counts"].values()) == sum(t["fault_type_counts"].values()) == 122
    assert t["majority_rate"] == max(t["service_counts"].values()) / o["pure_service"] == 39/122
    assert sum(c["telemetry"]["observation_types_pure"].values()) == 122
    assert sum(c["telemetry"]["observation_types_all"].values()) == 400
    assert c["telemetry"]["per_case_traces"] == "UNKNOWN"
    prior = json.loads((ROOT / "artifacts/audits/MM12_P1_SIZE_AND_P4_SCREENING.json").read_bytes())
    r = c["resources"]
    sizes = {"AIOps2025/"+k: v["payload_bytes"] for k, v in r["archives"].items()}
    assert sizes == prior["p4_screen"]["archive_bytes"]
    assert len(sizes) == 18 and sum(sizes.values()) == r["archive_bytes"] == 9_741_961_087
    assert all(a["pointer_bytes"] < a["payload_bytes"] for a in r["archives"].values())


def test_release_scope_and_historical_records():
    r = CANDIDATES["RCABench"]["criteria"]
    z = json.loads((ROOT / "artifacts/manifests/public_metadata_snapshot.json").read_bytes())["zenodo"]
    assert r["resources"]["zenodo_files"] == z["17105974"]["files"]
    assert r["resources"]["reviewer_only"]["files"] == z["19494726"]["files"]
    assert r["resources"]["archive_bytes"] == 13_444_974_981
    a = r["resources"]["converted_release"]
    assert sum(x["bytes"] for x in a["shards"]) == a["archive_bytes"] == 2_888_936_013
    assert sum(x["cases"] for x in a["shards"]) == r["oracle"]["derived_cases"] == 1422
    assert r["oracle"]["cases"] == 1430 and r["oracle"]["cohort_crosswalk"] == "UNKNOWN"
    assert r["oracle"]["pure_service"] == "UNKNOWN"
    prior = json.loads((ROOT / "artifacts/manifests/extra_audit_details.json").read_bytes())
    ano = CANDIDATES["AnoMod"]["criteria"]
    assert ano["resources"]["zenodo_files"] == prior["anomod_zenodo_18342898"]["files"]
    assert ano["oracle"]["pure_service"] == ano["groups"]["verified_independent_count"] == "UNKNOWN"


def test_missing_lineage_requires_hold():
    assert set(CANDIDATES) == {"AIOps2025", "RCABench", "AnoMod"}
    for entry in CANDIDATES.values():
        c = entry["criteria"]
        p = c["provenance"]
        assert p["independence_vs_RCA100_v1_1"] == p["independence_vs_Mendes"] == "UNKNOWN"
        assert p["independence"] == "UNKNOWN"
        assert c["groups"]["verified_independent_count"] == "UNKNOWN"
        assert entry["blocking_facts"] and entry["eligible"] is False
    assert AUDIT["decision"] == "HOLD_E1" and AUDIT["recommendation"] is None
    report = (DOC / "MM12_E1_PREFLIGHT_REPORT.md").read_text()
    assert report.count("HOLD_E1") == 1 and "RECOMMEND_E1_SOURCE" not in report
