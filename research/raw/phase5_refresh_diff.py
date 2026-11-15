"""Phase 5, part B: refresh replay and difference report.

Runs the full chain on the fresh 2026-11-15 snapshot, compares every headline
number against the committed artefacts, and then restores the published
artefacts. The committed numbers are the red line: this script only reports
differences, it never changes them.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
NEW_SNAPSHOT = "data/raw/20261115T095546Z"
OLD_SNAPSHOT = "data/raw/20261113T100627Z"
OUT_JSON = REPO / "research" / "raw" / "refresh_diff_2026-11-15.json"

SUMMARY_FILES = [
    "data/processed/panel_summary.json",
    "data/processed/implied_counts_summary.json",
    "data/processed/persistence_summary.json",
    "data/processed/calibration_tests.json",
    "data/processed/carbon_chain_summary.json",
    "data/processed/carbon_chain_scenarios_summary.json",
    "data/processed/phase2_sensitivity.csv",
    "data/processed/threshold_summary.json",
    "data/processed/scenario_price_map.json",
]


def git_show(path: str) -> str | None:
    proc = subprocess.run(
        ["git", "show", f"HEAD:{path}"], cwd=REPO, capture_output=True, text=True
    )
    return proc.stdout if proc.returncode == 0 else None


def load_committed(path: str):
    raw = git_show(path)
    if raw is None:
        return None
    if path.endswith(".json"):
        return json.loads(raw)
    return raw.splitlines()


def load_new(path: str):
    target = REPO / path
    if not target.exists():
        return None
    if path.endswith(".json"):
        return json.loads(target.read_text(encoding="utf-8"))
    return target.read_text(encoding="utf-8").splitlines()


def flatten(obj, prefix=""):
    flat = {}
    if isinstance(obj, dict):
        for key, value in obj.items():
            flat.update(flatten(value, f"{prefix}.{key}" if prefix else str(key)))
    elif isinstance(obj, list):
        for index, value in enumerate(obj):
            flat.update(flatten(value, f"{prefix}[{index}]"))
    else:
        flat[prefix] = obj
    return flat


def main() -> int:
    print(f"== replay on {NEW_SNAPSHOT} ==", flush=True)
    proc = subprocess.run(
        [
            str(REPO / ".venv" / "Scripts" / "python.exe"),
            "-m",
            "course_eco_service.reproduce",
            "--snapshot",
            NEW_SNAPSHOT,
        ],
        cwd=REPO,
        env={"PYTHONPATH": str(REPO / "src"), "PATH": ""},
        capture_output=True,
        text=True,
    )
    print(proc.stdout[-4000:])
    if proc.returncode != 0:
        print(proc.stderr[-4000:], file=sys.stderr)
        return proc.returncode

    differences = []
    for path in SUMMARY_FILES:
        old = load_committed(path)
        new = load_new(path)
        if old is None or new is None:
            differences.append({"file": path, "status": "missing on one side"})
            continue
        if isinstance(old, dict):
            old_flat, new_flat = flatten(old), flatten(new)
            keys = sorted(set(old_flat) | set(new_flat))
            for key in keys:
                a, b = old_flat.get(key), new_flat.get(key)
                if a == b:
                    continue
                if isinstance(a, (int, float)) and isinstance(b, (int, float)):
                    rel = abs(b - a) / abs(a) if a else abs(b)
                    differences.append(
                        {
                            "file": path,
                            "key": key,
                            "committed": a,
                            "refreshed": b,
                            "abs_diff": b - a,
                            "rel_diff": rel,
                        }
                    )
                else:
                    differences.append(
                        {"file": path, "key": key, "committed": a, "refreshed": b}
                    )
        else:
            if old != new:
                differences.append({"file": path, "status": "text differs", "old": old, "new": new})

    report = {
        "refreshed_at": "2026-11-15",
        "old_snapshot": OLD_SNAPSHOT,
        "new_snapshot": NEW_SNAPSHOT,
        "files_compared": SUMMARY_FILES,
        "difference_count": len(differences),
        "differences": differences,
    }
    OUT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n== {len(differences)} difference(s) written to {OUT_JSON.name} ==")
    for item in differences[:40]:
        print(item)

    print("\n== restoring the published artefacts ==", flush=True)
    restore = subprocess.run(
        ["git", "checkout", "--", "data/processed", "figures", "tables"],
        cwd=REPO,
        capture_output=True,
        text=True,
    )
    print(restore.stdout, restore.stderr)
    status = subprocess.run(
        ["git", "status", "--porcelain"], cwd=REPO, capture_output=True, text=True
    )
    print("git status:", status.stdout or "(clean)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
