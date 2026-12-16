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
    # - Process the text character by character
    # - Track current line length
    # - When we encounter a space, we can break the line (dropping trailing whitespace of current line and leading whitespace of next)
    # - Leading whitespace of the whole text is kept
    # - Words longer than width are broken
    #
    # Let me think about this more carefully.
    # 
    # textwrap.wrap behavior:
    # - It splits on whitespace
    # - Leading whitespace of the first line is preserved
    # - Whitespace at line breaks is dropped
    # - If a word is longer than width, it's broken
    #
    # Let me implement this step by step:
    
    # First, let's identify the structure. We'll process the text and build lines.
    # 
    # Key insight: we can think of the text as a sequence of "tokens" where tokens are either
    # individual non-space characters or spaces. But actually, it's easier to think in terms of
    # words (maximal non-space sequences) and the spaces between them.
    
    # Let's extract words and their positions
    words = []  # list of (word, leading_spaces_count) where leading_spaces_count is the number of spaces before this word
    i = 0
    n = len(text)
    first_word = True
    
    while i < n:
        if text[i] == ' ':
            # Count spaces
            j = i
            while j < n and text[j] == ' ':
                j += 1
            space_count = j - i
            if first_word:
                # Leading whitespace of the whole text is kept, so we need to track it
                # But actually, leading whitespace of the first line is kept
                # Let me store the leading spaces separately
                words.append(('spaces', space_count))
                i = j
            else:
                words.append(('spaces', space_count))
                i = j
        else:
            j = i
            while j < n and text[j] != ' ':
                j += 1
            word = text[i:j]
            if first_word:
                words.append(('word', word))
                first_word = False
            else:
                words.append(('word', word))
            i = j
    
    # Now we have a list of tokens. Let's process them to build lines.
    # 
    # Actually, let me reconsider the approach. Let me think about it differently.
    # 
    # The textwrap algorithm essentially:
    # 1. Splits the text into words (maximal non-whitespace sequences)
    # 2. Keeps track of leading whitespace for the first line
    # 3. For each subsequent word, tries to fit it on the current line
    # 4. If it doesn't fit, starts a new line
    # 5. If a word is longer than width, breaks it
    #
    # Let me implement this more directly.
    
    # Re-extract words properly
    words = []
    i = 0
    n = len(text)
    
    # Get leading whitespace of the entire text
    leading_ws = 0
    while i < n and text[i] == ' ':
        leading_ws += 1
        i += 1
    
    while i < n:
        # Get next word
        j = i
        while j < n and text[j] != ' ':
            j += 1
        word = text[i:j]
        words.append(word)
        i = j
        
        # Skip spaces
        while i < n and text[i] == ' ':
            i += 1
    
    # Now build lines
    lines = []
    current_line = ''
    current_len = 0
    
    for idx, word in enumerate(words):
        if idx == 0:
            # First word: include leading whitespace
            prefix = ' ' * leading_ws
            if current_len + len(prefix) + len(word) <= width:
                current_line = prefix + word
                current_len = len(prefix) + len(word)
            else:
                # Need to break
                # If the prefix + word is too long, we might need to break the word itself
                available = width
                if len(prefix) > available:
                    # Even the prefix is too long (shouldn't happen normally, but handle it)
                    lines.append(prefix[:available])
                    remaining_prefix = prefix[available:]
                    # Now try to add the word
                    if len(remaining_prefix) + len(word) <= width:
                        current_line = remaining_prefix + word
                        current_len = len(remaining_prefix) + len(word)
                    else:
                        # Break the word
                        space_left = width - len(remaining_prefix)
                        if space_left > 0:
                            current_line = remaining_prefix + word[:space_left]
                            current_len = width
                            # Push back the rest of the word
                            words.insert(idx + 1, word[space_left:])
                        else:
                            current_line = remaining_prefix
                            current_len = len(remaining_prefix)
                            words.insert(idx + 1, word)
                else:
                    space_left = available - len(prefix)
                    if space_left >= len(word):
                        current_line = prefix + word
                        current_len = len(prefix) + len(word)
                    else:
                        current_line = prefix + word[:space_left]
                        current_len = width
                        words.insert(idx + 1, word[space_left:])
        else:
            # Subsequent words: need a space before them
            # Check if we can fit the word on the current line
            if current_len + 1 + len(word) <= width:
                current_line += ' ' + word
                current_len += 1 + len(word)
            else:
                # Can't fit, start a new line
                if current_line:
                    lines.append(current_line)
                current_line = ''
                current_len = 0
                
                if len(word) <= width:
                    current_line = word
                    current_len = len(word)
                else:
                    # Break the word
                    current_line = word[:width]
                    current_len = width
                    words.insert(idx + 1, word[width:])
    
    # Don't forget the last line
    if current_line:
        lines.append(current_line)
    
    return lines
