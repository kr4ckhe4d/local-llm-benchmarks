def wrap_(text, width):
    """Reproduce textwrap.wrap(text, width) with default options from scratch."""
    if width <= 0:
        raise ValueError("invalid width %r (must be > 0)" % width)

    # Expand tabs to spaces (tabsize=8, default)
    text = text.expandtabs()

    # Split into chunks: sequences of whitespace or sequences of non-whitespace
    chunks = []
    i = 0
    n = len(text)
    while i < n:
        if text[i].isspace():
            j = i
            while j < n and text[j].isspace():
                j += 1
            chunks.append(text[i:j])
            i = j
        else:
            j = i
            while j < n and not text[j].isspace():
                j += 1
            chunks.append(text[i:j])
            i = j

    # Break any chunk longer than width into pieces of exactly width
    broken_chunks = []
    for chunk in chunks:
        if len(chunk) > width:
            for k in range(0, len(chunk), width):
                broken_chunks.append(chunk[k:k + width])
        else:
            broken_chunks.append(chunk)

    # Greedy line-wrapping
    lines = []
    cur_line = ""
    first_word = True  # True until we place the first word on the current line

    for chunk in broken_chunks:
        if chunk.isspace():
            # Whitespace chunk: tentatively add it
            if first_word:
                # Leading whitespace of the whole text is kept
                cur_line += chunk
            else:
                # Tentatively add whitespace; will be dropped if line break follows
                cur_line += chunk
        else:
            # Non-whitespace chunk (a word or word-piece)
            if first_word:
                # This is the first word on the line
                if len(cur_line) + len(chunk) <= width:
                    cur_line += chunk
                    first_word = False
                else:
                    # Doesn't fit even on an empty line — force it
                    # (cur_line contains only leading whitespace of the text)
                    cur_line += chunk
                    first_word = False
            else:
                # Not the first word — check if it fits
                if len(cur_line) + len(chunk) <= width:
                    cur_line += chunk
                else:
                    # Doesn't fit: drop trailing whitespace, emit line, start new
                    cur_line = cur_line.rstrip()
                    lines.append(cur_line)
                    cur_line = chunk
                    first_word = False

    # Don't forget the last line
    if cur_line:
        lines.append(cur_line)

    return lines
