"""Offline MM12-P1 preflight. No remote access, telemetry reader, fitting or scoring."""
import argparse
import hashlib
import json
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone
from itertools import combinations
from pathlib import Path

from scripts.audits.mm12_p0_audit import is_lfs_pointer, require

ROOT = Path(__file__).resolve().parents[2]
AUDIT = ROOT / "artifacts/audits"
P0 = AUDIT / "MM12_P0_MANIFEST.json"
DATA = AUDIT / "MM12_P1_DATA_VERIFICATION.json"
LOCK = AUDIT / "MM12_P1_SPLIT_LOCK.json"
PROTOCOL = ROOT / "docs/research/MM12_P1_PROTOCOL.md"
REV = "69cf36430b43024d02530c610b1a4738b5c9a7fb"
BASE = "https://www.aiops.cn/gitlab/aiops-live-benchmark/agenticopseval/-/raw/" + REV + "/RCA100/"
IDS = [f"t{i:03}" for i in range(1, 104)]
KEY = sorted(["RCA100_ANSWER_KEY_README.md", "mapping.json", "taxonomy.json",
              *(t + ".gt.json" for t in IDS)])
FILES = ["manifest.txt", *("answer_key/" + name for name in KEY)]
PARTS = ("P1_dev", "P1_cal", "P1_eval", "P4_confirm")


def sha(b):
    return hashlib.sha256(b).hexdigest()


