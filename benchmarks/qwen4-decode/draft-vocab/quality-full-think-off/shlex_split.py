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
        
        # Skip whitespace
        if c in ' \t\n\r':
            if current_token:
                tokens.append(''.join(current_token))
                current_token = []
            i += 1
            continue
        
        # Single quote: everything literal until next single quote
        if c == "'":
            i += 1
            while i < n and s[i] != "'":
                current_token.append(s[i])
                i += 1
            if i < n:
                i += 1  # skip closing quote
            # If no closing quote, we just stop (POSIX mode would error, but we'll be lenient)
            continue
        
        # Double quote: backslash escapes only backslash or double quote
        if c == '"':
            i += 1
            while i < n and s[i] != '"':
                if s[i] == '\\' and i + 1 < n and s[i + 1] in ('\\', '"'):
                    current_token.append(s[i + 1])
                    i += 2
                else:
                    current_token.append(s[i])
                    i += 1
            if i < n:
                i += 1  # skip closing quote
            continue
        
        # Backslash outside quotes: escape next character
        if c == '\\':
            if i + 1 < n:
                current_token.append(s[i + 1])
                i += 2
            else:
                # Trailing backslash, ignore or keep? POSIX shlex would error, but let's just skip
                i += 1
            continue
        
        # Regular character
        current_token.append(c)
        i += 1
    
    # Append last token if any
    if current_token:
        tokens.append(''.join(current_token))
    
    return tokens
