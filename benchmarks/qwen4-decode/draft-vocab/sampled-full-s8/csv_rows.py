def csv_rows(text):
    rows = []
    row = []
    field = []
    in_quotes = False
    i = 0
    n = len(text)
    
    while i < n:
        char = text[i]
        
        if in_quotes:
            if char == '"':
                if i + 1 < n and text[i + 1] == '"':
                    field.append('"')
                    i += 2
                    continue
                else:
                    in_quotes = False
                    i += 1
                    continue
            else:
                field.append(char)
                i += 1
                continue
        else:
            if char == '"':
                if not field:
                    in_quotes = True
                    i += 1
                    continue
                else:
                    # A quote that is not at the start of a field is treated as a literal
                    field.append(char)
                    i += 1
                    continue
            elif char == ',':
                row.append(''.join(field))
                field = []
                i += 1
                continue
            elif char == '\r':
                if i + 1 < n and text[i + 1] == '\n':
                    row.append(''.join(field))
                    field = []
                    rows.append(row)
                    row = []
                    i += 2
                    continue
                else:
                    row.append(''.join(field))
                    field = []
                    rows.append(row)
                    row = []
                    i += 1
                    continue
            elif char == '\n':
                row.append(''.join(field))
                field = []
                rows.append(row)
                row = []
                i += 1
                continue
            else:
                field.append(char)
                i += 1
                continue
    
    # Handle the last field/row if text doesn't end with a newline
    if field or row:
        row.append(''.join(field))
        rows.append(row)
    
    return rows
