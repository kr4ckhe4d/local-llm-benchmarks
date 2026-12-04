def shlex_split(s):
    """Split a string into tokens the way shlex.split(s) does in POSIX mode."""
    WHITESPACE = ' \t\r\n'
    tokens = []
    token = []
    started = False          # True while we are accumulating a token
    i, n = 0, len(s)

    while i < n:
        c = s[i]

        if c in WHITESPACE:
            # Whitespace ends the current token (runs of it are collapsed).
            if started:
                tokens.append(''.join(token))
                token, started = [], False
            i += 1

        elif c == "'":
            # Single quotes: everything inside is literal, no escapes at all.
            started = True
            i += 1
            while i < n and s[i] != "'":
                token.append(s[i])
                i += 1
            i += 1                      # skip closing quote (or run off the end)

        elif c == '"':
            # Double quotes: backslash escapes only " and \, else it is literal.
            started = True
            i += 1
            while i < n and s[i] != '"':
                if s[i] == '\\' and i + 1 < n and s[i + 1] in ('"', '\\'):
                    token.append(s[i + 1])
                    i += 2
                else:
                    token.append(s[i])
                    i += 1
            i += 1                      # skip closing quote (or run off the end)

        elif c == '\\':
            # Outside quotes a backslash escapes the next character literally.
            started = True
            if i + 1 < n:
                token.append(s[i + 1])
                i += 2
            else:
                token.append('\\')      # trailing backslash stays literal
                i += 1

        else:
            started = True
            token.append(c)
            i += 1

    if started:
        tokens.append(''.join(token))
    return tokens
