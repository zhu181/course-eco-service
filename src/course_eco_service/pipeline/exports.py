"""Generate the paper figures and tables from the processed artefacts.

PROTOTYPE (ticket 06, W4). Figures are written as PNG at 300 dpi into
``figures/`` and tables as CSV plus Markdown into ``tables/``. Everything is
derived from the committed artefacts under ``data/processed`` and
``data/reference``, so the paper's figures can be rebuilt without touching
the network.

Figure list (matching ticket 06):

  fig1_ladder_structure   ladder bounds over time, one ladder's price path,
                          overround by month
  fig2_calibration        implied distribution against the realised bucket,
                          Brier by arm
  fig3_power              average implied CDF against the benchmarks, power
                          table
  fig4_value              value interval per month against the implied
                          anomaly shift
  fig5_variance           single-factor variance decomposition

Usage::

    python -m course_eco_service.pipeline.exports
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import warnings
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

REPO = Path(__file__).resolve().parents[3]
PROCESSED = REPO / "data" / "processed"
REFERENCE = REPO / "data" / "reference"
FIGURES = REPO / "figures"
TABLES = REPO / "tables"

# --- figure style (single source of truth, ticket 04) ------------------------
# Every figure is written at 300 dpi, every panel is 3.6 inch wide (so a
# one-panel figure is 7.5 inch wide, the width a journal column expects) and
# no label is smaller than 9 pt.
FIG_DPI = 300
PANEL_WIDTH = 3.6
PANEL_HEIGHT = 4.0
BASE_FONT_SIZE = 10
MIN_FONT_SIZE = 9

matplotlib.rcParams.update(
    {
        "figure.dpi": FIG_DPI,
        "savefig.dpi": FIG_DPI,
        "font.size": BASE_FONT_SIZE,
        "axes.titlesize": BASE_FONT_SIZE + 1,
        "axes.labelsize": BASE_FONT_SIZE,
        "xtick.labelsize": MIN_FONT_SIZE,
        "ytick.labelsize": MIN_FONT_SIZE,
        "legend.fontsize": MIN_FONT_SIZE,
        "figure.autolayout": False,
    }
)

STYLE = {
    "market": "#1f5c99",
    "climatology": "#b0b0b0",
    "persistence": "#d98c2b",
    "c3s": "#7a4fa3",
    "accent": "#b03030",
}

# --- vector export (LaTeX build and reveal.js slides) ------------------------
# Every figure is additionally written as SVG (primary vector format) and PDF
# (LaTeX-friendly fallback). The committed PNG artefacts must stay byte
# identical, so these options are applied through ``matplotlib.rc_context``
# only around the vector savefig calls and never alter the PNG path.
VECTOR_FORMATS = ("svg", "pdf")
SVG_FONTTYPE = "none"  # keep SVG text as text (editable in LaTeX / slides)
PDF_FONTTYPE = 42  # embed TrueType fonts instead of Type 3 bitmaps
SVG_HASH_SALT = "course-eco-service"  # fixed element ids -> byte-identical SVGs


def save_figure(fig: Any, name: str) -> None:
    """Write ``figures/<name>.png`` plus the vector variants.

    The PNG is written first, with exactly the same arguments as before, so
    its bytes stay identical to the committed artefacts. The vector formats
    are written afterwards and are best effort: a missing backend only
    produces a warning, never a crash.
    """
    fig.savefig(FIGURES / f"{name}.png", dpi=FIG_DPI)
    for fmt in VECTOR_FORMATS:
        path = FIGURES / f"{name}.{fmt}"
        overrides = {}
        metadata = None
        if fmt == "svg":
            overrides["svg.fonttype"] = SVG_FONTTYPE
            overrides["svg.hashsalt"] = SVG_HASH_SALT
            # omit the embedded creation date so reruns are byte-identical
            metadata = {"Date": None}
        elif fmt == "pdf":
            overrides["pdf.fonttype"] = PDF_FONTTYPE
            # omit the creation/modification dates so reruns are byte-identical
            metadata = {"CreationDate": None, "ModDate": None}
        try:
            with matplotlib.rc_context(overrides):
                # write text formats through a handle with LF newlines so the
                # artefacts stay byte-identical to the committed ones on
                # Windows (matplotlib opens SVG files in text mode)
                if fmt == "svg":
                    # matplotlib writes SVG as bytes; decode and write the text
                    # with LF newlines so the bytes match the committed
                    # artefacts on Windows (a text-mode savefig would emit CRLF)
                    buffer = io.BytesIO()
                    fig.savefig(buffer, format="svg", metadata=metadata)
                    path.write_text(
                        buffer.getvalue().decode("utf-8"), encoding="utf-8", newline="\n"
                    )
                else:
                    fig.savefig(path, metadata=metadata)
        except Exception as exc:  # pragma: no cover - depends on matplotlib build
            warnings.warn(
                f"skipping {fmt} export for {name}: {exc}",
                RuntimeWarning,
                stacklevel=2,
            )
            if path.exists():
                path.unlink()


def read_csv(name: str) -> list[dict[str, str]]:
    path = PROCESSED / name
    with path.open(encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def read_json(name: str) -> dict[str, Any]:
    return json.loads((PROCESSED / name).read_text(encoding="utf-8"))


def to_float(value: Any) -> float | None:
    if value in (None, ""):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def month_order(labels: list[str]) -> list[str]:
    """Sort month labels such as 'April 2024' chronologically."""
    months = [
        "January", "February", "March", "April", "May", "June",
        "July", "August", "September", "October", "November", "December",
    ]

    def key(label: str) -> tuple[int, int]:
        parts = label.split()
        if len(parts) != 2:
            return (0, 0)
        return (int(parts[1]), months.index(parts[0]) + 1 if parts[0] in months else 0)

    return sorted(labels, key=key)


def short_month(label: str) -> str:
    """Compact month label such as '24-04' for dense axes."""
    parts = label.split()
    if len(parts) != 2:
        return label
    return f"{parts[1][2:]}-{months_short_index(parts[0]):02d}"


def months_short_index(name: str) -> int:
    months = [
        "January", "February", "March", "April", "May", "June",
        "July", "August", "September", "October", "November", "December",
    ]
    return months.index(name) + 1 if name in months else 0


def thin_month_labels(months: list[str], step: int = 2) -> list[str]:
    """Label every `step`-th month so dense axes stay readable."""
    labels = [short_month(month) for month in months]
    return [label if index % step == 0 else "" for index, label in enumerate(labels)]


def figure1(panel: list[dict[str, str]], scores: list[dict[str, str]]) -> None:
    """Ladder bounds over time, one ladder's price path and the overround."""
    fig, axes = plt.subplots(1, 3, figsize=(3 * PANEL_WIDTH, PANEL_HEIGHT))

    by_month: dict[str, list[dict[str, str]]] = {}
    for row in panel:
        by_month.setdefault(row["month"], []).append(row)
    months = month_order(list(by_month))

    ax = axes[0]
    for month in months:
        legs = sorted(
            by_month[month],
            key=lambda row: to_float(row["lower"]) if row["lower"] else -99,
        )
        lowers = [to_float(leg["lower"]) for leg in legs]
        uppers = [to_float(leg["upper"]) for leg in legs]
        labels = [leg["leg_label"] for leg in legs]
        x = [months.index(month)] * len(legs)
        ax.plot(x, uppers, "o", color=STYLE["market"], markersize=3, alpha=0.6)
        ax.plot(x, lowers, "o", color=STYLE["market"], markersize=3, alpha=0.6)
    ax.set_title("Ladder bounds shift from month to month")
    ax.set_xlabel("settled month")
    ax.set_ylabel("temperature anomaly (degC, 1951-1980 base)")
    ax.set_xticks(range(len(months)))
    ax.set_xticklabels(thin_month_labels(months, 3), rotation=90)

    ax = axes[1]
    reference_month = months[-2] if len(months) > 1 else months[0]
    from course_eco_service.analysis import datasets  # noqa: PLC0415

    snapshot = datasets.latest_snapshot("temperature")
    frame = datasets.price_frame(snapshot)
    subset = frame[frame["event_title"].str.startswith(reference_month)]
    for label, group in subset.groupby("leg_label"):
        ax.plot(group["t"], group["price"], marker="o", markersize=2, label=label)
    ax.set_title(f"Leg prices of the {reference_month} ladder")
    ax.set_xlabel("date")
    ax.set_ylabel("price")
    ax.legend(fontsize=MIN_FONT_SIZE, ncol=2)
    ax.tick_params(axis="x", rotation=30)

    ax = axes[2]
    values = [
        (row["month"], to_float(row["overround"]))
        for row in scores
        if to_float(row["overround"]) is not None
    ]
    ordered = month_order([month for month, _ in values])
    lookup = dict(values)
    ax.bar(
        range(len(ordered)),
        [lookup[month] for month in ordered],
        color=STYLE["market"],
        alpha=0.8,
    )
    ax.axhline(0, color="black", linewidth=0.8)
    ax.set_title("Overround before settlement")
    ax.set_xlabel("settled month")
    ax.set_ylabel("sum of leg prices - 1")
    ax.set_xticks(range(len(ordered)))
    ax.set_xticklabels(thin_month_labels(ordered, 3), rotation=90)

    fig.tight_layout()
    save_figure(fig, "fig1_ladder_structure")
    plt.close(fig)


