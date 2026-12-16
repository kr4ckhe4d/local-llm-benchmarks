def shlex_split(s):
    """
    Reproduce shlex.split(s) in POSIX mode without importing shlex.
    
    Handles:
    - Whitespace splitting
    - Single quotes (everything literal inside, no escapes)
    - Double quotes (backslash escapes only backslash or double quote, otherwise literal)
    - Backslash escaping outside quotes
    - Adjacent quoted and unquoted runs concatenating into ONE token
    """
    tokens = []
    current = []
    in_single = False
    in_double = False
    i = 0
    n = len(s)
    # Track whether we have started a token (to distinguish empty vs whitespace)
    token_started = False
    
    while i < n:
        c = s[i]
        
        if in_single:
            if c == "'":
                in_single = False
                i += 1
            else:
                current.append(c)
                i += 1
        elif in_double:
            if c == '\\':
                if i + 1 < n:
                    next_c = s[i + 1]
                    if next_c == '\\' or next_c == '"':
                        current.append(next_c)
                        i += 2
                    else:
                        # Backslash is literal in double quotes if not escaping \ or "
                        current.append('\\')
                        i += 1
                else:
                    # Trailing backslash in double quotes
                    current.append('\\')
                    i += 1
            elif c == '"':
                in_double = False
                i += 1
            else:
                current.append(c)
                i += 1
        else:
            # Not in any quote
            if c == '\\':
                if i + 1 < n:
                    next_c = s[i + 1]
                    current.append(next_c)
                    token_started = True
                    i += 2
                else:
                    # Trailing backslash outside quotes
                    current.append('\\')
                    token_started = True
                    i += 1
            elif c == "'":
                in_single = True
                token_started = True
                i += 1
            elif c == '"':
                in_double = True
                token_started = True
                i += 1
            elif c.isspace():
                if token_started:
                    tokens.append(''.join(current))
                    current = []
                    token_started = False
                i += 1
            else:
                current.append(c)
                token_started = True
                i += 1
    
    # End of string
    if in_single or in_double:
        # Unterminated quote - in POSIX mode, this is an error, but shlex.split 
        # actually raises ValueError for unterminated quotes. However, the problem 
        # says "reproducing shlex.split(s) in POSIX mode". Let's check: shlex.split 
        # with posix=True raises ValueError on unterminated quotes.
        # But the problem doesn't specify error handling. Let's assume well-formed input.
        # Actually, to be safe, if we end in a quote, we could raise or just finalize.
        # shlex.split does raise ValueError("No closing quotation") for unterminated quotes.
        # But since the problem says "reproduce", let's handle it similarly.
        # However, the problem says "Output only the function", so let's keep it simple.
        # If unterminated, we'll just finalize what we have (or raise). Let's raise to match shlex.
        raise ValueError("No closing quotation")
    
    if token_started:
        tokens.append(''.join(current))
    
    return tokens
