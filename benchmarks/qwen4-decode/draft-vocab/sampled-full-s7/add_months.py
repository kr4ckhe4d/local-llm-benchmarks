def add_months(y, m, d, n):
    """Return a (year, month, day) tuple n calendar months after the given date.
    
    If the day does not exist in the target month, it is clamped to the last day
    of that month. Handles year rollover in both directions.
    """
    import calendar
    
    # Calculate total months from year 0
    total_months = y * 12 + (m - 1) + n
    
    # Get new year and month
    new_y = total_months // 12
    new_m = total_months % 12 + 1
    
    # Handle negative year correctly
    if new_m == 0:
        new_y -= 1
        new_m = 12
    
    # Get the last day of the new month
    last_day = calendar.monthrange(new_y, new_m)[1]
    
    # Clamp the day
    new_d = min(d, last_day)
    
    return (new_y, new_m, new_d)
