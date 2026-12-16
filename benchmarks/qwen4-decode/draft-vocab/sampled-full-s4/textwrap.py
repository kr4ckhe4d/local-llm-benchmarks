def wrap_(text, width):
    # Expand tabs to spaces (default tabsize=8)
    expanded = text.expandtabs(8)
    
    # Split into words, keeping whitespace as separate tokens
    # We need to preserve runs of whitespace (not collapse them)
    # So we'll parse character by character to identify "words" (non-whitespace sequences) and whitespace runs
    
    # A "word" is a sequence of non-whitespace characters
    # Whitespace between words will be handled: at line breaks, trailing ws of current line and leading ws of next are dropped
    
    # First, let's tokenize: list of (is_whitespace, content)
    tokens = []
    i = 0
    n = len(expanded)
    while i < n:
        if expanded[i] in ' \t\n\r\f\v':
            j = i
            while j < n and expanded[j] in ' \t\n\r\f\v':
                j += 1
            tokens.append((True, expanded[i:j]))
            i = j
        else:
            j = i
            while j < n and expanded[j] not in ' \t\n\r\f\v':
                j += 1
            tokens.append((False, expanded[i:j]))
            i = j
    
    if not tokens:
        return []
    
    lines = []
    current_line = []  # list of tokens for current line
    current_length = 0  # length of current line (excluding leading whitespace of first word if line is empty)
    
    # We need to handle: leading whitespace of the whole text is kept
    # At line breaks: trailing whitespace of current line is dropped, leading whitespace of next word is dropped
    
    # Let's think about this differently.
    # We build lines by adding words (non-whitespace tokens) and the whitespace before them.
    # The first word in the text: its preceding whitespace (if any) is kept as leading whitespace of the first line.
    # Subsequent words: the whitespace before them is used as separator, but at line breaks it's dropped.
    
    # Let me re-approach: 
    # - Split into words (non-whitespace sequences) and remember the whitespace before each word
    # - First word: if there's leading whitespace, it's part of the first line
    # - For subsequent words: the whitespace before the word is the "gap"
    # - When starting a new line, the gap (whitespace) is dropped
    
    # Parse into words with their preceding whitespace
    words_with_ws = []  # list of (preceding_ws, word)
    i = 0
    n = len(expanded)
    while i < n:
        # Collect whitespace
        ws_start = i
        while i < n and expanded[i] in ' \t\n\r\f\v':
            i += 1
        ws = expanded[ws_start:i]
        # Collect word
        word_start = i
        while i < n and expanded[i] not in ' \t\n\r\f\v':
            i += 1
        word = expanded[word_start:i]
        if word:  # only add if there's an actual word
            words_with_ws.append((ws, word))
    
    if not words_with_ws:
        return []
    
    lines = []
    current_line_parts = []  # list of strings to join for current line
    current_length = 0
    
    for idx, (ws, word) in enumerate(words_with_ws):
        if idx == 0:
            # First word: keep its leading whitespace
            prefix = ws if ws else ''
            # But wait: the problem says "leading whitespace of the whole text is kept"
            # So we keep the ws before the first word
            word_str = prefix + word
            # Check if it fits
            if current_length + len(word_str) <= width:
                current_line_parts.append(word_str)
                current_length += len(word_str)
            else:
                # Need to break this word
                # Start a new line with this word (broken)
                if current_line_parts:
                    lines.append(''.join(current_line_parts))
                    current_line_parts = []
                    current_length = 0
                # Break the word
                remaining = word_str
                while remaining:
                    if len(remaining) <= width:
                        if current_length + len(remaining) <= width:
                            current_line_parts.append(remaining)
                            current_length += len(remaining)
                        else:
                            # Shouldn't happen if we just started a new line, but handle edge case
                            if current_line_parts:
                                lines.append(''.join(current_line_parts))
                                current_line_parts = []
                                current_length = 0
                            current_line_parts.append(remaining)
                            current_length += len(remaining)
                        remaining = ''
                    else:
                        # Take up to width characters
                        if current_length == 0:
                            # Start of a new line
                            chunk = remaining[:width]
                            current_line_parts.append(chunk)
                            current_length += len(chunk)
                            remaining = remaining[width:]
                            lines.append(''.join(current_line_parts))
                            current_line_parts = []
                            current_length = 0
                        else:
                            space_left = width - current_length
                            if space_left <= 0:
                                # Shouldn't happen
                                if current_line_parts:
                                    lines.append(''.join(current_line_parts))
                                    current_line_parts = []
                                    current_length = 0
                                chunk = remaining[:width]
                                current_line_parts.append(chunk)
                                current_length += len(chunk)
                                remaining = remaining[width:]
                                lines.append(''.join(current_line_parts))
                                current_line_parts = []
                                current_length = 0
                            else:
                                chunk = remaining[:space_left]
                                current_line_parts.append(chunk)
                                current_length += len(chunk)
                                remaining = remaining[space_left:]
                                lines.append(''.join(current_line_parts))
                                current_line_parts = []
                                current_length = 0
        else:
            # Subsequent word: the whitespace ws is the gap
            # At a line break, the gap is dropped
            # Try to fit: current_length + len(ws) + len(word) <= width
            if current_length + len(ws) + len(word) <= width:
                current_line_parts.append(ws + word)
                current_length += len(ws) + len(word)
            else:
                # Try without the whitespace (start new line)
                if current_length + len(word) <= width:
                    # Start new line with this word
                    if current_line_parts:
                        lines.append(''.join(current_line_parts))
                        current_line_parts = []
                        current_length = 0
                    current_line_parts.append(word)
                    current_length += len(word)
                else:
                    # Need to break the word
                    if current_line_parts:
                        lines.append(''.join(current_line_parts))
                        current_line_parts = []
                        current_length = 0
                    remaining = word
                    while remaining:
                        if len(remaining) <= width:
                            if current_length + len(remaining) <= width:
                                current_line_parts.append(remaining)
                                current_length += len(remaining)
                            else:
                                if current_line_parts:
                                    lines.append(''.join(current_line_parts))
                                    current_line_parts = []
                                    current_length = 0
                                current_line_parts.append(remaining)
                                current_length += len(remaining)
                            remaining = ''
                        else:
                            if current_length == 0:
                                chunk = remaining[:width]
                                current_line_parts.append(chunk)
                                current_length += len(chunk)
                                remaining = remaining[width:]
                                lines.append(''.join(current_line_parts))
                                current_line_parts = []
                                current_length = 0
                            else:
                                space_left = width - current_length
                                if space_left <= 0:
                                    if current_line_parts:
                                        lines.append(''.join(current_line_parts))
                                        current_line_parts = []
                                        current_length = 0
                                    chunk = remaining[:width]
                                    current_line_parts.append(chunk)
                                    current_length += len(chunk)
                                    remaining = remaining[width:]
                                    lines.append(''.join(current_line_parts))
                                    current_line_parts = []
                                    current_length = 0
                                else:
                                    chunk = remaining[:space_left]
                                    current_line_parts.append(chunk)
                                    current_length += len(chunk)
                                    remaining = remaining[space_left:]
                                    lines.append(''.join(current_line_parts))
                                    current_line_parts = []
                                    current_length = 0
    
    if current_line_parts:
        lines.append(''.join(current_line_parts))
    
    return lines
