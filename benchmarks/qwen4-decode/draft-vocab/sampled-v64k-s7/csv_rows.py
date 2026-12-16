def csv_rows(text):
    """
    Parse RFC 4180 CSV text and return a list of rows, each a list of string fields.
    Matches csv.reader(io.StringIO(text)) behavior.
    """
    rows = []
    current_row = []
    current_field = []
    in_quotes = False
    i = 0
    n = len(text)
    
    while i < n:
        char = text[i]
        
        if in_quotes:
            if char == '"':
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
                # Any character inside quotes is literal
                current_field.append(char)
                i += 1
                continue
        else:
            if char == '"':
                # Start of quoted field (only valid at start of field)
                in_quotes = True
                i += 1
                continue
            elif char == ',':
                # End of field
                current_row.append(''.join(current_field))
                current_field = []
                i += 1
                continue
            elif char == '\r':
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
                    # Standalone CR
                    current_row.append(''.join(current_field))
                    current_field = []
                    rows.append(current_row)
                    current_row = []
                    i += 1
                    continue
            elif char == '\n':
                # LF
                current_row.append(''.join(current_field))
                current_field = []
                rows.append(current_row)
                current_row = []
                i += 1
                continue
            else:
                # Regular character
                current_field.append(char)
                i += 1
                continue
    
    # After loop, if we have any remaining field or row
    if current_field or current_row:
        current_row.append(''.join(current_field))
        rows.append(current_row)
    
    return rows
