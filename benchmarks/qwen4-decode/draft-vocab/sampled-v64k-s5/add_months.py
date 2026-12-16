import calendar

def add_months(y, m, d, n):
    # Convert to zero-indexed month for easier arithmetic
    total_months = y * 12 + (m - 1) + n
    new_year = total_months // 12
    new_month = (total_months % 12) + 1
    
    # Handle negative modulo in Python (it already works correctly, but let's be safe)
    # In Python, -1 % 12 = 11, so this is fine
    
    # Clamp the day to the last day of the new month
    last_day = calendar.monthrange(new_year, new_month)[1]
    new_day = min(d, last_day)
    
    return (new_year, new_month, new_day)
