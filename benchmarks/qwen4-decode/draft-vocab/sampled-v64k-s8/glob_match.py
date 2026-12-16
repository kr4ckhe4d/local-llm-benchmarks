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
    # Given the complexity of * (which can match empty), a DFS with memoization is clean.
    
    from functools import lru_cache
    
    @lru_cache(maxsize=None)
    def dp(p, s):
        """Return True if pattern[p:] matches name[s:]."""
        if p == n:
            return s == m
        
        if pattern[p] == '*':
            # * can match empty, or match one char and continue
            # Option 1: * matches empty, so check pattern[p+1:] against name[s:]
            # Option 2: * matches name[s], so check pattern[p:] against name[s+1:]
            # But we need to be careful: * matches zero or more, so:
            # dp(p, s) = dp(p+1, s) or (s < m and dp(p, s+1))
            if dp(p + 1, s):
                return True
            if s < m:
                if dp(p, s + 1):
                    return True
            return False
        
        if s == m:
            return False
        
        c = pattern[p]
        
        if c == '?':
            return dp(p + 1, s + 1)
        
        if c == '[':
            # Find the closing ]
            # A ] immediately after [ or [! is a literal ]
            q = p + 1
            negated = False
            if q < n and pattern[q] == '!':
                negated = True
                q += 1
            
            # Now find the closing ]
            # If the first char after [ or [! is ], it's a literal
            start = q
            if q < n and pattern[q] == ']':
                # ] is literal, so we need to find the next ]
                q += 1
            
            # Find the closing ]
            close = q
            while close < n and pattern[close] != ']':
                close += 1
            
            if close == n:
                # Unterminated [, so [ is a literal
                return name[s] == '[' and dp(p + 1, s + 1)
            
            # Extract the sequence inside
            seq_start = start
            seq_end = close
            seq = pattern[seq_start:seq_end]
            
            # Check if name[s] is in the sequence
            ch = name[s]
            in_seq = False
            i = 0
            while i < len(seq):
                if i + 2 < len(seq) and seq[i + 1] == '-':
                    # Range
                    lo = seq[i]
                    hi = seq[i + 2]
                    if lo <= ch <= hi:
                        in_seq = True
                        break
                    i += 3
                else:
                    if ch == seq[i]:
                        in_seq = True
                        break
                    i += 1
            
            if negated:
                in_seq = not in_seq
            
            if in_seq:
                return dp(p + 1, s + 1)
            else:
                return False
        
        # Literal character
        if c == name[s]:
            return dp(p + 1, s + 1)
        return False
    
    return dp(0, 0)
