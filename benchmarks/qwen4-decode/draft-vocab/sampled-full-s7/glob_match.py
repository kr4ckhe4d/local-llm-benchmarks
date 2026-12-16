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
    
    def match_here(pat, s):
        """
        Try to match pattern pat against string s, both consumed from start.
        Returns True if full match, False otherwise.
        """
        while pat:
            if pat[0] == '*':
                # Skip consecutive stars
                while pat and pat[0] == '*':
                    pat = pat[1:]
                # If pattern is exhausted, match succeeds
                if not pat:
                    return True
                # Try matching the rest of pattern at every position in s
                for i in range(len(s) + 1):
                    if match_here(pat, s[i:]):
                        return True
                return False
            elif pat[0] == '?':
                if not s:
                    return False
                pat = pat[1:]
                s = s[1:]
            elif pat[0] == '[':
                # Find the closing ]
                # A ] immediately after [ or [! is a literal
                j = 1
                if j < len(pat) and pat[j] == '!':
                    j += 1
                # Check if next char is ], which is literal
                if j < len(pat) and pat[j] == ']':
                    j += 1
                # Now find the closing ]
                while j < len(pat) and pat[j] != ']':
                    j += 1
                
                if j >= len(pat):
                    # Unterminated [ is literal
                    if not s or s[0] != '[':
                        return False
                    pat = pat[1:]
                    s = s[1:]
                else:
                    # Extract the character class content
                    negated = j > 1 and pat[1] == '!'
                    start = 1 if negated else 0
                    content = pat[start:j]
                    
                    # Check if s has a character
                    if not s:
                        return False
                    ch = s[0]
                    
                    # Check if ch is in the character class
                    in_class = False
                    k = 0
                    while k < len(content):
                        if k + 2 < len(content) and content[k+1] == '-':
                            # Range: content[k] - content[k+2]
                            lo = content[k]
                            hi = content[k+2]
                            if lo <= ch <= hi:
                                in_class = True
                                break
                            k += 3
                        else:
                            if ch == content[k]:
                                in_class = True
                                break
                            k += 1
                    
                    if in_class == negated:
                        return False
                    
                    pat = pat[j+1:]
                    s = s[1:]
            else:
                # Literal character
                if not s or s[0] != pat[0]:
                    return False
                pat = pat[1:]
                s = s[1:]
        
        return not s
    
    return match_here(pattern, name)
