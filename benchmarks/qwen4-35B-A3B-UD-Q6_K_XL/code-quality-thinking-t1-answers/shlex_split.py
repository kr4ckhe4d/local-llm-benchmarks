def shlex_split(s):
    """Split `s` into tokens exactly like ``shlex.split(s)`` in POSIX mode.

    Rules implemented:
      * whitespace (' \\t\\r\\n') separates tokens; leading/trailing and repeated
        whitespace is ignored
      * a token is the concatenation of all adjacent runs, so quoted and
        unquoted parts merge into ONE token  ("a"b'c'd\\ e" -> abcd e")
      * inside single quotes every character is literal (backslash included)
      * inside double quotes a backslash is special only before '\\' and '"'
      * outside quotes a backslash escapes the next character (backslash dropped)
      * unterminated quotes / a trailing backslash raise ValueError, as shlex does
    """
    WHITESPACE = ' \t\r\n'
    ESCAPABLE_IN_DQ = ('\\', '"')

    tokens = []
    buf = []            # pieces of the token currently being read
    has_token = False   # True once something has been seen for this token
    i, n = 0, len(s)

    while i < n:
        ch = s[i]

        # --- whitespace: token boundary -------------------------------
        if ch in WHITESPACE:
            if has_token:
                tokens.append(''.join(buf))
                buf = []
                has_token = False
            i += 1
            continue

        has_token = True

        # --- single quotes: fully literal ------------------------------
        if ch == "'":
            i += 1
            start = i
            while i < n and s[i] != "'":
                i += 1
            if i >= n:
                raise ValueError("No closing quotation")
            buf.append(s[start:i])   # no escape processing whatsoever
            i += 1

        # --- double quotes: only \\ and \" are escaped ------------------
        elif ch == '"':
            i += 1
            while True:
                if i >= n:
                    raise ValueError("No closing quotation")
                c = s[i]
                if c == '"':
                    i += 1
                    break
                if c == '\\' and i + 1 < n and s[i + 1] in ESCAPABLE_IN_DQ:
                    buf.append(s[i + 1])   # keep escaped char, drop backslash
                    i += 2
                else:
                    buf.append(c)          # backslash is literal here
                    i += 1

        # --- backslash outside quotes: escapes next char ---------------
        elif ch == '\\':
            if i + 1 >= n:
                raise ValueError("No escaped character")
            buf.append(s[i + 1])
            i += 2

        # --- ordinary character ----------------------------------------
        else:
            buf.append(ch)
            i += 1

    if has_token:
        tokens.append(''.join(buf))
    return tokens
