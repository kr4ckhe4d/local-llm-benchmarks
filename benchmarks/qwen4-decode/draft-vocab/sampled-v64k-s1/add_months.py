import calendar

def add_months(y, m, d, n):
    """
    Add n months to the date (y, m, d), clamping the day to the last day
    of the resulting month if necessary. n can be negative.
    Returns a (year, month, day) tuple.
    """
    # Convert to zero-based month for easier arithmetic
    total_months = y * 12 + (m - 1) + n
    new_year = total_months // 12
    new_month = total_months % 12 + 1
    
    # Handle negative modulo correctly (Python's % already handles this for positive divisors)
    # But let's be safe:
    if new_month < 1:
        new_month += 12
        new_year -= 1
    
    # Get the last day of the new month
    last_day = calendar.monthrange(new_year, new_month)[1]
    new_day = min(d, last_day)
    
    return (new_year, new_month, new_day)
