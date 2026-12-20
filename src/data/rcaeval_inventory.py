"""Read-only validation of extracted RCAEval inputs against a pinned archive."""

from __future__ import annotations

import hashlib
from pathlib import Path, PurePosixPath
from zipfile import ZipFile
from zlib import crc32


def validate_extracted_inventory(
    suite_dir: Path, archive_path: Path, *, expected_size_bytes: int, expected_md5: str,
) -> dict:
    """Compare every extracted file with the pinned ZIP member path, size and CRC-32."""
    md5 = hashlib.md5(usedforsecurity=False)
    sha256 = hashlib.sha256()
    with archive_path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            md5.update(chunk)
            sha256.update(chunk)
    size = archive_path.stat().st_size
    archive_matches = size == expected_size_bytes and md5.hexdigest() == expected_md5.lower()
    if not archive_matches:
        raise ValueError(f"Archive size or MD5 differs from pinned inputs: {archive_path}")
    if not suite_dir.is_dir():
        raise FileNotFoundError(f"Extraction directory not found: {suite_dir}")

    with ZipFile(archive_path) as archive:
        expected: dict[str, tuple[int, int]] = {}
        names: set[str] = set()
        for entry in archive.infolist():
            if entry.is_dir():
                continue
            path = PurePosixPath(entry.filename)
            name = path.as_posix()
            if (
                path.is_absolute() or ".." in path.parts or "\\" in name or ":" in name
                or name.casefold() in names
            ):
                raise ValueError(f"Unsafe or duplicate archive member {entry.filename!r}")
            names.add(name.casefold())
            expected[name] = (entry.file_size, entry.CRC)

    actual = {p.relative_to(suite_dir).as_posix(): p for p in suite_dir.rglob("*") if p.is_file()}
    mismatched = []
    for name in sorted(expected.keys() & actual.keys()):
        path = actual[name]
        expected_size, expected_crc = expected[name]
        checksum = 0
        with path.open("rb") as source:
            for chunk in iter(lambda: source.read(1024 * 1024), b""):
                checksum = crc32(chunk, checksum)
        if path.stat().st_size != expected_size or checksum != expected_crc:
            mismatched.append(name)

    missing = sorted(expected.keys() - actual.keys())
    extra = sorted(actual.keys() - expected.keys())
    return {
        "archive": archive_path.name,
        "archive_size_bytes": size,
        "archive_md5": md5.hexdigest(),
        "archive_sha256": sha256.hexdigest(),
        "expected_file_count": len(expected),
        "extracted_file_count": len(actual),
        "verified_file_count": len(expected) - len(missing) - len(mismatched),
        "missing_files": missing,
        "extra_files": extra,
        "mismatched_files": mismatched,
        "matches_pinned_archive": bool(expected) and not (missing or extra or mismatched),
    }
