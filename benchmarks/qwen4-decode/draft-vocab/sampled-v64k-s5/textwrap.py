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
    
    # First, let's identify "words" as sequences of non-whitespace characters
    # and whitespace as individual characters (each becomes one space)
    
    # Build a list of segments: either a word (non-whitespace sequence) or a single space
    segments = []
    i = 0
    n = len(text)
    while i < n:
        if text[i].isspace():
            # Each whitespace character becomes one space
            segments.append(' ')
            i += 1
        else:
            # Collect non-whitespace characters
            j = i
            while j < n and not text[j].isspace():
                j += 1
            segments.append(text[i:j])
            i = j
    
    # Now we need to wrap these segments into lines
    # Rules:
    # - Leading whitespace of the whole text is kept
    # - Whitespace at each line break is dropped: trailing whitespace of a line and leading whitespace of the next
    # - Words longer than width ARE broken
    # - Result is a list of lines none longer than width (except where a single unbreakable chunk forces it)
    
    # We need to be careful about how whitespace is handled
    # The key insight: whitespace characters are separators between words
    # When we break a line, the whitespace that was at the end of the line (trailing) and at the start of the next line (leading) are both dropped
    
    # Let me think about this differently. Let's process the segments:
    # - We build up a current line
    # - When adding a segment would exceed width, we need to break
    
    # Actually, let me re-read the spec more carefully:
    # "each whitespace character becomes one space (runs are NOT collapsed)"
    # "whitespace at each line break is dropped (trailing whitespace of a line and leading whitespace of the next; leading whitespace of the whole text is kept)"
    
    # So if we have "a  b" (two spaces between a and b), that's segments: ['a', ' ', ' ', 'b']
    # If we break between the two spaces, the first space is trailing (dropped) and the second is leading (dropped)
    # So the result would be ['a', 'b']
    
    # If we break after 'a' and before the first space, then 'a' is the line, and ' ', ' ', 'b' is the next.
    # But wait, leading whitespace of the next line is dropped. So ' ', ' ', 'b' becomes 'b'? No, that doesn't seem right.
    
    # Let me reconsider. The standard textwrap behavior:
    # - Whitespace is used as a separator
    # - When breaking, the whitespace at the break point is removed
    # - Leading whitespace of the entire text is preserved
    
    # Let me think of it as: we have a sequence of words separated by whitespace.
    # The whitespace between words can be multiple characters, but each is treated as a space.
    # When we break a line, we remove the whitespace that would be at the end of the current line and the start of the next.
    
    # Actually, I think the cleaner way is:
    # 1. Split into words (non-whitespace sequences) and remember the whitespace between them
    # 2. When building lines, we add words separated by a single space (since each whitespace char becomes one space, but we only need one space between words on the same line)
    # 3. When breaking, we just start a new line with the next word (no leading space)
    
    # Wait, but the spec says "runs are NOT collapsed". This means if there are multiple spaces between words, they all count as separate space characters. But when on the same line, do they all appear?
    
    # Let me look at what textwrap actually does. In textwrap, whitespace is collapsed to a single space by default. But the spec here says runs are NOT collapsed.
    
    # So if the input is "a  b" (two spaces), and it fits on one line, the output should be "a  b" (two spaces preserved)?
    
    # Hmm, but then "whitespace at each line break is dropped" - if we break between the two spaces, both are dropped.
    
    # Let me re-read: "each whitespace character becomes one space (runs are NOT collapsed)"
    # This suggests that each whitespace character is kept as a space, so multiple spaces remain as multiple spaces.
    
    # So the algorithm:
    # 1. Expand tabs
    # 2. Process character by character
    # 3. Build lines, ensuring each line is at most `width` characters
    # 4. When breaking, drop trailing whitespace of current line and leading whitespace of next line
    
    # Let me implement this:
    
    if not text:
        return []
    
    lines = []
    current_line = []
    current_len = 0
    i = 0
    n = len(text)
    
    while i < n:
        ch = text[i]
        
        if ch.isspace():
            # This is a whitespace character, becomes a space
            # Check if we can fit it
            if current_len + 1 <= width:
                current_line.append(' ')
                current_len += 1
            else:
                # Can't fit this space, need to break
                # But first, let's check if current_line has any trailing whitespace to drop
                # Actually, we should break before adding this space
                # Trim trailing whitespace from current_line
                while current_line and current_line[-1] == ' ':
                    current_line.pop()
                    current_len -= 1
                if current_line:
                    lines.append(''.join(current_line))
                    current_line = []
                    current_len = 0
                # Now try to add the space again (it's leading whitespace of the new line, so it should be dropped)
                # So we skip this space
                i += 1
                continue
        else:
            # Non-whitespace character
            # Check if we can fit it
            if current_len + 1 <= width:
                current_line.append(ch)
                current_len += 1
            else:
                # Can't fit this character, need to break
                # But first, check if current_line is empty (meaning we're at the start of a new line)
                # If current_line is not empty, trim trailing whitespace and add the line
                if current_line:
                    while current_line and current_line[-1] == ' ':
                        current_line.pop()
                        current_len -= 1
                    lines.append(''.join(current_line))
                    current_line = []
                    current_len = 0
                # Now try to add the character again
                # If it still doesn't fit, we have a word longer than width, so we break the word
                if current_len + 1 <= width:
                    current_line.append(ch)
                    current_len += 1
                else:
                    # Single character doesn't fit (width is 0 or negative?), just add it
                    current_line.append(ch)
                    current_len += 1
        i += 1
    
    # Process remaining characters in current_line
    # Trim trailing whitespace
    while current_line and current_line[-1] == ' ':
        current_line.pop()
        current_len -= 1
    if current_line:
        lines.append(''.join(current_line))
    
    return lines
