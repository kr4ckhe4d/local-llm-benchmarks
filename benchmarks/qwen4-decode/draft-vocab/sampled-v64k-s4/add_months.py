def add_months(y, m, d, n):
    """
    Return a (year, month, day) tuple that is n calendar months after the given date.
    n may be negative. If the day does not exist in the target month, it is clamped
    to the last day of that month.
    """
    import calendar

    # Convert to a zero-based month index for easier arithmetic
    # Total months since year 0
    total_months = y * 12 + (m - 1)
    total_months += n

    # Compute new year and month
    new_year = total_months // 12
    new_month = (total_months % 12) + 1

    # Handle negative total_months correctly
    if total_months < 0:
        new_year = (total_months - 11) // 12
        new_month = (total_months % 12) + 1

    # Get the last day of the new month
    last_day = calendar.monthrange(new_year, new_month)[1]

    # Clamp the day
    new_day = min(d, last_day)

    return (new_year, new_month, new_day)