def figure2(scores: list[dict[str, str]], persistence: list[dict[str, str]], c3s: list[dict[str, str]]) -> None:
    """Implied distribution against the realised bucket, and Brier by arm."""
    fig, axes = plt.subplots(1, 2, figsize=(2 * PANEL_WIDTH, PANEL_HEIGHT))

    ax = axes[0]
    months = month_order([row["month"] for row in scores])
    lookup = {row["month"]: to_float(row["implied_prob_on_realised"]) for row in scores}
    hits = {row["month"]: row["vintage_conflict"] for row in scores}
    plotted = [month for month in months if lookup.get(month) is not None]
    values = [lookup[month] for month in plotted]
    colours = [STYLE["accent"] if hits[month] == "True" else STYLE["market"] for month in plotted]
    ax.bar(range(len(plotted)), values, color=colours, alpha=0.85)
    ax.axhline(0, color="black", linewidth=0.8)
    ax.axhline(sum(values) / len(values), color="black", linestyle="--", linewidth=1,
               label=f"mean = {sum(values) / len(values):.3f}")
    ax.set_ylim(0, 1)
    ax.set_title("Probability mass on the realised bucket")
    ax.set_xlabel("settled month")
    ax.set_ylabel("implied probability")
    ax.set_xticks(range(len(plotted)))
    ax.set_xticklabels(thin_month_labels(plotted, 3), rotation=90)
    ax.legend(fontsize=MIN_FONT_SIZE)

    ax = axes[1]
    arms = {
        "market": [to_float(row["market_brier"]) for row in scores],
        "climatology": [to_float(row["climatology_brier"]) for row in scores],
        "persistence": [to_float(row["persistence_brier"]) for row in persistence],
        "c3s": [to_float(row["c3s_brier"]) for row in c3s],
    }
    arms = {name: [value for value in values if value is not None] for name, values in arms.items()}
    arms = {name: values for name, values in arms.items() if values}
    boxplot = ax.boxplot(
        [arms[name] for name in arms],
        tick_labels=list(arms),
        showmeans=True,
        patch_artist=True,
        boxprops={"facecolor": "white"},
    )
    for patch, name in zip(boxplot["boxes"], arms):
        patch.set_edgecolor(STYLE.get(name, "black"))
    ax.set_yscale("log")
    ax.set_title("Multiclass Brier by arm (lower is better)")
    ax.set_ylabel("Brier score (log scale)")
    ax.tick_params(axis="x", rotation=20)

    fig.tight_layout()
    save_figure(fig, "fig2_calibration")
    plt.close(fig)


