"""RCA-00C infrastructure check only; no policy evaluation or scientific inference."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path, PurePosixPath
import shutil
import sys
import time
import zipfile

import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.download_rcaeval_sample import FILES, md5_file

RAW = ROOT / "data/raw/rcaeval"
EVIDENCE = ROOT / "cloud-evidence"


def save(name, payload):
    EVIDENCE.mkdir(exist_ok=True)
    (EVIDENCE / name).write_text(json.dumps(payload, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def download():
    RAW.mkdir(parents=True, exist_ok=True)
    manifest = {"scope": "infrastructure_only", "zenodo_record": "14590730", "files": {}}
    for name, spec in FILES.items():
        start = time.monotonic()
        archive = RAW / name
        part = archive.with_suffix(".part")
        with requests.get(spec["url"], stream=True, timeout=(15, 60)) as response:
            response.raise_for_status()
            total = 0
            with part.open("wb") as target:
                for chunk in response.iter_content(1024 * 1024):
                    total += len(chunk)
                    if total > 200 * 1024**2 or time.monotonic() - start > 300:
                        raise RuntimeError("Bounded download exceeded")
                    target.write(chunk)
        actual = md5_file(part)
        if actual != spec["md5"]:
            raise RuntimeError(f"{name}: checksum mismatch")
        part.replace(archive)
        sha = hashlib.sha256()
        with archive.open("rb") as source:
            for chunk in iter(lambda: source.read(1024 * 1024), b""):
                sha.update(chunk)
        dest = RAW / spec["extract_dir"]
        if dest.exists():
            raise RuntimeError("Use a fresh checkout; refusing to overwrite existing dataset")
        with zipfile.ZipFile(archive) as zf:
            infos = zf.infolist()
            if len(infos) > 20000 or sum(i.file_size for i in infos) > 3 * 1024**3:
                raise RuntimeError("Archive exceeds extraction bounds")
            for item in infos:
                p = PurePosixPath(item.filename)
                if p.is_absolute() or ".." in p.parts or "\\" in item.filename or (item.external_attr >> 16) & 0o170000 == 0o120000:
                    raise RuntimeError("Unsafe archive entry")
            if shutil.disk_usage(RAW).free < sum(i.file_size for i in infos) + 1024**3:
                raise RuntimeError("Insufficient free disk")
            zf.extractall(dest)
        manifest["files"][name] = {"url": spec["url"], "md5": actual, "sha256": sha.hexdigest(), "bytes": archive.stat().st_size, "entries": len(infos)}
        save("download-manifest.json", manifest)
        print(f"Verified and extracted {name}")


def smoke():
    from src.data.rcaeval_adapter import load_rcaeval_suite
    result = {"scope": "loader_smoke_only", "scientific_gate": "HOLD", "suites": {}}
    for suite in ("RE1-OB", "RE1-SS"):
        bundles, failed = load_rcaeval_suite(RAW / suite, suite, max_cases=1)
        result["suites"][suite] = {"loaded": len(bundles), "failed_before_first_success": len(failed), "rows": len(bundles[0].record.telemetry) if bundles else None, "candidate_count": len(bundles[0].record.candidate_services) if bundles else None}
        save("loader-smoke.json", result)
        if len(bundles) != 1 or failed or bundles[0].record.telemetry.empty:
            raise RuntimeError(f"{suite}: loader smoke failed")
    print("Loader smoke complete; no scientific gate changed.")


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in {"download", "smoke"}:
        raise SystemExit("Usage: python scripts/cloud_readiness.py download|smoke")
    {"download": download, "smoke": smoke}[sys.argv[1]]()
