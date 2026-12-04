def csv_rows(text):
    """Parse RFC 4180 CSV text into a list of rows of string fields.

    Equivalent to ``list(csv.reader(io.StringIO(text)))`` for the default
    dialect: ',' separator, '"' quote character, doubled quotes as an
    escaped quote, and CR, LF or CRLF record separators.
    """
    rows = []
    row = []        # fields completed in the current record
    field = []      # characters of the field currently being read
    in_quotes = False
    i, n = 0, len(text)

    while i < n:
        ch = text[i]

        if in_quotes:
            if ch == '"':
                if text[i + 1:i + 2] == '"':   # "" -> one literal quote
                    field.append('"')
                    i += 2
                else:                          # closing quote
                    in_quotes = False
                    i += 1
            else:
                # commas, CR and LF are just data inside a quoted field
                field.append(ch)
                i += 1
            continue

        if ch == '"' and not field:            # quote opens a field
            in_quotes = True
            i += 1
        elif ch == ',':
            row.append(''.join(field))
            field = []
            i += 1
        elif ch == '\r' or ch == '\n':
            row.append(''.join(field))
            rows.append(row)
            row, field = [], []
            i += 1
            if ch == '\r' and text[i:i + 1] == '\n':   # swallow CRLF
                i += 1
        else:
            field.append(ch)
            i += 1

    if field or row:                           # unterminated final record
        rows.append(row + [''.join(field)])

    return rows
