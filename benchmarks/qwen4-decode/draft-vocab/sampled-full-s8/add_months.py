def add_months(y, m, d, n):
    """Return a (year, month, day) tuple n calendar months after the given date.
    
    If the day does not exist in the target month, it is clamped to the last day
    of that month. Handles year rollover in both directions.
    """
    # Calculate total months
    total_months = y * 12 + (m - 1) + n
    # Get new year and month (1-indexed)
    new_year = total_months // 12
    new_month = (total_months % 12) + 1
    
    # Handle negative total_months correctly
    if total_months < 0:
        new_year = (total_months - 11) // 12
        new_month = (total_months % 12) + 1
    
    # Determine the last day of the target month
    def days_in_month(year, month):
        if month in (1, 3, 5, 7, 8, 10, 12):
            return 31
        elif month in (4, 6, 9, 11):
            return 30
        elif month == 2:
            # Leap year check
            if (year % 4 == 0 and year % 100 != 0) or (year % 400 == 0):
                return 29
            else:
                return 28
    
    last_day = days_in_month(new_year, new_month)
    new_day = min(d, last_day)
    
    return (new_year, new_month, new_day)
