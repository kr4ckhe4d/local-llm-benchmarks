def csv_rows(text):
    # RFC 4180 CSV parser equivalent to csv.reader(io.StringIO(text)).
    text = text.replace('\r\n', '\n')  # universal newlines, like StringIO's reader

    rows, row, field = [], [], []
    state = 'start'      # start | unquoted | quoted | quotesee
    i, n = 0, len(text)

    while i < n:
        c = text[i]

        if state == 'start':
            if c == '"':
                state = 'quoted'
                i += 1
            elif c == ',':
                row.append('')
                i += 1
            elif c == '\n':
                row.append('')
                rows.append(row)
                row, field = [], []
                i += 1
            else:
                state, field = 'unquoted', [c]
                i += 1

        elif state == 'unquoted':
            if c == '"':
                state = 'quotesee'      # possible escaped quote
                i += 1
            elif c == ',':
                row.append(''.join(field))
                field = []
                i += 1
            elif c == '\n':
                row.append(''.join(field))
                rows.append(row)
                field, row = [], []
                i += 1
            else:
                field.append(c)
                i += 1

        elif state == 'quoted':
            if c == '"':
                state = 'quotesee'
                i += 1
            elif c == '\n':
                field.append(c)         # newlines inside quotes are data
                i += 1
            else:
                field.append(c)
                i += 1

        else:  # 'quotesee': right after a closing quote
            if c == '"':                # "" -> literal quote
                field.append('"')
                state = 'quoted'
                i += 1
            elif c == ',':
                row.append(''.join(field))
                field, state = [], 'start'
                i += 1
            elif c == '\n':
                row.append(''.join(field))
                rows.append(row)
                field, state, row = [], 'start', []
                i += 1
            elif c == ' ':              # non-strict: skip junk after quote
                i += 1
            else:
                state = 'unquoted'      # append it literally (non-strict)

    if state != 'start':                # trailing unterminated record
        if state == 'quotesee':
            row.append(''.join(field))
        elif state == 'unquoted':
            row.append(''.join(field))
        elif state == 'quoted':
            row.append(''.join(field))  # missing closing quote: take the rest
        rows.append(row)

    return rows
