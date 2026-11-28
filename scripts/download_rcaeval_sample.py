"""Download and verify RCAEval RE1-OB and RE1-SS sample subsets from Zenodo 14590730."""

from __future__ import annotations

import hashlib
import json
import zipfile
from pathlib import Path

import requests

FILES = {
    "RE1-OB.zip": {
        "url": "https://zenodo.org/records/14590730/files/RE1-OB.zip?download=1",
        "md5": "47cce26ed24140e8974e68f9db2a5e9c",
        "extract_dir": "RE1-OB",
    },
    "RE1-SS.zip": {
        "url": "https://zenodo.org/records/14590730/files/RE1-SS.zip?download=1",
        "md5": "d2b15cbd3bb3cf6ec5f3cc65f7fac225",
        "extract_dir": "RE1-SS",
    },
}


def md5_file(path: Path) -> str:
    h = hashlib.md5()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    repo_root = Path(__file__).resolve().parents[1]
    raw_dir = repo_root / "data" / "raw" / "rcaeval"
    raw_dir.mkdir(parents=True, exist_ok=True)
    manifest: dict = {"zenodo_record": "14590730", "files": {}}

    for fname, info in FILES.items():
        zip_path = raw_dir / fname
        if not zip_path.exists():
            print(f"Downloading {fname}...")
            with requests.get(info["url"], stream=True, timeout=60) as r:
                r.raise_for_status()
                with zip_path.open("wb") as f:
                    for chunk in r.iter_content(chunk_size=1024 * 1024):
                        if chunk:
                            f.write(chunk)
        actual_md5 = md5_file(zip_path)
        if actual_md5 != info["md5"]:
            raise RuntimeError(f"MD5 mismatch for {fname}: expected {info['md5']}, got {actual_md5}")
        print(f"Verified {fname} MD5: {actual_md5}")

        extract_dir = raw_dir / info["extract_dir"]
        if not extract_dir.exists() or not any(extract_dir.iterdir()):
            extract_dir.mkdir(parents=True, exist_ok=True)
            with zipfile.ZipFile(zip_path, "r") as zf:
                zf.extractall(extract_dir)
            print(f"Extracted {fname} -> {extract_dir}")

        manifest["files"][fname] = {
            "size_bytes": zip_path.stat().st_size,
            "md5": actual_md5,
            "md5_verified": True,
            "extract_dir": str(extract_dir.relative_to(repo_root)),
        }

    # Light Plan E check: fault-localization.cs.washington.edu reachability
    try:
        r = requests.head("http://fault-localization.cs.washington.edu", timeout=15, allow_redirects=True)
        manifest["plan_e_fl_data_http"] = r.status_code
    except Exception as exc:
        manifest["plan_e_fl_data_http"] = repr(exc)

    manifest_path = repo_root / "artifacts" / "manifests" / "rcaeval_sample_download.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Wrote {manifest_path}")


if __name__ == "__main__":
    main()
