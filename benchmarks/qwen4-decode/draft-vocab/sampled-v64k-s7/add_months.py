def add_months(y, m, d, n):
    """Return a (year, month, day) tuple n calendar months after the given date.
    
    If the day does not exist in the target month, it is clamped to the last day
    of that month. Handles year rollover in both directions.
    """
    import calendar
    
    # Calculate total months from year 0
    total_months = y * 12 + (m - 1) + n
    
    # Calculate new year and month
    new_year = total_months // 12
    new_month = (total_months % 12) + 1
    
    # Handle negative modulo correctly (Python's % already handles this for positive divisor)
    # But let's be explicit: if total_months is negative, // and % work correctly in Python
    
    # Get the last day of the new month
    last_day = calendar.monthrange(new_year, new_month)[1]
    
    # Clamp the day
    new_day = min(d, last_day)
    
    return (new_year, new_month, new_day)
