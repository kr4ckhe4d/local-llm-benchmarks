def glob_match(pattern, name):
    """Return True iff the whole of `name` matches the shell pattern `pattern`.

    Syntax (fnmatch.fnmatchcase semantics):
        *             any run of characters, including the empty run
        ?             exactly one character (newlines included)
        [abc] [a-z]   one character taken from the listed set / range
        [!abc]        one character *not* taken from the set / range
        ']' directly after '[' or '[!' is a plain ']'
        a '[' with no matching ']' is a plain '['
    """

    # ---------------------------------------------------------------- parse
    # tokens:  '*'                                any run of characters
    #          '?'                                exactly one character
    #          ('lit', ch)                        that exact character
    #          ('set', chars, ranges, negated)    character class
    toks = []
    i, n = 0, len(pattern)
    while i < n:
        c = pattern[i]
        i += 1
        if c == '*':
            if not toks or toks[-1] != '*':          # '**' behaves like '*'
                toks.append('*')
        elif c == '?':
            toks.append('?')
        elif c == '[':
            j = i
            if j < n and pattern[j] == '!':
                j += 1                               # optional negation
            if j < n and pattern[j] == ']':
                j += 1                               # ']' is literal right here
            while j < n and pattern[j] != ']':
                j += 1
            if j >= n:                               # unterminated '['
                toks.append(('lit', '['))
                continue
            body = pattern[i:j]
            i = j + 1
            negated = body[0] == '!'
            if negated:
                body = body[1:]
            chars, ranges = set(), []
            k, m = 0, len(body)
            while k < m:
                if k + 2 < m and body[k + 1] == '-':
                    lo, hi = body[k], body[k + 2]
                    if lo <= hi:                     # reversed range: no match
                        ranges.append((lo, hi))
                    k += 3
                else:
                    chars.add(body[k])               # also a trailing '-'
                    k += 1
            toks.append(('set', frozenset(chars), tuple(ranges), negated))
        else:
            toks.append(('lit', c))

    # --------------------------------------------------------------- match
    def single(tok, ch):
        kind = tok[0]                                # '*' -> '*', '?' -> '?'
        if kind == '?':
            return True
        if kind == 'lit':
            return tok[1] == ch
        inside = ch in tok[1] or any(lo <= ch <= hi for lo, hi in tok[2])
        return inside != tok[3]                      # XOR with the negation

    t = 0                                            # pattern index
    s = 0                                            # string index
    star = -1                                        # token index of last '*'
    star_at = 0                                      # string offset it began at
    nt, nn = len(toks), len(name)

    while s < nn:
        if t < nt and toks[t] == '*':                # try to stretch the '*'
            star, star_at, t = t, s, t + 1
        elif t < nt and single(toks[t], name[s]):    # consume one character
            t += 1
            s += 1
        elif star >= 0:                              # let the last '*' grow by 1
            star_at += 1
            s, t = star_at, star + 1
        else:
            return False

    while t < nt and toks[t] == '*':                 # trailing '*' can be empty
        t += 1
    return t == nt
