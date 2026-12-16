def shlex_split(s):
    tokens = []
    i = 0
    n = len(s)
    
    while i < n:
        # Skip whitespace
        if s[i] in ' \t\n\r':
            i += 1
            continue
        
        # Start building a token
        token = []
        while i < n:
            c = s[i]
            
            # Check for whitespace that ends the token
            if c in ' \t\n\r':
                break
            
            if c == "'":
                # Single quote: everything literal until next single quote
                i += 1
                while i < n:
                    if s[i] == "'":
                        i += 1
                        break
                    token.append(s[i])
                    i += 1
            elif c == '"':
                # Double quote: backslash escapes only backslash or double quote
                i += 1
                while i < n:
                    if s[i] == '"':
                        i += 1
                        break
                    elif s[i] == '\\':
                        if i + 1 < n and s[i + 1] in ('\\', '"'):
                            token.append(s[i + 1])
                            i += 2
                        else:
                            token.append('\\')
                            i += 1
                    else:
                        token.append(s[i])
                        i += 1
            elif c == '\\':
                # Backslash outside quotes: escapes next character
                i += 1
                if i < n:
                    token.append(s[i])
                    i += 1
                else:
                    # Trailing backslash, ignore it
                    pass
            else:
                token.append(c)
                i += 1
        
        # If we broke out due to whitespace or end of string, add the token
        # But only if the token is non-empty OR if we consumed any characters
        # Actually, in shlex, empty tokens are not produced. A token is added if it has content.
        # However, we need to be careful: if we entered the token loop but didn't add anything, 
        # it means we hit whitespace immediately? No, we skipped whitespace before entering.
        # So token should be non-empty if we processed anything. But what if the token was just quotes that contained nothing?
        # E.g., '' produces an empty token? In shlex, '' produces an empty string token.
        # Let's check: shlex.split("''") returns ['']. So yes, empty quoted strings produce empty tokens.
        # So we should add the token if we consumed any characters (i.e., if the token list was built from at least one character processed in the loop).
        
        # The issue: how do we know if we actually started a token? 
        # We entered the inner while loop because s[i] was not whitespace.
        # So we always start a token. Even if it ends up empty (like from '' or ""), it's still a token.
        tokens.append(''.join(token))
    
    return tokens
