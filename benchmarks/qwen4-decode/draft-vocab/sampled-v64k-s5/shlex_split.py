def shlex_split(s):
    tokens = []
    current = []
    i = 0
    n = len(s)
    
    while i < n:
        c = s[i]
        
        # Skip whitespace
        if c in (' ', '\t', '\n', '\r', '\v', '\f'):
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
            # If no closing quote, we've consumed until end
            continue
        
        # Double quote
        if c == '"':
            i += 1
            while i < n and s[i] != '"':
                if s[i] == '\\':
                    # Backslash inside double quotes
                    if i + 1 < n and s[i+1] in ('"', '\\'):
                        current.append(s[i+1])
                        i += 2
                    else:
                        # Backslash is literal
                        current.append(s[i])
                        i += 1
                else:
                    current.append(s[i])
                    i += 1
            if i < n:
                i += 1  # skip closing quote
            continue
        
        # Backslash outside quotes
        if c == '\\':
            if i + 1 < n:
                current.append(s[i+1])
                i += 2
            else:
                # Trailing backslash
                i += 1
            continue
        
        # Regular character
        current.append(c)
        i += 1
    
    if current:
        tokens.append(''.join(current))
    
    return tokens
