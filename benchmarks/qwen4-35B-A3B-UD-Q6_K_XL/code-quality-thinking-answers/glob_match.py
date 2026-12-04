def glob_match(pattern, name):
    """Match `name` against `pattern` using fnmatch.fnmatchcase semantics.

    Metacharacters:
        *        any run of characters, including the empty run
        ?        exactly one character
        [abc]    one character from the set
        [a-z]    one character in the range (inclusive, codepoint order)
        [!abc]   one character NOT in the set  (also [!a-z])

    A ']' immediately after '[' or '[!' is a literal ']'.
    A '[' with no matching ']' is a literal '['.
    The pattern must match the whole of `name` (anchored both ends).
    Matching is case sensitive.
    """
    # ---- compile the pattern into a flat list of tokens ----------------
    tokens = []
    i, n = 0, len(pattern)
    while i < n:
        c = pattern[i]
        i += 1
        if c == '*':
            if not tokens or tokens[-1][0] != 'star':   # collapse '**' -> '*'
                tokens.append(('star',))
        elif c == '?':
            tokens.append(('any',))
        elif c == '[':
            j = i                       # first index inside the brackets
            neg = False
            if j < n and pattern[j] == '!':
                neg = True
                j += 1
            if j < n and pattern[j] == ']':
                j += 1                  # ']' right after '[' or '[!' is literal
            while j < n and pattern[j] != ']':
                j += 1
            if j >= n:                  # unterminated: '[' is an ordinary char
                tokens.append(('lit', '['))
                # `i` still points just past the '[', so scanning resumes there
            else:
                body = pattern[i + (1 if neg else 0):j]
                i = j + 1
                items = []              # list of (low, high) inclusive pairs
                k, m = 0, len(body)
                while k < m:
                    lo = body[k]
                    k += 1
                    if k + 1 < m and body[k] == '-':
                        items.append((lo, body[k + 1]))
                        k += 2
                    else:
                        items.append((lo, lo))
                tokens.append(('set', neg, items))
        else:
            tokens.append(('lit', c))

    # ---- match with backtracking on '*' --------------------------------
    nt = len(tokens)
    ns = len(name)
    t = 0            # token index
    s = 0            # index into name
    star_t = -1      # token index of the most recent '*'
    star_s = 0       # name index that '*' has absorbed so far

    while s < ns:
        hit = False
        if t < nt:
            tok = tokens[t]
            kind = tok[0]
            if kind == 'star':
                star_t, star_s = t, s
                t += 1
                hit = True
            elif kind == 'any':
                t += 1
                s += 1
                hit = True
            elif kind == 'lit':
                if tok[1] == name[s]:
                    t += 1
                    s += 1
                    hit = True
            else:                                   # character set
                ch = name[s]
                inside = False
                for lo, hi in tok[2]:
                    if lo <= ch <= hi:
                        inside = True
                        break
                if inside != tok[1]:                # xor with negation
                    t += 1
                    s += 1
                    hit = True
        if not hit:
            if star_t < 0:
                return False
            star_s += 1                             # let '*' swallow one more
            s = star_s
            t = star_t + 1

    while t < nt and tokens[t][0] == 'star':        # trailing '*'s match empty
        t += 1
    return t == nt
