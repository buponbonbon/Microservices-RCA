"""Fetch secondary metadata details for AnoMod (Zenodo 18342898), HF RCAEval tree, Bitbucket FL data, and publisher fee text."""

from __future__ import annotations

import json
import re
from pathlib import Path
import requests

HEADERS = {"User-Agent": "Microservices-RCA-Audit/0.1"}
TIMEOUT = 20


def strip_html(html: str) -> str:
    no_script = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", html, flags=re.S | re.I)
    text = re.sub(r"<[^>]+>", " ", no_script)
    return " ".join(text.split())


def main() -> None:
    out: dict = {}

    # 1. AnoMod Zenodo 18342898
    r = requests.get("https://zenodo.org/api/records/18342898", headers=HEADERS, timeout=TIMEOUT)
    if r.status_code == 200:
        d = r.json()
        files = [{"key": f["key"], "size_bytes": f["size"], "checksum": f.get("checksum")} for f in d.get("files", [])]
        out["anomod_zenodo_18342898"] = {
            "status_code": 200,
            "doi": d.get("doi"),
            "title": d.get("metadata", {}).get("title"),
            "license": d.get("metadata", {}).get("license"),
            "total_size_mb": round(sum(f["size_bytes"] for f in files) / (1024 * 1024), 2),
            "files": files,
        }
    else:
        out["anomod_zenodo_18342898"] = {"status_code": r.status_code}

    # 2. HuggingFace RCAEval tree + RCAEval GitHub key files
    hf = requests.get("https://huggingface.co/api/datasets/phamquiluan/RCAEval/tree/main", headers=HEADERS, timeout=TIMEOUT)
    out["hf_rcaeval_tree"] = hf.json() if hf.status_code == 200 else {"status_code": hf.status_code}

    rcaeval_readme = requests.get("https://raw.githubusercontent.com/phamquiluan/RCAEval/main/README.md", headers=HEADERS, timeout=TIMEOUT)
    out["rcaeval_readme_full_len"] = len(rcaeval_readme.text) if rcaeval_readme.status_code == 200 else None
    out["rcaeval_readme_tail"] = rcaeval_readme.text[3500:12000] if rcaeval_readme.status_code == 200 else None

    rcaeval_utility = requests.get("https://api.github.com/repos/phamquiluan/RCAEval/contents/RCAEval", headers=HEADERS, timeout=TIMEOUT)
    out["rcaeval_pkg_dirs"] = [x["name"] for x in rcaeval_utility.json()] if rcaeval_utility.status_code == 200 else None

    # 3. Bitbucket fault-localization-data README & tree
    bb_tree = requests.get("https://api.bitbucket.org/2.0/repositories/rjust/fault-localization-data/src", headers=HEADERS, timeout=TIMEOUT)
    out["bitbucket_fl_tree"] = bb_tree.json() if bb_tree.status_code == 200 else {"status_code": bb_tree.status_code}
    bb_readme = requests.get("https://bitbucket.org/rjust/fault-localization-data/raw/HEAD/README.md", headers=HEADERS, timeout=TIMEOUT)
    out["bitbucket_fl_readme"] = bb_readme.text[:4000] if bb_readme.status_code == 200 else {"status_code": bb_readme.status_code}

    # 4. Publisher fee extracts
    emse = requests.get("https://link.springer.com/journal/10664/how-to-publish-with-us", headers=HEADERS, timeout=TIMEOUT)
    emse_txt = strip_html(emse.text) if emse.status_code == 200 else ""
    out["emse_fee_extract"] = [
        emse_txt[max(0, m.start() - 120): m.end() + 260]
        for m in re.finditer(r"Subscription|Article processing charge|APC|3390|open access", emse_txt, re.I)
    ][:8]

    tse = requests.get("https://www.computer.org/publications/author-resources", headers=HEADERS, timeout=TIMEOUT)
    tse_txt = strip_html(tse.text) if tse.status_code == 200 else ""
    out["tse_fee_extract"] = [
        tse_txt[max(0, m.start() - 120): m.end() + 260]
        for m in re.finditer(r"overlength|page charge|220|open access|traditional", tse_txt, re.I)
    ][:8]

    acm = requests.get("https://ht.acm.org/ht2026/open-calls/submission-instructions/open-access-publishing-at-acm/", headers=HEADERS, timeout=TIMEOUT)
    acm_txt = strip_html(acm.text) if acm.status_code == 200 else ""
    out["acm_oa_extract"] = acm_txt[:1800]

    # 5. Alshammari processing-dataset README (Plan D audit)
    plan_d = requests.get("https://raw.githubusercontent.com/AlshammariA/FailureLogClassifiers/main/processing-dataset/README.md", headers=HEADERS, timeout=TIMEOUT)
    out["plan_d_processing_readme"] = plan_d.text[:3500] if plan_d.status_code == 200 else {"status_code": plan_d.status_code}

    # 6. Additional arXiv entries (CONCH / CROC / W-CROC) + RCAEval main.py excerpt
    import xml.etree.ElementTree as ET
    ax = requests.get("https://export.arxiv.org/api/query", params={"id_list": "2602.06267,2605.21627,2607.26481"}, headers=HEADERS, timeout=TIMEOUT)
    if ax.status_code == 200:
        ns = {"atom": "http://www.w3.org/2005/Atom"}
        root = ET.fromstring(ax.text)
        out["extra_arxiv"] = {
            (e.findtext("atom:id", "", ns).rsplit("/", 1)[-1].split("v")[0]): {
                "title": " ".join((e.findtext("atom:title", "", ns) or "").split()),
                "published": e.findtext("atom:published", "", ns),
                "authors": [a.findtext("atom:name", "", ns) for a in e.findall("atom:author", ns)],
                "abstract": " ".join((e.findtext("atom:summary", "", ns) or "").split()),
            }
            for e in root.findall("atom:entry", ns)
        }
    rcaeval_main = requests.get("https://raw.githubusercontent.com/phamquiluan/RCAEval/main/main.py", headers=HEADERS, timeout=TIMEOUT)
    out["rcaeval_main_excerpt"] = rcaeval_main.text[:6000] if rcaeval_main.status_code == 200 else None

    out_path = Path(__file__).resolve().parents[1] / "artifacts" / "manifests" / "extra_audit_details.json"
    out_path.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {out_path}")


if __name__ == "__main__":
    main()
