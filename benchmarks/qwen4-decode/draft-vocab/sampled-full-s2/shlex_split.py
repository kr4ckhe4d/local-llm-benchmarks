def shlex_split(s):
    tokens = []
    i = 0
    n = len(s)
    
    while i < n:
        # Skip whitespace
        while i < n and s[i] in ' \t\n\r':
            i += 1
        
        if i >= n:
            break
        
        # Start a new token
        token = []
        has_content = False
        
        while i < n and s[i] not in ' \t\n\r':
            c = s[i]
            
            if c == "'":
                # Single quote: everything literal until next single quote
                i += 1
                while i < n and s[i] != "'":
                    token.append(s[i])
                    i += 1
                if i < n:
                    i += 1  # skip closing quote
                else:
                    # Unterminated single quote; in shlex POSIX mode this is an error,
                    # but we'll just stop
                    pass
                has_content = True
            elif c == '"':
                # Double quote: backslash escapes only backslash or double quote
                i += 1
                while i < n and s[i] != '"':
                    if s[i] == '\\':
                        if i + 1 < n and s[i + 1] in ('\\', '"'):
                            token.append(s[i + 1])
                            i += 2
                        else:
                            # Backslash is literal
                            token.append(s[i])
                            i += 1
                    else:
                        token.append(s[i])
                        i += 1
                if i < n:
                    i += 1  # skip closing quote
                else:
                    # Unterminated double quote
                    pass
                has_content = True
            elif c == '\\':
                # Backslash outside quotes: escapes next character
                if i + 1 < n:
                    token.append(s[i + 1])
                    i += 2
                    has_content = True
                else:
                    # Trailing backslash
                    i += 1
            else:
                token.append(c)
                i += 1
                has_content = True
        
        if has_content:
            tokens.append(''.join(token))
    
    return tokens
