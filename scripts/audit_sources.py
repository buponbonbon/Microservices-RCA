"""Fetch public primary-source metadata from arXiv, Zenodo, GitHub, Crossref, and publisher URLs.

Saves a dated JSON snapshot to artifacts/manifests/public_metadata_snapshot.json
for transparent verification of literature, benchmarks, and target journals.
"""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests

TIMEOUT = 20
HEADERS = {"User-Agent": "Microservices-RCA-Audit/0.1 (academic-research-verification)"}


def fetch_arxiv(arxiv_ids: list[str]) -> dict[str, Any]:
    url = "https://export.arxiv.org/api/query"
    resp = requests.get(url, params={"id_list": ",".join(arxiv_ids)}, headers=HEADERS, timeout=TIMEOUT)
    result: dict[str, Any] = {"status_code": resp.status_code, "entries": {}}
    if resp.status_code != 200:
        result["error"] = resp.text[:500]
        return result
    ns = {"atom": "http://www.w3.org/2005/Atom"}
    root = ET.fromstring(resp.text)
    for entry in root.findall("atom:entry", ns):
        raw_id = (entry.findtext("atom:id", default="", namespaces=ns) or "").strip()
        short_id = raw_id.rsplit("/", 1)[-1].split("v")[0]
        title = " ".join((entry.findtext("atom:title", default="", namespaces=ns) or "").split())
        summary = " ".join((entry.findtext("atom:summary", default="", namespaces=ns) or "").split())
        published = (entry.findtext("atom:published", default="", namespaces=ns) or "").strip()
        authors = [
            a.findtext("atom:name", default="", namespaces=ns)
            for a in entry.findall("atom:author", ns)
        ]
        result["entries"][short_id] = {
            "id": raw_id,
            "title": title,
            "published": published,
            "authors": authors,
            "abstract": summary,
        }
    return result


def fetch_zenodo_record(record_id: str) -> dict[str, Any]:
    url = f"https://zenodo.org/api/records/{record_id}"
    try:
        resp = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
        if resp.status_code != 200:
            return {"record_id": record_id, "status_code": resp.status_code, "error": resp.text[:300]}
        data = resp.json()
        meta = data.get("metadata", {})
        files = [
            {
                "key": f.get("key"),
                "size_bytes": f.get("size"),
                "checksum": f.get("checksum"),
            }
            for f in data.get("files", [])
        ]
        return {
            "record_id": record_id,
            "status_code": resp.status_code,
            "doi": data.get("doi"),
            "title": meta.get("title"),
            "publication_date": meta.get("publication_date"),
            "license": (meta.get("license") or {}).get("id") if isinstance(meta.get("license"), dict) else meta.get("license"),
            "creators": [c.get("name") for c in meta.get("creators", [])],
            "description_excerpt": (meta.get("description") or "")[:1000],
            "files": files,
            "total_size_mb": round(sum((f.get("size_bytes") or 0) for f in files) / (1024 * 1024), 2),
        }
    except Exception as exc:
        return {"record_id": record_id, "error": repr(exc)}


def fetch_github_repo(repo_slug: str) -> dict[str, Any]:
    api_url = f"https://api.github.com/repos/{repo_slug}"
    try:
        resp = requests.get(api_url, headers=HEADERS, timeout=TIMEOUT)
        if resp.status_code != 200:
            return {"repo": repo_slug, "status_code": resp.status_code, "error": resp.text[:300]}
        data = resp.json()
        default_branch = data.get("default_branch", "main")
        commit_resp = requests.get(
            f"https://api.github.com/repos/{repo_slug}/commits/{default_branch}",
            headers=HEADERS,
            timeout=TIMEOUT,
        )
        head_sha = commit_resp.json().get("sha") if commit_resp.status_code == 200 else None
        tree_resp = requests.get(
            f"https://api.github.com/repos/{repo_slug}/contents",
            headers=HEADERS,
            timeout=TIMEOUT,
        )
        root_items = (
            [{"name": item.get("name"), "type": item.get("type"), "size": item.get("size")} for item in tree_resp.json()]
            if tree_resp.status_code == 200 and isinstance(tree_resp.json(), list)
            else []
        )
        readme_resp = requests.get(
            f"https://raw.githubusercontent.com/{repo_slug}/{default_branch}/README.md",
            headers=HEADERS,
            timeout=TIMEOUT,
        )
        readme_excerpt = readme_resp.text[:4000] if readme_resp.status_code == 200 else None
        return {
            "repo": repo_slug,
            "status_code": resp.status_code,
            "default_branch": default_branch,
            "head_sha": head_sha,
            "license": (data.get("license") or {}).get("spdx_id") if isinstance(data.get("license"), dict) else None,
            "pushed_at": data.get("pushed_at"),
            "size_kb": data.get("size"),
            "root_items": root_items,
            "readme_excerpt": readme_excerpt,
        }
    except Exception as exc:
        return {"repo": repo_slug, "error": repr(exc)}


