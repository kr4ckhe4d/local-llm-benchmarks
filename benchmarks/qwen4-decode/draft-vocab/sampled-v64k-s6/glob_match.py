def glob_match(pattern, name):
    """
    Match a string against a glob pattern with fnmatch.fnmatchcase semantics.
    Supports:
      - '*' : any run of characters (including empty)
      - '?' : exactly one character
      - '[abc]' : any one of the characters
      - '[a-z]' : range
      - '[!abc]' : negation (any one char not in set)
      - ']' immediately after '[' or '[!' is a literal
      - unterminated '[' is a literal '['
    Match is anchored to the whole string.
    """
    def _match_here(pat, p, s, i):
        """
        Try to match pattern pat[p:] against s[i:].
        Returns True if the entire remaining pattern matches the entire remaining string.
        """
        while p < len(pat):
            c = pat[p]
            if c == '*':
                # Skip consecutive stars
                while p < len(pat) and pat[p] == '*':
                    p += 1
                # If at end of pattern, match succeeds (star matches rest)
                if p == len(pat):
                    return True
                # Try matching the rest of pattern starting at each position in s
                for j in range(i, len(s) + 1):
                    if _match_here(pat, p, s, j):
                        return True
                return False
            elif c == '?':
                if i >= len(s):
                    return False
                i += 1
                p += 1
            elif c == '[':
                # Parse the bracket expression
                # Find the closing ']'
                # A ']' immediately after '[' or '[!' is a literal
                q = p + 1
                negated = False
                if q < len(pat) and pat[q] == '!':
                    negated = True
                    q += 1
                # Now find the closing bracket
                # If q is at end, or if the next char is ']' (literal), we need to handle
                # Check if ']' is literal: it's literal if it's the first char after [ or [!
                if q >= len(pat):
                    # Unterminated [ - treat as literal [
                    # Match literal '['
                    if i >= len(s) or s[i] != '[':
                        return False
                    i += 1
                    p += 1
                    continue
                
                # Determine if the ']' at position q is a literal
                # It's a literal if it's the first character after [ or [!
                if pat[q] == ']':
                    # This ']' is a literal, so we need to find the real closing ']'
                    # Search for the next ']' after q
                    r = q + 1
                    while r < len(pat) and pat[r] != ']':
                        r += 1
                    if r >= len(pat):
                        # No closing ']' found, unterminated - treat '[' as literal
                        if i >= len(s) or s[i] != '[':
                            return False
                        i += 1
                        p += 1
                        continue
                    # The bracket expression is pat[p+1:r+1]
                    # The literal ']' at q is part of the set
                    end = r
                else:
                    # Find the closing ']'
                    r = q
                    while r < len(pat) and pat[r] != ']':
                        r += 1
                    if r >= len(pat):
                        # No closing ']', unterminated - treat '[' as literal
                        if i >= len(s) or s[i] != '[':
                            return False
                        i += 1
                        p += 1
                        continue
                    end = r
                
                # Now we have a bracket expression from p+1 to end (inclusive)
                # The content is pat[p+1 : end+1]
                # Check if s[i] is in the set
                if i >= len(s):
                    return False
                ch = s[i]
                
                # Parse the set
                # Content starts at p+1, but if negated, the '!' is at p+1, so set content starts at p+2
                # Actually, let's just parse the characters between the brackets
                # The set content is pat[p+1 : end] (excluding the closing ])
                # But we need to handle the literal ']' case
                # Let me re-parse: the bracket expression content is pat[p+1:end+1] minus the closing ]
                # So content = pat[p+1:end]
                
                # Let's build the set of characters
                # Handle negation
                set_start = p + 1
                if negated:
                    set_start = p + 2
                
                # The set content is pat[set_start:end]
                # But we need to handle ranges and the literal ']'
                # Actually, the literal ']' was already accounted for in finding 'end'
                # The content between [ and ] is pat[p+1:end]
                
                # Parse the content
                in_set = False
                k = set_start
                # We need to check if ch is in the set
                # Iterate through the content
                while k < end:
                    ck = pat[k]
                    if ck == '-' and k + 1 < end and pat[k+1] != ']':
                        # It's a range
                        # But we need the previous char
                        # Actually, let's handle ranges properly
                        # We need to look back
                        # Let me restructure: parse all items in the set
                        break
                    else:
                        if ch == ck:
                            in_set = True
                        k += 1
                
                # Hmm, this is getting complicated. Let me restructure the parsing.
                
                # Let me redo: parse the bracket content into a set of characters
                # The content is pat[p+1:end]
                content_start = p + 1
                content_end = end  # exclusive
                # But if negated, the '!' is at content_start, so actual content starts at content_start+1
                # Actually, let's just parse from p+1 to end, skipping the '!' if present
                
                # Let me create a helper to check if a char is in the bracket expression
                # Parse the bracket expression pat[p:end+1]
                
                # Reset
                in_set = False
                # Parse items
                idx = p + 1
                if negated:
                    idx += 1  # skip '!'
                
                while idx < end:
                    ch_item = pat[idx]
                    if ch_item == ']':
                        # Literal ']' (shouldn't happen since we handled it, but just in case)
                        if ch == ']':
                            in_set = True
                        idx += 1
                    elif ch_item == '-' and idx + 1 < end and pat[idx + 1] != ']':
                        # Range: need previous char
                        # The previous char is at idx - 1
                        prev_ch = pat[idx - 1]
                        next_ch = pat[idx + 1]
                        if ord(prev_ch) <= ord(ch) <= ord(next_ch):
                            in_set = True
                        idx += 2  # skip the range
                    else:
                        if ch == ch_item:
                            in_set = True
                        idx += 1
                
                if negated:
                    in_set = not in_set
                
                if not in_set:
                    return False
                i += 1
                p = end + 1
            else:
                # Literal character
                if i >= len(s) or s[i] != c:
                    return False
                i += 1
                p += 1
        
        # End of pattern: check if we've consumed the entire string
        return i == len(s)
    
    return _match_here(pattern, 0, name, 0)
