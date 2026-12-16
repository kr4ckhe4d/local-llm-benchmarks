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
        if i + 1 >= n:
            # Unterminated [
            return None, False, i + 1
        
        j = i + 1
        negated = False
        if j < n and pattern[j] == '!':
            negated = True
            j += 1
        
        # If ] is immediately after [ or [!, it's a literal ]
        if j < n and pattern[j] == ']':
            # The ] is part of the set
            chars = set()
            chars.add(']')
            j += 1
        else:
            chars = set()
        
        # Parse the rest of the bracket expression
        terminated = False
        while j < n:
            if pattern[j] == ']':
                terminated = True
                j += 1
                break
            # Check for range
            if j + 2 < n and pattern[j + 1] == '-':
                start = pattern[j]
                end = pattern[j + 2]
                # Add all chars in range
                for c in range(ord(start), ord(end) + 1):
                    chars.add(chr(c))
                j += 3
            else:
                chars.add(pattern[j])
                j += 1
        
        if not terminated:
            # Unterminated [
            return None, False, i + 1
        
        return chars, negated, j
    
    def _match(pattern, name, pi, ni):
        """
        Recursive match with memoization.
        pi: current index in pattern
        ni: current index in name
        """
        # Base case: both exhausted
        if pi == len(pattern) and ni == len(name):
            return True
        # Pattern exhausted but name not
        if pi == len(pattern):
            return False
        # Name exhausted but pattern not
        if ni == len(name):
            # Only match if remaining pattern is all *
            while pi < len(pattern) and pattern[pi] == '*':
                pi += 1
            return pi == len(pattern)
        
        c = pattern[pi]
        
        if c == '*':
            # * matches any run including empty
            # Try matching 0, 1, 2, ... characters
            # Optimization: skip consecutive *
            while pi < len(pattern) and pattern[pi] == '*':
                pi += 1
            # Now try to match from pi with name starting at ni, ni+1, ...
            for k in range(ni, len(name) + 1):
                if _match(pattern, name, pi, k):
                    return True
            return False
        elif c == '?':
            # ? matches exactly one character
            if _match(pattern, name, pi + 1, ni + 1):
                return True
            return False
        elif c == '[':
            chars, negated, next_pi = _parse_bracket(pattern, pi)
            if chars is None:
                # Unterminated [, treat as literal [
                if name[ni] == '[' and _match(pattern, name, pi + 1, ni + 1):
                    return True
                return False
            else:
                # Check if name[ni] matches the bracket expression
                if negated:
                    if name[ni] not in chars:
                        if _match(pattern, name, next_pi, ni + 1):
                            return True
                else:
                    if name[ni] in chars:
                        if _match(pattern, name, next_pi, ni + 1):
                            return True
                return False
        else:
            # Literal character
            if name[ni] == c and _match(pattern, name, pi + 1, ni + 1):
                return True
            return False
    
    return _match(pattern, name, 0, 0)
