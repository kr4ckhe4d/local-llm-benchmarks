def csv_rows(text):
    rows = []
    if not text:
        return rows
    
    i = 0
    n = len(text)
    
    while i < n:
        row = []
        # Skip empty lines (but be careful: a single \r or \n might be a line with no fields)
        # Actually, RFC 4180 says each record is on a separate line. Empty line = empty record?
        # csv.reader treats a trailing newline as no extra row, but an empty line in the middle as a row with one empty field?
        # Let's match csv.reader behavior: csv.reader(io.StringIO("a,b\n\nc,d")) gives [['a','b'], [''], ['c','d']]
        # So an empty line produces a row with one empty string.
        
        # Parse one row
        while True:
            if i >= n:
                # End of input
                break
            
            if text[i] == '"':
                # Quoted field
                i += 1  # skip opening quote
                field = []
                while i < n:
                    if text[i] == '"':
                        if i + 1 < n and text[i + 1] == '"':
                            # Doubled quote
                            field.append('"')
                            i += 2
                        else:
                            # Closing quote
                            i += 1  # skip closing quote
                            break
                    else:
                        field.append(text[i])
                        i += 1
                row.append(''.join(field))
            else:
                # Unquoted field
                field = []
                while i < n:
                    if text[i] == ',':
                        i += 1  # skip comma
                        break
                    elif text[i] == '\r':
                        if i + 1 < n and text[i + 1] == '\n':
                            i += 2  # skip CRLF
                        else:
                            i += 1  # skip LF (or lone CR)
                        break
                    elif text[i] == '\n':
                        i += 1  # skip LF
                        break
                    else:
                        field.append(text[i])
                        i += 1
                row.append(''.join(field))
            
            # After parsing a field, check if we're at end of row
            if i >= n:
                break
            if text[i] == ',':
                # Already skipped in unquoted case; in quoted case, we need to check
                # Actually, in the quoted case above, we don't skip the comma after the closing quote
                # Let me re-examine: in the quoted field parsing, after the closing quote, i points to the char after the quote
                # So if that char is a comma, we need to handle it
                # But wait, in my loop structure, after appending the field, I check if i >= n or if text[i] is a delimiter
                # For unquoted, I already skipped the comma or newline
                # For quoted, I didn't skip anything after the closing quote
                # So I need to check: if text[i] == ',', skip it and continue to next field
                # If text[i] is \r or \n, we're done with this row
                # If text[i] is something else, it's malformed but we'll handle it
                if text[i] == ',':
                    i += 1
                    continue
                elif text[i] == '\r':
                    if i + 1 < n and text[i + 1] == '\n':
                        i += 2
                    else:
                        i += 1
                    break
                elif text[i] == '\n':
                    i += 1
                    break
                else:
                    # Shouldn't happen in well-formed CSV, but continue
                    continue
            elif text[i] == '\r':
                if i + 1 < n and text[i + 1] == '\n':
                    i += 2
                else:
                    i += 1
                break
            elif text[i] == '\n':
                i += 1
                break
            else:
                # Unexpected character, continue
                continue
        
        rows.append(row)
        
        # After finishing a row, check if we should continue
        # If we broke out because of end of input, we're done
        # But we need to be careful: if the last row didn't end with a newline, we still add it
        # The while i < n loop will exit naturally
        
        # However, there's a subtlety: if the text ends with a newline, we might have an empty last row
        # csv.reader(io.StringIO("a,b\n")) gives [['a','b']] - no empty row
        # csv.reader(io.StringIO("a,b\n\n")) gives [['a','b'], ['']]
        # So a trailing single newline doesn't create an empty row, but a trailing empty line does
        # My current logic: after parsing a row that ended with \n or \r\n, i points to the next char
        # If i >= n, the outer while exits
        # If i < n, we parse another row
        # For "a,b\n": after parsing row ['a','b'], i points to end, outer while exits. Good.
        # For "a,b\n\n": after first row, i points to the second \n. Outer while continues, parses a row with one empty field. Good.
    
    return rows
