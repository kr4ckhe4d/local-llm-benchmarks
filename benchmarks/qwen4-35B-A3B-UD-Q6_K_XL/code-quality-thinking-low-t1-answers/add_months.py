import calendar


def add_months(y, m, d, n):
    """
    Return (year, month, day) that is `n` calendar months after (y, m, d).

    `n` may be negative. If the resulting month has fewer days than `d`,
    the day is clamped to the last day of the target month.

    >>> add_months(2023, 1, 31, 1)
    (2023, 2, 28)
    >>> add_months(2024, 1, 31, 1)
    (2024, 2, 29)
    >>> add_months(2023, 3, 31, -1)
    (2023, 2, 28)
    >>> add_months(2023, 1, 15, -14)
    (2021, 11, 15)
    """
    total_months = y * 12 + (m - 1) + n
    year, month0 = divmod(total_months, 12)   # floor division handles negatives
    month = month0 + 1
    day = min(d, calendar.monthrange(year, month)[1])
    return (year, month, day)
