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
                # If at end of pattern, match
                if p == len(pat):
                    return True
                # Try matching from each position in s
                for k in range(i, len(s) + 1):
                    if _match_here(pat, p, s, k):
                        return True
                return False
            elif c == '?':
                if i < len(s):
                    i += 1
                    p += 1
                else:
                    return False
            elif c == '[':
                # Find the closing ']'
                # Check for '!' negation
                neg = False
                j = p + 1
                if j < len(pat) and pat[j] == '!':
                    neg = True
                    j += 1
                # Check if ']' is immediately after '[' or '[!'
                if j < len(pat) and pat[j] == ']':
                    # ']' is literal, so we need to find the real closing ']'
                    j += 1
                # Now find the closing ']'
                found_close = False
                while j < len(pat):
                    if pat[j] == ']':
                        found_close = True
                        break
                    j += 1
                if not found_close:
                    # Unterminated '[' is a literal '['
                    if i < len(s) and s[i] == '[':
                        i += 1
                        p += 1
                    else:
                        return False
                else:
                    # We have a valid character class from p+1 to j (inclusive of ])
                    # The set of characters is pat[p+1:j] (excluding the negation flag and the brackets)
                    # But we need to handle the case where ']' was immediately after '[' or '[!'
                    # Let's extract the inner part
                    inner_start = p + 1
                    if neg:
                        inner_start += 1
                    # The inner characters are from inner_start to j-1
                    # But if there was a ']' immediately after '[' or '[!', it's part of the set
                    inner_end = j  # exclusive
                    inner = pat[inner_start:inner_end]
                    
                    if i >= len(s):
                        return False
                    ch = s[i]
                    
                    # Check if ch is in the set
                    in_set = False
                    k = 0
                    while k < len(inner):
                        if inner[k] == '-' and k > 0 and k + 1 < len(inner):
                            # Range
                            low = inner[k-1]
                            high = inner[k+1]
                            if low <= ch <= high:
                                in_set = True
                                break
                            k += 2
                        else:
                            if ch == inner[k]:
                                in_set = True
                                break
                            k += 1
                    
                    if neg:
                        if not in_set:
                            i += 1
                            p = j + 1
                        else:
                            return False
                    else:
                        if in_set:
                            i += 1
                            p = j + 1
                        else:
                            return False
            else:
                # Literal character
                if i < len(s) and s[i] == c:
                    i += 1
                    p += 1
                else:
                    return False
        
        return i == len(s)
    
    return _match_here(pattern, 0, name, 0)
