"""Contract-time helpers for the disaster ladder families.

Two ladders in this study are settled on a *calendar* boundary rather than on
a fixed instant: the monthly precipitation ladders settle on the last day of
the contract month in the **city's local time**, and the weekly earthquake
count ladders settle on the last day of the window in **US Eastern time**.
Both contracts also carry an ``endDate`` that may sit later than the event
window (the city ladders for 2026-09/10/11 were settled eight days late).

Everything the analysis layer needs to turn a contract into a local month, a
local month end and a UTC cutoff is collected here, so the two new family
modules do not each re-implement time-zone arithmetic.

Standard library only: ``zoneinfo`` needs a tzdata installation that is not
guaranteed on the analysis machines, so the US and EU daylight-saving rules
are written out explicitly.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

MONTH_NAMES = {
    "january": 1,
    "february": 2,
    "march": 3,
    "april": 4,
    "may": 5,
    "june": 6,
    "july": 7,
    "august": 8,
    "september": 9,
    "october": 10,
    "november": 11,
    "december": 12,
}


def _nth_weekday(year: int, month: int, weekday: int, n: int) -> datetime:
    """The n-th ``weekday`` (Monday=0) of a month as an aware UTC instant.

    ``n=-1`` means the last such weekday in the month.
    """
    first = datetime(year, month, 1, tzinfo=timezone.utc)
    offset = (weekday - first.weekday()) % 7
    day = 1 + offset + 7 * (n - 1 if n > 0 else 0)
    if n < 0:
        day = 1 + offset
        while day + 7 <= _days_in_month(year, month):
            day += 7
    return datetime(year, month, day, tzinfo=timezone.utc)


def _days_in_month(year: int, month: int) -> int:
    if month == 12:
        return 31
    return (datetime(year, month + 1, 1) - timedelta(days=1)).day


def _as_utc(moment: datetime) -> datetime:
    """Naive instants are treated as UTC (the analysis stores naive local times)."""
    if moment.tzinfo is None:
        return moment.replace(tzinfo=timezone.utc)
    return moment


def _us_is_dst(moment: datetime) -> bool:
    """Whether US daylight saving is in force at a UTC instant.

    Daylight saving runs from the second Sunday of March (07:00 UTC) to the
    first Sunday of November (06:00 UTC).
    """
    moment = _as_utc(moment)
    start = _nth_weekday(moment.year, 3, 6, 2) + timedelta(hours=7)
    end = _nth_weekday(moment.year, 11, 6, 1) + timedelta(hours=6)
    return start <= moment < end


def _eu_is_dst(moment: datetime) -> bool:
    """Whether European daylight saving is in force at a UTC instant."""
    moment = _as_utc(moment)
    start = _nth_weekday(moment.year, 3, 6, -1) + timedelta(hours=1)
    end = _nth_weekday(moment.year, 10, 6, -1) + timedelta(hours=1)
    return start <= moment < end


def city_offset_hours(city: str, moment: datetime) -> int:
    """UTC offset in hours of a settlement city at a UTC instant."""
    city = city.lower()
    moment = _as_utc(moment)
    if city in {"new york", "nyc"}:
        return -4 if _us_is_dst(moment) else -5
    if city == "seattle":
        return -7 if _us_is_dst(moment) else -8
    if city == "london":
        return 1 if _eu_is_dst(moment) else 0
    if city in {"hong kong", "hongkong"}:
        return 8
    if city == "seoul":
        return 9
    # The city daily high-temperature ladders (path J) settle in ten more
    # cities: four US eastern, three central, one mountain, one pacific,
    # one European and Seoul. They use the same rules as the cities above.
    if city in {"atlanta", "miami"}:
        return -4 if _us_is_dst(moment) else -5
    if city in {"chicago", "dallas", "houston"}:
        return -5 if _us_is_dst(moment) else -6
    if city == "denver":
        return -6 if _us_is_dst(moment) else -7
    if city in {"los angeles", "los-angeles"}:
        return -7 if _us_is_dst(moment) else -8
    if city == "paris":
        return 2 if _eu_is_dst(moment) else 1
    raise ValueError(f"unknown settlement city: {city}")


def local_day_start_utc(city: str, day: date) -> datetime:
    """The UTC instant at which the local calendar day ``day`` starts in ``city``.

    The city daily high-temperature ladders (path J) are read at two points:
    the local open of the observation day and the contract's own end date.
    The first one needs the local day boundary, so it is derived here from the
    same city offsets the rest of the analysis layer uses.

    The offset is the one in force at the local midnight itself, so a day that
    contains a daylight-saving switch is resolved by a second pass.
    """
    naive = datetime(day.year, day.month, day.day, tzinfo=timezone.utc)
    offset = city_offset_hours(city, naive)
    for _ in range(2):
        candidate = naive - timedelta(hours=offset)
        offset_at_candidate = city_offset_hours(city, candidate)
        if offset_at_candidate == offset:
            break
        offset = offset_at_candidate
    return naive - timedelta(hours=offset)


def local_date(moment: datetime, city: str) -> datetime:
    """The local calendar date of a UTC instant (naive datetime)."""
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return (moment + timedelta(hours=city_offset_hours(city, moment))).replace(tzinfo=None)


def month_end_utc(year: int, month: int, city: str) -> datetime:
    """The UTC instant of the last second of a local calendar month."""
    days = _days_in_month(year, month)
    local_end = datetime(year, month, days, 23, 59, 59)
    offset = city_offset_hours(city, local_end.replace(tzinfo=timezone.utc))
    return (local_end - timedelta(hours=offset)).replace(tzinfo=timezone.utc)


def named_month(text: str) -> int | None:
    """Month number from a month name such as ``'November'``."""
    return MONTH_NAMES.get(text.strip().lower())


def resolve_contract_month(
    named: int,
    created: datetime | None,
    ended: datetime | None,
    city: str,
) -> tuple[int, int, str]:
    """Resolve the contract's calendar month (year, month) and how it was found.

    The month name comes from the contract title; the year has to be
    recovered from dates that mean different things in different contracts:

    * the creation date is before or inside the contract month;
    * ``endDate`` is either the end of the contract month or, for the
      contracts settled late, a date in the following month.

    The two candidate rules are applied in that order and the source of the
    answer is reported so a disagreement is visible in the output.
    """
    if created is not None:
        local = local_date(created, city)
        year = local.year if local.month <= named else local.year + 1
        source = "creation_date"
    elif ended is not None:
        year = ended.year
        source = "end_date"
    else:
        raise ValueError("a contract needs a creation or an end date")

    if ended is not None:
        expected_next = (named % 12) + 1
        if ended.month == expected_next:
            year = ended.year if named < 12 else ended.year - 1
            source = "end_date_next_month"
        elif ended.month == named:
            year = ended.year
            source = "end_date_same_month"
    return year, named, source
