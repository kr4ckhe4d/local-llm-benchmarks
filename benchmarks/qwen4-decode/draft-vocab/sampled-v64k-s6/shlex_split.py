def shlex_split(s):
    """
    Reproduce shlex.split(s) in POSIX mode from scratch.
    
    Handles:
    - Whitespace splitting
    - Single quotes (everything literal inside, no escapes)
    - Double quotes (backslash escapes only another backslash or a double quote, otherwise literal)
    - Backslash escaping outside quotes
    - Adjacent quoted and unquoted runs concatenating into ONE token
    """
    tokens = []
    current_token = []
    in_single_quote = False
    in_double_quote = False
    i = 0
    n = len(s)
    
    while i < n:
        c = s[i]
        
        if in_single_quote:
            if c == "'":
                in_single_quote = False
                i += 1
            else:
                current_token.append(c)
                i += 1
        elif in_double_quote:
            if c == '"':
                in_double_quote = False
                i += 1
            elif c == '\\':
                # Backslash escapes only another backslash or a double quote
                if i + 1 < n:
                    next_c = s[i + 1]
                    if next_c == '\\' or next_c == '"':
                        current_token.append(next_c)
                        i += 2
                    else:
                        # Backslash is literal
                        current_token.append(c)
                        i += 1
                else:
                    # Backslash at end of string, literal
                    current_token.append(c)
                    i += 1
            else:
                current_token.append(c)
                i += 1
        else:
            # Not in any quote
            if c == "'":
                in_single_quote = True
                i += 1
            elif c == '"':
                in_double_quote = True
                i += 1
            elif c == '\\':
                # Backslash escaping outside quotes
                if i + 1 < n:
                    next_c = s[i + 1]
                    current_token.append(next_c)
                    i += 2
                else:
                    # Backslash at end of string, ignore or treat as literal?
                    # In shlex, a trailing backslash is an error, but let's just append it
                    current_token.append(c)
                    i += 1
            elif c in (' ', '\t', '\n', '\r', '\v', '\f'):
                # Whitespace: if we have a current token, finalize it
                if current_token:
                    tokens.append(''.join(current_token))
                    current_token = []
                i += 1
            else:
                current_token.append(c)
                i += 1
    
    # Finalize any remaining token
    if current_token:
        tokens.append(''.join(current_token))
    
    return tokens
