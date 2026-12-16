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
            # i.e., try to match pattern[pattern_idx:] against name[name_idx:], name[name_idx+1:], ...
            for i in range(name_idx, len(name) + 1):
                if match_here(pattern_idx, i):
                    return True
            return False
        
        elif p_char == '?':
            # ? matches exactly one character
            if name_idx < len(name):
                return match_here(pattern_idx + 1, name_idx + 1)
            return False
        
        elif p_char == '[':
            # Find the closing ]
            # A ] immediately after [ or [! is a literal ]
            close_idx = -1
            start = pattern_idx + 1
            if start < len(pattern) and pattern[start] == '!':
                start += 1
            # Look for closing ]
            # If start < len(pattern) and pattern[start] == ']', then ] is literal, so look for next ]
            if start < len(pattern) and pattern[start] == ']':
                # First ] is literal, look for next ]
                for j in range(start + 1, len(pattern)):
                    if pattern[j] == ']':
                        close_idx = j
                        break
            else:
                for j in range(start, len(pattern)):
                    if pattern[j] == ']':
                        close_idx = j
                        break
            
            if close_idx == -1:
                # Unterminated [ is a literal [
                if name_idx < len(name) and name[name_idx] == '[':
                    return match_here(pattern_idx + 1, name_idx + 1)
                return False
            
            # We have a valid [ ... ]
            # Extract the sequence
            seq_start = pattern_idx + 1
            negated = False
            if seq_start < len(pattern) and pattern[seq_start] == '!':
                negated = True
                seq_start += 1
            
            # The characters in the set are pattern[seq_start:close_idx]
            # But we need to handle ranges like a-z
            # Build a set of characters that match
            # We'll check if name[name_idx] is in the set
            
            if name_idx >= len(name):
                return False
            
            c = name[name_idx]
            
            # Check if c is in the set defined by pattern[seq_start:close_idx]
            in_set = False
            i = seq_start
            while i < close_idx:
                if i + 2 < close_idx and pattern[i + 1] == '-':
                    # Range pattern[i] to pattern[i+2]
                    low = pattern[i]
                    high = pattern[i + 2]
                    if low <= c <= high:
                        in_set = True
                        break
                    i += 3
                else:
                    if c == pattern[i]:
                        in_set = True
                        break
                    i += 1
            
            if negated:
                in_set = not in_set
            
            if in_set:
                return match_here(pattern_idx + close_idx - pattern_idx + 1, name_idx + 1)
            return False
        
        else:
            # Literal character
            if name_idx < len(name) and name[name_idx] == p_char:
                return match_here(pattern_idx + 1, name_idx + 1)
            return False
    
    return match_here(0, 0)
