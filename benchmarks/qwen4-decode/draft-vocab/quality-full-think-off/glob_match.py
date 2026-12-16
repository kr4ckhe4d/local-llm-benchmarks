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
                # Try matching the rest of the pattern against each suffix of name
                for ni_try in range(ni, len(name) + 1):
                    if match_here(pattern, name, pi, ni_try):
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
                
                # Determine if we have a valid bracket expression
                # Start scanning from pi+1
                j = pi + 1
                negated = False
                if j < len(pattern) and pattern[j] == '!':
                    negated = True
                    j += 1
                
                # If ] is immediately after [ or [!, it's a literal ]
                # So we need to find the closing ] that is NOT immediately after [ or [!
                # Actually, the rule is: a ] immediately after [ or [! is a literal.
                # So we look for the first ] that is not at position pi+1 (if not negated) 
                # or pi+2 (if negated).
                
                # Let's find the closing bracket
                # The closing ] is the first ] that is not the literal one.
                # If pattern[j] == ']' and j == pi+1 (not negated) or j == pi+2 (negated), 
                # then this ] is literal, so we continue looking.
                
                # Actually, let me re-read: "A ] immediately after [ or [! is a literal."
                # So if we have [!], the ] is literal, and we need another ] to close.
                # If we have []], the first ] is literal, the second ] closes.
                
                # Find the closing ]
                close_idx = -1
                k = j
                while k < len(pattern):
                    if pattern[k] == ']':
                        # Check if this ] is the literal one
                        # The literal ] is the one immediately after [ or [!
                        # That would be at position pi+1 (if not negated) or pi+2 (if negated)
                        if not negated and k == pi + 1:
                            # This is the literal ], continue
                            k += 1
                            continue
                        elif negated and k == pi + 2:
                            # This is the literal ], continue
                            k += 1
                            continue
                        else:
                            close_idx = k
                            break
                    k += 1
                
                if close_idx == -1:
                    # Unterminated [, treat [ as literal
                    if ni >= len(name):
                        return False
                    if name[ni] != '[':
                        return False
                    ni += 1
                    pi += 1
                else:
                    # We have a valid bracket expression from pi to close_idx
                    # The characters inside are pattern[pi+1:close_idx]
                    # But we need to handle the literal ] case
                    # The actual content is from j to close_idx-1
                    # Wait, let me reconsider.
                    
                    # The bracket expression is pattern[pi:close_idx+1]
                    # The content between [ and ] (excluding the literal ] if any)
                    # Let's extract the content properly.
                    
                    # The content starts at j (after [ and optional !)
                    # The content ends at close_idx-1
                    # But if there's a literal ] at position pi+1 or pi+2, it's part of the content
                    
                    # Let's just extract pattern[j:close_idx] as the content
                    # This includes any literal ] that was at the start
                    
                    content = pattern[j:close_idx]
                    
                    if ni >= len(name):
                        return False
                    
                    ch = name[ni]
                    
                    # Check if ch is in the bracket expression
                    in_set = False
                    i = 0
                    while i < len(content):
                        if i + 2 < len(content) and content[i+1] == '-':
                            # Range
                            start = content[i]
                            end = content[i+2]
                            if start <= ch <= end:
                                in_set = True
                                break
                            i += 3
                        else:
                            if ch == content[i]:
                                in_set = True
                                break
                            i += 1
                    
                    if negated:
                        in_set = not in_set
                    
                    if not in_set:
                        return False
                    
                    ni += 1
                    pi = close_idx + 1
            
            else:
                # Literal character
                if ni >= len(name):
                    return False
                if name[ni] != c:
                    return False
                ni += 1
                pi += 1
        
        # Pattern exhausted, check if name is also exhausted
        return ni == len(name)
    
    return match_here(pattern, name, 0, 0)
