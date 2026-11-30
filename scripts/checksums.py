"""Write or verify the SHA-256 manifest of the committed data and artefacts.

The manifest (``data/reference/CHECKSUMS.sha256``) lists one line per file:

    <sha256>  <relative/path>

Covered scope:

* ``data/raw/**``          - frozen Polymarket snapshots and the C3S probe cache
* ``data/reference/**``    - offline reference caches (the manifest itself excluded)
* ``figures/**``           - committed figures
* ``tables/**``            - committed tables
* ``data/processed/**``    - the committed ``*_summary.json`` artefacts and
                             ``scenario_price_map.json``

Standard library only.  The script is deterministic: file order is sorted by
the relative POSIX path, and only the manifest file is ever written.

Usage::

    python scripts/checksums.py                # write the manifest
    python scripts/checksums.py --check        # verify an existing manifest
    python scripts/checksums.py --repo-root D:\\path\\to\\repo
"""

from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

MANIFEST_REL = Path("data") / "reference" / "CHECKSUMS.sha256"

# Directories covered in full.
TREE_DIRS = ("data/raw", "data/reference", "figures", "tables")

# Individual files inside data/processed that count as committed summaries.
PROCESSED_FILES = (
    "data/processed/calibration_tests.json",
    "data/processed/carbon_chain_scenarios_summary.json",
    "data/processed/carbon_chain_summary.json",
    "data/processed/c3s_summary.json",
    "data/processed/earthquake_family_summary.json",
    "data/processed/gistemp_check.json",
    "data/processed/persistence_summary.json",
    "data/processed/panel_summary.json",
    "data/processed/precip_family_summary.json",
    "data/processed/scenario_price_map.json",
    "data/processed/sensitivity_summary.json",
    "data/processed/storm_count_summary.json",
    "data/processed/temp_daily_family_summary.json",
    "data/processed/threshold_summary.json",
)

CHUNK = 1 << 20


def sha256_of(path: Path) -> str:
    """Return the hex SHA-256 digest of a file, read in chunks."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            block = handle.read(CHUNK)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


def collect(repo: Path) -> list[Path]:
    """Return the sorted list of files covered by the manifest."""
    files: set[Path] = set()
    manifest = (repo / MANIFEST_REL).resolve()

    for tree in TREE_DIRS:
        base = repo / tree
        if not base.is_dir():
            continue
        for path in base.rglob("*"):
            if not path.is_file():
                continue
            if path.resolve() == manifest:
                continue
            files.add(path)

    for relative in PROCESSED_FILES:
        path = repo / relative
        if path.is_file():
            files.add(path)

    return sorted(files, key=lambda p: p.relative_to(repo).as_posix())


def render(repo: Path, files: list[Path]) -> str:
    """Return the manifest text for the given files."""
    lines = [f"{sha256_of(path)}  {path.relative_to(repo).as_posix()}" for path in files]
    return "\n".join(lines) + "\n"


def write_manifest(repo: Path, text: str) -> Path:
    """Write the manifest with LF newlines and UTF-8 encoding."""
    target = repo / MANIFEST_REL
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
    return target


def parse_manifest(text: str) -> dict[str, str]:
    """Parse a manifest into a {relative path: sha256} mapping."""
    entries: dict[str, str] = {}
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        digest, _, relative = line.partition("  ")
        entries[relative] = digest
    return entries


def check(repo: Path) -> int:
    """Verify the existing manifest against the files on disk."""
    target = repo / MANIFEST_REL
    if not target.is_file():
        print(f"[checksums] FAIL: manifest not found: {MANIFEST_REL.as_posix()}")
        return 1
    recorded = parse_manifest(target.read_text(encoding="utf-8"))
    files = collect(repo)
    current = {path.relative_to(repo).as_posix(): sha256_of(path) for path in files}

    missing = sorted(set(recorded) - set(current))
    extra = sorted(set(current) - set(recorded))
    changed = sorted(p for p in set(recorded) & set(current) if recorded[p] != current[p])

    for path in changed:
        print(f"[checksums] changed: {path}")
    for path in missing:
        print(f"[checksums] missing: {path}")
    for path in extra:
        print(f"[checksums] untracked: {path}")

    if changed or missing or extra:
        print(
            f"[checksums] FAIL: {len(recorded)} recorded, "
            f"{len(changed)} changed, {len(missing)} missing, {len(extra)} untracked"
        )
        return 1
    print(f"[checksums] OK: {len(recorded)} files match the manifest")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--repo-root",
        default=None,
        help="repository root (default: the parent directory of this script)",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="verify the existing manifest instead of writing it",
    )
    args = parser.parse_args(argv)

    repo = Path(args.repo_root).resolve() if args.repo_root else Path(__file__).resolve().parents[1]
    if not (repo / "data").is_dir():
        print(f"[checksums] FAIL: not a repository root: {repo}")
        return 2

    if args.check:
        return check(repo)

    files = collect(repo)
    text = render(repo, files)
    target = write_manifest(repo, text)
    print(
        f"[checksums] wrote {target.relative_to(repo).as_posix()} "
        f"with {len(files)} files"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
