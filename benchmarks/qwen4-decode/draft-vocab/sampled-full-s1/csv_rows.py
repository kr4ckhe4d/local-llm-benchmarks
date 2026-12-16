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
                # Already skipped comma in unquoted case, but in quoted case we didn't skip it
                # Wait, in quoted case, after closing quote, the next char should be comma or line ending
                # Let me re-examine: in the quoted branch, after the closing quote, i points to the char after the quote
                # So if it's a comma, we need to skip it and continue to next field
                if text[i] == ',':
                    i += 1  # skip comma, continue to next field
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
                    # Shouldn't happen in valid CSV, but break anyway
                    break
            else:
                # text[i] is \r or \n, already handled in unquoted branch
                break
        
        rows.append(row)
        
        # After finishing a row, if we're at end of input, stop
        if i >= n:
            break
        # If the last character was a newline, we've already consumed it
        # But what if there's a trailing newline? csv.reader doesn't produce an extra empty row for a single trailing newline
        # However, if there are multiple trailing newlines, each empty line produces a row
        # Let's check: csv.reader(io.StringIO("a,b\n")) gives [['a','b']]
        # csv.reader(io.StringIO("a,b\n\n")) gives [['a','b'], ['']]
        # So after consuming the newline that ends a row, if the next char is also a newline, that's an empty row
        
        # Actually, let me reconsider. The loop above breaks when it encounters a line ending.
        # After the inner while loop, we're at the position after the line ending (or at end).
        # If we broke due to a line ending, i points to the char after the line ending.
        # If i < n, we continue to parse the next row.
        # But if the text ends with a single newline, after parsing the last row, i == n, so we break.
        # If text ends with two newlines, after parsing the last non-empty row, i points to the second newline.
        # Then we enter the outer while loop again, and parse an empty row.
        
        # Wait, there's a subtle issue. Let me trace through "a,b\n":
        # i=0, parse row:
        #   field1: unquoted, read 'a', hit ',', i=1, skip comma, i=2
        #   field2: unquoted, read 'b', hit '\n', i=3, skip newline, i=4
        #   i=4 == n, break inner loop
        #   row = ['a','b'], append to rows
        #   i=4 == n, break outer loop
        # Result: [['a','b']] ✓
        
        # "a,b\n\n":
        # i=0, parse row:
        #   field1: 'a', comma, i=2
        #   field2: 'b', '\n', i=4
        #   i=4 < n, text[4] = '\n'
        #   In the post-field check: text[i] is '\n', so i=5, break inner loop
        #   row = ['a','b'], append
        #   i=5 == n, break outer loop
        # Result: [['a','b']] but expected [['a','b'], ['']]
        
        # Hmm, that's wrong. Let me re-examine.
        
        # I think the issue is that after parsing a field and encountering a line ending, we break the inner loop.
        # But we need to handle the case where there are more rows after.
        
        # Let me restructure. The problem is that after the inner while loop, we've consumed the line ending.
        # If i < n, there's more to parse. But in the "a,b\n\n" case, after the first row, i=4, text[4]='\n'.
        # We should NOT consume that second newline as part of the first row.
        
        # I think the issue is in how I'm handling the line ending after a quoted field.
        # Let me re-trace "a,b\n\n":
        # i=0
        # Outer loop: i=0 < 4
        #   row = []
        #   Inner loop:
        #     i=0, text[0]='a' (not quote)
        #     Unquoted: read 'a', i=1, text[1]=',' so i=2, break
        #     row=['a']
        #     i=2 < 4, text[2]='b' (not comma, not \r, not \n)
        #     Wait, after the unquoted field, we check: text[i] is 'b'? No, i=2, text[2]='b'
        #     That's wrong. After reading 'a' and the comma, i should be 2, and text[2]='b'.
        #     But in my code, after the unquoted field, I check if text[i] is comma, \r, or \n.
        #     text[2]='b', so we go to else: break. That's wrong!
        
        # I see the bug. After parsing an unquoted field, if the field ended because of a comma, I already skipped the comma (i += 1). So i points to the start of the next field.
        # But then I check text[i] again, which is the start of the next field, not a delimiter.
        
        # Let me fix the logic. After parsing a field:
        # - If the field was unquoted and ended with a comma, i already points past the comma. We should continue to the next field.
        # - If the field was unquoted and ended with a line ending, i already points past the line ending. We should break.
        # - If the field was quoted, i points to the char after the closing quote. If it's a comma, skip it and continue. If it's a line ending, skip it and break.
        
        # Let me rewrite more carefully.
        
    return rows


def csv_rows(text):
    rows = []
    if not text:
        return rows
    
    i = 0
    n = len(text)
    
    while i < n:
        row = []
        while True:
            if i >= n:
                break
            
            if text[i] == '"':
                # Quoted field
                i += 1
                field = []
                while i < n:
                    if text[i] == '"':
                        if i + 1 < n and text[i + 1] == '"':
                            field.append('"')
                            i += 2
                        else:
                            i += 1
                            break
                    else:
                        field.append(text[i])
                        i += 1
                row.append(''.join(field))
            else:
                # Unquoted field
                field = []
                while i < n:
                    c = text[i]
                    if c == ',' or c == '\r' or c == '\n':
                        break
                    field.append(c)
                    i += 1
                row.append(''.join(field))
            
            # After parsing a field, determine what's next
            if i >= n:
                break
            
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
                # Shouldn't happen, but break
                break
        
        rows.append(row)
    
    # Handle trailing newline: csv.reader doesn't add an extra empty row for a single trailing newline
    # But our logic above: if text ends with \n, after the last row, i == n, so no extra row.
    # If text ends with \n\n, after the last non-empty row, i points to the second \n.
    # Then the outer loop continues, and we parse an empty row.
    # Let's verify: "a,b\n\n"
    # i=0: parse 'a' (unquoted, stops at comma at i=1), i=2, skip comma, i=2
    # i=2: parse 'b' (unquoted, stops at \n at i=3), i=4, skip \n, i=4
    # row=['a','b'], i=4
    # i=4 < 5? n=5 ("a,b\n\n" has 5 chars: a, ,, b, \n, \n)
    # Wait, "a,b\n\n" is 5 characters: index 0='a', 1=',', 2='b', 3='\n', 4='\n'
    # So n=5.
    # After first row: i=4 (after skipping the first \n at i=3, i becomes 4)
    # i=4 < 5, so outer loop continues
    # i=4: text[4]='\n', not quote
    # Unquoted field: read until comma, \r, or \n. text[4]='\n', so field is empty, i stays 4? No:
    #   c = text[4] = '\n', which is in the break condition, so field=[], i=4
    #   row.append('')
    #   i=4 < 5, text[4]='\n', so i=5, break
    #   row=[''], append to rows
    #   i=5 == n, break outer loop
    # Result: [['a','b'], ['']] ✓
    
    return rows
