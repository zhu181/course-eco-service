"""Read processed panels and snapshots for the analysis notebook.

The notebook only consumes artefacts produced by the pipeline modules; it
never calls the Polymarket API itself. That keeps the published figures
reproducible from the frozen snapshots alone (ticket 04).
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from course_eco_service.pipeline.snapshot import (
    has_events,
    read_events,
    read_histories,
)

REPO_ROOT = Path(__file__).resolve().parents[3]
DATA = REPO_ROOT / "data"
PROCESSED = DATA / "processed"
RAW = DATA / "raw"
REFERENCE = DATA / "reference"


def snapshot_family(snapshot: Path) -> str:
    """Family of a snapshot.

    Snapshots written before the collector became family-parameterised carry
    no ``family`` field; they are all temperature ladders, so they default to
    ``"temperature"``.
    """
    return _manifest(snapshot).get("family") or "temperature"


def latest_snapshot(family: str | None = None) -> Path:
    """Most recent snapshot directory, optionally filtered by family."""
    candidates = sorted(
        path for path in RAW.iterdir() if path.is_dir() and has_events(path)
    )
    if family:
        candidates = [path for path in candidates if snapshot_family(path) == family]
    if not candidates:
        raise FileNotFoundError(f"no snapshot found for family={family!r} under {RAW}")
    return candidates[-1]


def _manifest(snapshot: Path) -> dict:
    path = snapshot / "manifest.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def manifest(snapshot: Path) -> dict:
    """The snapshot manifest: what was fetched, when, with which parameters."""
    return _manifest(snapshot)


def events(snapshot: Path) -> list[dict]:
    """Raw Gamma event payloads of one snapshot.

    Large snapshots store the payload gzip-compressed (``events.json.gz``),
    the rest keep ``events.json``; the shared reader handles both.
    """
    return read_events(snapshot)


def histories(snapshot: Path) -> dict[str, list[dict[str, float]]]:
    """Per-leg CLOB price history of one snapshot, keyed by market id."""
    return read_histories(snapshot)


def price_frame(snapshot: Path, events_payload: list[dict] | None = None) -> pd.DataFrame:
    """Long price frame: one row per (market, timestamp).

    Columns: market_id, leg_label, event_title, source (settled bucket drawn
    from the event, or the market's own resolution), t (UTC), price.
    """
    events_payload = events_payload if events_payload is not None else events(snapshot)
    series = histories(snapshot)
    rows: list[dict] = []
    for event in events_payload:
        title = event.get("title", "")
        for market in event.get("markets", []):
            market_id = str(market.get("id"))
            for point in series.get(market_id, []) or []:
                rows.append(
                    {
                        "market_id": market_id,
                        "leg_label": market.get("groupItemTitle") or "",
                        "event_title": title,
                        "t": pd.to_datetime(point["t"], unit="s", utc=True),
                        "price": float(point["p"]),
                    }
                )
    frame = pd.DataFrame(rows)
    if not frame.empty:
        frame = frame.sort_values(["event_title", "leg_label", "t"]).reset_index(drop=True)
    return frame


def ladder_panel() -> pd.DataFrame:
    """Monthly global temperature anomaly ladder panel (main case)."""
    return pd.read_csv(PROCESSED / "ladder_panel.csv")


def storm_count_panel() -> pd.DataFrame:
    """Atlantic hurricane season count ladder panel (extension case)."""
    return pd.read_csv(PROCESSED / "storm_count_panel.csv")


def implied_scores() -> pd.DataFrame:
    """Per-month implied distribution scores (main case)."""
    return pd.read_csv(PROCESSED / "implied_scores.csv")


def storm_count_scores() -> pd.DataFrame:
    """Per-season implied distribution scores (extension case)."""
    return pd.read_csv(PROCESSED / "storm_count_implied_scores.csv")


def calibration_tests() -> dict:
    """Permutation test, block bootstrap CI and power table."""
    return json.loads((PROCESSED / "calibration_tests.json").read_text(encoding="utf-8"))


def sensitivity_matrix() -> pd.DataFrame:
    """Preprocessing sensitivity matrix (liquidity, normalisation, fee, exclusions)."""
    path = PROCESSED / "sensitivity_matrix.csv"
    return pd.read_csv(path) if path.exists() else pd.DataFrame()


def persistence_scores() -> pd.DataFrame:
    """Per-month market vs persistence-baseline scores."""
    path = PROCESSED / "persistence_scores.csv"
    return pd.read_csv(path) if path.exists() else pd.DataFrame()


def persistence_summary() -> dict:
    """Summary of the market vs persistence comparison."""
    path = PROCESSED / "persistence_summary.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def c3s_scores() -> pd.DataFrame:
    """Per-month market vs C3S seasonal forecast scores."""
    path = PROCESSED / "c3s_scores.csv"
    return pd.read_csv(path) if path.exists() else pd.DataFrame()


def c3s_summary() -> dict:
    """Summary of the C3S arm, including the hindcast diagnostic."""
    path = PROCESSED / "c3s_summary.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def carbon_chain() -> pd.DataFrame:
    """Per-month value chain output (service value intervals)."""
    path = PROCESSED / "carbon_chain.csv"
    return pd.read_csv(path) if path.exists() else pd.DataFrame()


def carbon_chain_summary() -> dict:
    """Beta regression, sink baseline and value-chain summary."""
    path = PROCESSED / "carbon_chain_summary.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def sensitivity_summary() -> dict:
    """Summary of the sensitivity matrix, including the leave-one-out band."""
    path = PROCESSED / "sensitivity_summary.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def panel_summary(name: str = "panel_summary.json") -> dict:
    """Panel build summary, including partition failures."""
    return json.loads((PROCESSED / name).read_text(encoding="utf-8"))


def season_counts() -> dict:
    """HURDAT2 named-storm counts used for the climatology benchmark."""
    return json.loads((REFERENCE / "atlantic_season_counts.json").read_text(encoding="utf-8"))


def gistemp_check() -> dict:
    """Baseline offset and GISTEMP vintage-conflict report."""
    return json.loads((PROCESSED / "gistemp_check.json").read_text(encoding="utf-8"))


def first_release() -> pd.DataFrame:
    """Reconstructed GISTEMP first-release values against the settled bucket.

    The market settles against the value published at the time; GISTEMP
    revises afterwards. The first-release series was reconstructed from
    Wayback Machine snapshots of the GISTEMP table, so this frame shows how
    often the *current* vintage would misassign a settled month.
    """
    path = DATA / "first_release" / "gistemp_first_release.csv"
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path)


def overround_by_event(panel: pd.DataFrame, price_column: str) -> pd.DataFrame:
    """Pre-settlement price sum per ladder event.

    ``price_column`` is ``last_history_price`` (the last observed price of the
    ladder, used for settled events) or ``mid`` (open events). Settled legs
    have no live quote, so their price comes from the history series.
    """
    frame = panel.dropna(subset=[price_column])
    grouped = (
        frame.groupby(["event_title", "month"])[price_column]
        .agg(["sum", "count"])
        .reset_index()
        .rename(columns={"sum": "price_sum", "count": "legs"})
    )
    grouped["overround"] = grouped["price_sum"] - 1.0
    return grouped.sort_values("month").reset_index(drop=True)
