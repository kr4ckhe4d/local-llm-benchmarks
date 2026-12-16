def glob_match(pattern, name):
    """
    Implement fnmatch.fnmatchcase semantics from scratch.
    
    Supports:
    - * : matches any run of characters (including empty)
    - ? : matches exactly one character
    - [seq] : matches any character in seq
    - [!seq] : matches any character NOT in seq
    - ] immediately after [ or [! is a literal ]
    - Unterminated [ is a literal [
    
    Matching is anchored to the whole string.
    """
    def match_here(pattern, name, pi, ni):
        """
        Try to match pattern[pi:] against name[ni:].
        Returns True if match succeeds.
        """
        while pi < len(pattern):
            c = pattern[pi]
            
            if c == '*':
                # Skip consecutive *
                while pi < len(pattern) and pattern[pi] == '*':
                    pi += 1
                # If * is at the end of pattern, it matches everything remaining
                if pi == len(pattern):
                    return True
                # Try matching the rest of the pattern against each possible
                # suffix of name starting from ni
                for k in range(ni, len(name) + 1):
                    if match_here(pattern, name, pi, k):
                        return True
                return False
            
            elif c == '?':
                if ni >= len(name):
                    return False
                ni += 1
                pi += 1
            
            elif c == '[':
                # Parse the bracket expression
                # Check for unterminated [
                # Find the closing ]
                # ] immediately after [ or [! is a literal ]
                j = pi + 1
                negate = False
                if j < len(pattern) and pattern[j] == '!':
                    negate = True
                    j += 1
                
                # If ] is immediately after [ or [!, it's a literal ]
                if j < len(pattern) and pattern[j] == ']':
                    # This ] is a literal, so we need to find the next ]
                    j += 1
                    # Now look for the actual closing ]
                    while j < len(pattern) and pattern[j] != ']':
                        j += 1
                    if j >= len(pattern):
                        # Unterminated [ - treat [ as literal
                        if ni >= len(name) or name[ni] != '[':
                            return False
                        ni += 1
                        pi += 1
                        continue
                    # The bracket expression includes the literal ]
                    # seq is pattern[pi+1:j] which includes the ! if present and the literal ]
                    # Actually, let's re-parse more carefully
                    # The bracket expression starts at pi, ends at j
                    # The content is pattern[pi+1:j]
                    # But we need to handle the literal ] properly
                    # Let's just extract the content and check membership
                    content = pattern[pi+1:j]
                    # content includes the ! if negate, and the literal ]
                    # For matching, we check if name[ni] is in the set of chars
                    # defined by the bracket expression
                    if ni >= len(name):
                        return False
                    ch = name[ni]
                    # Build the set of characters in the bracket expression
                    # We need to handle ranges like a-z
                    # Parse the content
                    chars = set()
                    k = 0
                    # Skip the ! if present
                    if negate:
                        k = 1
                    while k < len(content):
                        if k + 2 < len(content) and content[k+1] == '-':
                            # Range
                            start = content[k]
                            end = content[k+2]
                            if start <= end:
                                for code in range(ord(start), ord(end) + 1):
                                    chars.add(chr(code))
                            k += 3
                        else:
                            chars.add(content[k])
                            k += 1
                    if negate:
                        if ch in chars:
                            return False
                    else:
                        if ch not in chars:
                            return False
                    ni += 1
                    pi = j + 1
                    continue
                
                # Normal case: find the closing ]
                while j < len(pattern) and pattern[j] != ']':
                    j += 1
                if j >= len(pattern):
                    # Unterminated [ - treat [ as literal
                    if ni >= len(name) or name[ni] != '[':
                        return False
                    ni += 1
                    pi += 1
                    continue
                
                # j is the index of the closing ]
                # The bracket expression is pattern[pi+1:j]
                if ni >= len(name):
                    return False
                ch = name[ni]
                content = pattern[pi+1:j]
                # Parse the content for ranges and individual chars
                chars = set()
                k = 0
                if negate:
                    k = 1
                while k < len(content):
                    if k + 2 < len(content) and content[k+1] == '-':
                        start = content[k]
                        end = content[k+2]
                        if start <= end:
                            for code in range(ord(start), ord(end) + 1):
                                chars.add(chr(code))
                        k += 3
                    else:
                        chars.add(content[k])
                        k += 1
                if negate:
                    if ch in chars:
                        return False
                else:
                    if ch not in chars:
                        return False
                ni += 1
                pi = j + 1
            
            else:
                # Literal character
                if ni >= len(name) or name[ni] != c:
                    return False
                ni += 1
                pi += 1
        
        # Pattern exhausted; name must also be exhausted
        return ni == len(name)
    
    return match_here(pattern, name, 0, 0)
