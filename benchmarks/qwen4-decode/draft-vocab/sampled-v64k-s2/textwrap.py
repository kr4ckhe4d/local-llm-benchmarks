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
    
    # Convert all whitespace characters to single space, but keep runs as individual spaces
    # Actually, the problem says "each whitespace character becomes one space (runs are NOT collapsed)"
    # So we just replace each whitespace char with a space
    result_chars = []
    for ch in text:
        if ch.isspace():
            result_chars.append(' ')
        else:
            result_chars.append(ch)
    text = ''.join(result_chars)
    
    # Now we need to wrap the text
    # Words are sequences of non-space characters
    # Whitespace at line breaks is dropped: trailing whitespace of a line and leading whitespace of the next line
    # Leading whitespace of the whole text is kept
    
    # Let's parse the text into tokens: words and whitespace runs
    # But since each whitespace is a single space, whitespace runs are just sequences of spaces
    
    # Strategy: split into words and track whitespace
    # A "word" is a maximal sequence of non-space characters
    # Between words there may be zero or more spaces
    
    # We need to handle:
    # 1. Leading whitespace of the whole text is kept
    # 2. When breaking a line, trailing whitespace of that line is dropped, and leading whitespace of next line is dropped
    # 3. Words longer than width are broken (hard break)
    
    # Let's identify all "chunks": either a word or a run of spaces
    # Actually, let me think differently.
    
    # The text is a sequence of characters. We iterate through it.
    # We build lines. A line starts after a break.
    # Leading whitespace of the whole text: if the text starts with spaces, those are kept as part of the first line.
    
    # Let me use a different approach:
    # Split the text into segments: each segment is either a word (non-space chars) or a whitespace run (spaces)
    # But for wrapping, we need to decide where to break.
    
    # Key insight: breaks can only happen at whitespace positions (between words) or in the middle of a word (if word is too long)
    
    # Let me process character by character, tracking:
    # - current line
    # - whether we're at the start of a line (to handle leading whitespace)
    # - current position in line
    
    lines = []
    current_line = []
    line_len = 0
    i = 0
    n = len(text)
    
    # Track if we're at the very beginning of the text (for leading whitespace preservation)
    at_text_start = True
    
    while i < n:
        ch = text[i]
        
        if ch == ' ':
            # Whitespace character
            # We need to see how many consecutive spaces there are
            j = i
            while j < n and text[j] == ' ':
                j += 1
            num_spaces = j - i
            
            if at_text_start:
                # Leading whitespace of the whole text is kept
                # Add all these spaces to the current line
                current_line.append(' ' * num_spaces)
                line_len += num_spaces
                at_text_start = False
                i = j
            else:
                # Whitespace between words or trailing
                # We need to decide if we should break here
                # Look ahead to see what word comes after
                # The next non-space character starts a new word
                
                # Find the next word
                k = j
                while k < n and text[k] != ' ':
                    k += 1
                next_word = text[j:k]
                next_word_len = k - j
                
                if not next_word:
                    # Trailing whitespace at end of text
                    # Drop it (trailing whitespace of a line is dropped)
                    # But wait, if this is the last thing, it's trailing whitespace of the last line
                    # Drop it
                    i = j
                    continue
                
                # Can we fit the next word on the current line?
                # Current line length + 1 (for one space separator) + next_word_len
                # But we have num_spaces spaces. Only one space is needed as separator.
                # The extra spaces would be dropped if we break here.
                
                # If we break here:
                # - Trailing whitespace of current line is dropped (so we don't add the spaces)
                # - Leading whitespace of next line is dropped (so the spaces between current word and next word are dropped)
                # - The next word starts a new line
                
                # If we don't break here:
                # - We add one space (the separator) and the next word
                # - But what about the extra spaces? They're part of the whitespace run.
                # - The problem says "each whitespace character becomes one space" and "runs are NOT collapsed"
                # - So if there are multiple spaces between words and we don't break, we keep all of them?
                
                # Wait, let me re-read: "each whitespace character becomes one space (runs are NOT collapsed)"
                # So if original text has "hello    world" (4 spaces), after expansion it's still 4 spaces.
                # If we don't break between hello and world, the line would be "hello    world" with 4 spaces.
                
                # So if we don't break, we add all num_spaces spaces and the next word.
                # If we do break, we drop all the spaces (trailing of current, leading of next).
                
                # Can we fit?
                if line_len + num_spaces + next_word_len <= width:
                    # Fits on current line
                    current_line.append(' ' * num_spaces)
                    current_line.append(next_word)
                    line_len += num_spaces + next_word_len
                    i = k
                else:
                    # Doesn't fit, break here
                    # But first, check if the current line is empty
                    if line_len == 0:
                        # Current line is empty, so the next word must start here
                        # But the word might be longer than width, so we need to break the word
                        # First, add any leading spaces? No, we're at text start already handled
                        # Actually, if line_len is 0, we're starting a new line
                        # The next word starts this line
                        # If the word is longer than width, break it
                        if next_word_len <= width:
                            current_line.append(next_word)
                            line_len = next_word_len
                            i = k
                        else:
                            # Break the word
                            # Take as much as fits
                            take = width
                            current_line.append(next_word[:take])
                            line_len = take
                            lines.append(''.join(current_line))
                            current_line = []
                            line_len = 0
                            i = j + take  # Wait, we need to skip the spaces and part of the word
                            # Actually, i should point to the position after what we've consumed
                            # We consumed num_spaces spaces and 'take' characters of the word
                            # But we're breaking the word, so the remaining word continues on the next line
                            # Let me restructure
                            
                            # Let me handle word breaking more carefully
                            # When a word doesn't fit, we break it
                            # First, finish the current line with as much of the word as fits
                            # Then start a new line with the rest
                            
                            # But we also need to handle the spaces before the word
                            # If we're breaking here, the spaces are dropped
                            
                            # Let me restart this section
                            pass
                    else:
                        # Current line has content, finish it
                        lines.append(''.join(current_line))
                        current_line = []
                        line_len = 0
                        # Now start a new line with the next word
                        # The spaces are dropped
                        if next_word_len <= width:
                            current_line.append(next_word)
                            line_len = next_word_len
                            i = k
                        else:
                            # Break the word
                            take = width
                            current_line.append(next_word[:take])
                            line_len = take
                            lines.append(''.join(current_line))
                            current_line = []
                            line_len = 0
                            # Remaining word
                            remaining = next_word[take:]
                            # Process remaining word
                            while len(remaining) > width:
                                current_line.append(remaining[:width])
                                lines.append(''.join(current_line))
                                current_line = []
                                line_len = 0
                                remaining = remaining[width:]
                            current_line.append(remaining)
                            line_len = len(remaining)
                            i = k
            continue
        
        else:
            # Non-space character, part of a word
            j = i
            while j < n and text[j] != ' ':
                j += 1
            word = text[i:j]
            word_len = j - i
            
            if line_len == 0:
                # Starting a new line
                if word_len <= width:
                    current_line.append(word)
                    line_len = word_len
                    i = j
                else:
                    # Break the word
                    take = width
                    current_line.append(word[:take])
                    line_len = take
                    lines.append(''.join(current_line))
                    current_line = []
                    line_len = 0
                    remaining = word[take:]
                    while len(remaining) > width:
                        current_line.append(remaining[:width])
                        lines.append(''.join(current_line))
                        current_line = []
                        line_len = 0
                        remaining = remaining[width:]
                    current_line.append(remaining)
                    line_len = len(remaining)
                    i = j
            else:
                # Current line has content
                # Can we fit this word?
                # We need at least 1 space + word_len
                # But wait, we might have trailing spaces already in current_line? No, we only add spaces when we decide not to break
                # Actually, in my logic above, when I encounter spaces, I either add them all or drop them
                # So current_line doesn't have trailing spaces unless I added them
                
                # Hmm, but what if the previous iteration added spaces and now we're at a word?
                # No, in my logic, when I see spaces, I look ahead to the next word and decide whether to break
                # So I don't add spaces to current_line until I know the next word fits
                
                # So current_line has no trailing spaces
                # Can we fit? line_len + 1 + word_len <= width?
                # Wait, but what if there were multiple spaces in the original?
                # In my logic, when I see spaces, I check if the next word fits with ALL the spaces
                # If it does, I add all spaces + word
                # If not, I break
                
                # But what if the word itself is too long to fit even with 1 space?
                # Then we need to break the word
                
                if line_len + 1 + word_len <= width:
                    # Fits with at least one space
                    # But we need to know how many spaces were before this word
                    # Hmm, this is getting complicated. Let me restructure.
                    pass
                else:
                    # Doesn't fit, break before this word
                    lines.append(''.join(current_line))
                    current_line = []
                    line_len = 0
                    if word_len <= width:
                        current_line.append(word)
                        line_len = word_len
                        i = j
                    else:
                        take = width
                        current_line.append(word[:take])
                        line_len = take
                        lines.append(''.join(current_line))
                        current_line = []
                        line_len = 0
                        remaining = word[take:]
                        while len(remaining) > width:
                            current_line.append(remaining[:width])
                            lines.append(''.join(current_line))
                            current_line = []
                            line_len = 0
                            remaining = remaining[width:]
                        current_line.append(remaining)
                        line_len = len(remaining)
                        i = j
    
    # Finish last line
    if current_line or line_len > 0:
        lines.append(''.join(current_line))
    
    return lines
