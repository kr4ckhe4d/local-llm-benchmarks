def wrap_(text, width):
    # Expand tabs: replace each tab with spaces to reach the next multiple of 8
    # Standard tab expansion: tab advances to next multiple of 8 columns
    expanded = []
    col = 0
    for ch in text:
        if ch == '\t':
            # Calculate spaces needed to reach next multiple of 8
            spaces = 8 - (col % 8)
            expanded.append(' ' * spaces)
            col += spaces
        else:
            expanded.append(ch)
            col += 1
    text = ''.join(expanded)
    
    # Split into tokens: each whitespace character becomes one space, but runs are NOT collapsed
    # So we need to track each whitespace character individually
    # We'll process character by character, building words and tracking whitespace
    
    # First, let's identify "words" - sequences of non-whitespace characters
    # Whitespace characters are: space, tab (already expanded to spaces), newline, carriage return, form feed, vertical tab
    # Actually, after tab expansion, we have: space, newline, carriage return, form feed, vertical tab
    
    # Let's split the text into alternating non-whitespace and whitespace segments
    # But we need to be careful: each whitespace character is separate
    
    # Approach: iterate through characters, build up current word
    # When we hit whitespace, we finalize the current word and remember the whitespace
    # At line breaks, we drop trailing whitespace of current line and leading whitespace of next line
    
    # Let's think about this differently:
    # 1. Split into "words" (non-whitespace sequences) and remember whitespace between them
    # 2. When building lines, we join words with single spaces (since each whitespace char becomes one space, but runs are not collapsed... wait)
    
    # Re-reading: "each whitespace character becomes one space (runs are NOT collapsed)"
    # This means if there are multiple whitespace characters between words, each becomes a space, so multiple spaces remain
    # But "whitespace at each line break is dropped (trailing whitespace of a line and leading whitespace of the next)"
    
    # So the algorithm is:
    # 1. Expand tabs
    # 2. Process the text, breaking it into words separated by whitespace sequences
    # 3. When wrapping, we try to fit words into lines of width `width`
    # 4. Words longer than width are broken (character by character)
    # 5. At line breaks, trailing whitespace of current line and leading whitespace of next line are dropped
    # 6. Leading whitespace of the whole text is kept
    
    # Let me re-think: textwrap.wrap with default options:
    # - expand_tabs=True: tabs are expanded
    # - replace_whitespace=True: each whitespace character is replaced by a single space, but runs are NOT collapsed (this is the default behavior)
    # - Actually, replace_whitespace=True means each whitespace character is replaced by a single space. So a run of 3 spaces becomes 3 spaces.
    # - break_long_words=True: words longer than width are broken
    # - break_on_hyphens=True: but for simplicity, let's assume words are broken anywhere
    # - The key: when a line break occurs, the whitespace that would have been at the end of the line and the beginning of the next line is dropped
    
    # Let me implement this step by step:
    
    # Step 1: Expand tabs (done above)
    
    # Step 2: Identify words and the whitespace between them
    # A word is a sequence of non-whitespace characters
    # Whitespace characters: ' ', '\n', '\r', '\f', '\v'
    
    def is_whitespace(c):
        return c in ' \n\r\f\v'
    
    # Parse the text into tokens: alternating words and whitespace sequences
    # Each whitespace sequence is kept as-is (each char is a whitespace char)
    
    tokens = []  # list of (type, value) where type is 'word' or 'ws'
    i = 0
    n = len(text)
    while i < n:
        if is_whitespace(text[i]):
            j = i
            while j < n and is_whitespace(text[j]):
                j += 1
            tokens.append(('ws', text[i:j]))
            i = j
        else:
            j = i
            while j < n and not is_whitespace(text[j]):
                j += 1
            tokens.append(('word', text[i:j]))
            i = j
    
    # Now we need to wrap these tokens into lines
    # The rules:
    # - We build lines by adding words, separated by whitespace
    # - The whitespace between words is the actual whitespace from the text
    # - But at line breaks, trailing whitespace of current line and leading whitespace of next line are dropped
    # - Leading whitespace of the whole text is kept
    
    # Let me think about this more carefully by considering how textwrap works:
    # 
    # textwrap.wrap essentially:
    # 1. Splits the text into words (sequences of non-whitespace)
    # 2. The whitespace between words is preserved as-is (each whitespace char becomes a space)
    # 3. When building a line, it tries to fit as many words as possible
    # 4. The separator between words on the same line is the whitespace that was between them
    # 5. When a line break occurs, the whitespace at the end of the line and the beginning of the next line are dropped
    # 6. Leading whitespace of the entire text is kept (it's attached to the first word)
    
    # Actually, let me reconsider. The standard textwrap behavior:
    # - Leading whitespace before the first word is kept
    # - Between words, the whitespace is used as the separator
    # - When a line break happens, the whitespace that would be at the end of the line is dropped, and the whitespace at the start of the next line is also dropped
    # - This means effectively, words on different lines are not separated by whitespace (the whitespace is dropped)
    
    # Wait, that's not quite right either. Let me think again.
    # 
    # Consider: "hello   world" with width 5
    # Words: "hello", "world"
    # Whitespace between: "   " (3 spaces)
    # Line 1: "hello" (5 chars, fits)
    # Next word "world" doesn't fit after "hello" + whitespace
    # So line break. The trailing whitespace of line 1 is dropped, and the leading whitespace of line 2 is dropped.
    # Result: ["hello", "world"]
    
    # Consider: "  hello world" with width 10
    # Leading whitespace: "  " (2 spaces)
    # Words: "hello", "world"
    # Whitespace between: " " (1 space)
    # Line 1: "  hello" (7 chars, fits)
    # Next: "  hello" + " " + "world" = "  hello world" (13 chars, doesn't fit in 10)
    # So line break. Trailing whitespace of line 1 dropped (none, since "hello" is the last word), leading whitespace of line 2 dropped (none, since "world" starts the line)
    # Result: ["  hello", "world"]
    
    # Hmm, but what about: "hello   world" with width 10
    # Words: "hello", "world"
    # Whitespace between: "   " (3 spaces)
    # Line 1: "hello" (5 chars)
    # Can we fit "hello" + "   " + "world"? That's 5 + 3 + 5 = 13, doesn't fit in 10
    # So line break. Result: ["hello", "world"]
    
    # What about: "hello  world" with width 12
    # "hello" + "  " + "world" = 5 + 2 + 5 = 12, fits exactly
    # Result: ["hello  world"]
    
    # OK so the algorithm is:
    # 1. Extract leading whitespace (before first word)
    # 2. Extract words and the whitespace between them
    # 3. Build lines greedily: start with leading whitespace + first word, then try to add more words
    # 4. When adding a word, the separator is the whitespace that was between the previous word and this word
    # 5. If the line would exceed width, break the line (dropping trailing whitespace of current line and leading whitespace of next line)
    # 6. Words longer than width are broken character by character
    
    # Let me implement this:
    
    # First, separate leading whitespace
    leading_ws = ''
    words = []
    ws_between = []  # ws_between[i] is the whitespace between words[i] and words[i+1]
    
    idx = 0
    # Find leading whitespace
    while idx < n and is_whitespace(text[idx]):
        idx += 1
    leading_ws = text[:idx]
    
    # Now parse words and whitespace between them
    while idx < n:
        # Should be at start of a word
        j = idx
        while j < n and not is_whitespace(text[j]):
            j += 1
        word = text[idx:j]
        words.append(word)
        idx = j
        
        # Now get whitespace after this word (if any)
        if idx < n:
            k = idx
            while k < n and is_whitespace(text[k]):
                k += 1
            ws = text[idx:k]
            ws_between.append(ws)
            idx = k
    
    # Now wrap:
    lines = []
    current_line = leading_ws
    
    for i, word in enumerate(words):
        # Determine the whitespace to use before this word
        # If i == 0, no whitespace before (leading_ws already added)
        # If i > 0, use ws_between[i-1]
        
        if i == 0:
            # Try to add the word to current_line
            candidate = current_line + word
            if len(candidate) <= width:
                current_line = candidate
            else:
                # Word is too long, need to break it
                # Break the word character by character
                remaining = word
                while remaining:
                    space_left = width - len(current_line)
                    if space_left <= 0:
                        # Start a new line
                        lines.append(current_line)
                        current_line = ''
                        space_left = width
                    take = min(len(remaining), space_left)
                    current_line += remaining[:take]
                    remaining = remaining[take:]
                # After breaking the word, if there's whitespace after it, it will be handled when we try to add the next word
                # But we need to remember that the whitespace after this word is ws_between[i] if it exists
                # Actually, after breaking a word, the next word will use ws_between[i] as separator
                # But we've already consumed the word, so we continue to the next word
                continue
        else:
            # i > 0, use ws_between[i-1] as separator
            ws = ws_between[i-1]
            candidate = current_line + ws + word
            if len(candidate) <= width:
                current_line = candidate
            else:
                # Can't fit, need to break the line
                # Drop trailing whitespace of current line and leading whitespace of next line
                # The current line ends with the previous word (no trailing ws since we only add ws before words)
                # So just append current_line and start new line with the word
                lines.append(current_line)
                current_line = word
                
                # If the word itself is longer than width, break it
                if len(current_line) > width:
                    remaining = current_line
                    current_line = ''
                    while remaining:
                        space_left = width - len(current_line)
                        if space_left <= 0:
                            lines.append(current_line)
                            current_line = ''
                            space_left = width
                        take = min(len(remaining), space_left)
                        current_line += remaining[:take]
                        remaining = remaining[take:]
                    continue
    
    # Append the last line
    if current_line:
        lines.append(current_line)
    
    return lines
