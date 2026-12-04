def wrap_(text, width):
    """Reimplementation of textwrap.wrap(text, width) with default options."""
    text = str(text)
    if width < 1:
        width = 1

    # expand_tabs (tabsize=8) and replace_whitespace: every whitespace
    # character becomes a single space (runs are not collapsed).
    text = text.expandtabs(8)
    text = text.translate({ord(c): ' ' for c in '\t\x0b\x0c\r\n\f\v'})

    # Split into chunks: runs of spaces, or words (with hyphen/em-dash
    # break opportunities) that may be broken if too long.
    chunks = []
    i, n = 0, len(text)
    while i < n:
        if text[i] == ' ':
            j = i
            while j < n and text[j] == ' ':
                j += 1
            chunks.append(text[i:j])
            i = j
        else:
            j = i
            while j < n and text[j] != ' ':
                j += 1
            word = text[i:j]
            i = j
            if len(word) <= width:
                chunks.append(word)
                continue
            # break_long_words: split into width-sized pieces
            start = 0
            if width == 1:
                for ch in word:
                    chunks.append(ch)
                continue
            while True:
                end = start + width
                if end >= len(word):
                    chunk = word[start:]
                    chunks.append(chunk)
                    break
                # break_on_hyphens: back off to after a hyphen or em-dash
                if word[end - 1] == '-' and end < len(word):
                    hy = end - 1
                    em = word.find('--', start)
                    if 1 <= em < end - 1:
                        hy = em + 1
                    chunks.append(word[start:hy])
                    start = hy
                else:
                    chunks.append(word[start:end])
                    start = end

    # Greedy line filling (drop_whitespace: whitespace at a break is dropped)
    lines = []
    cur = ''
    idx = 0
    m = len(chunks)
    while idx < m:
        if not cur:
            chunk = chunks[idx]
            idx += 1
            cur = chunk
            if len(cur) > width and idx < m:
                cur = cur[:width]
                cur, chunks[idx] = chunks[idx], cur
        while cur and idx < m:
            chunk = chunks[idx]
            if chunk.isspace():
                if len(cur) + len(chunk) <= width:
                    cur += chunk
                    idx += 1
                    continue
                k = idx
                while k < m and chunks[k].isspace():
                    k += 1
                if k < m and len(cur) + len(chunks[k]) <= width:
                    cur += chunk
                    idx += 1
                else:
                    break
                continue
            if len(cur) + len(chunk) <= width:
                cur += chunk
                idx += 1
            else:
                break
        lines.append(cur.rstrip(' '))
        cur = ''

    if cur:
        lines.append(cur.rstrip(' '))
    return lines
