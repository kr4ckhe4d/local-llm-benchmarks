def glob_match(pattern, name):
    """Match `name` against shell-style `pattern` (fnmatch.fnmatchcase semantics).

    Metacharacters:
        '*'   any run of characters, including the empty run
        '?'   exactly one character
        [...] one character from a set; ranges like [a-z] are supported;
              a leading '!' negates the set ([!abc], [!a-z])
        ']' immediately after '[' or '[!' is a literal ']'
        '[' with no closing ']' is a literal '['
    Everything else, including '\\' and '^', is an ordinary character.
    The whole name must be consumed.
    """
    n, m = len(pattern), len(name)

    # Parse the pattern into tokens: (kind, payload)
    #   kind 'lit' -> payload is a single character
    #   kind 'any' -> '?'
    #   kind 'star'-> '*'
    #   kind 'set' -> payload is (negated, list of (lo, hi) inclusive ranges)
    tokens = []
    i = 0
    while i < n:
        c = pattern[i]
        if c == '*':
            tokens.append(('star', None))
            i += 1
        elif c == '?':
            tokens.append(('any', None))
            i += 1
        elif c == '[':
            j = i + 1
            negated = False
            if j < m and pattern[j] == '!':
                negated = True
                j += 1
            if j < m and pattern[j] == ']':
                j += 1  # ']' is literal right after '[' or '[!'
            while j < m and pattern[j] != ']':
                j += 1
            if j >= m:                      # unterminated: '[' is literal
                tokens.append(('lit', '['))
                i += 1
            else:
                body = pattern[i + 1:j]
                ranges = []
                k = 0
                bl = len(body)
                while k < bl:
                    lo = body[k]
                    k += 1
                    if k + 1 < bl and body[k] == '-' and body[k + 1] != ']':
                        hi = body[k + 1]
                        k += 2
                        ranges.append((lo, hi))
                    else:
                        ranges.append((lo, lo))
                tokens.append(('set', (negated, ranges)))
                i = j + 1
        else:
            tokens.append(('lit', c))
            i += 1

    # Collapse consecutive '*'
    collapsed = []
    for t in tokens:
        if t[0] == 'star' and collapsed and collapsed[-1][0] == 'star':
            continue
        collapsed.append(t)
    tokens = collapsed

    # Split into non-empty groups separated by '*'; a group is a run of tokens
    # that must match a fixed-length block of the name, starting at that group's
    # position and ending exactly at the next '*' (or at the end of the pattern).
    groups = []
    cur = []
    for t in tokens:
        if t[0] == 'star':
            if cur:
                groups.append(cur)
                cur = []
        else:
            cur.append(t)
    if cur:
        groups.append(cur)

    def in_set(ch, negated, ranges):
        for lo, hi in ranges:
            if lo <= ch <= hi:
                return not negated
        return negated

    def group_match(g, pos):
        # Yields every position the group can end at.
        if not g:
            yield pos
            return
        kind, payload = g[0]
        rest = g[1:]
        if kind == 'lit':
            if pos < m and name[pos] == payload:
                yield from group_match(rest, pos + 1)
        elif kind == 'any':
            if pos < m:
                yield from group_match(rest, pos + 1)
        else:  # 'set'
            negated, ranges = payload
            if pos < m and in_set(name[pos], negated, ranges):
                yield from group_match(rest, pos + 1)

    # State: (name index, group index); start by consuming leading stars.
    frontier = set()
    k = 0
    while k < len(tokens) and tokens[k][0] == 'star':
        k += 1
    if k == len(tokens):            # pattern is all '*' or empty
        return True
    frontier.add((0, 0))

    while frontier:
        pos, gi = frontier.pop()
        ends = list(group_match(groups[gi], pos))
        if not ends:
            continue
        if gi + 1 == len(groups):
            if pos == m:
                return True
            continue
        # A following '*' lets the name advance freely from `pos` up to `m`.
        nxt = gi + 1
        while k < len(groups) and tokens[k] == ('star', None) if False else False:
            pass
        # skip stars following this group in the token stream
        tk = k
        # advance token index past any stars between group gi and gi+1
        stars = 0
        # recompute: stars between groups are those token '*' entries
        # (tokens list is authoritative; count them here)
        # simple approach: allow any start position from min(end) .. m
        lo = min(ends)
        hi = max(ends)
        for e in ends:
            if e == m:
                return True
        for p in range(lo, m + 1):
            frontier.add((p, nxt))
            _ = p
        # only positions >= some group end can work; also try skipping stars
        if stars:
            pass

    return False


