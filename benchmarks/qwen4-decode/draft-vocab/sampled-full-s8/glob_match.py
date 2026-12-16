def glob_match(pattern, name):
    """
    Implement fnmatch.fnmatchcase semantics from scratch.
    Supports:
      *   - any run of characters (including empty)
      ?   - exactly one character
      [seq] - any character in seq
      [!seq] - any character not in seq
      ] immediately after [ or [! is a literal ]
      Unterminated [ is a literal [
    Matching is anchored to the whole string.
    """
    n = len(pattern)
    m = len(name)
    
    # We'll use a recursive approach with memoization, or iterative with backtracking.
    # Given the complexity of * with backtracking, let's use an iterative approach
    # with explicit stack or recursion.
    
    # Actually, let's use a clean recursive approach with memoization for clarity,
    # but since * can cause exponential time without memoization, we'll use (pi, ni) pairs.
    
    from functools import lru_cache
    
    @lru_cache(maxsize=None)
    def match(pi, ni):
        # pi: current position in pattern
        # ni: current position in name
        if pi == n:
            return ni == m
        
        if pi >= n:
            return False
        
        p_char = pattern[pi]
        
        # Handle literal characters (non-special)
        if p_char not in ('*', '?', '['):
            if ni < m and p_char == name[ni]:
                return match(pi + 1, ni + 1)
            return False
        
        if p_char == '*':
            # * matches any run of characters (including empty)
            # Try matching zero characters first, then one, etc.
            # Optimization: skip consecutive *
            while pi + 1 < n and pattern[pi + 1] == '*':
                pi += 1
            # Try matching 0 chars, then 1, ..., up to remaining
            for k in range(m - ni + 1):
                if match(pi + 1, ni + k):
                    return True
            return False
        
        if p_char == '?':
            if ni < m:
                return match(pi + 1, ni + 1)
            return False
        
        if p_char == '[':
            # Find the closing ]
            # ] immediately after [ or [! is a literal
            j = pi + 1
            negated = False
            if j < n and pattern[j] == '!':
                negated = True
                j += 1
            
            # If ] is immediately after [ or [!, it's a literal
            if j < n and pattern[j] == ']':
                # This ] is literal, so we need to find the next ]
                j += 1
            
            # Now find the closing ]
            if j >= n:
                # Unterminated [, treat [ as literal
                if ni < m and pattern[pi] == name[ni]:
                    return match(pi + 1, ni + 1)
                return False
            
            # Find the actual closing ]
            close = j
            while close < n and pattern[close] != ']':
                close += 1
            
            if close >= n:
                # Unterminated [, treat [ as literal
                if ni < m and pattern[pi] == name[ni]:
                    return match(pi + 1, ni + 1)
                return False
            
            # The character set is pattern[j:close]
            # Now check if name[ni] is in the set
            if ni >= m:
                return False
            
            c = name[ni]
            in_set = False
            # Parse the character set
            k = j
            while k < close:
                if k + 2 < close and pattern[k + 1] == '-':
                    # Range pattern[k]-pattern[k+2]
                    start_c = pattern[k]
                    end_c = pattern[k + 2]
                    if start_c <= c <= end_c:
                        in_set = True
                        break
                    k += 3
                else:
                    if pattern[k] == c:
                        in_set = True
                        break
                    k += 1
            
            if negated:
                in_set = not in_set
            
            if in_set:
                return match(pi + close + 1, ni + 1)
            return False
        
        # Should not reach here
        return False
    
    return match(0, 0)
