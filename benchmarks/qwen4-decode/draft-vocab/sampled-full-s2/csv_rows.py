def csv_rows(text):
    """
    Parse RFC 4180 CSV text and return a list of rows, each a list of string fields.
    Matches the behavior of csv.reader(io.StringIO(text)) without importing csv.
    """
    if not text:
        return []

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
                # Any character inside quotes is part of the field
                current_field.append(char)
                i += 1
                continue
        else:
            if char == '"':
                # Start of quoted field
                in_quotes = True
                i += 1
                continue
            elif char == ',':
                # End of field, start new field
                current_row.append(''.join(current_field))
                current_field = []
                i += 1
                continue
            elif char == '\r':
                # Check for CRLF
                if i + 1 < n and text[i + 1] == '\n':
                    # End of row
                    current_row.append(''.join(current_field))
                    rows.append(current_row)
                    current_row = []
                    current_field = []
                    i += 2
                    continue
                else:
                    # Lone CR, treat as line ending
                    current_row.append(''.join(current_field))
                    rows.append(current_row)
                    current_row = []
                    current_field = []
                    i += 1
                    continue
            elif char == '\n':
                # LF line ending
                current_row.append(''.join(current_field))
                rows.append(current_row)
                current_row = []
                current_field = []
                i += 1
                continue
            else:
                # Regular character
                current_field.append(char)
                i += 1
                continue

    # After loop, check if there's a remaining field
    # If we have any content in current_field or current_row is non-empty, or we ended with a field
    # We need to handle the case where the last row doesn't end with a newline
    if current_field or current_row:
        current_row.append(''.join(current_field))
        rows.append(current_row)

    return rows
