def csv_rows(text):
    rows = []
    if not text:
        return rows
    
    i = 0
    n = len(text)
    row = []
    field = []
    in_quotes = False
    
    while i < n:
        c = text[i]
        
        if in_quotes:
            if c == '"':
                if i + 1 < n and text[i + 1] == '"':
                    field.append('"')
                    i += 2
                else:
                    in_quotes = False
                    i += 1
            else:
                field.append(c)
                i += 1
        else:
            if c == '"':
                in_quotes = True
                i += 1
            elif c == ',':
                row.append(''.join(field))
                field = []
                i += 1
            elif c == '\r':
                if i + 1 < n and text[i + 1] == '\n':
                    i += 2
                else:
                    i += 1
                row.append(''.join(field))
                field = []
                rows.append(row)
                row = []
            elif c == '\n':
                i += 1
                row.append(''.join(field))
                field = []
                rows.append(row)
                row = []
            else:
                field.append(c)
                i += 1
    
    # Handle last field/row if text doesn't end with newline
    if field or row:
        row.append(''.join(field))
        rows.append(row)
    
    return rows
