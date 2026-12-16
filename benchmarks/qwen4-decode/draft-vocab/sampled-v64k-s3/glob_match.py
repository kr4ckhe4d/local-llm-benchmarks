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
    # Let's do it with a recursive helper that returns (index_in_name, True/False)
    # Actually, let's do a simple recursive match with backtracking on *.

    def match(pattern_idx, name_idx):
        # Base case: both exhausted
        if pattern_idx == len(pattern) and name_idx == len(name):
            return True
        # Pattern exhausted but name not
        if pattern_idx == len(pattern):
            return False
        # Name exhausted but pattern not
        if name_idx == len(name):
            # Check if remaining pattern can match empty string
            # Only * can match empty; ? and [ ] cannot
            # So we need to see if all remaining pattern chars are *
            # Actually, we can just recurse: if next is *, try matching empty
            # But to avoid infinite recursion, handle it here:
            # If remaining pattern is all '*', return True
            # Otherwise, return False
            # But careful: [ ] could have issues? No, [ ] requires at least one char.
            # ? requires one char. So only * can match empty.
            # Let's just check: can the rest of the pattern match empty?
            return _can_match_empty(pattern, pattern_idx)

        p = pattern[pattern_idx]

        if p == '*':
            # * matches any run including empty
            # Try matching 0, 1, 2, ... characters
            for i in range(name_idx, len(name) + 1):
                if match(pattern_idx + 1, i):
                    return True
            return False

        elif p == '?':
            # ? matches exactly one character
            return match(pattern_idx + 1, name_idx + 1)

        elif p == '[':
            # Parse the character class
            class_end, negated = _parse_class(pattern, pattern_idx)
            if class_end is None:
                # Unterminated [ is a literal [
                if name_idx < len(name) and name[name_idx] == '[':
                    return match(pattern_idx + 1, name_idx + 1)
                return False
            else:
                # class_end is the index of ']'
                # The class content is pattern[pattern_idx+1 : class_end]
                # negated is True if [!...]
                char = name[name_idx]
                if _char_in_class(char, pattern, pattern_idx, class_end, negated):
                    return match(class_end + 1, name_idx + 1)
                return False

        else:
            # Literal character
            if name_idx < len(name) and name[name_idx] == p:
                return match(pattern_idx + 1, name_idx + 1)
            return False

    def _can_match_empty(pattern, idx):
        """Check if pattern[idx:] can match an empty string."""
        i = idx
        while i < len(pattern):
            if pattern[i] == '*':
                i += 1
            else:
                return False
        return True

    def _parse_class(pattern, start):
        """
        Parse a character class starting at pattern[start] which is '['.
        Returns (end_idx, negated) where end_idx is the index of the closing ']',
        or (None, False) if unterminated.
        """
        i = start + 1
        negated = False
        if i < len(pattern) and pattern[i] == '!':
            negated = True
            i += 1
        # Now look for ']'
        # A ']' immediately after '[' or '[!' is a literal
        if i < len(pattern) and pattern[i] == ']':
            # This ] is a literal, so we need to find the next ]
            i += 1
        # Now find the closing ]
        while i < len(pattern):
            if pattern[i] == ']':
                return (i, negated)
            i += 1
        # Unterminated
        return (None, False)

    def _char_in_class(char, pattern, start, end, negated):
        """
        Check if char is in the character class pattern[start+1:end].
        start is index of '[', end is index of ']'.
        """
        # The class content is pattern[start+1 : end]
        # But if negated, the content starts at start+2 (after '!')
        # Actually, we need to be careful about the literal ] case.
        # Let's re-extract: the content between [ and ]
        # If negated, first char after [ is !, so content is pattern[start+2:end]
        # If not negated, content is pattern[start+1:end]
        # But wait: if there's a literal ] right after [ or [!, it's part of the class.
        # _parse_class already handled that by finding the correct end.
        # So the content is pattern[start+1:end] if not negated, pattern[start+2:end] if negated.
        # Actually no: _parse_class returns end as the index of the closing ].
        # The content is everything between [ and ].
        # If negated, the first char of content is !, but ! is not a literal char in the class,
        # it's a modifier. So the actual class chars are pattern[start+2:end].
        # If not negated, the class chars are pattern[start+1:end].

        if negated:
            content_start = start + 2
        else:
            content_start = start + 1

        found = False
        i = content_start
        while i < end:
            c = pattern[i]
            if i + 2 < end and pattern[i + 1] == '-':
                # Range: c - pattern[i+2]
                low = c
                high = pattern[i + 2]
                if low <= char <= high:
                    found = True
                    break
                i += 3
            else:
                if char == c:
                    found = True
                    break
                i += 1

        if negated:
            return not found
        else:
            return found

    return match(0, 0)