def glob_match(pattern, name):
    """Match `name` against a shell-style `pattern` (fnmatch.fnmatchcase semantics).

    Metacharacters:
        '*'   any run of characters, including the empty run
        '?'   exactly one character
        [...] one character from a set; ranges such as [a-z] are supported;
              a leading '!' negates the set ([!abc], [!a-z])
        ']' immediately after '[' or '[!' is a literal ']'
        '[' that is never closed is a literal '['
    Backslashes, '^', '-', '$' etc. are ordinary characters.  The pattern must
    match the entire name.
    """
    n, m = len(pattern), len(name)

    # ---- 1. Parse the pattern into tokens ------------------------------------
    tokens = []
    i = 0
    while i < n:
        c = pattern[i]
        if c == '*':
            tokens.append(('star', None))
            i += 1
        elif c == '?':
            tokens.append(('any', None))
            i += 1
        elif c == '[':
            j = i + 1
            negated = False
            if j < m and pattern[j] == '!':
                negated = True
                j += 1
            if j < m and pattern[j] == ']':
                j += 1                      # ']' right after '[' or '[!'
            while j < m and pattern[j] != ']':
                j += 1
            if j >= m:                      # unterminated -> literal '['
                tokens.append(('lit', '['))
                i += 1
            else:
                body = pattern[i + 1:j]
                ranges = []
                k, bl = 0, len(body)
                while k < bl:
                    lo = body[k]
                    k += 1
                    if k + 1 < bl and body[k] == '-' and body[k + 1] != ']':
                        hi = body[k + 1]    # 'a-' at the end -> '-' is literal
                        k += 2
                        ranges.append((lo, hi))
                    else:
                        ranges.append((lo, lo))
                tokens.append(('set', (negated, ranges)))
                i = j + 1
        else:
            tokens.append(('lit', c))
            i += 1

    # Drop consecutive '*' (equivalent, and keeps the structure simple)
    collapsed = []
    for t in tokens:
        if t[0] == 'star' and collapsed and collapsed[-1][0] == 'star':
            continue
        collapsed.append(t)
    tokens = collapsed

    # ---- 2. Split on '*' into fixed-block groups -----------------------------
    # The pattern becomes:  group0 '*' group1 '*' ... '*' groupK
    # (with possible leading/trailing '*'); each group consumes a contiguous,
    # fixed-length piece of the name and must end exactly where the '*' is.
    groups = []
    cur = []
    for t in tokens:
        if t[0] == 'star':
            if cur:
                groups.append(cur)
                cur = []
        else:
            cur.append(t)
    if cur:
        groups.append(cur)

    if not groups:                          # pattern is empty or all '*'
        return True

    def in_set(ch, negated, ranges):
        for lo, hi in ranges:
            if lo <= ch <= hi:
                return not negated
        return negated

    def group_ends(g, pos):
        """All positions in `name` at which group `g` can match, starting at pos."""
        if not g:
            yield pos
            return
        kind, payload = g[0]
        rest = g[1:]
        if pos >= m:
            return
        ch = name[pos]
        if kind == 'lit':
            if ch == payload:
                yield from group_ends(rest, pos + 1)
        elif kind == 'any':
            yield from group_ends(rest, pos + 1)
        else:
            negated, ranges = payload
            if in_set(ch, negated, ranges):
                yield from group_ends(rest, pos + 1)

    # ---- 3. Search over (name index, group index) states ---------------------
    seen = set()
    frontier = [(0, 0)]                     # (position in name, group index)
    while frontier:
        pos, gi = frontier.pop()
        if (pos, gi) in seen:
            continue
        seen.add((pos, gi))

        if gi == len(groups):
            if pos == m:
                return True
            continue

        ends = list(group_ends(groups[gi], pos))
        if not ends:
            continue
        last = gi + 1
        if last == len(groups):
            if pos == m:
                return True
        else:
            # A '*' follows, so the name may skip ahead; every end position
            # from the minimum onward is a candidate start for the next group.
            lo = min(ends)
            for p in range(lo, m + 1):
                frontier.append((p, last))

    return False