def figure3(tests: dict[str, Any], scores: list[dict[str, str]]) -> None:
    """Average implied CDF against the benchmarks, plus the power table."""
    fig, axes = plt.subplots(
        1, 2, figsize=(2.5 * PANEL_WIDTH, PANEL_HEIGHT), gridspec_kw={"width_ratios": [1.0, 1.5]}
    )

    ax = axes[0]
    months = month_order([row["month"] for row in scores])
    # Average implied distribution per calendar month from the panel.
    panel = read_csv("ladder_panel.csv")
    climatology_reference = json.loads(
        (REFERENCE / "c3s_climatology.json").read_text(encoding="utf-8")
    )
    implied_by_month: dict[int, list[float]] = {}
    for row in scores:
        value = to_float(row["implied_prob_on_realised"])
        if value is None:
            continue
        month_name = row["month"].split()[0]
        implied_by_month.setdefault(
            [
                "January", "February", "March", "April", "May", "June",
                "July", "August", "September", "October", "November", "December",
            ].index(month_name) + 1,
            [],
        ).append(value)
    monthly_means = [
        (month, sum(values) / len(values)) for month, values in sorted(implied_by_month.items())
    ]
    ax.bar(
        range(len(monthly_means)),
        [value for _, value in monthly_means],
        color=STYLE["market"],
        alpha=0.85,
    )
    ax.set_xticks(range(len(monthly_means)))
    ax.set_xticklabels([str(month) for month, _ in monthly_means])
    ax.set_title("Mean probability on the realised bucket")
    ax.set_xlabel("calendar month")
    ax.set_ylabel("mean implied probability")

    ax = axes[1]
    power = tests["power_table"]
    probabilities = sorted({row["probability"] for row in power})
    deltas = sorted({row["delta"] for row in power})
    matrix = np.zeros((len(probabilities), len(deltas)))
    for row in power:
        i = probabilities.index(row["probability"])
        j = deltas.index(row["delta"])
        matrix[i, j] = row["n_required"]
    image = ax.imshow(matrix, cmap="viridis_r", aspect="auto")
    ax.set_xticks(range(len(deltas)))
    ax.set_xticklabels([f"{delta:.0%}" for delta in deltas])
    ax.set_yticks(range(len(probabilities)))
    ax.set_yticklabels([f"{value:.0%}" for value in probabilities])
    ax.set_xlabel("probability shift to detect")
    ax.set_ylabel("leg probability")
    ax.set_title("Months required (30 available)")
    largest = float(matrix.max()) if matrix.size else 1.0
    for i in range(len(probabilities)):
        for j in range(len(deltas)):
            # Light cells need dark text, dark cells light text.
            colour = "black" if matrix[i, j] < 0.55 * largest else "white"
            ax.text(j, i, f"{int(matrix[i, j])}", ha="center", va="center", color=colour,
                    fontsize=MIN_FONT_SIZE)
    fig.colorbar(image, ax=ax, label="months required")

    fig.tight_layout()
    save_figure(fig, "fig3_power")
    plt.close(fig)


