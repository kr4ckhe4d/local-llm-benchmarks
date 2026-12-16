def shlex_split(s):
    """
    Split a string into a list of tokens, similar to shlex.split(s) in POSIX mode.
    
    Handles:
    - Whitespace splitting
    - Single quotes (everything literal inside, no escapes)
    - Double quotes (backslash escapes only another backslash or a double quote, otherwise literal)
    - Backslash escaping outside quotes
    - Adjacent quoted and unquoted runs concatenating into ONE token
    """
    tokens = []
    current_token = []
    i = 0
    n = len(s)
    
    while i < n:
        c = s[i]
        
        # Whitespace: if we have a current token, finalize it
        if c in ' \t\n\r':
            if current_token:
                tokens.append(''.join(current_token))
                current_token = []
            i += 1
        elif c == "'":
            # Single quote: everything until next single quote is literal
            i += 1
            while i < n and s[i] != "'":
                current_token.append(s[i])
                i += 1
            if i < n:
                i += 1  # skip the closing quote
            # else: unterminated single quote, just stop
        elif c == '"':
            # Double quote: backslash escapes only \ or ", otherwise literal
            i += 1
            while i < n and s[i] != '"':
                if s[i] == '\\' and i + 1 < n and s[i + 1] in ('\\', '"'):
                    current_token.append(s[i + 1])
                    i += 2
                else:
                    current_token.append(s[i])
                    i += 1
            if i < n:
                i += 1  # skip the closing quote
        elif c == '\\':
            # Backslash outside quotes: escapes the next character
            if i + 1 < n:
                current_token.append(s[i + 1])
                i += 2
            else:
                # Trailing backslash, ignore it (or keep it? In shlex, trailing backslash is ignored)
                i += 1
        else:
            current_token.append(c)
            i += 1
    
    # Finalize last token if any
    if current_token:
        tokens.append(''.join(current_token))
    
    return tokens
