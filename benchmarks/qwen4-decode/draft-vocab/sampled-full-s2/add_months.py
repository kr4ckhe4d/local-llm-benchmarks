def add_months(y, m, d, n):
    """
    Return a (year, month, day) tuple n calendar months after the given date.
    If the day does not exist in the target month, it is clamped to the last
    day of that month.
    """
    import calendar

    # Normalize the date to a zero-based month index
    total_months = y * 12 + (m - 1) + n
    new_year = total_months // 12
    new_month = total_months % 12 + 1

    # Get the last day of the target month
    last_day = calendar.monthrange(new_year, new_month)[1]

    # Clamp the day
    new_day = min(d, last_day)

    return (new_year, new_month, new_day)
