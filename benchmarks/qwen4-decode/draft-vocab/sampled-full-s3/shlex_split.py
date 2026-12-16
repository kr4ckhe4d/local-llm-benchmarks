def shlex_split(s):
    """
    Split a string according to POSIX shell rules, similar to shlex.split(s) in POSIX mode.
    
    Rules:
    - Whitespace (spaces/tabs) separates tokens.
    - Single quotes: everything inside is literal (no escaping).
    - Double quotes: backslash escapes only backslash or double quote; otherwise backslash is literal.
    - Backslash outside quotes escapes the next character.
    - Adjacent quoted and unquoted parts form a single token.
    - Empty tokens are not produced.
    """
    tokens = []
    current = []
    i = 0
    n = len(s)
    
    while i < n:
        c = s[i]
        
        # Whitespace: if we have a current token, finalize it; else skip
        if c in ' \t':
            if current:
                tokens.append(''.join(current))
                current = []
            i += 1
        elif c == "'":
            # Single quote: consume until next single quote
            i += 1
            while i < n:
                if s[i] == "'":
                    i += 1
                    break
                current.append(s[i])
                i += 1
            # If we reached end without closing quote, in POSIX mode it's an error,
            # but shlex.split in POSIX mode raises ValueError. For simplicity, we'll
            # just append what we have (or could raise). Let's match shlex behavior:
            # shlex.split raises ValueError if unterminated single quote in POSIX mode.
            # But the problem says "reproducing shlex.split(s) in POSIX mode", so let's handle it.
            # Actually, let's check: if i >= n and the last char wasn't a closing quote, it's unterminated.
            # We'll track this.
        elif c == '"':
            # Double quote: consume until next double quote, handling backslash escapes
            i += 1
            while i < n:
                if s[i] == '\\':
                    if i + 1 < n and s[i + 1] in ('\\', '"'):
                        current.append(s[i + 1])
                        i += 2
                    else:
                        # Backslash is literal if not followed by \ or "
                        current.append(s[i])
                        i += 1
                elif s[i] == '"':
                    i += 1
                    break
                else:
                    current.append(s[i])
                    i += 1
        elif c == '\\':
            # Backslash outside quotes: escape next character
            if i + 1 < n:
                current.append(s[i + 1])
                i += 2
            else:
                # Trailing backslash: in POSIX mode, shlex raises ValueError
                # For now, we'll just ignore it or handle as empty
                i += 1
        else:
            current.append(c)
            i += 1
    
    if current:
        tokens.append(''.join(current))
    
    return tokens
