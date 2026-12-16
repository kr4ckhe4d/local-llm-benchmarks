def add_months(y, m, d, n):
    """Return a (year, month, day) tuple n calendar months after the given date.
    
    If the day does not exist in the target month, it is clamped to the last day
    of that month. Handles year rollover in both directions.
    """
    # Calculate total months
    total_months = y * 12 + (m - 1) + n
    
    # Calculate new year and month
    new_year = total_months // 12
    new_month = total_months % 12 + 1
    
    # Handle negative total_months correctly
    if total_months < 0:
        # Python's floor division and modulo handle negatives, but let's verify
        # For example, total_months = -1: new_year = -1 // 12 = -1, new_month = -1 % 12 + 1 = 11 + 1 = 12
        # That gives year -1, month 12, which is correct (Dec of year -1)
        # But we need to be careful. Let's use a different approach.
        pass
    
    # Actually, let's recalculate more carefully
    # total_months = y * 12 + (m - 1) + n
    # We want new_year and new_month such that:
    # new_year * 12 + (new_month - 1) == total_months
    # and 1 <= new_month <= 12
    
    # Using floor division:
    new_year = total_months // 12
    new_month = (total_months % 12) + 1
    
    # For negative total_months, Python's % gives non-negative result when divisor is positive
    # e.g., -1 % 12 = 11, so new_month = 12, new_year = -1 // 12 = -1. Correct.
    # e.g., -12 % 12 = 0, so new_month = 1, new_year = -12 // 12 = -1. Correct (Jan of year -1).
    
    # Now clamp the day
    # Get the last day of the target month
    import calendar
    last_day = calendar.monthrange(new_year, new_month)[1]
    new_day = min(d, last_day)
    
    return (new_year, new_month, new_day)
