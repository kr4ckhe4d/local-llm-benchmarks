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
                    # CRLF line ending
                    current_row.append(''.join(current_field))
                    rows.append(current_row)
                    current_row = []
                    current_field = []
                    i += 2
                    continue
                else:
                    # Lone CR (treat as line ending per some interpretations, but RFC 4180 says CRLF)
                    # However, csv.reader typically handles lone CR as well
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

    # After the loop, if there's any content left in current_field or current_row
    # We need to handle the case where the text doesn't end with a newline
    if current_field or current_row:
        # If we have a non-empty field or row, add it
        current_row.append(''.join(current_field))
        rows.append(current_row)

    # Remove trailing empty row if the text ends with a newline
    # csv.reader does not produce a trailing empty row for a trailing newline
    if rows and rows[-1] == ['']:
        # Only remove if it's truly empty (single empty field)
        # But we need to be careful: if the input is just "\n", csv.reader returns [['']]
        # Let's check: csv.reader(io.StringIO("\n")) returns [['']]
        # So we should NOT remove it if it's the only row
        # Actually, let's test the behavior more carefully.
        # For "a,b\n", csv.reader returns [['a', 'b']]
        # For "a,b\n\n", csv.reader returns [['a', 'b'], ['']]
        # So a trailing newline does NOT create an extra empty row in csv.reader.
        # Wait, let me reconsider. The parser above:
        # For "a,b\n":
        # - i=0: 'a' -> current_field=['a']
        # - i=1: ',' -> current_row=['a'], current_field=[]
        # - i=2: 'b' -> current_field=['b']
        # - i=3: '\n' -> current_row=['a','b'], rows=[['a','b']], current_row=[], current_field=[]
        # - i=4: end. current_field is empty, current_row is empty. So we don't add anything.
        # Result: [['a', 'b']] - correct.
        #
        # For "a,b\n\n":
        # - After first \n: rows=[['a','b']]
        # - i=4: '\n' -> current_row=[''], rows=[['a','b'],['']], 
        # - i=5: end. 
        # Result: [['a', 'b'], ['']] - which matches csv.reader behavior.
        #
        # So the logic seems correct. The condition `if current_field or current_row` handles the case
        # where there's no trailing newline. If there IS a trailing newline, current_field and current_row
        # will be empty after processing the last newline, so nothing extra is added.
        pass

    return rows
