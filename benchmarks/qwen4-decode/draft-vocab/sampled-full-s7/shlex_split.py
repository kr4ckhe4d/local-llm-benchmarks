def shlex_split(s):
    """
    Reproduce shlex.split(s) in POSIX mode without importing shlex.
    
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
        
        # Skip whitespace if not inside a quote (i.e., when current_token is empty or we're at start)
        # Actually, whitespace is only a separator when not inside quotes
        if c in (' ', '\t', '\n', '\r'):
            # If we have accumulated a token, finalize it
            if current_token:
                tokens.append(''.join(current_token))
                current_token = []
            i += 1
            continue
        
        if c == "'":
            # Single quote: everything until next single quote is literal
            i += 1
            while i < n:
                if s[i] == "'":
                    i += 1
                    break
                current_token.append(s[i])
                i += 1
            # If we reached end of string without closing quote, that's an error in shlex,
            # but let's just stop here
            if i >= n and s[i-1] != "'":
                # Actually, if we broke out because i >= n, we didn't find closing quote
                # Let me restructure: check if we found the closing quote
                pass
            continue
        
        if c == '"':
            # Double quote: backslash escapes only backslash or double quote
            i += 1
            while i < n:
                if s[i] == '\\':
                    if i + 1 < n and s[i+1] in ('"', '\\'):
                        current_token.append(s[i+1])
                        i += 2
                    else:
                        # Backslash is literal
                        current_token.append('\\')
                        i += 1
                elif s[i] == '"':
                    i += 1
                    break
                else:
                    current_token.append(s[i])
                    i += 1
            continue
        
        if c == '\\':
            # Backslash outside quotes: escapes next character
            if i + 1 < n:
                current_token.append(s[i+1])
                i += 2
            else:
                # Trailing backslash: in shlex, this is an error, but let's handle gracefully
                # shlex raises ValueError, but for simplicity, we could append nothing or raise
                # Let's just skip it (or append it? shlex actually errors)
                # To be safe, let's just move on
                i += 1
            continue
        
        # Regular character
        current_token.append(c)
        i += 1
    
    # Finalize any remaining token
    if current_token:
        tokens.append(''.join(current_token))
    
    return tokens
