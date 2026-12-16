def glob_match(pattern, name):
    """
    Match a name against a glob pattern, implementing fnmatch.fnmatchcase semantics.
    
    Supports:
    - * : matches any sequence of characters (including empty)
    - ? : matches exactly one character
    - [seq] : matches any character in seq
    - [!seq] : matches any character NOT in seq
    - [a-z] : range within brackets
    - ] immediately after [ or [! is a literal ]
    - Unterminated [ is treated as literal [
    
    The match is anchored to the entire string.
    """
    
    def match_bracket(pattern, pos, name, npos):
        """
        Try to match a bracket expression starting at pattern[pos] (which is '[').
        Returns (matched, new_pattern_pos, new_name_pos) or (False, pos, npos) if no match.
        """
        if pos >= len(pattern) or pattern[pos] != '[':
            return False, pos, npos
        
        pos += 1  # skip '['
        negated = False
        if pos < len(pattern) and pattern[pos] == '!':
            negated = True
            pos += 1
        
        # Check if ] is immediately after [ or [! -> literal ]
        if pos < len(pattern) and pattern[pos] == ']':
            # The ] is a literal, so we need to find the closing ]
            # Actually, per the spec: "A ] immediately after [ or [! is a literal."
            # This means the first ] after [ or [! is part of the set, not the closing bracket.
            # So we need to continue looking for the actual closing ].
            pass
        
        # Find the closing ]
        # We need to scan for the closing ]
        # The first ] after [ or [! that is not immediately following [ or [! is the closing one?
        # Wait, let me re-read: "A ] immediately after [ or [! is a literal."
        # So if pattern is "[]]", the first ] is literal, and the second ] closes.
        # If pattern is "[!]]", the first ] after ! is literal, second ] closes.
        
        # Let's scan: we need to find the position of the closing ]
        # Start from current pos
        if pos >= len(pattern):
            # Unterminated [
            return False, pos - 1, npos  # treat [ as literal, so backtrack
        
        # Scan for closing ]
        close_pos = -1
        i = pos
        while i < len(pattern):
            if pattern[i] == ']':
                # Check if this is the "immediately after [ or [!" case
                # That would be if i == pos (the first char after [ or [!)
                # Actually, we already advanced past [ and optionally !
                # So if i == pos, it's the first char, which is literal if it's ]
                # But we need to find the CLOSING ], which is the first ] that is NOT the literal one
                # Hmm, let me think again.
                
                # The rule: ] immediately after [ or [! is a literal.
                # So in "[]a]", the first ] is literal, and the second ] closes.
                # In "[a]b]", the first ] after a closes the bracket.
                
                # So: if this ] is at position i, and i == pos (i.e., it's the first char after [ or [!),
                # then it's a literal, and we continue scanning.
                # Otherwise, it's the closing bracket.
                
                if i == pos:
                    # This is the literal ] (immediately after [ or [!)
                    # Continue scanning for the actual closing ]
                    i += 1
                    continue
                else:
                    close_pos = i
                    break
            i += 1
        
        if close_pos == -1:
            # No closing ] found, so [ is a literal
            return False, pos - 1, npos
        
        # Now we have the bracket expression from pos to close_pos-1 (the characters inside)
        # The inside is pattern[pos:close_pos]
        inside = pattern[pos:close_pos]
        
        # Now check if name[npos] matches the bracket expression
        if npos >= len(name):
            return False, close_pos + 1, npos
        
        c = name[npos]
        
        # Check if c is in the bracket expression
        # Handle ranges like a-z
        in_set = False
        j = 0
        while j < len(inside):
            if j + 2 < len(inside) and inside[j+1] == '-':
                # Range
                start_c = inside[j]
                end_c = inside[j+2]
                if start_c <= c <= end_c:
                    in_set = True
                    break
                j += 3
            else:
                if c == inside[j]:
                    in_set = True
                    break
                j += 1
        
        if negated:
            in_set = not in_set
        
        if in_set:
            return True, close_pos + 1, npos + 1
        else:
            return False, close_pos + 1, npos
    
    # Use recursive matching with memoization
    from functools import lru_cache
    
    @lru_cache(maxsize=None)
    def match(p, n):
        """
        Match pattern[p:] against name[n:].
        Returns True if it matches.
        """
        # Base case: both empty
        if p == len(pattern) and n == len(name):
            return True
        if p == len(pattern):
            return False
        if n == len(name):
            # Only match if remaining pattern is all *
            for i in range(p, len(pattern)):
                if pattern[i] != '*':
                    return False
            return True
        
        c = pattern[p]
        
        if c == '*':
            # * matches any sequence (including empty)
            # Try matching 0, 1, 2, ... characters
            # Skip consecutive * to avoid redundant work
            q = p
            while q < len(pattern) and pattern[q] == '*':
                q += 1
            # Now try matching pattern[q:] against name[n+k:] for k = 0, 1, ..., len(name)-n
            for k in range(len(name) - n + 1):
                if match(q, n + k):
                    return True
            return False
        
        elif c == '?':
            # ? matches exactly one character
            if match(p + 1, n + 1):
                return True
            return False
        
        elif c == '[':
            matched, new_p, new_n = match_bracket(pattern, p, name, n)
            if matched and match(new_p, new_n):
                return True
            return False
        
        else:
            # Literal character
            if c == name[n] and match(p + 1, n + 1):
                return True
            return False
    
    return match(0, 0)
