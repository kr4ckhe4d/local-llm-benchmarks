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
    # We need to preserve whitespace runs as single spaces (each whitespace char becomes one space)
    # But we also need to handle the logic of dropping whitespace at line breaks
    
    # Let's parse the text into tokens: words (non-whitespace sequences) and whitespace runs
    # Each whitespace character becomes one space, so a run of n whitespace chars becomes n spaces
    # But we need to track where whitespace is to handle the dropping logic
    
    # Approach: 
    # 1. Parse into a list of (type, content) where type is 'word' or 'space'
    # 2. For 'space' tokens, content is a string of spaces (one per original whitespace char)
    # 3. Build lines by adding words and spaces, respecting width
    # 4. When breaking a line, drop trailing spaces of current line and leading spaces of next line
    
    tokens = []
    i = 0
    n = len(text)
    while i < n:
        if text[i].isspace():
            j = i
            while j < n and text[j].isspace():
                j += 1
            # Each whitespace char becomes one space
            tokens.append(('space', ' ' * (j - i)))
            i = j
        else:
            j = i
            while j < n and not text[j].isspace():
                j += 1
            tokens.append(('word', text[i:j]))
            i = j
    
    if not tokens:
        return []
    
    lines = []
    current_line = []  # list of tokens for current line
    current_len = 0
    
    def flush_line():
        nonlocal current_line, current_len
        if not current_line:
            return
        # Build the line string
        line_str = ''.join(content for _, content in current_line)
        # Drop trailing whitespace
        line_str = line_str.rstrip()
        lines.append(line_str)
        current_line = []
        current_len = 0
    
    # Process tokens
    # We need to handle the case where leading whitespace of the whole text is kept
    # But leading whitespace of a line (after a break) is dropped
    
    # Let's think about this differently:
    # We iterate through tokens, building up the current line.
    # When we add a word, we check if it fits.
    # Whitespace tokens are added to the current line, but when we break, we drop trailing spaces.
    
    # Actually, let me reconsider. The standard textwrap behavior:
    # - Words are separated by whitespace
    # - When wrapping, the whitespace between words is replaced by a single space (but here, each whitespace char becomes one space, and runs are NOT collapsed)
    # - Wait, the problem says "each whitespace character becomes one space (runs are NOT collapsed)"
    # - So if there are 3 spaces between words, they become 3 spaces
    # - But "whitespace at each line break is dropped (trailing whitespace of a line and leading whitespace of the next; leading whitespace of the whole text is kept)"
    
    # So the algorithm:
    # 1. Parse into words and whitespace runs
    # 2. Build lines: start with first word (or leading whitespace if present)
    # 3. For each subsequent word, add the preceding whitespace run, then the word
    # 4. If the line exceeds width, break before the whitespace run (drop it) and start new line with the word
    # 5. If a word is longer than width, break it into chunks of width
    
    # Let me re-approach:
    # First, extract all words and the whitespace between them
    # words = list of non-whitespace sequences
    # spaces_between = list of whitespace runs between consecutive words
    
    words = []
    spaces_between = []
    leading_spaces = ''
    trailing_spaces = ''
    
    # Find first word
    i = 0
    while i < n and text[i].isspace():
        i += 1
    leading_spaces = ' ' * i  # each whitespace char becomes one space
    
    while i < n:
        # Read word
        j = i
        while j < n and not text[j].isspace():
            j += 1
        words.append(text[i:j])
        i = j
        # Read whitespace
        k = i
        while k < n and text[k].isspace():
            k += 1
        if k < n:
            spaces_between.append(' ' * (k - i))
        i = k
    
    trailing_spaces = ''  # trailing whitespace is dropped anyway
    
    if not words:
        # Only whitespace
        if leading_spaces:
            return [leading_spaces.rstrip()] if leading_spaces.strip() else []
        return []
    
    # Now build lines
    # We have words[0], spaces_between[0], words[1], spaces_between[1], ..., words[-1]
    # Leading spaces are kept for the first line
    
    lines = []
    current_line = leading_spaces
    current_len = len(current_line)
    
    for idx, word in enumerate(words):
        # If this is not the first word, we need to add the preceding space
        if idx > 0:
            space = spaces_between[idx - 1]
            # Try to add space + word
            if current_len + len(space) + len(word) <= width:
                current_line += space + word
                current_len += len(space) + len(word)
            else:
                # Need to break
                # Drop trailing whitespace of current line
                current_line = current_line.rstrip()
                lines.append(current_line)
                # Start new line with word (leading whitespace of next line is dropped)
                current_line = word
                current_len = len(word)
        else:
            # First word
            if current_len + len(word) <= width:
                current_line += word
                current_len += len(word)
            else:
                # Word is longer than remaining space, but since it's the first word,
                # we just start with it (it may exceed width if word > width)
                current_line += word
                current_len += len(word)
        
        # If current line exceeds width, we need to break the word
        while current_len > width:
            # Break the last word
            # Find the last word in current_line
            # Actually, let's track this differently
            
            # Let me restructure: instead of building current_line as a string,
            # let's track the words and spaces separately
    
    # Let me redo this with a cleaner approach
    
    lines = []
    current_line = []  # list of strings (words and spaces)
    current_len = 0
    
    # Add leading spaces
    if leading_spaces:
        current_line.append(leading_spaces)
        current_len += len(leading_spaces)
    
    for idx, word in enumerate(words):
        if idx > 0:
            space = spaces_between[idx - 1]
            # Try to add space and word
            if current_len + len(space) + len(word) <= width:
                current_line.append(space)
                current_line.append(word)
                current_len += len(space) + len(word)
            else:
                # Break before space
                # Flush current line
                line_str = ''.join(current_line).rstrip()
                lines.append(line_str)
                current_line = [word]
                current_len = len(word)
        else:
            # First word
            if current_len + len(word) <= width:
                current_line.append(word)
                current_len += len(word)
            else:
                current_line.append(word)
                current_len += len(word)
        
        # Handle word longer than width
        while current_len > width:
            # The last element in current_line is a word that's too long
            # We need to break it
            last_word = current_line[-1]
            # How much can we fit?
            # The current line has current_len characters
            # We need to reduce it to width
            # The last word contributes len(last_word) characters
            # We can keep (width - (current_len - len(last_word))) characters of the last word
            prefix_len = width - (current_len - len(last_word))
            if prefix_len <= 0:
                # This shouldn't happen if we're careful, but just in case
                prefix_len = 1
            prefix = last_word[:prefix_len]
            suffix = last_word[prefix_len:]
            current_line[-1] = prefix
            current_len = current_len - len(last_word) + len(prefix)
            # Now add the suffix as a new "word" to be processed
            # We'll insert it at the end
            current_line.append(suffix)
            current_len += len(suffix)
            # But now we have two words in a row without space, which is fine for breaking
            # Actually, we need to be careful: the suffix should be treated as a new word
            # Let's just continue the loop
    
    # Flush the last line
    if current_line:
        line_str = ''.join(current_line).rstrip()
        lines.append(line_str)
    
    return lines
