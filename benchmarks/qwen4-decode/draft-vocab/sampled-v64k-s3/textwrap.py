def wrap_(text, width):
    # Expand tabs to spaces, then replace each whitespace char with a single space
    # (runs of whitespace are NOT collapsed, so each whitespace char becomes one space)
    expanded = []
    for ch in text:
        if ch == '\t':
            # Expand tab: replace with spaces so that the next character lands on a multiple of 8
            # Actually, textwrap uses tabsize=8 by default. But the problem says "tabs are expanded".
            # Let's think about how textwrap handles tabs. In textwrap, tabs are expanded using tabsize=8.
            # However, the problem says "each whitespace character becomes one space". This is a bit ambiguous.
            # Let me re-read: "tabs are expanded and each whitespace character becomes one space (runs are NOT collapsed)"
            # I think this means: first expand tabs (using tabsize=8), then each whitespace character (space, newline, etc.) becomes one space.
            # But wait, "runs are NOT collapsed" means if there are 3 spaces, they stay as 3 spaces.
            # Let me reconsider. The textwrap module with default options:
            # - expand_tabs=True: tabs are expanded using tabsize=8
            # - Then, whitespace handling: each whitespace char becomes a space? No, that's not quite right.
            # 
            # Actually, looking at textwrap source code behavior:
            # 1. Tabs are expanded (tabsize=8)
            # 2. Then, the text is processed where runs of whitespace are treated specially
            # 
            # But the problem statement says: "each whitespace character becomes one space (runs are NOT collapsed)"
            # This suggests that after tab expansion, every whitespace character is replaced by a single space,
            # and consecutive whitespace characters remain as consecutive spaces.
            #
            # Let me just implement it as: expand tabs to spaces (tabsize=8), then replace each whitespace char with ' '.
            # Actually, I think the simplest interpretation is:
            # - Expand tabs using tabsize=8
            # - Then treat each character: if it's whitespace, it becomes a space; otherwise it stays as is.
            # But "runs are NOT collapsed" means we don't collapse multiple spaces into one.
            
            # Let me compute the number of spaces needed for tab expansion
            # We need to track column position
            pass
        else:
            expanded.append(ch)
    
    # Let me redo this properly
    expanded = []
    col = 0
    for ch in text:
        if ch == '\t':
            # Expand to next multiple of 8
            spaces_needed = 8 - (col % 8)
            expanded.append(' ' * spaces_needed)
            col += spaces_needed
        elif ch in ' \n\r\f\v':
            # Each whitespace character becomes one space
            expanded.append(' ')
            col += 1
        else:
            expanded.append(ch)
            col += 1
    
    text = ''.join(expanded)
    
    # Now split into "words" where a word is a maximal sequence of non-space characters,
    # but we need to handle the line breaking logic.
    # 
    # The algorithm:
    # - Iterate through the text, breaking lines at width
    # - Words longer than width are broken
    # - Whitespace at line breaks is dropped: trailing whitespace of a line and leading whitespace of the next line
    # - Leading whitespace of the whole text is kept
    
    # Let me think about this more carefully. The textwrap algorithm:
    # 1. Split the text into words and whitespace
    # 2. Pack words into lines of at most width characters
    # 3. When a line is full, drop trailing whitespace of that line and leading whitespace of the next
    # 4. Words longer than width are broken
    
    # Actually, let me think of it as: we have a stream of characters. We want to break into lines of at most width.
    # The rules for where to break:
    # - We can break after any character, but if we break in the middle of a run of whitespace, 
    #   the trailing whitespace of the current line and leading whitespace of the next line are dropped.
    # - Leading whitespace of the whole text is kept.
    
    # Let me implement this step by step:
    # 1. Identify "tokens": sequences of non-whitespace (words) and sequences of whitespace
    # 2. Pack tokens into lines
    
    # First, let's tokenize the text into words and whitespace runs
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
    
    # Now pack tokens into lines
    lines = []
    current_line = []
    current_len = 0
    
    for token_type, token_value in tokens:
        if token_type == 'word':
            word = token_value
            # If the word is longer than width, it might need to be broken
            if len(word) > width:
                # First, if current line is not empty, we need to handle it
                if current_len > 0:
                    # Check if we can fit the word (or part of it) on the current line
                    # The word is longer than width, so we'll break it
                    # But first, if current line has content, we might need to break the line
                    # Actually, if the word is longer than width, it will definitely overflow
                    # So if current line is not empty, we should finalize it
                    # But wait, we might be able to fit some of the word on the current line
                    remaining_width = width - current_len
                    if remaining_width > 0:
                        # We can fit part of the word
                        part = word[:remaining_width]
                        current_line.append(part)
                        current_len += len(part)
                        word = word[remaining_width:]
                        # Now the remaining word is still longer than width or equal
                        # Finalize current line
                        lines.append(''.join(current_line))
                        current_line = []
                        current_len = 0
                    # Now handle the remaining word
                    while len(word) > width:
                        lines.append(word[:width])
                        word = word[width:]
                    if word:
                        current_line.append(word)
                        current_len = len(word)
                else:
                    # Current line is empty
                    while len(word) > width:
                        lines.append(word[:width])
                        word = word[width:]
                    if word:
                        current_line.append(word)
                        current_len = len(word)
            else:
                # Word fits in width
                if current_len + len(word) <= width:
                    current_line.append(word)
                    current_len += len(word)
                else:
                    # Need to break line
                    # Drop trailing whitespace of current line (but we haven't added it yet)
                    # Finalize current line
                    lines.append(''.join(current_line))
                    current_line = [word]
                    current_len = len(word)
        else:
            # Whitespace token
            ws = token_value
            if current_len == 0:
                # Leading whitespace of a line
                # If this is the very first line, keep it
                # Otherwise, drop it
                if not lines and not current_line:
                    # This is the leading whitespace of the whole text
                    current_line.append(ws)
                    current_len += len(ws)
                # Else, drop it (leading whitespace of next line after a break)
            else:
                # There's already content on the current line
                # Check if we can fit the whitespace
                if current_len + len(ws) <= width:
                    current_line.append(ws)
                    current_len += len(ws)
                else:
                    # The whitespace doesn't fit entirely
                    # We can fit some of it, but trailing whitespace is dropped at line break
                    # So we should break the line here
                    # Drop the trailing whitespace (i.e., don't add it to current line)
                    lines.append(''.join(current_line))
                    current_line = []
                    current_len = 0
                    # Now the whitespace becomes leading whitespace of the new line
                    # Which will be dropped (unless it's the first line, but it's not)
                    # So we just skip it
                    # But wait, if there are more tokens after this whitespace, the whitespace
                    # between them should be handled. Since we're dropping leading whitespace of
                    # the new line, we just skip this whitespace token.
                    # Actually, we need to be careful. The whitespace is between two words.
                    # If we break the line, the trailing ws of the old line is dropped, and the
                    # leading ws of the new line is dropped. So all of this whitespace is dropped.
                    # But if there are multiple whitespace tokens... no, we've already grouped them.
    
    # Finalize the last line
    if current_line:
        # Drop trailing whitespace
        line_str = ''.join(current_line)
        line_str = line_str.rstrip(' ')
        if line_str or not lines:
            lines.append(line_str)
    
    # Wait, I need to reconsider. Let me think about the trailing whitespace dropping more carefully.
    # When we finalize a line, we should drop trailing whitespace.
    # Let me revise: when we append a line, we should rstrip it.
    
    # Actually, let me redo this more carefully.
    
    # Let me restart with a cleaner approach.
    
    # After tokenization, we have tokens. We'll process them to build lines.
    # Key insight: when we break a line, trailing whitespace of the current line is dropped,
    # and leading whitespace of the next line is dropped.
    
    # So the algorithm is:
    # - Build up a current line
    # - When adding a token would exceed width, or when we need to break:
    #   - If the current line ends with whitespace, drop that trailing whitespace
    #   - Start a new line
    #   - If the next token is whitespace, drop it (leading whitespace of new line)
    
    # Let me implement this properly.
    
    # Clear previous work
    lines = []
    current_line = []
    current_len = 0
    
    for idx, (token_type, token_value) in enumerate(tokens):
        if token_type == 'word':
            word = token_value
            if len(word) > width:
                # Word is longer than width
                if current_len > 0:
                    # Current line has content
                    remaining = width - current_len
                    if remaining > 0:
                        part = word[:remaining]
                        current_line.append(part)
                        current_len += len(part)
                        word = word[remaining:]
                    # Finalize current line (drop trailing whitespace - but we just added a word part, so no trailing ws)
                    lines.append(''.join(current_line).rstrip(' '))
                    current_line = []
                    current_len = 0
                # Now handle remaining word
                while len(word) > width:
                    lines.append(word[:width])
                    word = word[width:]
                if word:
                    current_line.append(word)
                    current_len = len(word)
            else:
                if current_len + len(word) <= width:
                    current_line.append(word)
                    current_len += len(word)
                else:
                    # Break line
                    lines.append(''.join(current_line).rstrip(' '))
                    current_line = [word]
                    current_len = len(word)
        else:
            ws = token_value
            if current_len == 0:
                # Leading whitespace of a line
                if not lines:
                    # First line, keep it
                    current_line.append(ws)
                    current_len += len(ws)
                # Else, drop it
            else:
                if current_len + len(ws) <= width:
                    current_line.append(ws)
                    current_len += len(ws)
                else:
                    # Doesn't fit, break line (trailing ws dropped)
                    lines.append(''.join(current_line).rstrip(' '))
                    current_line = []
                    current_len = 0
                    # Leading ws of new line is dropped, so we skip this ws
    
    # Finalize last line
    if current_line:
        lines.append(''.join(current_line).rstrip(' '))
    
    return lines
