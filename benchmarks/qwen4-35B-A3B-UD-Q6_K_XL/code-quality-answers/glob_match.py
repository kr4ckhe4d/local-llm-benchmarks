def glob_match(pattern, name):
    """Match name against pattern using fnmatch.fnmatchcase semantics.
    
    Supports:
      *   - matches any sequence of characters (including empty)
      ?   - matches exactly one character
      [abc] - matches one character in the set
      [a-z] - matches one character in the range
      [!abc] - matches one character NOT in the set
      A ']' immediately after '[' or '[!' is treated as a literal.
      An unterminated '[' is treated as a literal '['.
    """
    def parse_bracket(pat, i):
        """Try to parse a bracket expression starting at pat[i] (which is '[').
        Returns (set_of_chars, negated, end_index) or None if unterminated.
        end_index is the index after the closing ']'.
        """
        i += 1  # skip '['
        negated = False
        if i < len(pat) and pat[i] == '!':
            negated = True
            i += 1
        
        # Collect characters in the set
        chars = set()
        first = True
        while i < len(pat):
            if pat[i] == ']' and not first:
                # End of bracket expression
                return (chars, negated, i + 1)
            # Handle ']' as first char (literal)
            first = False
            # Check for range
            if i + 2 < len(pat) and pat[i + 2] == ']' and pat[i + 1] == '-':
                # range like a-z
                start_ch = pat[i]
                end_ch = pat[i + 2]
                for c in range(ord(start_ch), ord(end_ch) + 1):
                    chars.add(chr(c))
                i += 3
            else:
                chars.add(pat[i])
                i += 1
        
        # Unterminated bracket expression
        return None

    def match(p, pi, s, si):
        """Recursive matching with memoization-friendly structure."""
        # Use iterative approach with backtracking for '*'
        star_p = -1
        star_s = -1
        
        while si < len(s) or pi < len(p):
            if pi < len(p):
                c = p[pi]
                if c == '*':
                    # Try to match '*' with zero characters first, remember position
                    star_p = pi
                    star_s = si
                    pi += 1
                    continue
                elif c == '?':
                    if si < len(s):
                        pi += 1
                        si += 1
                        continue
                elif c == '[':
                    # Try to parse bracket expression
                    result = parse_bracket(p, pi)
                    if result is None:
                        # Unterminated '[' - treat as literal '['
                        if si < len(s) and s[si] == '[':
                            pi += 1
                            si += 1
                            continue
                        else:
                            # No match, try backtracking
                            if star_p != -1:
                                star_s += 1
                                pi = star_p + 1
                                si = star_s
                                continue
                            else:
                                return False
                    else:
                        chars, negated, end_idx = result
                        if si < len(s):
                            in_set = s[si] in chars
                            if negated:
                                if not in_set:
                                    pi = end_idx
                                    si += 1
                                    continue
                            else:
                                if in_set:
                                    pi = end_idx
                                    si += 1
                                    continue
                        # No match
                        if star_p != -1:
                            star_s += 1
                            pi = star_p + 1
                            si = star_s
                            continue
                        else:
                            return False
                else:
                    # Literal character
                    if si < len(s) and s[si] == c:
                        pi += 1
                        si += 1
                        continue
            else:
                # Pattern exhausted, but string not exhausted
                break
            
            # If we get here, current position doesn't match
            # Try backtracking with last '*'
            if star_p != -1:
                star_s += 1
                pi = star_p + 1
                si = star_s
                continue
            else:
                return False
        
        # Both pattern and string should be exhausted
        # But there might be trailing '*' in pattern
        while pi < len(p) and p[pi] == '*':
            pi += 1
        
        return pi == len(p) and si == len(s)
    
    return match(pattern, 0, name, 0)