def figure4(chain: list[dict[str, str]]) -> None:
    """Present value per month against the no-market baseline, and the shift."""
    fig, axes = plt.subplots(1, 2, figsize=(2 * PANEL_WIDTH, PANEL_HEIGHT))

    ax = axes[0]
    months = month_order([row["month"] for row in chain])
    lookup = {row["month"]: row for row in chain}
    positions: list[int] = []
    npv: list[float] = []
    no_market: list[float] = []
    shifts: list[float] = []
    for index, month in enumerate(months):
        row = lookup[month]
        values = [
            to_float(row["npv_risk_neutral"]),
            to_float(row["npv_no_market"]),
            to_float(row["implied_mean_anomaly_shift"]),
        ]
        if any(value is None for value in values):
            continue
        positions.append(index)
        npv.append(values[0])  # type: ignore[arg-type]
        no_market.append(values[1])  # type: ignore[arg-type]
        shifts.append(values[2])  # type: ignore[arg-type]
    ax.plot(positions, npv, color=STYLE["market"], marker="o", markersize=3,
            label="market-implied scenario")
    ax.plot(positions, no_market, color=STYLE["accent"], linestyle="--", linewidth=1,
            label="no market information")
    ax.set_title("Service-flow NPV by settled month")
    ax.set_xlabel("settled month")
    ax.set_ylabel("NPV (USD)")
    ax.set_xticks(range(len(months)))
    ax.set_xticklabels(thin_month_labels(months, 3), rotation=90)
    ax.legend(fontsize=MIN_FONT_SIZE)

    ax = axes[1]
    ax.scatter(shifts, npv, color=STYLE["market"], s=18)
    ax.set_xlabel("implied mean anomaly shift (degC)")
    ax.set_ylabel("risk-neutral NPV (USD)")
    ax.set_title("NPV against the implied anomaly shift")

    fig.tight_layout()
    save_figure(fig, "fig4_value")
    plt.close(fig)


