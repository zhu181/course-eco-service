"""Diagnose why replayed earthquake counts disagree with settled buckets.

The weekly count ladders settle on the number of earthquakes above a
magnitude threshold that the USGS search page displayed at resolution time.
The USGS catalogue is revised afterwards: magnitudes are recomputed, and
events can move across a threshold.  This probe checks, for every window
whose replayed count conflicts with the settled bucket, whether the
conflict is explained by events sitting within a narrow band of the
threshold whose catalogue record was updated after the window closed.

For each conflicting window it reports

* ``down_candidates`` -- events currently below the threshold but within
  ``band`` of it, whose record was updated after the window closed (a
  downward revision would explain a settled count above the replayed one);
* ``up_candidates`` -- events currently at or above the threshold whose
  record was updated after the window closed (an upward revision would
  explain a settled count below the replayed one);
* ``gap`` -- the signed difference between the settled count implied by the
  winning bucket and the replayed count.

Usage::

    python research/raw/earthquake_revision_probe.py
"""

from __future__ import annotations

import csv
import io
import json
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

PROXY = "http://127.0.0.1:7890"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
ROOT = Path(__file__).resolve().parent
SUMMARY = ROOT / "earthquake_weekly_replay_summary.json"
OUT = ROOT / "earthquake_revision_probe.json"
BAND = 0.5

_opener = urllib.request.build_opener(
    urllib.request.ProxyHandler({"http": PROXY, "https": PROXY})
)
_opener.addheaders = [("User-Agent", UA)]


def get(url: str) -> str:
    return _opener.open(urllib.request.Request(url), timeout=120).read().decode("utf-8", "replace")


def query_csv(start: str, end: str, min_magnitude: float) -> list[dict[str, str]]:
    url = (
        "https://earthquake.usgs.gov/fdsnws/event/1/query"
        f"?starttime={start}&endtime={end}&format=csv&minmagnitude={min_magnitude}&orderby=time"
    )
    return list(csv.DictReader(io.StringIO(get(url))))


def settled_count(winner_label: str, threshold: float) -> int | None:
    """Count implied by the settled bucket label, when it is an exact value."""
    text = winner_label.strip().lower()
    if text.isdigit():
        return int(text)
    if text.startswith("≤") or text.startswith("<="):
        return None  # a range, not an exact count
    return None


def main() -> None:
    summary = json.loads(SUMMARY.read_text(encoding="utf-8"))
    rows = summary["rows"]
    conflicts = [row for row in rows if row["truth_in_winner_bucket"] is False]
    findings: list[dict] = []

    for row in conflicts:
        threshold = float(row["threshold"])
        start, end = row["start_et"], row["end_et"]
        window_end_date = row["window_end_date"]
        events = query_csv(start, end, threshold - BAND)
        now_at_or_above = sum(
            1 for event in events if event.get("mag") and float(event["mag"]) >= threshold
        )
        down_candidates = []
        up_candidates = []
        for event in events:
            mag = event.get("mag")
            if not mag:
                continue
            mag_value = float(mag)
            updated = event.get("updated") or ""
            revised_after = bool(updated) and updated[:10] > window_end_date
            if mag_value < threshold and mag_value >= threshold - BAND and revised_after:
                down_candidates.append(
                    {
                        "id": event.get("id"),
                        "mag": mag_value,
                        "magType": event.get("magType"),
                        "updated": updated,
                        "place": event.get("place"),
                    }
                )
            elif mag_value >= threshold and revised_after:
                up_candidates.append(
                    {
                        "id": event.get("id"),
                        "mag": mag_value,
                        "magType": event.get("magType"),
                        "updated": updated,
                        "place": event.get("place"),
                    }
                )
        settled = settled_count(str(row["winner_label"]), threshold)
        findings.append(
            {
                "threshold": threshold,
                "window": row["window"],
                "replayed_count": now_at_or_above,
                "settled_label": row["winner_label"],
                "settled_exact_count": settled,
                "gap_settled_minus_replayed": (
                    settled - now_at_or_above if settled is not None else None
                ),
                "down_candidates": down_candidates,
                "up_candidates": up_candidates,
                "explained_by_revision": bool(down_candidates or up_candidates),
            }
        )
        print(
            f"{threshold} {row['window']}: replayed={now_at_or_above} settled={row['winner_label']} "
            f"down_candidates={len(down_candidates)} up_candidates={len(up_candidates)}"
        )

    payload = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "purpose": "explain conflicts between replayed USGS counts and settled buckets",
        "band_magnitude": BAND,
        "conflicts_examined": len(conflicts),
        "conflicts_with_revision_candidates": sum(1 for f in findings if f["explained_by_revision"]),
        "findings": findings,
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in payload.items() if k != "findings"}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
