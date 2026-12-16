def glob_match(pattern, name):
    """
    Match pattern against name using fnmatch.fnmatchcase semantics.
    Supports:
      * - any run of characters (including empty)
      ? - exactly one character
      [abc] - character class
      [a-z] - range
      [!abc] - negated class
      ] immediately after [ or [! is a literal
      Unterminated [ is a literal [
    Match is anchored to the whole string.
    """
    # We'll use a recursive approach with memoization, or iterative backtracking.
    # Let's do it with a recursive helper that returns (match, next_index) or uses
    # a standard approach: try to match pattern[i:] against name[j:].
    
    def match_from(pi, ni):
        """
        Try to match pattern[pi:] against name[ni:].
        Returns True if they match.
        """
        # If pattern is exhausted, name must also be exhausted
        if pi == len(pattern):
            return ni == len(name)
        
        c = pattern[pi]
        
        if c == '*':
            # '*' matches any run of characters (including empty)
            # Try matching zero chars first, then one, etc.
            # To avoid exponential time, we can use a smarter approach:
            # For each possible length k (0 to len(name)-ni), try to match
            # pattern[pi+1:] against name[ni+k:]
            # But this can be O(n*m) in worst case. Let's use a more efficient
            # backtracking: try k=0, then if that fails, try k=1, etc.
            # Actually, a common trick: for '*', we can try to match the rest
            # of the pattern against every suffix of the remaining name.
            # We'll iterate through possible positions.
            for k in range(len(name) - ni + 1):
                if match_from(pi + 1, ni + k):
                    return True
            return False
        
        elif c == '?':
            # '?' matches exactly one character
            if ni < len(name):
                return match_from(pi + 1, ni + 1)
            return False
        
        elif c == '[':
            # Parse the character class
            # Find the closing ']'
            # A ']' immediately after '[' or '[!' is a literal
            j = pi + 1
            negate = False
            if j < len(pattern) and pattern[j] == '!':
                negate = True
                j += 1
            
            # Check if next char is ']' (literal ])
            if j < len(pattern) and pattern[j] == ']':
                # ']' is a literal part of the class
                # Find the actual closing ']'
                k = j + 1
                while k < len(pattern) and pattern[k] != ']':
                    k += 1
                if k >= len(pattern):
                    # Unterminated '[' -> treat as literal '['
                    if ni < len(name) and name[ni] == '[':
                        return match_from(pi + 1, ni + 1)
                    return False
                # The class is pattern[j:k+1]
                class_str = pattern[j:k+1]
                next_pi = k + 1
            else:
                # Normal case: find the closing ']'
                k = j
                while k < len(pattern) and pattern[k] != ']':
                    k += 1
                if k >= len(pattern):
                    # Unterminated '[' -> treat as literal '['
                    if ni < len(name) and name[ni] == '[':
                        return match_from(pi + 1, ni + 1)
                    return False
                # The class is pattern[j:k+1]
                class_str = pattern[j:k+1]
                next_pi = k + 1
            
            # Now check if name[ni] matches the class
            if ni >= len(name):
                return False
            
            ch = name[ni]
            matched = False
            # Parse the class_str which starts after any '!'
            # class_str includes the leading ']' if it was literal, and the rest
            # Actually, class_str is the content between [ and ] (inclusive of the first ] if literal)
            # Let me re-parse: the actual characters in the class are in class_str
            # We need to parse ranges and individual chars
            
            # Parse the class content
            idx = 0
            while idx < len(class_str):
                # Check for range: char '-' char
                if idx + 2 < len(class_str) and class_str[idx + 1] == '-':
                    start_c = class_str[idx]
                    end_c = class_str[idx + 2]
                    if start_c <= ch <= end_c:
                        matched = True
                        break
                    idx += 3
                else:
                    if class_str[idx] == ch:
                        matched = True
                        break
                    idx += 1
            
            if negate:
                matched = not matched
            
            if matched:
                return match_from(next_pi, ni + 1)
            return False
        
        else:
            # Literal character
            if ni < len(name) and name[ni] == c:
                return match_from(pi + 1, ni + 1)
            return False
    
    # To prevent stack overflow for long strings, we could use an iterative
    # approach, but for simplicity, let's add memoization.
    # Actually, the recursive approach with '*' can be O(n*m) which is fine.
    # But let's use memoization to be safe.
    
    from functools import lru_cache
    
    @lru_cache(maxsize=None)
    def match_from(pi, ni):
        if pi == len(pattern):
            return ni == len(name)
        
        c = pattern[pi]
        
        if c == '*':
            for k in range(len(name) - ni + 1):
                if match_from(pi + 1, ni + k):
                    return True
            return False
        
        elif c == '?':
            if ni < len(name):
                return match_from(pi + 1, ni + 1)
            return False
        
        elif c == '[':
            j = pi + 1
            negate = False
            if j < len(pattern) and pattern[j] == '!':
                negate = True
                j += 1
            
            if j < len(pattern) and pattern[j] == ']':
                k = j + 1
                while k < len(pattern) and pattern[k] != ']':
                    k += 1
                if k >= len(pattern):
                    if ni < len(name) and name[ni] == '[':
                        return match_from(pi + 1, ni + 1)
                    return False
                class_str = pattern[j:k+1]
                next_pi = k + 1
            else:
                k = j
                while k < len(pattern) and pattern[k] != ']':
                    k += 1
                if k >= len(pattern):
                    if ni < len(name) and name[ni] == '[':
                        return match_from(pi + 1, ni + 1)
                    return False
                class_str = pattern[j:k+1]
                next_pi = k + 1
            
            if ni >= len(name):
                return False
            
            ch = name[ni]
            matched = False
            idx = 0
            while idx < len(class_str):
                if idx + 2 < len(class_str) and class_str[idx + 1] == '-':
                    start_c = class_str[idx]
                    end_c = class_str[idx + 2]
                    if start_c <= ch <= end_c:
                        matched = True
                        break
                    idx += 3
                else:
                    if class_str[idx] == ch:
                        matched = True
                        break
                    idx += 1
            
            if negate:
                matched = not matched
            
            if matched:
                return match_from(next_pi, ni + 1)
            return False
        
        else:
            if ni < len(name) and name[ni] == c:
                return match_from(pi + 1, ni + 1)
            return False
    
    result = match_from(0, 0)
    match_from.cache_clear()
    return result
