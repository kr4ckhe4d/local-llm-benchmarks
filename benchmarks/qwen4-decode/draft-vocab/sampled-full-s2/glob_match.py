def glob_match(pattern, name):
    """
    Implement fnmatch.fnmatchcase semantics from scratch.
    
    Supports:
    - * : matches any run of characters (including empty)
    - ? : matches exactly one character
    - [abc] : matches any one of the characters a, b, c
    - [a-z] : matches any character in the range a to z
    - [!abc] : matches any character not in the set
    - ] immediately after [ or [! is a literal
    - unterminated [ is a literal [
    - Match is anchored to the whole string
    """
    def _parse_bracket(pattern, i):
        """
        Parse a bracket expression starting at pattern[i] which is '['.
        Returns (matched_chars_set, negated, next_index) where matched_chars_set
        is a set of characters, negated is a bool, and next_index is the index
        after the closing ']'.
        If unterminated, returns (None, False, i + 1) indicating literal '['.
        """
        n = len(pattern)
        if i >= n:
            return None, False, i + 1
        
        # pattern[i] is '['
        j = i + 1
        negated = False
        if j < n and pattern[j] == '!':
            negated = True
            j += 1
        
        chars = set()
        first_char_seen = False
        
        if j >= n:
            # No characters after [, unterminated
            return None, False, i + 1
        
        # Check if first char is ']' - it's literal
        if pattern[j] == ']':
            chars.add(']')
            first_char_seen = True
            j += 1
        
        while j < n:
            if pattern[j] == ']':
                if first_char_seen:
                    # Terminated bracket expression
                    return chars, negated, j + 1
                else:
                    # This ']' is literal (but we already handled first char case)
                    # Actually, if we're here and pattern[j] == ']' and not first_char_seen,
                    # that means the first char wasn't ']', so this ']' closes the bracket
                    # Wait, let me reconsider.
                    # If j points to ']' and we haven't seen any chars yet (first_char_seen is False),
                    # but we already checked if pattern[i+1] (or i+2 if negated) is ']' and added it.
                    # So if we're in the loop and pattern[j] == ']', it should close the bracket.
                    return chars, negated, j + 1
            
            c = pattern[j]
            # Check for range
            if j + 2 < n and pattern[j + 1] == '-':
                end_char = pattern[j + 2]
                # Verify end_char is not ']' (unless it's the closing one, but we check that)
                # Actually, we need to make sure j+2 is not the closing ']'
                if end_char != ']':
                    # Add all chars in range
                    for ch in range(ord(c), ord(end_char) + 1):
                        chars.add(chr(ch))
                    j += 3
                    first_char_seen = True
                    continue
            
            chars.add(c)
            first_char_seen = True
            j += 1
        
        # Reached end of pattern without finding ']'
        return None, False, i + 1
    
    # Use recursive matching with memoization
    # State: (p_idx, n_idx)
    from functools import lru_cache
    
    @lru_cache(maxsize=None)
    def match(p_idx, n_idx):
        """Return True if pattern[p_idx:] matches name[n_idx:]"""
        # Base case: both exhausted
        if p_idx == len(pattern) and n_idx == len(name):
            return True
        # Pattern exhausted but name not
        if p_idx == len(pattern):
            return False
        # Name exhausted but pattern not
        if n_idx == len(name):
            # Pattern must be all '*' from here on
            for k in range(p_idx, len(pattern)):
                if pattern[k] != '*':
                    return False
            return True
        
        p_char = pattern[p_idx]
        
        if p_char == '*':
            # '*' matches any run of characters (including empty)
            # Try matching zero or more characters
            # We can try: skip the * (match 0 chars) or consume one char and keep *
            # To avoid exponential blowup, we try all possibilities
            # Option 1: * matches empty string
            if match(p_idx + 1, n_idx):
                return True
            # Option 2: * matches at least one character
            # We need to be careful: consecutive *'s should be treated as one *
            # Actually, let's just try consuming one character at a time
            # But we should skip consecutive *'s first to optimize
            next_p = p_idx + 1
            while next_p < len(pattern) and pattern[next_p] == '*':
                next_p += 1
            
            # Try consuming characters from name
            for n_idx2 in range(n_idx, len(name) + 1):
                if match(next_p, n_idx2):
                    return True
            return False
        
        elif p_char == '?':
            # '?' matches exactly one character
            return match(p_idx + 1, n_idx + 1)
        
        elif p_char == '[':
            # Parse bracket expression
            chars, negated, next_p = _parse_bracket(pattern, p_idx)
            if chars is None:
                # Unterminated [, treat as literal '['
                if n_idx < len(name) and name[n_idx] == '[':
                    return match(p_idx + 1, n_idx + 1)
                return False
            
            c = name[n_idx]
            if negated:
                if c not in chars:
                    return match(next_p, n_idx + 1)
                return False
            else:
                if c in chars:
                    return match(next_p, n_idx + 1)
                return False
        
        else:
            # Literal character
            if n_idx < len(name) and name[n_idx] == p_char:
                return match(p_idx + 1, n_idx + 1)
            return False
    
    return match(0, 0)
