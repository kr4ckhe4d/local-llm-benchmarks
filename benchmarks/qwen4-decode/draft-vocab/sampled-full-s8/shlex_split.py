def shlex_split(s):
    tokens = []
    current = []
    i = 0
    n = len(s)
    
    while i < n:
        c = s[i]
        
        # Skip whitespace (only when not in a token)
        if c in ' \t\n\r':
            if current:
                tokens.append(''.join(current))
                current = []
            i += 1
            continue
        
        # Single quote
        if c == "'":
            i += 1
            while i < n and s[i] != "'":
                current.append(s[i])
                i += 1
            if i < n:
                i += 1  # skip closing quote
            # else: unterminated, just stop
        
        # Double quote
        elif c == '"':
            i += 1
            while i < n and s[i] != '"':
                if s[i] == '\\':
                    if i + 1 < n and s[i+1] in ('\\', '"'):
                        current.append(s[i+1])
                        i += 2
                    else:
                        current.append(s[i])
                        i += 1
                else:
                    current.append(s[i])
                    i += 1
            if i < n:
                i += 1  # skip closing quote
        
        # Backslash outside quotes
        elif c == '\\':
            if i + 1 < n:
                current.append(s[i+1])
                i += 2
            else:
                i += 1
        
        # Regular character
        else:
            current.append(c)
            i += 1
    
    if current:
        tokens.append(''.join(current))
    
    return tokens
