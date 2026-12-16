def wrap_(text, width):
    # Expand tabs: replace each tab with spaces to reach the next multiple of 8
    # Then split into words where each whitespace character becomes one space,
    # but runs are NOT collapsed. However, the spec says "each whitespace character
    # becomes one space (runs are NOT collapsed)" but also "whitespace at each line
    # break is dropped (trailing whitespace of a line and leading whitespace of the next;
    # leading whitespace of the whole text is kept)".
    
    # Let me re-read: "tabs are expanded and each whitespace character becomes one space
    # (runs are NOT collapsed), whitespace at each line break is dropped (trailing whitespace
    # of a line and leading whitespace of the next; leading whitespace of the whole text is kept)"
    
    # So the process is:
    # 1. Expand tabs (tab stops at every 8 characters)
    # 2. Each whitespace character (space, tab after expansion, newline, etc.) becomes one space
    #    BUT runs are NOT collapsed - so "a  b" (two spaces) stays as two spaces
    # 3. When breaking lines, trailing whitespace on a line and leading whitespace on the next
    #    are dropped. Leading whitespace of the whole text is kept.
    
    # Actually, let me think about this more carefully. The standard textwrap.wrap with
    # default options:
    # - expand_tabs=True: tabs are expanded
    # - Each whitespace character becomes a single space (but this is about how words are
    #   separated in the output)
    # - Actually in textwrap, by default, consecutive whitespace is collapsed to a single
    #   space when wrapping. But the spec says "runs are NOT collapsed".
    
    # Let me re-read the spec: "each whitespace character becomes one space (runs are NOT
    # collapsed)". This means if there are 2 spaces, they become 2 spaces in the output.
    
    # "whitespace at each line break is dropped (trailing whitespace of a line and leading
    # whitespace of the next; leading whitespace of the whole text is kept)"
    
    # So the algorithm:
    # 1. Expand tabs to spaces (tab stop at 8)
    # 2. Replace each newline with a space? Or handle newlines specially?
    #    Actually, in textwrap, newlines are treated as whitespace.
    
    # Let me think step by step:
    # Step 1: Expand tabs
    # Step 2: Process the text to identify "words" and whitespace runs
    # Step 3: Wrap according to width, dropping trailing/leading whitespace at breaks
    
    # First, expand tabs
    expanded = []
    col = 0
    for ch in text:
        if ch == '\t':
            # Next tab stop is at next multiple of 8
            next_stop = (col // 8 + 1) * 8
            spaces = next_stop - col
            expanded.append(' ' * spaces)
            col += spaces
        else:
            expanded.append(ch)
            col += 1
    text = ''.join(expanded)
    
    # Now, we need to wrap. The approach:
    # - We iterate through the text, building lines
    # - Whitespace characters are ' ', '\n', '\r', '\f', '\v' (but tabs are already expanded)
    # - Actually after tab expansion, the only whitespace chars are ' ', '\n', '\r', '\f', '\v'
    
    # Let me define what's a whitespace character
    def is_ws(c):
        return c in ' \n\r\f\v'
    
    # The strategy:
    # - Split the text into tokens: sequences of non-whitespace chars (words) and 
    #   sequences of whitespace chars
    # - But we need to preserve the exact whitespace (runs not collapsed)
    
    # Alternative approach: process character by character
    # - Keep track of current line
    # - When we hit whitespace, we need to decide if it's at a line break
    
    # Let me think differently. The key insight from the spec:
    # - Leading whitespace of the whole text is kept
    # - At each line break, trailing whitespace of the current line and leading whitespace
    #   of the next line are dropped
    # - Words longer than width ARE broken
    
    # So the algorithm:
    # 1. Expand tabs
    # 2. Go through the text, building lines
    # 3. For each position, if adding the next char would exceed width, we need to break
    # 4. When breaking, we drop trailing whitespace from current line and leading whitespace
    #    from what remains
    
    # Let me implement this carefully:
    
    if not text:
        return []
    
    lines = []
    current_line = []
    current_len = 0
    
    i = 0
    n = len(text)
    
    # Track if we're at the start of the text (for leading whitespace preservation)
    at_start = True
    
    while i < n:
        ch = text[i]
        
        if is_ws(ch):
            # This is a whitespace character
            # If we're at the start, we keep it
            # Otherwise, we need to see if this whitespace will be at a line break
            
            # Collect the run of whitespace
            ws_start = i
            while i < n and is_ws(text[i]):
                i += 1
            ws_end = i
            ws_run = text[ws_start:ws_end]
            ws_len = ws_end - ws_start
            
            # Now, the current line has current_len characters
            # If we add the whitespace run, the line would have current_len + ws_len
            # But we need to check if the next word (or part of it) fits
            
            # Actually, let me think about this differently.
            # The whitespace is between words (or at start/end).
            # If we're going to break after this whitespace, we drop it.
            # If we're not breaking, we include it.
            
            # Let's look ahead to see what comes after the whitespace
            if i >= n:
                # End of text, all remaining whitespace
                if at_start and current_len == 0:
                    # Leading whitespace of the whole text
                    current_line.append(ws_run)
                    current_len += ws_len
                else:
                    # Trailing whitespace - will be dropped at line break
                    # So we don't add it to current_line
                    pass
                # After this, we're done
                break
            else:
                # There's more text after the whitespace
                # The next non-whitespace character is at position i
                # We need to decide whether to include this whitespace in the current line
                
                # If the current line is empty and we're at the start, keep leading whitespace
                if at_start and current_len == 0:
                    # This is leading whitespace of the whole text, keep it
                    current_line.append(ws_run)
                    current_len += ws_len
                    at_start = False
                else:
                    # Not at start. We need to check if the next word fits
                    # after the whitespace
                    
                    # Find the next word (non-whitespace sequence)
                    word_start = i
                    while i < n and not is_ws(text[i]):
                        i += 1
                    word_end = i
                    word = text[word_start:word_end]
                    word_len = word_end - word_start
                    
                    # If we add the whitespace and the word, would it exceed width?
                    # current_len + ws_len + word_len
                    # But we can break the word if it's too long
                    
                    # Actually, the whitespace itself takes ws_len characters.
                    # If current_len + ws_len > width, we might need to break before the whitespace
                    # But the spec says trailing whitespace of a line is dropped.
                    
                    # Let me reconsider. The approach should be:
                    # - Try to add as much as possible to the current line
                    # - If adding a word (with its preceding whitespace) exceeds width,
                    #   break the line before the whitespace
                    
                    # For now, let's tentatively add the whitespace and see
                    # if the next word fits
                    
                    # If the word is empty (shouldn't happen since we skipped whitespace)
                    # word_len > 0
                    
                    # Check if current_len + ws_len + word_len <= width
                    # If yes, add whitespace and word
                    # If no, we might need to break
                    
                    # But words can be broken, so even if the whole word doesn't fit,
                    # we can add part of it
                    
                    # Let's handle it:
                    # First, can we add the whitespace?
                    # If current_len + ws_len > width, then we can't even fit the whitespace
                    # In that case, break before the whitespace
                    if current_len + ws_len > width:
                        # Break before the whitespace
                        # The current line ends here
                        # Drop trailing whitespace (which is the ws_run, not yet added)
                        lines.append(''.join(current_line))
                        current_line = []
                        current_len = 0
                        # Don't advance i, we'll reprocess the whitespace
                        i = ws_start
                        continue
                    else:
                        # We can add the whitespace
                        # Now check if the word fits
                        # If current_len + ws_len + word_len <= width, add both
                        # Otherwise, we need to break the word
                        if current_len + ws_len + word_len <= width:
                            # Add whitespace and entire word
                            current_line.append(ws_run)
                            current_len += ws_len
                            current_line.append(word)
                            current_len += word_len
                            # i is already at word_end
                        else:
                            # Add whitespace, then break the word
                            current_line.append(ws_run)
                            current_len += ws_len
                            
                            # How much of the word can we add?
                            remaining = width - current_len
                            if remaining > 0:
                                current_line.append(word[:remaining])
                                current_len += remaining
                                # The rest of the word starts at word_start + remaining
                                i = word_start + remaining
                            else:
                                # No space left, break before the word
                                # Actually we already added whitespace, so break after
                                # Hmm, this is getting complicated
                                # Let me restructure
                                pass
                    continue
        
        else:
            # Non-whitespace character
            # Add to current line
            current_line.append(ch)
            current_len += 1
            i += 1
            
            # Check if we've reached width
            if current_len >= width:
                # We need to break after this character
                # But we should only break if the next character is whitespace
                # or if we're at the end
                # Actually, we can break anywhere, but we prefer to break at whitespace
                # For simplicity, let's break here if next is whitespace or end
                if i >= n or is_ws(text[i]):
                    lines.append(''.join(current_line))
                    current_line = []
                    current_len = 0
                    at_start = False
                # If next is non-whitespace, we can't break in the middle of a word
                # unless the word is longer than width. But we handle that when we
                # encounter the word.
    
    # Don't forget the last line
    if current_line:
        lines.append(''.join(current_line))
    
    return lines