def figure5(summary: dict[str, Any]) -> None:
    """Single-factor variance decomposition of the value interval."""
    shares = summary.get("mean_variance_shares", {})
    labels = ["market belief", "sink response (beta)", "carbon price"]
    values = [shares.get("market_belief"), shares.get("beta_regression"), shares.get("carbon_price")]
    values = [value if value is not None else 0.0 for value in values]
    fig, ax = plt.subplots(figsize=(7.5, 3.8))
    bars = ax.bar(labels, values, color=[STYLE["market"], STYLE["persistence"], STYLE["accent"]])
    for bar, value in zip(bars, values):
        ax.text(bar.get_x() + bar.get_width() / 2, value + 0.02, f"{value:.1%}", ha="center", fontsize=9)
    ax.set_ylabel("share of the value variance")
    ax.set_ylim(0, 1.1)
    ax.set_title("Where the uncertainty of the service value comes from")
    fig.tight_layout()
    save_figure(fig, "fig5_variance")
    plt.close(fig)


def write_tables(
    panel: list[dict[str, str]],
    scores: list[dict[str, str]],
    tests: dict[str, Any],
    sensitivity: list[dict[str, str]],
    chain: list[dict[str, str]],
) -> None:
    """Table 1 (monthly), table 2 (calibration and power) and table 3 (value)."""
    TABLES.mkdir(parents=True, exist_ok=True)

    table1 = []
    for row in sorted(scores, key=lambda r: month_order([r["month"]]).index(r["month"])):
        table1.append(
            {
                "month": row["month"],
                "legs": row["legs"],
                "implied_prob_on_realised": row["implied_prob_on_realised"],
                "top_bucket_equals_realised": row["implied_top_bucket"] == row["realised_bucket_settled"],
                "market_brier": row["market_brier"],
                "climatology_brier": row["climatology_brier"],
                "gistemp_current (degC)": row["gistemp_current"],
                "vintage_conflict": row["vintage_conflict"],
            }
        )
    _write_csv_and_md(TABLES / "table1_monthly.csv", table1, "Table 1: monthly ladder results")

    table2 = [
        {"quantity": "months scored", "value": tests["months_scored"]},
        {"quantity": "mean Brier, market", "value": tests.get("mean_market_brier", "")},
        {"quantity": "mean Brier, climatology", "value": tests.get("mean_climatology_brier", "")},
        {"quantity": "Brier difference vs climatology", "value": tests["brier_market_vs_climatology"]["mean_difference"]},
        {"quantity": "95% CI low", "value": tests["brier_market_vs_climatology"]["ci_low"]},
        {"quantity": "95% CI high", "value": tests["brier_market_vs_climatology"]["ci_high"]},
        {"quantity": "sign-flip p-value", "value": tests["brier_market_vs_climatology"]["p_value"]},
        {"quantity": "top-bucket hits", "value": tests["top_bucket_accuracy"]["hits"]},
    ]
    _write_csv_and_md(TABLES / "table2_calibration.csv", table2, "Table 2: calibration results")

    power_rows = [
        {
            "leg probability": row["probability"],
            "probability shift": row["delta"],
            "Brier shift": row["brier_shift"],
            "months required": row["n_required"],
            "detectable with 30 months": row["detectable_with_n30"],
        }
        for row in tests["power_table"]
    ]
    _write_csv_and_md(TABLES / "table2b_power.csv", power_rows, "Table 2b: power table")

    sensitivity_rows = [
        {
            "configuration": row["configuration"],
            "months scored": row["months_scored"],
            "mean Brier": row["mean_brier"],
            "top-bucket hits": row["top_bucket_hits"],
            "Brier difference vs climatology": row["brier_difference_vs_climatology"],
            "sign-flip p-value": row["sign_flip_p"],
        }
        for row in sensitivity
    ]
    _write_csv_and_md(TABLES / "table2c_sensitivity.csv", sensitivity_rows, "Table 2c: preprocessing sensitivity")

    table3 = [
        {
            "month": row["month"],
            "implied anomaly shift (degC)": row["implied_mean_anomaly_shift"],
            "NPV risk-neutral (USD)": row["npv_risk_neutral"],
            "NPV no market (USD)": row["npv_no_market"],
            "increment NPV risk-neutral (USD)": row["npv_increment_risk_neutral"],
            "increment NPV certainty equivalent (USD)": row["npv_increment_certainty_equivalent"],
            "variance share: market belief": row["variance_share_market_belief"],
            "variance share: beta": row["variance_share_beta"],
            "variance share: carbon price": row["variance_share_carbon_price"],
        }
        for row in chain
    ]
    _write_csv_and_md(TABLES / "table3_value.csv", table3, "Table 3: present value of the service flow")


