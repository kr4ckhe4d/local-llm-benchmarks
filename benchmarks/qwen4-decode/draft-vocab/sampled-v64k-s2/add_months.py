def add_months(y, m, d, n):
    """
    Return a (year, month, day) tuple representing the date n calendar months
    after the given date (y, m, d). n may be negative.
    
    If the resulting day does not exist in the target month, it is clamped
    to the last day of that month.
    """
    # Convert to a zero-based month index for easier arithmetic
    # Total months since year 0, month 1
    total_months = (y - 1) * 12 + (m - 1) + n
    new_year = total_months // 12 + 1
    new_month = total_months % 12 + 1
    
    # Determine the last day of the new month
    if new_month in (1, 3, 5, 7, 8, 10, 12):
        last_day = 31
    elif new_month in (4, 6, 9, 11):
        last_day = 30
    else:  # February
        if (new_year % 4 == 0 and new_year % 100 != 0) or (new_year % 400 == 0):
            last_day = 29
        else:
            last_day = 28
    
    # Clamp the day to the last day of the month if necessary
    new_day = min(d, last_day)
    
    return (new_year, new_month, new_day)
