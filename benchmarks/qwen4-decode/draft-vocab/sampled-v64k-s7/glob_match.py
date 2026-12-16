def glob_match(pattern, name):
    """
    Match a string against a glob pattern with fnmatch.fnmatchcase semantics.
    Supports:
      - * : matches any sequence of characters (including empty)
      - ? : matches exactly one character
      - [seq] : matches any character in seq
      - [!seq] : matches any character NOT in seq
      - [a-z] : range within character class
      - ] immediately after [ or [! is a literal ]
      - Unterminated [ is treated as literal [
    Matching is anchored to the whole string.
    """
    
    def match_here(pat, p, name, s):
        """
        Recursive matcher.
        pat: the pattern string
        p: current index in pattern
        name: the string to match
        s: current index in name
        Returns True if pat[p:] matches name[s:]
        """
        # If pattern is exhausted, name must also be exhausted
        if p == len(pat):
            return s == len(name)
        
        c = pat[p]
        
        if c == '*':
            # Skip consecutive stars
            while p < len(pat) and pat[p] == '*':
                p += 1
            # Now pat[p] is either end of pattern or a non-star char
            if p == len(pat):
                # Rest of pattern is all stars, matches anything remaining
                return True
            # Try matching from each position in name
            for i in range(s, len(name) + 1):
                if match_here(pat, p, name, i):
                    return True
            return False
        
        elif c == '?':
            # Matches exactly one character
            if s < len(name):
                return match_here(pat, p + 1, name, s + 1)
            return False
        
        elif c == '[':
            # Check for unterminated [
            # Find the closing ]
            # A ] immediately after [ or [! is a literal ]
            q = p + 1
            negate = False
            if q < len(pat) and pat[q] == '!':
                negate = True
                q += 1
            # If ] is immediately after [ or [!, it's a literal ]
            if q < len(pat) and pat[q] == ']':
                q += 1
            # Now find the closing ]
            found = False
            while q < len(pat):
                if pat[q] == ']':
                    found = True
                    break
                q += 1
            
            if not found:
                # Unterminated [ is a literal [
                if s < len(name) and name[s] == '[':
                    return match_here(pat, p + 1, name, s + 1)
                return False
            
            # Parse the character class from pat[p+1:q]
            # The class content is pat[p+1:q], with possible ! at start
            class_start = p + 1
            if negate:
                class_start += 1
            class_content = pat[class_start:q]
            
            # Check if name[s] is in the class
            if s < len(name):
                ch = name[s]
                in_class = False
                i = 0
                while i < len(class_content):
                    if i + 2 < len(class_content) and class_content[i+1] == '-':
                        # Range
                        low = class_content[i]
                        high = class_content[i+2]
                        if low <= ch <= high:
                            in_class = True
                            break
                        i += 3
                    else:
                        if ch == class_content[i]:
                            in_class = True
                            break
                        i += 1
                
                if negate:
                    in_class = not in_class
                
                if in_class:
                    return match_here(pat, q + 1, name, s + 1)
            return False
        
        else:
            # Literal character
            if s < len(name) and name[s] == c:
                return match_here(pat, p + 1, name, s + 1)
            return False
    
    return match_here(pattern, 0, name, 0)
