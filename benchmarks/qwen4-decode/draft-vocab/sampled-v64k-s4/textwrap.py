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
    # Process tokens sequentially. For each non-whitespace token (word), we try to add it to the current line.
    # The whitespace token immediately preceding a word is the "leading whitespace" of that word.
    # For the very first word in the text, if there's leading whitespace, it's kept.
    # For subsequent words, the leading whitespace is used as separator on the same line, or dropped if a new line is started.
    
    # Let's identify words with their preceding whitespace
    words = []  # list of (leading_ws, word)
    pending_ws = ''
    for is_ws, content in tokens:
        if is_ws:
            pending_ws += content
        else:
            words.append((pending_ws, content))
            pending_ws = ''
    # Any trailing whitespace after the last word is dropped (trailing whitespace of the last line)
    
    if not words:
        return []
    
    lines = []
    current_line_parts = []
    current_length = 0
    
    for idx, (leading_ws, word) in enumerate(words):
        if idx == 0:
            # First word: keep leading whitespace
            if leading_ws:
                current_line_parts.append(leading_ws)
                current_length += len(leading_ws)
            # Now try to add the word
            # If the word itself is longer than width, we may need to break it
            if current_length + len(word) <= width:
                current_line_parts.append(word)
                current_length += len(word)
            else:
                # Need to break the word
                # But first, if current_line_parts has only whitespace (or is empty), we might start a new line
                # Actually, if current_line_parts is empty or only has whitespace, and the word doesn't fit, we break the word
                # Let's handle word breaking
                remaining_width = width - current_length
                if remaining_width > 0:
                    # Put as much of the word as fits
                    chunk = word[:remaining_width]
                    current_line_parts.append(chunk)
                    current_length += remaining_width
                    rest = word[remaining_width:]
                    # Now we need to handle the rest
                    # The rest starts a new line (or continues with further breaks)
                    # But wait, we need to flush the current line first
                    lines.append(''.join(current_line_parts))
                    current_line_parts = []
                    current_length = 0
                    # Now process the rest of the word
                    while len(rest) > width:
                        lines.append(rest[:width])
                        rest = rest[width:]
                    if rest:
                        current_line_parts.append(rest)
                        current_length += len(rest)
                else:
                    # current_length == width, so we need a new line for the whole word
                    # Flush current line
                    if current_line_parts:
                        lines.append(''.join(current_line_parts))
                        current_line_parts = []
                        current_length = 0
                    # Now break the word if needed
                    while len(word) > width:
                        lines.append(word[:width])
                        word = word[width:]
                    if word:
                        current_line_parts.append(word)
                        current_length += len(word)
        else:
            # Subsequent word
            # The leading_ws is the separator. If we're on a new line, it's dropped.
            # If we're continuing the current line, the leading_ws is added.
            # But we need to check if word + leading_ws fits
            # If current line is empty (no parts), leading_ws is dropped
            if not current_line_parts:
                # New line, drop leading_ws
                effective_ws = ''
            else:
                effective_ws = leading_ws
            
            total_needed = len(effective_ws) + len(word)
            
            if current_length + total_needed <= width:
                # Fits on current line
                if effective_ws:
                    current_line_parts.append(effective_ws)
                    current_length += len(effective_ws)
                current_line_parts.append(word)
                current_length += len(word)
            else:
                # Doesn't fit. Start a new line.
                # Flush current line
                if current_line_parts:
                    lines.append(''.join(current_line_parts))
                    current_line_parts = []
                    current_length = 0
                # On the new line, leading_ws is dropped
                # Now try to fit the word on the new line
                if len(word) <= width:
                    current_line_parts.append(word)
                    current_length += len(word)
                else:
                    # Break the word
                    while len(word) > width:
                        lines.append(word[:width])
                        word = word[width:]
                    if word:
                        current_line_parts.append(word)
                        current_length += len(word)
    
    # Flush the last line
    if current_line_parts:
        lines.append(''.join(current_line_parts))
    
    return lines
