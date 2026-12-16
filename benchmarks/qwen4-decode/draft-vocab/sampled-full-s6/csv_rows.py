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
                else:
                    # End of quoted field
                    in_quotes = False
                    i += 1
            else:
                current_field.append(ch)
                i += 1
        else:
            if ch == '"':
                # Start of quoted field (only valid at start of field)
                in_quotes = True
                i += 1
            elif ch == ',':
                # End of field, not in quotes
                current_row.append(''.join(current_field))
                current_field = []
                i += 1
            elif ch == '\r':
                # Handle CRLF or CR
                if i + 1 < n and text[i + 1] == '\n':
                    # CRLF
                    current_row.append(''.join(current_field))
                    current_field = []
                    rows.append(current_row)
                    current_row = []
                    i += 2
                else:
                    # Standalone CR
                    current_row.append(''.join(current_field))
                    current_field = []
                    rows.append(current_row)
                    current_row = []
                    i += 1
            elif ch == '\n':
                # LF
                current_row.append(''.join(current_field))
                current_field = []
                rows.append(current_row)
                current_row = []
                i += 1
            else:
                current_field.append(ch)
                i += 1
    
    # Handle the last field/row if there's any remaining content
    # We need to decide: if current_field has content or if we've seen at least one character after the last delimiter
    # csv.reader behavior: if the text ends with a newline, the last empty row is not included.
    # If there's content in current_field or current_row has fields, we add it.
    
    # Check if we have any pending field
    if current_field or current_row:
        current_row.append(''.join(current_field))
        rows.append(current_row)
    elif current_row == [] and current_field == []:
        # Nothing left
        pass
    
    return rows
