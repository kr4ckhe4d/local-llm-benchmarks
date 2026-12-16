def add_months(y, m, d, n):
    # Normalize month to 1-12
    # Calculate total months from year 0
    total_months = y * 12 + (m - 1) + n
    # Handle negative total_months correctly
    new_y = total_months // 12
    new_m = total_months % 12 + 1
    # But for negative numbers, Python's // and % work correctly (floor division)
    # e.g., -1 // 12 = -1, -1 % 12 = 11, so new_y = -1, new_m = 12
    # That's correct: month 12 of year -1 (which is year 0, month 12)
    
    # Clamp day to last day of new month
    # Determine days in new_m of new_y
    # Leap year check
    def is_leap(year):
        return (year % 4 == 0 and year % 100 != 0) or (year % 400 == 0)
    
    days_in_month = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    max_day = days_in_month[new_m - 1]
    if new_m == 2 and is_leap(new_y):
        max_day = 29
    
    new_d = min(d, max_day)
    
    return (new_y, new_m, new_d)
