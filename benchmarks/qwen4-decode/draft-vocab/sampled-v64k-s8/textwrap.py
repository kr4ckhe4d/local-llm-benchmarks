def wrap_(text, width):
    # Expand tabs: replace each tab with spaces to reach next multiple of 8
    expanded = []
    col = 0
    for ch in text:
        if ch == '\t':
            spaces = 8 - (col % 8)
            expanded.append(' ' * spaces)
            col += spaces
        else:
            expanded.append(ch)
            col += 1
    text = ''.join(expanded)
    
    # Split into words and whitespace runs
    # A "word" is a maximal run of non-whitespace characters
    # Whitespace runs are preserved as-is (not collapsed)
    # But we need to handle the wrapping logic
    
    # First, let's identify the tokens: alternating non-whitespace and whitespace
    tokens = []
    i = 0
    n = len(text)
    while i < n:
        if text[i] == ' ':
            j = i
            while j < n and text[j] == ' ':
                j += 1
            tokens.append(('ws', text[i:j]))
            i = j
        else:
            j = i
            while j < n and text[j] != ' ':
                j += 1
            tokens.append(('word', text[i:j]))
            i = j
    
    if not tokens:
        return []
    
    lines = []
    current_line = []  # list of (type, content) tokens for current line
    current_len = 0    # length of current line (sum of lengths of tokens)
    
    # We'll process tokens, building up lines
    # The key rules:
    # - Whitespace at line break is dropped: trailing ws of a line and leading ws of next line
    # - Leading whitespace of the whole text is kept
    # - Words longer than width are broken
    
    # Strategy: iterate through tokens, try to add each to current line.
    # If a word doesn't fit, we may need to break it or start a new line.
    
    # Let's think more carefully. The standard textwrap.wrap behavior:
    # 1. Expand tabs
    # 2. Replace each whitespace char with a single space (but runs are NOT collapsed per the problem statement... wait, let me re-read)
    # "each whitespace character becomes one space (runs are NOT collapsed)"
    # So tabs are expanded, and other whitespace chars (like \n, \r) become spaces, but runs of spaces stay as multiple spaces.
    
    # Wait, I need to re-read: "tabs are expanded and each whitespace character becomes one space (runs are NOT collapsed)"
    # So \t is expanded to spaces, and any other whitespace char (\n, \r, etc.) becomes a single space.
    # But runs of whitespace are NOT collapsed, so "a  b" stays as "a  b" (two spaces).
    
    # Let me redo the expansion
    expanded = []
    col = 0
    for ch in text:
        if ch == '\t':
            spaces = 8 - (col % 8)
            expanded.append(' ' * spaces)
            col += spaces
        elif ch in ' \n\r\t':
            # Wait, \t is already handled above. Other whitespace becomes one space
            if ch == ' ':
                expanded.append(' ')
                col += 1
            else:
                expanded.append(' ')
                col += 1
        else:
            expanded.append(ch)
            col += 1
    text = ''.join(expanded)
    
    # Now text has only spaces and non-space chars
    # Split into words (non-space runs) and whitespace (space runs)
    tokens = []
    i = 0
    n = len(text)
    while i < n:
        if text[i] == ' ':
            j = i
            while j < n and text[j] == ' ':
                j += 1
            tokens.append(('ws', text[i:j]))
            i = j
        else:
            j = i
            while j < n and text[j] != ' ':
                j += 1
            tokens.append(('word', text[i:j]))
            i = j
    
    if not tokens:
        return []
    
    lines = []
    current_line = []  # list of (type, content)
    current_len = 0
    
    idx = 0
    total_tokens = len(tokens)
    
    # We need to handle the case where a word is longer than width
    # In that case, we break it into chunks of size width
    
    while idx < total_tokens:
        ttype, tcontent = tokens[idx]
        
        if ttype == 'ws':
            # Whitespace token
            # If current line is empty, keep it (leading whitespace of whole text or after a break where we keep leading ws)
            # Wait, the rule says: "whitespace at each line break is dropped (trailing whitespace of a line and leading whitespace of the next; leading whitespace of the whole text is kept)"
            # So:
            # - If it's the very beginning (no lines yet, current_line empty), keep it
            # - If we're starting a new line (current_line is empty but lines is non-empty), drop it
            # - If we're in the middle of a line, keep it
            if current_line:
                # We're in the middle of a line, add the whitespace
                # But we need to check if it fits
                # Actually, whitespace always fits if the line isn't full? No, we need to check.
                # But whitespace alone can't exceed width unless width is 0
                if current_len + len(tcontent) <= width:
                    current_line.append((ttype, tcontent))
                    current_len += len(tcontent)
                    idx += 1
                else:
                    # This shouldn't happen normally unless width is very small
                    # But let's handle it: break the line before this whitespace
                    if current_line:
                        lines.append(''.join(content for _, content in current_line))
                    current_line = []
                    current_len = 0
                    # Now current_line is empty and lines is non-empty, so this leading ws should be dropped
                    # But wait, we're in the middle of processing. Let me reconsider.
                    # Actually, if current_line is non-empty and adding ws would exceed width, we should break the line.
                    # The trailing ws of the current line is dropped, and the leading ws of the next line is also dropped.
                    # So we just break and skip this ws? No, that's not right.
                    # Let me think again.
                    # If we have "hello  world" with width=6:
                    # "hello " is 6 chars, fits. Then "world" doesn't fit, so we break.
                    # The line is "hello " but trailing ws is dropped, so "hello".
                    # Next line starts with "world", no leading ws to drop.
                    # 
                    # So the whitespace is part of the current line if it fits. If it doesn't fit, we break before it.
                    # When we break, the current line's trailing ws is dropped.
                    # The next line will start with whatever comes after this ws.
                    # 
                    # So if adding ws would exceed width, we finalize the current line (dropping trailing ws) and start a new line.
                    # The ws itself is dropped (it was trailing of the old line and leading of the new line).
                    if current_line:
                        # Drop trailing whitespace from current line
                        while current_line and current_line[-1][0] == 'ws':
                            current_line.pop()
                            current_len -= len(current_line[-1][1]) if current_line else 0
                        # Wait, I'm modifying current_len incorrectly. Let me redo.
                        pass
                    # Let me restart this logic more carefully.
                    break
            else:
                # current_line is empty
                if lines:
                    # Starting a new line, drop leading whitespace
                    idx += 1
                else:
                    # Leading whitespace of the whole text, keep it
                    current_line.append((ttype, tcontent))
                    current_len += len(tcontent)
                    idx += 1
        
        else:
            # Word token
            word = tcontent
            if len(word) <= width:
                # Word fits in width
                if current_line:
                    # Check if word fits in current line
                    # We need to account for potential whitespace between
                    # But we haven't added the whitespace yet. The whitespace should have been added already.
                    # So if current_line ends with ws, the word follows directly.
                    if current_len + len(word) <= width:
                        current_line.append(('word', word))
                        current_len += len(word)
                        idx += 1
                    else:
                        # Word doesn't fit, break line
                        # Drop trailing ws from current line
                        while current_line and current_line[-1][0] == 'ws':
                            current_line.pop()
                        line = ''.join(content for _, content in current_line)
                        lines.append(line)
                        current_line = []
                        current_len = 0
                        # Now try to add the word to the new line
                        # It should fit since len(word) <= width
                        current_line.append(('word', word))
                        current_len += len(word)
                        idx += 1
                else:
                    # Current line is empty
                    current_line.append(('word', word))
                    current_len += len(word)
                    idx += 1
            else:
                # Word is longer than width, break it
                # First, if current_line has content, finalize it
                if current_line:
                    # Drop trailing ws
                    while current_line and current_line[-1][0] == 'ws':
                        current_line.pop()
                    line = ''.join(content for _, content in current_line)
                    lines.append(line)
                    current_line = []
                    current_len = 0
                
                # Break the word into chunks of size width
                for start in range(0, len(word), width):
                    chunk = word[start:start+width]
                    lines.append(chunk)
                idx += 1
    
    # Finalize last line
    if current_line:
        # Drop trailing whitespace
        while current_line and current_line[-1][0] == 'ws':
            current_line.pop()
        line = ''.join(content for _, content in current_line)
        if line:  # Only add if non-empty
            lines.append(line)
    
    return lines
