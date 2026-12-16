def csv_rows(text):
    rows = []
    row = []
    field = []
    i = 0
    n = len(text)
    
    while i < n:
        c = text[i]
        if c == '"':
            # Start of quoted field
            i += 1
            while i < n:
                c = text[i]
                if c == '"':
                    if i + 1 < n and text[i + 1] == '"':
                        # Escaped quote
                        field.append('"')
                        i += 2
                    else:
                        # End of quoted field
                        i += 1
                        break
                else:
                    field.append(c)
                    i += 1
            # After closing quote, expect comma or line ending
            if i < n and text[i] == ',':
                row.append(''.join(field))
                field = []
                i += 1
            elif i < n and text[i] == '\r' and i + 1 < n and text[i + 1] == '\n':
                row.append(''.join(field))
                field = []
                rows.append(row)
                row = []
                i += 2
            elif i < n and text[i] == '\n':
                row.append(''.join(field))
                field = []
                rows.append(row)
                row = []
                i += 1
            else:
                # End of input or unexpected character
                row.append(''.join(field))
                field = []
                if i < n:
                    # Shouldn't happen in well-formed CSV, but handle gracefully
                    pass
        elif c == ',':
            row.append(''.join(field))
            field = []
            i += 1
        elif c == '\r' and i + 1 < n and text[i + 1] == '\n':
            row.append(''.join(field))
            field = []
            rows.append(row)
            row = []
            i += 2
        elif c == '\n':
            row.append(''.join(field))
            field = []
            rows.append(row)
            row = []
            i += 1
        else:
            field.append(c)
            i += 1
    
    # Handle last field/row if not empty
    if field or row:
        row.append(''.join(field))
        rows.append(row)
    
    return rows
