def add_months(y, m, d, n):
    """Return (year, month, day) that is `n` calendar months after (y, m, d).

    `n` may be negative (past months). If the target month is too short for
    `d`, the day is clamped to the last valid day of that month
    (e.g. (2023, 1, 31) + 1 -> (2023, 2, 28); (2024, 1, 31) + 1 -> (2024, 2, 29)).
    """
    if not 1 <= m <= 12:
        raise ValueError("month must be in 1..12")
    if not 1 <= d <= 31:
        raise ValueError("day must be in 1..31")

    # Total months since year 0; floor division handles negative n correctly.
    total = y * 12 + (m - 1) + n
    ny, nm = divmod(total, 12)
    nm += 1

    if nm in (1, 3, 5, 7, 8, 10, 12):
        last = 31
    elif nm in (4, 6, 9, 11):
        last = 30
    elif (ny % 4 == 0 and ny % 100 != 0) or ny % 400 == 0:
        last = 29
    else:
        last = 28

    return (ny, nm, min(d, last))