def fetch_crossref_doi(doi: str) -> dict[str, Any]:
    url = f"https://api.crossref.org/works/{doi}"
    try:
        resp = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
        if resp.status_code != 200:
            return {"doi": doi, "status_code": resp.status_code}
        msg = resp.json().get("message", {})
        return {
            "doi": doi,
            "status_code": resp.status_code,
            "title": (msg.get("title") or [""])[0],
            "container_title": (msg.get("container-title") or [""])[0],
            "published": msg.get("published", {}).get("date-parts"),
            "authors": [
                f"{a.get('given', '')} {a.get('family', '')}".strip()
                for a in msg.get("author", [])[:10]
            ],
            "abstract": (msg.get("abstract") or "")[:1200],
        }
    except Exception as exc:
        return {"doi": doi, "error": repr(exc)}


def fetch_url_status(url: str) -> dict[str, Any]:
    try:
        resp = requests.get(url, headers=HEADERS, timeout=TIMEOUT, allow_redirects=True)
        text = resp.text[:3000] if resp.status_code == 200 else ""
        return {
            "url": url,
            "final_url": resp.url,
            "status_code": resp.status_code,
            "snippet": " ".join(text.split())[:800],
        }
    except Exception as exc:
        return {"url": url, "error": repr(exc)}


def main() -> None:
    out_path = Path(__file__).resolve().parents[1] / "artifacts" / "manifests" / "public_metadata_snapshot.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    payload = {
        "audited_at_utc": datetime.now(timezone.utc).isoformat(),
        "arxiv": fetch_arxiv(["2405.09330", "2412.17015", "2510.04711", "2601.22881", "2604.13522", "2608.21310"]),
        "zenodo": {
            rid: fetch_zenodo_record(rid)
            for rid in ["14590730", "19494726", "17105974", "10531160", "23645351"]
        },
        "github": {
            slug: fetch_github_repo(slug)
            for slug in [
                "phamquiluan/RCAEval",
                "EvoTestOps/AnoMod",
                "AlshammariA/FailureLogClassifiers",
                "rjust/defects4j",
                "soarsmu/BugsInPy",
            ]
        },
        "crossref": {
            doi: fetch_crossref_doi(doi)
            for doi in [
                "10.1145/3660805",
                "10.1145/3691620.3695485",
                "10.1016/j.jss.2024.112145",
                "10.1016/j.infsof.2025.107938",
                "10.1109/MSR66628.2025.00022",
                "10.1007/s10664-024-10475-3",
                "10.1145/3808110",
                "10.3390/app13020819",
            ]
        },
        "urls": {
            name: fetch_url_status(url)
            for name, url in [
                ("emse_publish", "https://link.springer.com/journal/10664/how-to-publish-with-us"),
                ("jss_guide", "https://www.sciencedirect.com/journal/journal-of-systems-and-software/publish/guide-for-authors"),
                ("ist_guide", "https://www.sciencedirect.com/journal/information-and-software-technology/publish/guide-for-authors"),
                ("tse_cfp", "https://www.computer.org/digital-library/journals/ts/cfp-ieee-transactions-on-software-engineering"),
                ("acm_oa_2026", "https://ht.acm.org/ht2026/open-calls/submission-instructions/open-access-publishing-at-acm/"),
                ("fse2026_site", "https://operationspai.github.io/revisiting-rca-evaluation/"),
                ("fl_data_bitbucket", "https://bitbucket.org/rjust/fault-localization-data"),
                ("hf_rcaeval", "https://huggingface.co/api/datasets/phamquiluan/RCAEval"),
            ]
        },
    }
    out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote audit snapshot to {out_path}")


if __name__ == "__main__":
    main()
