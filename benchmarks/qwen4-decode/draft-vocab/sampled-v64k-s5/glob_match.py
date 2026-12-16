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
            
            # Find the closing ]
            # A ] immediately after [ or [! is a literal
            bracket_end = close_idx
            if bracket_end < len(pattern) and pattern[bracket_end] == ']':
                # ] is literal, keep looking
                bracket_end += 1
                while bracket_end < len(pattern) and pattern[bracket_end] != ']':
                    bracket_end += 1
            
            if bracket_end >= len(pattern):
                # Unterminated [ is literal
                if name[n_idx] == '[':
                    result = match_here(p_idx + 1, n_idx + 1)
                else:
                    result = False
                memo[(p_idx, n_idx)] = result
                return result
            
            # Now bracket_end is the index of the closing ]
            # The characters between close_idx and bracket_end-1 are the range spec
            # But we need to handle the first ] being literal if it was immediately after [ or [!
            # Let's extract the content
            content_start = close_idx
            # Check if first char after [ or [! is ]
            if content_start < bracket_end and pattern[content_start] == ']':
                # This ] is literal, include it in the set
                content_start += 1
            
            # Now parse the ranges from pattern[content_start:bracket_end]
            n_char = name[n_idx]
            matched = False
            i = content_start
            while i < bracket_end:
                c = pattern[i]
                if i + 2 < bracket_end and pattern[i + 1] == '-':
                    # Range
                    start_c = c
                    end_c = pattern[i + 2]
                    if start_c <= n_char <= end_c:
                        matched = True
                        break
                    i += 3
                else:
                    if c == n_char:
                        matched = True
                        break
                    i += 1
            
            if negated:
                matched = not matched
            
            if matched:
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
