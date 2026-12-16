def csv_rows(text):
    rows = []
    i = 0
    n = len(text)
    while i < n:
        row = []
        while True:
            # Parse a single field
            if i < n and text[i] == '"':
                # Quoted field
                i += 1  # skip opening quote
                field = []
                while i < n:
                    if text[i] == '"':
                        if i + 1 < n and text[i + 1] == '"':
                            # Doubled quote -> literal quote
                            field.append('"')
                            i += 2
                        else:
                            # Closing quote
                            i += 1
                            break
                    else:
                        field.append(text[i])
                        i += 1
                row.append(''.join(field))
            else:
                # Unquoted field
                field = []
                while i < n and text[i] != ',' and text[i] != '\r' and text[i] != '\n':
                    field.append(text[i])
                    i += 1
                row.append(''.join(field))
            
            # After the field, check for delimiter or end of line
            if i < n and text[i] == ',':
                i += 1  # skip comma, continue to next field
                continue
            elif i < n and text[i] == '\r':
                if i + 1 < n and text[i + 1] == '\n':
                    i += 2  # skip CRLF
                else:
                    i += 1  # skip lone CR
                break
            elif i < n and text[i] == '\n':
                i += 1  # skip LF
                break
            else:
                # End of input
                break
        
        rows.append(row)
        
        # If we're at the end of input, break
        if i >= n:
            break
    
    return rows
