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
    # We need to preserve the structure: words are non-whitespace sequences,
    # whitespace runs are sequences of whitespace characters
    words = []  # list of (word, leading_ws) where leading_ws is the whitespace before this word
    i = 0
    n = len(text)
    first_word = True
    while i < n:
        if text[i].isspace():
            # Collect whitespace run
            j = i
            while j < n and text[j].isspace():
                j += 1
            ws = text[i:j]
            i = j
            if first_word:
                # Leading whitespace of the whole text is kept
                # We'll handle this by storing it separately
                pass
            else:
                # This whitespace is between words; it will be dropped at line breaks
                # but we need to remember it for potential use within a line
                # Actually, per the spec: "each whitespace character becomes one space (runs are NOT collapsed)"
                # But "whitespace at each line break is dropped (trailing whitespace of a line and leading whitespace of the next)"
                # So within a line, whitespace runs are preserved as-is (each char is a space)
                # At line breaks, the trailing ws of the previous line and leading ws of the next are dropped
                # This means we need to track whitespace between words
                pass
        else:
            # Collect word
            j = i
            while j < n and not text[j].isspace():
                j += 1
            word = text[i:j]
            i = j
            if first_word:
                # Find leading whitespace before this word
                # We need to go back to find it
                # Actually, let's restructure
                pass
            words.append(word)
            first_word = False
    
    # Let me restructure: parse into tokens
    tokens = []  # list of ('word', str) or ('ws', str)
    i = 0
    n = len(text)
    while i < n:
        if text[i].isspace():
            j = i
            while j < n and text[j].isspace():
                j += 1
            tokens.append(('ws', text[i:j]))
            i = j
        else:
            j = i
            while j < n and not text[j].isspace():
                j += 1
            tokens.append(('word', text[i:j]))
            i = j
    
    # Now build lines
    # The first token might be whitespace (leading whitespace of the whole text is kept)
    # We need to handle:
    # - Leading whitespace of the whole text is kept
    # - Whitespace at line breaks is dropped
    # - Words longer than width are broken
    # - Result lines are none longer than width (except where a single unbreakable chunk forces it)
    
    lines = []
    current_line = []
    current_len = 0
    
    # Process tokens
    # We need to track whether we're at the start of a line
    # Leading whitespace of the whole text: if the first token is ws, it's kept
    
    idx = 0
    total_tokens = len(tokens)
    
    # Handle leading whitespace
    if idx < total_tokens and tokens[idx][0] == 'ws':
        # This is leading whitespace of the whole text, keep it
        current_line.append(tokens[idx][1])
        current_len += len(tokens[idx][1])
        idx += 1
    
    while idx < total_tokens:
        if tokens[idx][0] == 'ws':
            # Whitespace between words
            ws = tokens[idx][1]
            # Check if adding this ws and the next word would exceed width
            # We need to look ahead to the next word
            next_idx = idx + 1
            if next_idx < total_tokens and tokens[next_idx][0] == 'word':
                next_word = tokens[next_idx][1]
                # Try to add ws + next_word
                # But we need to consider if the word is longer than width
                # First, check if current_line + ws + next_word fits
                # If not, we might need to break the line before ws
                # Or break the word if it's too long
                
                # Check if we can fit ws + next_word on current line
                # The word might need to be broken
                remaining = width - current_len
                if remaining < 0:
                    # Shouldn't happen if we're careful
                    remaining = 0
                
                # Can we fit the entire word after ws?
                if len(ws) + len(next_word) <= remaining:
                    current_line.append(ws)
                    current_line.append(next_word)
                    current_len += len(ws) + len(next_word)
                    idx += 2
                else:
                    # Can't fit the whole word. Need to break.
                    # First, can we fit ws + part of the word?
                    # Or do we need to break the line before ws?
                    
                    # If current line is empty (or only has leading ws that we already added),
                    # we might need to break the word
                    # Actually, if current_len == 0, we can start with part of the word
                    
                    # Let's think: we have current_line with length current_len
                    # We want to add ws + next_word
                    # If it doesn't fit, we have options:
                    # 1. Break the line before ws (if current_line is not empty)
                    # 2. Break the word
                    
                    # If current_line is empty, we must break the word
                    if current_len == 0:
                        # Break the word
                        # Take as much of the word as fits
                        take = min(len(next_word), remaining)
                        if take > 0:
                            current_line.append(next_word[:take])
                            current_len += take
                            # The rest of the word will be handled
                            # We need to remember the remaining part
                            # Let's push back the remaining word
                            remaining_word = next_word[take:]
                            # We'll handle this by adjusting
                            # Actually, let's restructure to handle word breaking more carefully
                            # For now, let's just add what fits and remember the rest
                            # This is getting complex. Let me restructure.
                            pass
                        idx += 2  # This is a simplification, need to handle remaining word
                    else:
                        # Current line has content. Break the line before ws.
                        lines.append(''.join(current_line))
                        current_line = []
                        current_len = 0
                        # Don't advance idx, so we'll process ws again
                        # But wait, the ws is at the start of the new line, and leading ws of a line is dropped
                        # So we should skip the ws
                        idx += 1  # Skip the ws
                        # Now the next word will be processed at the start of the new line
                        # But we need to handle if the word is longer than width
                        # This will be handled in the next iteration when we see the word
                        # Actually, we need to handle word breaking when a word is at the start of a line
                        # Let me restructure the whole approach
                        pass
        else:
            # Word
            word = tokens[idx][1]
            remaining = width - current_len
            if remaining < 0:
                remaining = 0
            
            if len(word) <= remaining:
                current_line.append(word)
                current_len += len(word)
                idx += 1
            else:
                # Word is longer than remaining space
                if current_len == 0:
                    # Start of line, break the word
                    take = min(len(word), width)
                    current_line.append(word[:take])
                    current_len += take
                    remaining_word = word[take:]
                    # Push back the remaining word
                    # We'll handle this by inserting it back
                    # For simplicity, let's just process it in the next iteration
                    # But we need to remember it
                    # Let's use a different approach: process words character by character if needed
                    # Actually, let's just add what fits and remember the rest
                    # This is getting complex. Let me rewrite more carefully.
                    pass
                else:
                    # Break the line before this word
                    lines.append(''.join(current_line))
                    current_line = []
                    current_len = 0
                    # Don't advance idx, process the word again at start of new line
                    pass
    
    # This approach is getting messy. Let me rewrite from scratch with a cleaner algorithm.
    pass
