def glob_match(pattern, name):
    """
    Match a name against a glob pattern with fnmatch.fnmatchcase semantics.
    
    Supports:
    - * : matches any sequence of characters (including empty)
    - ? : matches exactly one character
    - [seq] : matches any single character in seq
    - [!seq] : matches any single character not in seq
    - ] immediately after [ or [! is a literal ]
    - Unterminated [ is treated as a literal [
    
    The match is anchored to the whole string.
    """
    def match_here(pattern_idx, name_idx):
        """
        Recursively match pattern[pattern_idx:] against name[name_idx:].
        Returns True if they match.
        """
        # Base case: both exhausted
        if pattern_idx >= len(pattern) and name_idx >= len(name):
            return True
        # Pattern exhausted but name remains -> no match
        if pattern_idx >= len(pattern):
            return False
        # Name exhausted but pattern remains
        if name_idx >= len(name):
            # Check if remaining pattern can match empty string
            # Only possible if all remaining are *
            while pattern_idx < len(pattern) and pattern[pattern_idx] == '*':
                pattern_idx += 1
            return pattern_idx >= len(pattern)
        
        p_char = pattern[pattern_idx]
        
        if p_char == '*':
            # * matches any sequence including empty
            # Skip consecutive *
            while pattern_idx < len(pattern) and pattern[pattern_idx] == '*':
                pattern_idx += 1
            # Now pattern_idx points to non-* or end
            # Try matching empty, then one char, two chars, etc.
            # First try matching empty (i.e., skip the *)
            if match_here(pattern_idx, name_idx):
                return True
            # Then try matching one char, then the rest
            # We need to consume characters from name
            # Try all possible lengths: 0, 1, 2, ...
            # But we already tried 0. Try 1, 2, ...
            for i in range(name_idx, len(name) + 1):
                # Actually, we tried empty above. Now try consuming 1, 2, ... chars
                # But this is inefficient. Let's restructure.
                # Better: try matching with 0 chars consumed (done), then 1, 2, ...
                pass
            # Let me restructure: try all possible positions in name
            # We already tried name_idx (empty match). Now try name_idx+1, name_idx+2, ...
            for next_name_idx in range(name_idx + 1, len(name) + 1):
                if match_here(pattern_idx, next_name_idx):
                    return True
            return False
        
        elif p_char == '?':
            # Matches exactly one character
            if name_idx < len(name):
                return match_here(pattern_idx + 1, name_idx + 1)
            return False
        
        elif p_char == '[':
            # Parse the bracket expression
            # Find the closing ]
            # A ] immediately after [ or [! is a literal ]
            i = pattern_idx + 1
            negated = False
            if i < len(pattern) and pattern[i] == '!':
                negated = True
                i += 1
            
            # Check if ] is immediately after [ or [!
            # If pattern[i] == ']' and it's the first char in the bracket, it's literal
            # We need to find the closing ]
            # The closing ] is the first ] that is not immediately after [ or [!
            # Actually, per the spec: "A ] immediately after [ or [! is a literal"
            # So if we see ] as the first character inside the brackets, it's part of the set.
            
            # Find the closing bracket
            close_idx = -1
            j = i
            while j < len(pattern):
                if pattern[j] == ']':
                    # Check if this ] is immediately after [ or [!
                    # That is, if j == pattern_idx + 1 or (negated and j == pattern_idx + 2)
                    if j == pattern_idx + 1 or (negated and j == pattern_idx + 2):
                        # This ] is a literal, continue looking
                        j += 1
                        continue
                    else:
                        close_idx = j
                        break
                j += 1
            
            if close_idx == -1:
                # Unterminated [ is a literal [
                # Match literal [
                if name_idx < len(name) and name[name_idx] == '[':
                    return match_here(pattern_idx + 1, name_idx + 1)
                return False
            
            # Extract the set contents
            set_contents = pattern[i:close_idx]
            pattern_idx_after = close_idx + 1
            
            if name_idx >= len(name):
                return False
            
            c = name[name_idx]
            
            # Check if c is in the set
            in_set = False
            # Parse the set_contents which may contain ranges like a-z
            k = 0
            while k < len(set_contents):
                if k + 2 < len(set_contents) and set_contents[k + 1] == '-':
                    # Possible range
                    start = set_contents[k]
                    end = set_contents[k + 2]
                    if start <= c <= end:
                        in_set = True
                        break
                    k += 3
                else:
                    if set_contents[k] == c:
                        in_set = True
                        break
                    k += 1
            
            if negated:
                in_set = not in_set
            
            if in_set:
                return match_here(pattern_idx_after, name_idx + 1)
            return False
        
        else:
            # Literal character
            if name_idx < len(name) and name[name_idx] == p_char:
                return match_here(pattern_idx + 1, name_idx + 1)
            return False
    
    return match_here(0, 0)
