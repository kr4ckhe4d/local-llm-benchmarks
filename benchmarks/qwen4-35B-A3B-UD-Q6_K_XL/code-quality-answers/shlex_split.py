def shlex_split(s):
    tokens = []
    current = []
    in_token = False
    i = 0
    n = len(s)

    while i < n:
        c = s[i]

        # Whitespace outside quotes: end current token
        if c in (' ', '\t', '\n', '\r'):
            if in_token:
                tokens.append(''.join(current))
                current = []
                in_token = False
            i += 1

        # Backslash outside quotes: escape next character
        elif c == '\\':
            in_token = True
            if i + 1 < n:
                current.append(s[i + 1])
                i += 2
            else:
                # Trailing backslash with nothing to escape
                current.append('\\')
                i += 1

        # Single quote: everything until next single quote is literal
        elif c == "'":
            in_token = True
            i += 1
            while i < n and s[i] != "'":
                current.append(s[i])
                i += 1
            if i < n:
                i += 1  # skip closing single quote
            # If we reach end without closing quote, that's fine (consume rest)

        # Double quote: backslash escapes only \ and ", otherwise literal
        elif c == '"':
            in_token = True
            i += 1
            while i < n and s[i] != '"':
                if s[i] == '\\' and i + 1 < n and s[i + 1] in ('\\', '"'):
                    current.append(s[i + 1])
                    i += 2
                else:
                    current.append(s[i])
                    i += 1
            if i < n:
                i += 1  # skip closing double quote

        # Any other character outside quotes
        else:
            in_token = True
            current.append(c)
            i += 1

    if in_token:
        tokens.append(''.join(current))

    return tokens