def canonical(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()


def pinned():
    payload = P0.read_bytes()
    require(sha(payload) == "1a1ada1a4d2d6dea3aefdb20c8ab3c8a64eaadfb771c039fd177c73db0d75da2",
            "unexpected P0 manifest")
    return json.loads(payload)["sources"]["RCA100 v1.1"]


def read_payload(folder, name):
    require(name in FILES and folder.parent == Path("/tmp")
            and re.fullmatch(r"mm12p1[.][a-zA-Z0-9]+", folder.name), "unexpected path")
    path = folder / name
    require(path.is_absolute() and path.resolve() == path, "redirected path")
    with path.open("rb") as stream:
        b = stream.read(1_000_000)
    require(0 < len(b) < 1_000_000 and not is_lfs_pointer(b), "empty, oversized or LFS pointer")
    return b


def git_id(kind, data):
    return hashlib.sha1(kind + b" %d\0" % len(data) + data).digest()


def verify_source(folder):
    reference = pinned()
    payloads = {n: read_payload(folder, n) for n in FILES}
    receipts = {n: {"sha256": sha(b), "bytes": len(b)} for n, b in payloads.items()}
    manifest = payloads["manifest.txt"]
    require(sha(manifest) == reference["upstream_manifest_sha256"]
            and manifest.decode().splitlines() == IDS, "manifest mismatch")
    files = {k: payloads["answer_key/" + k] for k in KEY}
    tree = b"".join(b"100644 " + k.encode() + b"\0" + git_id(b"blob", b) for k, b in files.items())
    require(git_id(b"tree", tree).hex() == reference["answer_key_git_tree"]
            and sha(tree) == reference["answer_key_tree_sha256"], "key tree mismatch")
    require(b"RCA-100 v1.1" in files[KEY[0]], "wrong key version")
    mapping = json.loads(files["mapping.json"])
    forward = mapping["task_to_case_id"]
    require(set(forward) == set(IDS) and len(set(forward.values())) == len(IDS)
            and {v: k for k, v in forward.items()} == mapping["case_id_to_task"], "mapping mismatch")
    cases = {t: json.loads(files[t + ".gt.json"]) for t in IDS}
    for task, gt in cases.items():
        require(gt["case_id"] == gt["incident_id"] == forward[task], "GT identity mismatch")
    return receipts, cases


def oracle(gt):
    raw = json.loads(gt["raw_ground_truth"])
    outcome = raw["outcome"]
    targets = outcome["target_entities"]
    levels = {"apm.service": "service", "k8s.node": "node", "k8s.pod": "pod"}
    kinds = {levels.get(t["entity_type"]) for t in targets}
    roots = set(gt["root_cause_entities"])
    if not roots or roots != {t["entity_name"] for t in targets} or None in kinds:
        return "unspecified", None
    if len(kinds) > 1:
        return "multi_level", None
    level, = kinds
    if level != "service":
        return level, None
    target, = roots
    return level, (outcome["expected_fault_id"], target)


def utc(value):
    ts = datetime.fromisoformat(value)
    require(ts.utcoffset() is not None, "timezone required")
    return ts.astimezone(timezone.utc)


def distribution(cases):
    """Describe possible dependence. No grouping by timestamps, task IDs or alert IDs."""
    counts = dict.fromkeys(("service", "pod", "node", "multi_level", "unspecified"), 0)
    rows = []
    for task, gt in cases.items():
        level, pair = oracle(gt)
        counts[level] += 1
        if level == "service":
            start, end = utc(gt["time_range_start"]), utc(gt["time_range_end"])
            require(start < end, "invalid incident interval")
            rows.append((start, end, task, pair))
    rows.sort()
    service_ids = [r[2] for r in rows]
    seen = set(pinned()["sample"]["task_ids"])
    require(seen <= set(service_ids), "P0 exposure missing")
    pairs, tokens = defaultdict(list), defaultdict(set)
    intervals, by_interval = [], {}
    metadata = Counter()
    for order, (start, end, task, pair) in enumerate(rows, 1):
        gt = cases[task]
        pairs[pair].append(order)
        md = json.loads(gt["raw_ground_truth"])["metadata"]
        for name in ("campaign_id", "batch_id", "run_id", "source_injection_run_id",
                     "injection_source_run_id", "follower_run_id"):
            metadata[name] += int(bool(md.get(name)))
        for token in re.findall(r"rca_run_[A-Za-z0-9_-]+", gt["raw_ground_truth"]):
            tokens[token].add(task)
        # Connected components of overlapping half-open windows within the same source.
        source = (gt["workspace"], gt["region_id"])
        if source not in by_interval or start >= by_interval[source][0]:
            by_interval[source] = [end, set()]
            intervals.append(by_interval[source][1])
        cluster = by_interval[source]
        cluster[0] = max(end, cluster[0])
        cluster[1].add(task)

    # Conservative exclusion stress check. Shared mechanisms need not imply shared runs.
    blocks = [{t} for t in service_ids]
    pair_sets = [{service_ids[j-1] for j in orders} for orders in pairs.values()]
    for related in [*intervals, *pair_sets, *tokens.values()]:
        hit = [b for b in blocks if b & related]
        blocks = [b for b in blocks if not b & related] + [set().union(*hit)]

    def sizes(groups):
        return [{"n": len(g), "p0": len(g & seen)} for g in sorted(groups, key=min)]

    return {
        "oracle_counts": counts,
        "service_ids": sorted(service_ids),
        "source_count": len(by_interval),
        "start_utc": rows[0][0].isoformat(),
        "end_utc": max(r[1] for r in rows).isoformat(),
        "distinct_starts": len({r[0] for r in rows}),
        "distinct_incidents": len({cases[t]["incident_id"] for t in service_ids}),
        "metadata_nonempty": dict(metadata),
        "run_literal_cases": len(set().union(*tokens.values())),
        "repeated_run_literals": sum(len(g) > 1 for g in tokens.values()),
        "overlap_size_histogram": dict(sorted(Counter(str(len(g)) for g in intervals).items())),
        "pair_exposed_cases": sum(len(g) for g in pair_sets if g & seen),
        "pair_overlap_run_components": sizes(blocks),
        "pairs": [{"fault_type": f, "target_service": s, "n": len(indices),
                   "time_order": indices} for (f, s), indices in sorted(pairs.items())],
    }


def lock_hash(lock):
    return sha(canonical({k: v for k, v in lock.items() if k != "sha256"}))


def check_split(parts, groups, population, exposed):
    """Validate a proposed complete assignment, including group boundaries."""
    require(set(parts) == set(PARTS), "missing partition")
    pools = [set(parts[k]) for k in PARTS]
    require(all(pools) and all(len(parts[k]) == len(set(parts[k])) for k in PARTS),
            "empty partition or duplicate")
    require(all(a.isdisjoint(b) for a, b in combinations(pools, 2)), "case overlap")
    require(set().union(*pools) == set(population), "incomplete population")
    require(set(exposed) <= pools[0] | pools[1], "exposure leak")
    require(set(groups) == set(population) and all(groups.values()), "unknown group")
    units = [{groups[t] for t in p} for p in pools]
    require(all(a.isdisjoint(b) for a, b in combinations(units, 2)), "group overlap")


def validate(data, lock):
    reference = pinned()
    require(data["commit"] == REV and data["raw_base"] == BASE
            and data["license"] == reference["license"] and data["access"] == "VERIFIED",
            "source mismatch")
    files = data["files"]
    require(set(files) == set(FILES), "unexpected files")
    require(all(re.fullmatch("[a-f0-9]{64}", f["sha256"]) and 0 < f["bytes"] < 1_000_000
                for f in files.values()), "invalid receipt")
    require(sum(f["bytes"] for f in files.values()) == data["total_bytes"] == 706583
            and files["manifest.txt"]["sha256"] == reference["upstream_manifest_sha256"],
            "receipt mismatch")
    require(lock["sha256"] == lock_hash(lock) and lock["data_sha256"] == sha(canonical(data))
            and lock["protocol_sha256"] == sha(PROTOCOL.read_bytes()), "digest mismatch")
    stats = lock["distribution"]
    require(lock["seed"] == 42 and lock["verified_group_count"] is None, "unknown provenance")
    require(stats["oracle_counts"] == reference["oracle_counts"], "oracle mismatch")
    service = set(stats["service_ids"])
    seen = set(reference["sample"]["task_ids"])
    require(len(service) == 77 and seen <= service <= set(IDS), "invalid service set")
    require(sorted(i for g in stats["pairs"] for i in g["time_order"]) == list(range(1, 78))
            and all(g["n"] == len(g["time_order"]) for g in stats["pairs"]), "time order")
    require(lock["p0_reservations"] == dict.fromkeys(seen, "P1_dev"), "exposure policy")
    # This release lacks verified source groups. Even a rehashed allocation must fail.
    require(lock["status"] == "HOLD_SAMPLE" and lock["executable"] is False
            and lock["partitions"] == {k: [] for k in PARTS}, "no executable assignment")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-cache", type=Path, help="absolute path of private preflight cache")
    args = parser.parse_args()
    data = json.loads(DATA.read_bytes())
    lock = json.loads(LOCK.read_bytes())
    validate(data, lock)
    if args.verify_cache:
        receipts, cases = verify_source(args.verify_cache)
        require(receipts == data["files"] and distribution(cases) == lock["distribution"],
                "raw verification mismatch")
    print("PASS", "byte replay" if args.verify_cache else "offline receipts", lock["status"])


if __name__ == "__main__":
    main()
