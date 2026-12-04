def add_months(y, m, d, n):
    """Return (year, month, day) n calendar months after (y, m, d).

    If the target month has fewer days than d, the day is clamped
    to the last valid day of that month.  n may be negative.
    """
    total = (y * 12 + (m - 1)) + n
    new_y, new_m = divmod(total, 12)
    new_m += 1  # divmod gives 0-11, we want 1-12

    # Determine the last day of the target month
    if new_m in (1, 3, 5, 7, 8, 10, 12):
        max_day = 31
    elif new_m in (4, 6, 9, 11):
        max_day = 30
    else:  # February
        if (new_y % 4 == 0 and new_y % 100 != 0) or new_y % 400 == 0:
            max_day = 29
        else:
            max_day = 28

    new_d = min(d, max_day)
    return (new_y, new_m, new_d)
