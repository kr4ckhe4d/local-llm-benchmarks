def glob_match(pattern, name):
    """
    Implement fnmatch.fnmatchcase semantics from scratch.
    Supports: * (any run including empty), ? (exactly one char),
    [abc], [a-z], [!abc], ] immediately after [ or [! is literal,
    unterminated [ is literal [.
    Anchored match to whole string.
    """
    def match_here(p_idx, n_idx):
        # Recursive helper with memoization
        if (p_idx, n_idx) in memo:
            return memo[(p_idx, n_idx)]
        
        # Base cases
        if p_idx == len(pattern) and n_idx == len(name):
            memo[(p_idx, n_idx)] = True
            return True
        if p_idx == len(pattern) or n_idx == len(name):
            memo[(p_idx, n_idx)] = False
            return False
        
        p_char = pattern[p_idx]
        
        if p_char == '*':
            # * matches any run including empty
            # Try matching zero characters first, then one, etc.
            # Optimize: skip consecutive *
            while p_idx < len(pattern) and pattern[p_idx] == '*':
                p_idx += 1
            # Now p_idx points to first non-* or end
            if p_idx == len(pattern):
                result = True
            else:
                # Try matching remaining pattern against name starting at n_idx, n_idx+1, ...
                result = False
                for i in range(n_idx, len(name) + 1):
                    if match_here(p_idx, i):
                        result = True
                        break
            memo[(original_p_idx, n_idx)] = result
            return result
        
        elif p_char == '?':
            # Matches exactly one character
            result = match_here(p_idx + 1, n_idx + 1)
            memo[(p_idx, n_idx)] = result
            return result
        
        elif p_char == '[':
            # Find the closing ]
            # Handle [! for negation
            negated = False
            close_idx = p_idx + 1
            if close_idx < len(pattern) and pattern[close_idx] == '!':
                negated = True
                close_idx += 1
            
            # Find the closing bracket
            # A ] immediately after [ or [! is a literal
            bracket_end = close_idx
            found_close = False
            if bracket_end < len(pattern):
                # If the first char after [ or [! is ], it's literal
                # We need to find the actual closing ]
                # Look for ] starting from bracket_end
                # But if pattern[bracket_end] == ']', and it's the first char, it's literal
                # Actually, per spec: "A ] immediately after [ or [! is a literal"
                # So if pattern[p_idx+1] == ']' (or pattern[p_idx+2] == ']' if negated), that ] is literal
                # We need to find the closing ] that is NOT the literal one
                
                # Let's find the closing ] properly
                i = bracket_end
                # If the character at i is ']' and i is the first position after [ or [!, it's literal
                # So we skip it for the purpose of finding the close
                # Actually, we need to find the first ] that is not the literal one
                # The literal ] is at position bracket_end if pattern[bracket_end] == ']'
                # But wait, the literal ] means it's part of the character set, not the terminator
                
                # Let me re-read: "A ] immediately after [ or [! is a literal"
                # This means if we have [!abc], the ] closes it. If we have [!], the first ] is literal, so we need another ] to close.
                # Example: [!] - the ! is negation, then ] is literal, so we need another ] to close. [!] is unterminated? No.
                # Let's think: [!abc] - negation, characters a,b,c, closed by ]
                # [!] - negation, then ] is literal (immediately after [!), so we need another ] to close. [!] alone is unterminated.
                # [!]] - negation, ] is literal, then ] closes. So it matches a single ] character that is not in the set... wait.
                # [!]] means: negated set containing literal ]. So it matches any single char except ].
                
                # Algorithm to find closing ]:
                # Start at close_idx
                # If pattern[close_idx] == ']', this ] is literal (immediately after [ or [!)
                # So we need to find the next ]
                # Otherwise, pattern[close_idx] is a regular char, and we look for the next ]
                
                # More precisely:
                # The closing ] is the first ] encountered, UNLESS it's the first character after [ or [!, in which case it's literal and we continue.
                
                i = close_idx
                # Check if the first char is a literal ]
                if i < len(pattern) and pattern[i] == ']':
                    # This ] is literal, so skip it and find the next ]
                    i += 1
                    while i < len(pattern) and pattern[i] != ']':
                        i += 1
                    if i < len(pattern):
                        found_close = True
                        bracket_end = i
                    else:
                        found_close = False
                else:
                    # Find the next ]
                    while i < len(pattern) and pattern[i] != ']':
                        i += 1
                    if i < len(pattern):
                        found_close = True
                        bracket_end = i
                    else:
                        found_close = False
            
            if not found_close:
                # Unterminated [ is a literal [
                result = (name[n_idx] == '[') and match_here(p_idx + 1, n_idx + 1)
                memo[(p_idx, n_idx)] = result
                return result
            
            # Now we have a valid character class from p_idx to bracket_end
            # The characters in the class are from close_idx to bracket_end-1
            # But we need to handle the literal ] case
            # Let's extract the class content
            class_start = close_idx
            class_end = bracket_end - 1  # exclusive
            
            # Check if the name character matches the class
            n_char = name[n_idx]
            in_class = False
            
            # Parse the character class
            i = class_start
            while i <= class_end:
                if i + 2 <= class_end and pattern[i + 1] == '-':
                    # Range pattern[i]-pattern[i+2]
                    lo = pattern[i]
                    hi = pattern[i + 2]
                    if lo <= n_char <= hi:
                        in_class = True
                        break
                    i += 3
                else:
                    if n_char == pattern[i]:
                        in_class = True
                        break
                    i += 1
            
            if negated:
                in_class = not in_class
            
            if in_class:
                result = match_here(p_idx + 1 + (bracket_end - p_idx), n_idx + 1)
                # Wait, p_idx + 1 + (bracket_end - p_idx) = bracket_end + 1
                # The next pattern index is bracket_end + 1
                result = match_here(bracket_end + 1, n_idx + 1)
            else:
                result = False
            
            memo[(p_idx, n_idx)] = result
            return result
        
        else:
            # Literal character
            if p_char == name[n_idx]:
                result = match_here(p_idx + 1, n_idx + 1)
            else:
                result = False
            memo[(p_idx, n_idx)] = result
            return result
    
    memo = {}
    return match_here(0, 0)
