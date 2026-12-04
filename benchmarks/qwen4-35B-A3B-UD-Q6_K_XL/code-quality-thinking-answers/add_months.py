def add_months(y, m, d, n):
    """Return (year, month, day) n calendar months after (y, m, d).

    n may be negative. If the target month has fewer days than d,
    the day is clamped to the last day of that month.
    """
    # Convert to a 0-based absolute month index so year rollover is automatic.
    total = y * 12 + (m - 1) + n
    ny, nm = divmod(total, 12)   # floor division handles negatives correctly
    nm += 1                      # back to 1-based month

    # Length of the target month.
    if nm == 2:
        leap = (ny % 4 == 0 and (ny % 100 != 0 or ny % 400 == 0))
        last = 29 if leap else 28
    elif nm in (4, 6, 9, 11):
        last = 30
    else:
        last = 31

    return (ny, nm, min(d, last))
