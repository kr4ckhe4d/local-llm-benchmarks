def add_months(y, m, d, n):
    # Combine year and month into a single month index
    total_months = y * 12 + (m - 1) + n
    new_y = total_months // 12
    new_m = total_months % 12 + 1
    
    # Handle negative modulo correctly
    if new_m == 0:
        new_m = 12
        new_y -= 1
    
    # Determine the last day of the new month
    if new_m in (1, 3, 5, 7, 8, 10, 12):
        last_day = 31
    elif new_m in (4, 6, 9, 11):
        last_day = 30
    else:  # February
        if (new_y % 4 == 0 and new_y % 100 != 0) or (new_y % 400 == 0):
            last_day = 29
        else:
            last_day = 28
    
    # Clamp the day to the last day of the month
    new_d = min(d, last_day)
    
    return (new_y, new_m, new_d)
