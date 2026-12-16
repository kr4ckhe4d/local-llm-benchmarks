def wrap_(text, width):
    # Expand tabs to spaces (replace each tab with spaces to reach next multiple of 8)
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
    
    # Now text has no tabs. Each whitespace char is a space (except newlines which we handle).
    # Actually, textwrap.wrap by default uses whitespace=" \t\n\r\x0b\x0c" and expands tabs.
    # The default behavior: 
    # - Tabs are expanded (done above)
    # - Each whitespace character (space, newline, etc.) becomes one space? 
    #   Wait, let me re-read: "each whitespace character becomes one space (runs are NOT collapsed)"
    #   So we need to replace all whitespace chars with spaces, but keep track of line breaks.
    #   Actually, textwrap.wrap treats newlines as word boundaries. Let me think about this more carefully.
    
    # Let me reconsider. The default textwrap.wrap behavior:
    # 1. Expand tabs
    # 2. Treat whitespace as word boundaries
    # 3. Words longer than width are broken
    # 4. Leading whitespace of the whole text is kept
    # 5. Whitespace at line breaks is dropped (trailing of current line, leading of next)
    # 6. Runs of whitespace are NOT collapsed - each whitespace char becomes one space
    
    # Actually, I think the key insight is: after tab expansion, we need to process the text
    # where whitespace characters define word boundaries. But "runs are NOT collapsed" means
    # if there are multiple spaces, they all count.
    
    # Let me approach this differently. I'll parse the text into tokens (words and whitespace),
    # then reconstruct lines.
    
    # After tab expansion, identify all whitespace characters
    whitespace_chars = set(' \n\r\x0b\x0c')  # After tab expansion, no tabs
    
    # Parse into tokens: each token is either a word (non-whitespace) or a whitespace char
    tokens = []
    i = 0
    n = len(text)
    while i < n:
        if text[i] in whitespace_chars:
            tokens.append(text[i])  # Single whitespace char
            i += 1
        else:
            # Collect a word
            j = i
            while j < n and text[j] not in whitespace_chars:
                j += 1
            tokens.append(text[i:j])
            i = j
    
    # Now we have tokens. We need to build lines.
    # Rules:
    # - Leading whitespace of the whole text is kept
    # - Whitespace at line breaks is dropped
    # - Words longer than width are broken
    # - Result lines are at most width (except unbreakable chunks)
    
    lines = []
    current_line = []
    current_len = 0
    
    # Track if we're at the start of the text (for leading whitespace)
    at_start = True
    
    for token in tokens:
        if token in whitespace_chars:
            # Whitespace token
            if at_start:
                # Leading whitespace of the whole text - keep it
                current_line.append(token)
                current_len += 1
            else:
                # Check if adding this whitespace would exceed width
                if current_len + 1 > width and current_line:
                    # Drop this whitespace (it's at a line break)
                    # But wait, we need to handle the case where the current line is empty
                    if not current_line:
                        # Line is empty, keep the whitespace? No, it should be dropped
                        # Actually, if current_line is empty, this whitespace is leading of the new line, drop it
                        pass
                    else:
                        # Drop trailing whitespace
                        pass
                else:
                    current_line.append(token)
                    current_len += 1
        else:
            # Word token
            word = token
            if at_start:
                at_start = False
            
            if len(word) <= width:
                # Word fits in a line
                if current_len + len(word) <= width:
                    current_line.append(word)
                    current_len += len(word)
                else:
                    # Need to start a new line
                    if current_line:
                        lines.append(''.join(current_line))
                    current_line = [word]
                    current_len = len(word)
            else:
                # Word is longer than width, break it
                # First, if current line has content, finalize it
                if current_line:
                    lines.append(''.join(current_line))
                    current_line = []
                    current_len = 0
                
                # Break the word into chunks of width
                pos = 0
                while pos < len(word):
                    chunk = word[pos:pos+width]
                    if current_line:
                        # This shouldn't happen since we just cleared, but handle it
                        lines.append(''.join(current_line))
                        current_line = []
                        current_len = 0
                    current_line.append(chunk)
                    current_len = len(chunk)
                    pos += width
                    # After the first chunk, if there are more chunks, we need a new line
                    if pos < len(word):
                        lines.append(''.join(current_line))
                        current_line = []
                        current_len = 0
    
    # Finalize the last line
    if current_line:
        lines.append(''.join(current_line))
    
    # Handle edge case: if text is empty
    if not text:
        return []
    
    return lines
