def add_months(y, m, d, n):
    """
    Add n calendar months to the given date (y, m, d).
    n may be negative.
    If the resulting day does not exist in the target month,
    it is clamped to the last day of that month.
    Returns a (year, month, day) tuple.
    """
    import calendar

    # Convert to zero-based month for easier arithmetic
    # Total months since year 0
    total_months = y * 12 + (m - 1) + n

    # Handle negative total_months correctly
    # We want floor division behavior for year and month
    if total_months >= 0:
        new_year = total_months // 12
        new_month = total_months % 12 + 1
    else:
        # For negative, we need to be careful
        # e.g., total_months = -1 should be year 0, month 12
        # Using floor division: -1 // 12 = -1, -1 % 12 = 11 -> month 12
        new_year = total_months // 12
        new_month = total_months % 12 + 1

    # Get the last day of the new month
    last_day = calendar.monthrange(new_year, new_month)[1]

    # Clamp the day
    new_day = min(d, last_day)

    return (new_year, new_month, new_day)