def _format_cell(header: str, value: Any) -> str:
    """Render one cell, with USD amounts scaled to 10^12 to avoid bare numbers."""
    text = str(value)
    if "usd" in header.lower() and text:
        try:
            number = float(text)
        except ValueError:
            return text
        return f"{number / 1e12:.3f}×10¹²"
    return text


def _write_csv_and_md(path: Path, rows: list[dict[str, Any]], title: str) -> None:
    if not rows:
        return
    headers = list(rows[0].keys())
    rendered = [{header: _format_cell(header, row.get(header, "")) for header in headers} for row in rows]
    with path.with_suffix(".csv").open("w", newline="", encoding="utf-8") as handle:
        # LF line endings keep the table bytes identical to the committed
        # artefacts (the csv module would otherwise emit CRLF)
        writer = csv.DictWriter(handle, fieldnames=headers, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    lines = [f"# {title}", ""]
    if any("usd" in header.lower() for header in headers):
        lines.append("USD amounts are shown in units of 10^12 USD; the CSV files carry the raw values.")
        lines.append("")
    lines.append("| " + " | ".join(headers) + " |")
    lines.append("| " + " | ".join("---" for _ in headers) + " |")
    for row in rendered:
        lines.append("| " + " | ".join(str(row.get(header, "")) for header in headers) + " |")
    path.with_suffix(".md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    FIGURES.mkdir(parents=True, exist_ok=True)
    TABLES.mkdir(parents=True, exist_ok=True)

    panel = read_csv("ladder_panel.csv")
    scores = read_csv("implied_scores.csv")
    persistence = read_csv("persistence_scores.csv")
    c3s = read_csv("c3s_scores.csv")
    chain = read_csv("carbon_chain.csv")
    tests = read_json("calibration_tests.json")
    sensitivity = read_csv("sensitivity_matrix.csv")
    chain_summary = read_json("carbon_chain_summary.json")

    figure1(panel, scores)
    figure2(scores, persistence, c3s)
    figure3(tests, scores)
    figure4(chain)
    figure5(chain_summary)
    write_tables(panel, scores, tests, sensitivity, chain)

    print("figures:", sorted(path.name for path in FIGURES.glob("*.png")))
    print("vector figures:", sorted(path.name for path in FIGURES.glob("*.svg")))
    print("pdf figures:", sorted(path.name for path in FIGURES.glob("*.pdf")))
    print("tables:", sorted(path.name for path in TABLES.glob("*.md")))


if __name__ == "__main__":
    main()


