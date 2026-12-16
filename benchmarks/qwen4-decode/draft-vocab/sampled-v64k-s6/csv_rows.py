def csv_rows(text):
    """
    Parse RFC 4180 CSV text and return a list of rows, each a list of string fields.
    Matches the behavior of csv.reader(io.StringIO(text)) without importing csv.
    Handles:
    - Quoted fields containing commas and newlines
    - Doubled quotes as escaped quotes
    - CRLF or LF line endings
    """
    if text is None:
        return []
    
    # Normalize line endings: treat CRLF, CR, and LF all as line separators
    # But we need to be careful: within quoted fields, newlines are part of the field.
    # So we parse character by character.
    
    rows = []
    current_row = []
    current_field = []
    in_quotes = False
    i = 0
    n = len(text)
    
    while i < n:
        ch = text[i]
        
        if in_quotes:
            if ch == '"':
                # Check if next char is also a quote (escaped quote)
                if i + 1 < n and text[i + 1] == '"':
                    current_field.append('"')
                    i += 2
                    continue
                else:
                    # End of quoted field
                    in_quotes = False
                    i += 1
                    continue
            else:
                # Any character inside quotes is part of the field
                current_field.append(ch)
                i += 1
                continue
        else:
            if ch == '"':
                # Start of quoted field
                in_quotes = True
                i += 1
                continue
            elif ch == ',':
                # End of field
                current_row.append(''.join(current_field))
                current_field = []
                i += 1
                continue
            elif ch == '\r':
                # Handle CRLF or CR
                if i + 1 < n and text[i + 1] == '\n':
                    # CRLF
                    current_row.append(''.join(current_field))
                    current_field = []
                    rows.append(current_row)
                    current_row = []
                    i += 2
                    continue
                else:
                    # Lone CR
                    current_row.append(''.join(current_field))
                    current_field = []
                    rows.append(current_row)
                    current_row = []
                    i += 1
                    continue
            elif ch == '\n':
                # LF
                current_row.append(''.join(current_field))
                current_field = []
                rows.append(current_row)
                current_row = []
                i += 1
                continue
            else:
                current_field.append(ch)
                i += 1
                continue
    
    # After the loop, if there's any content in current_field or current_row
    # We need to handle the case where the text doesn't end with a newline
    if current_field or current_row:
        current_row.append(''.join(current_field))
        rows.append(current_row)
    
    return rows
