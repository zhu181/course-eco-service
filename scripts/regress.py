"""Check the frozen main-case regression: current artefacts against the baseline.

The main case (the monthly temperature ladder) is frozen: every published
number comes from ``data/processed/``, ``figures/`` and ``tables/``.  This
script makes that freeze checkable in one command instead of by eye::

    python scripts/regress.py --check      # verify, exit 1 on any difference
    python scripts/regress.py --write      # re-record the baseline

The baseline is ``data/reference/regression_baseline.sha256``: one line per
artefact, ``<sha256>  <relative/path>``, sorted by path.  It holds the 58
committed artefacts of the main case and the two extension families
(precip, earthquake).  The path-J family products
(``data/processed/temp_daily_family_*``) are **not** in the baseline: they
belong to a separate snapshot and truth table, and they are checked by
``scripts/verify_family_alignment.py`` against the research side.

Hashing rule: text artefacts are hashed after normalising CRLF to LF, binary
artefacts (PDF, PNG) are hashed as they are.  On Windows the pipeline writes
text files with CRLF while the repository stores LF, so the normalisation
makes the baseline identical on every platform.  Binary files are never
rewritten by line endings, so their bytes are compared as they are.

Standard library only.
"""

from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

BASELINE_REL = Path("data") / "reference" / "regression_baseline.sha256"

# Artefact trees of the main case.
TREE_DIRS = ("data/processed", "figures", "tables")

# Artefacts excluded from the baseline: the path-J family products, which are
# verified against the research side by scripts/verify_family_alignment.py.
EXCLUDE_PREFIXES = ("data/processed/temp_daily_family_",)

# Text artefacts are normalised to LF before hashing.
TEXT_SUFFIXES = (".json", ".csv", ".md", ".svg", ".txt")

CHUNK = 1 << 20


def digest_of(path: Path) -> str:
    """Return the hex SHA-256 digest of one artefact."""
    data = path.read_bytes()
    if path.suffix.lower() in TEXT_SUFFIXES:
        data = data.replace(b"\r\n", b"\n")
    digest = hashlib.sha256()
    digest.update(data)
    return digest.hexdigest()


def collect(repo: Path) -> list[Path]:
    """Return the sorted list of baseline artefacts."""
    files: set[Path] = set()
    for tree in TREE_DIRS:
        base = repo / tree
        if not base.is_dir():
            continue
        for path in base.rglob("*"):
            if not path.is_file():
                continue
            rel = path.relative_to(repo).as_posix()
            if any(rel.startswith(prefix) for prefix in EXCLUDE_PREFIXES):
                continue
            files.add(path)
    return sorted(files, key=lambda p: p.relative_to(repo).as_posix())


def read_baseline(path: Path) -> dict[str, str]:
    """Return the recorded ``{path: digest}`` mapping of a baseline file."""
    recorded: dict[str, str] = {}
    if not path.is_file():
        return recorded
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        digest, _, rel = line.partition("  ")
        recorded[rel.strip()] = digest.strip()
    return recorded


def write_baseline(repo: Path, files: list[Path]) -> None:
    """Record the current artefacts as the new baseline."""
    lines = [f"{digest_of(path)}  {path.relative_to(repo).as_posix()}" for path in files]
    target = repo / BASELINE_REL
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(f"[regress] wrote {BASELINE_REL.as_posix()} with {len(lines)} files")


def check(repo: Path, files: list[Path]) -> int:
    """Compare the current artefacts against the baseline; return the failure count."""
    recorded = read_baseline(repo / BASELINE_REL)
    if not recorded:
        print(f"[regress] no baseline at {BASELINE_REL.as_posix()}; run --write first")
        return 1

    current = {path.relative_to(repo).as_posix(): digest_of(path) for path in files}
    diffs = [rel for rel, digest in sorted(recorded.items()) if current.get(rel) != digest]
    missing = [rel for rel in sorted(recorded) if rel not in current]
    extra = [rel for rel in sorted(current) if rel not in recorded]

    for rel in missing:
        print(f"[regress] MISSING  {rel}")
    for rel in extra:
        print(f"[regress] EXTRA    {rel}")
    for rel in diffs:
        print(f"[regress] DIFF     {rel}")

    agree = len(recorded) - len(diffs) - len(missing)
    if diffs or missing or extra:
        print(
            f"[regress] FAILED: {agree}/{len(recorded)} artefacts agree, "
            f"{len(diffs)} differ, {len(missing)} missing, {len(extra)} unexpected"
        )
        return 1
    print(f"[regress] OK: {agree}/{len(recorded)} artefacts match the baseline")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--check", action="store_true", help="verify the current artefacts")
    group.add_argument("--write", action="store_true", help="record the current artefacts")
    parser.add_argument(
        "--repo-root",
        default=str(Path(__file__).resolve().parent.parent),
        help="repository root (default: the parent of scripts/)",
    )
    args = parser.parse_args(argv)

    repo = Path(args.repo_root).resolve()
    files = collect(repo)
    if not files:
        print("[regress] no artefacts found; is --repo-root correct?")
        return 1

    if args.write:
        write_baseline(repo, files)
        return 0
    return check(repo, files)


if __name__ == "__main__":
    sys.exit(main())
