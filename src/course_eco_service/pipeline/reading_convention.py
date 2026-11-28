"""Reading conventions for the temperature ladder's price vector.

The main case reads the price vector once, at the contract's ``endDate``.
That single choice hides a substantive question: *when* was the GISTEMP
value for the target month already public?  A price vector read after the
publication can contain the settlement echo (the market already knows which
bracket won), so a reading window has to be declared, not implied.

Three conventions are defined here, one per rung of the reading-window
declaration (ticket 14):

``pre_publication``
    The last trade that happened *before* the GISTEMP value for the target
    month could have been public, capped at the contract's ``endDate`` (a
    post-settlement quote is not a market state a forecaster could have
    read).  The publication instant is never observed directly; the
    pipeline uses the repository's release proxy -- the first snapshot of
    the GISTEMP file that carries the value
    (``data/first_release/gistemp_first_release.csv``).  The proxy is
    *late* relative to the true publication (quantified in
    ``research/gistemp-release-proxy-bias.md``), so this reading is *not*
    a guarantee of echo-freeness: it is the most recent admissible
    pre-release price and therefore an upper bound on the information the
    market could have had at the end date.

``at_end_date``
    The last trade at or before the contract's ``endDate``.  This is the
    main case and the default everywhere; its behaviour is unchanged.

``post_publication``
    The last trade at or before the release proxy, i.e. after the value
    could have been public.  It contains the settlement echo (and, once the
    contract has settled, the settlement prices themselves) and must only
    ever be reported as an *echo upper bound*.  Every artefact produced
    with this convention carries the ``echo_upper_bound`` marker.

The conventions are pure functions of three inputs -- the convention, the
contract's ``endDate`` and the release proxy -- so they can be selected by
a caller (CLI flag or Python call) without touching the estimator, the
scoring or the ground truth.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import Enum
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
DEFAULT_RELEASE_PROXY_CSV = REPO / "data" / "first_release" / "gistemp_first_release.csv"

#: The release proxy is the *first appearance* of a month's value in the
#: archived GISTEMP snapshots.  One second of slack keeps a trade that
#: happened exactly at the proxy instant out of the pre-publication read.
PRE_PUBLICATION_SLACK = timedelta(seconds=1)


class ReadingConvention(str, Enum):
    """The three admissible reading windows for a price vector."""

    PRE_PUBLICATION = "pre_publication"
    AT_END_DATE = "at_end_date"
    POST_PUBLICATION = "post_publication"

    @property
    def is_echo_upper_bound(self) -> bool:
        """Whether readings under this convention may only be reported as an echo ceiling."""
        return self is ReadingConvention.POST_PUBLICATION


@dataclass(frozen=True)
class ReleaseProxy:
    """The pipeline's proxy for the moment a month's GISTEMP value became public.

    ``first_appearance`` is the timestamp of the earliest archived GISTEMP
    snapshot that carries the month's value.  It is a *late* proxy for the
    official publication moment (the archive captures the file after GISS
    has updated it), so ``first_appearance`` is an upper bound on the
    publication instant, not the publication instant itself.

    ``rule_date`` is the *declared approximation* of the official
    publication date used when no official date is available: GISS
    publishes the monthly update on the 8th of the following month
    (00:00 UTC).  It is an approximation and is never used as a fact.
    """

    month_key: str
    year: int
    month: int
    first_appearance: datetime
    rule_date: datetime


def conventional_release_date(year: int, month: int) -> datetime:
    """Declared approximation of the GISTEMP publication date for a month.

    The monthly GISTEMP update is published on the 8th of the following
    month; this is the *regular release rule*, used only as a stated
    approximation of the official date.
    """
    year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    return datetime(year, month, 8, tzinfo=timezone.utc)


def rule_date_at(year: int, month: int, hour: int) -> datetime:
    """The regular release rule evaluated at a given hour of the 8th."""
    year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    return datetime(year, month, 8, hour, tzinfo=timezone.utc)


def parse_month_key(month_key: str) -> tuple[int, int] | None:
    """Parse a ``YYYY-M`` or ``YYYY-MM`` month key into ``(year, month)``."""
    parts = month_key.strip().split("-")
    if len(parts) != 2:
        return None
    try:
        return int(parts[0]), int(parts[1])
    except ValueError:
        return None


def load_release_proxies(
    path: Path | str = DEFAULT_RELEASE_PROXY_CSV,
) -> dict[tuple[int, int], ReleaseProxy]:
    """Read the release proxies from the first-release table.

    The table has one row per month whose value was ever observed in the
    archived GISTEMP snapshots; months that are still unpublished have no
    proxy and are simply absent from the mapping.  The mapping is keyed by
    ``(year, month)`` so that the unpadded month keys in the table
    (``2024-4``) and the padded ones (``2024-04``) cannot be confused.
    """
    path = Path(path)
    proxies: dict[tuple[int, int], ReleaseProxy] = {}
    if not path.exists():
        return proxies
    with path.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            month_key = (row.get("month_key") or "").strip()
            stamp = (row.get("first_release_snapshot") or "").strip()
            if not month_key or not stamp:
                continue
            try:
                first_appearance = datetime.strptime(stamp, "%Y%m%d%H%M%S").replace(
                    tzinfo=timezone.utc
                )
            except ValueError:
                continue
            parsed = parse_month_key(month_key)
            if parsed is None:
                continue
            proxies[parsed] = ReleaseProxy(
                month_key=month_key,
                year=parsed[0],
                month=parsed[1],
                first_appearance=first_appearance,
                rule_date=conventional_release_date(*parsed),
            )
    return proxies


def cutoff_for(
    convention: ReadingConvention,
    end_date: datetime | None,
    release: ReleaseProxy | None,
) -> float | None:
    """The unix cutoff at which the price vector is read.

    Returns ``None`` when the convention cannot be applied (no release
    proxy for the pre/post readings, no end date for the end-date
    reading).  ``None`` means "this month has no reading", not "read the
    last price seen": callers skip the month.
    """
    if convention is ReadingConvention.AT_END_DATE:
        return end_date.timestamp() if end_date is not None else None
    if release is None:
        return None
    if convention is ReadingConvention.POST_PUBLICATION:
        return release.first_appearance.timestamp()
    # pre_publication: the last trade strictly before the publication
    # proxy, but never after the contract has closed (post-settlement
    # quotes are not a market state a forecaster could have read).
    before = release.first_appearance - PRE_PUBLICATION_SLACK
    if end_date is not None and end_date < before:
        return end_date.timestamp()
    return before.timestamp()


def window_offset_days(
    end_date: datetime | None,
    release: ReleaseProxy | None,
) -> float | None:
    """Days between the contract's end date and the GISTEMP release proxy.

    Negative values mean the contract ended *before* the release proxy, so
    the end-date reading cannot contain the settlement echo.  The value is
    measured against the *proxy* (first appearance in the archived
    snapshots), whose lateness is quantified in
    ``research/gistemp-release-proxy-bias.md``.
    """
    if end_date is None or release is None:
        return None
    return round((end_date - release.first_appearance).total_seconds() / 86400.0, 2)
