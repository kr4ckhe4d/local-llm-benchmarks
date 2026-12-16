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
    # So tabs are expanded, and each other whitespace char (like \n, \r, \t already handled) becomes a space.
    # Actually, the problem says "tabs are expanded and each whitespace character becomes one space (runs are NOT collapsed)"
    # So after tab expansion, any remaining whitespace char (\n, \r, etc.) becomes ' '.
    # But wait, we already expanded tabs. Let's handle other whitespace.
    
    # Let me redo: after tab expansion, replace any non-space whitespace with space
    # Actually, the text after tab expansion may contain \n, \r, etc.
    # "each whitespace character becomes one space" - so \n -> ' ', \r -> ' ', etc.
    # But runs are NOT collapsed, so "a  b" stays "a  b" (two spaces)
    
    # Let me reprocess:
    # Step 1: Expand tabs
    # Step 2: Replace each whitespace char (that isn't a space) with a space
    
    # Actually, let's just do it all at once:
    # For each char:
    #   if '\t': expand to spaces
    #   elif whitespace (isspace()): replace with ' '
    #   else: keep as is
    
    # But we already did tab expansion above. Let me redo from scratch.
    
    # Redo:
    processed = []
    col = 0
    for ch in text:
        if ch == '\t':
            spaces = 8 - (col % 8)
            processed.append(' ' * spaces)
            col += spaces
        elif ch.isspace():
            processed.append(' ')
            col += 1
        else:
            processed.append(ch)
            col += 1
    text = ''.join(processed)
    
    # Now split into words and whitespace runs again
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
    current_line = []
    current_len = 0
    
    idx = 0
    first_line = True
    
    while idx < len(tokens):
        ttype, tcontent = tokens[idx]
        
        if ttype == 'ws':
            # Whitespace run
            # If this is the first token and it's whitespace, keep it (leading whitespace of whole text)
            if first_line and not current_line:
                current_line.append((ttype, tcontent))
                current_len += len(tcontent)
                idx += 1
                continue
            
            # If current line is empty, this is leading whitespace of a new line - drop it
            if not current_line:
                idx += 1
                continue
            
            # Check if adding this whitespace would exceed width
            # Actually, whitespace at end of line is dropped, so we need to be careful
            # The whitespace is only kept if there's a word following it on the same line
            # Let's look ahead to see if there's a word after this whitespace
            
            # For now, let's tentatively add it and see
            new_len = current_len + len(tcontent)
            
            if new_len <= width:
                current_line.append((ttype, tcontent))
                current_len = new_len
                idx += 1
                continue
            else:
                # The whitespace doesn't fit. But it might be that we need to drop trailing whitespace
                # and start a new line. The whitespace at the break is dropped.
                # So we finalize the current line (dropping trailing whitespace if any)
                # and start a new line without this whitespace.
                
                # Drop trailing whitespace from current_line
                while current_line and current_line[-1][0] == 'ws':
                    current_line.pop()
                    current_len -= len(current_line[-1][1]) if current_line else 0
                    # Actually, we need to recalculate
                # Let me recalculate current_len properly
                current_len = sum(len(c) for _, c in current_line)
                
                if current_line:
                    lines.append(''.join(c for _, c in current_line))
                    current_line = []
                    current_len = 0
                # Don't increment idx, so the whitespace is skipped (dropped)
                # Actually, we should skip this whitespace
                idx += 1
                continue
        
        else:  # word
            word = tcontent
            word_len = len(word)
            
            if word_len <= width - current_len:
                # Word fits on current line
                current_line.append((ttype, word))
                current_len += word_len
                idx += 1
                continue
            
            # Word doesn't fit entirely. Need to handle.
            # If current line is empty, the word must be broken
            if not current_line:
                # Break the word into chunks of width
                while word:
                    chunk = word[:width]
                    lines.append(chunk)
                    word = word[width:]
                idx += 1
                continue
            
            # Current line has content. We need to finalize it and put part of the word on new line.
            # First, finalize current line (dropping trailing whitespace)
            while current_line and current_line[-1][0] == 'ws':
                current_line.pop()
            current_len = sum(len(c) for _, c in current_line)
            lines.append(''.join(c for _, c in current_line))
            current_line = []
            current_len = 0
            
            # Now break the word
            while word:
                chunk = word[:width]
                lines.append(chunk)
                word = word[width:]
            idx += 1
            continue
    
    # Finalize last line
    if current_line:
        # Drop trailing whitespace
        while current_line and current_line[-1][0] == 'ws':
            current_line.pop()
        if current_line:
            lines.append(''.join(c for _, c in current_line))
    
    return lines
