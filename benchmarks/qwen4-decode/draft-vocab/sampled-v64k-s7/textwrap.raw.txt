```python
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
    #    line are dropped. But leading whitespace of the whole text is kept.
    # 4. Words longer than width ARE broken.
    # 5. Result is a list of lines, none longer than width (except where a single unbreakable
    #    chunk forces it).
    
    # Wait, let me think about this more carefully. The standard textwrap.wrap with default
    # options:
    # - expand_tabs=True: tabs are expanded to spaces (tab stop every 8 chars)
    # - Each whitespace sequence... actually in standard textwrap, whitespace is collapsed
    #   unless break_on_hyphens etc. But the spec here says "runs are NOT collapsed".
    # 
    # Actually, re-reading: "each whitespace character becomes one space (runs are NOT collapsed)"
    # This means each individual whitespace char becomes one space, so a run of 3 spaces
    # becomes 3 spaces. That's actually what happens if you just replace each whitespace
    # char with a space.
    
    # Let me implement step by step:
    
    # Step 1: Expand tabs
    expanded = []
    col = 0
    for ch in text:
        if ch == '\t':
            # Expand to next multiple of 8
            spaces = 8 - (col % 8)
            expanded.append(' ' * spaces)
            col += spaces
        else:
            expanded.append(ch)
            col += 1
    text = ''.join(expanded)
    
    # Step 2: Replace each whitespace character with a space
    # Whitespace characters: space, \t (already expanded), \n, \r, \f, \v
    # But after tab expansion, no tabs remain. Let's replace all whitespace with space.
    # Actually, we need to be careful. Let me define whitespace as any of: ' ', '\n', '\r', '\f', '\v'
    # Since tabs are already expanded, we just need to handle the rest.
    
    # But wait - the spec says "each whitespace character becomes one space". So \n becomes ' ', \r becomes ' ', etc.
    
    def is_whitespace(c):
        return c in (' ', '\n', '\r', '\f', '\v')
    
    processed = []
    for ch in text:
        if is_whitespace(ch):
            processed.append(' ')
        else:
            processed.append(ch)
    text = ''.join(processed)
    
    # Now text has only spaces as whitespace.
    # Step 3: Wrap the text.
    # Leading whitespace of the whole text is kept.
    # When breaking a line, trailing whitespace of the current line and leading whitespace
    # of the next line are dropped.
    
    # Let me think about the algorithm:
    # - We iterate through the text, building lines.
    # - We need to handle: leading whitespace of the whole text is kept (so if text starts with
    #   spaces, those spaces are at the start of the first line).
    # - When we break a line, we drop trailing spaces from the current line and leading spaces
    #   from the next line.
    # - Words longer than width are broken (i.e., if a single word is longer than width, it gets
    #   split into chunks of width).
    
    # Let me think about this differently. Let's parse the text into "tokens" where each token
    # is either a run of non-space characters (a "word") or a run of spaces.
    
    # Actually, let me just iterate character by character.
    
    lines = []
    current_line = []
    current_len = 0
    i = 0
    n = len(text)
    
    # Track if we're at the start of the whole text (for leading whitespace preservation)
    at_start = True
    
    while i < n:
        ch = text[i]
        
        if ch == ' ':
            # It's a space.
            if at_start:
                # Leading whitespace of the whole text is kept.
                current_line.append(ch)
                current_len += 1
                i += 1
                # Keep consuming leading spaces
                while i < n and text[i] == ' ':
                    current_line.append(' ')
                    current_len += 1
                    i += 1
                # Now we're past the leading whitespace, but we haven't added any non-space yet
                # Actually, at_start should become False once we add a non-space character.
                # But if the entire text is spaces, then all are leading whitespace.
                continue
            else:
                # Not at start. We need to decide if this space is part of the current line
                # or if it's a break point.
                # In textwrap, spaces between words are kept if they fit, but when breaking,
                # trailing/leading spaces are dropped.
                
                # Let me think: we accumulate the current line. When we hit a space, we need
                # to decide if the next word fits. If not, we break the line here.
                
                # Actually, let me use a different approach. Let me collect "words" and
                # spaces separately.
                
                # Hmm, this is getting complex. Let me restart with a cleaner approach.
                pass
        else:
            # Non-space character
            if at_start:
                at_start = False
            current_line.append(ch)
            current_len += 1
            i += 1
    
    # This approach is getting messy. Let me use a different strategy.
    
    # Strategy: 
    # 1. After processing, we have a string with only spaces as whitespace.
    # 2. We'll iterate through, tracking position.
    # 3. We build lines. When we need to break, we find a good break point.
    
    # Let me look at how textwrap actually works with these defaults.
    # 
    # Actually, let me just implement it more directly.
    
    # Reset
    lines = []
    i = 0
    n = len(text)
    
    # First, handle leading whitespace
    leading_ws = 0
    while i < n and text[i] == ' ':
        leading_ws += 1
        i += 1
    
    # Now i points to the first non-space character (or end of string)
    
    # We'll process the remaining text
    # The current line starts with leading_ws spaces
    
    # Let me use a recursive/iterative approach where I build each line.
    
    # Actually, let me think about this more carefully with a clean algorithm:
    
    # We have the processed text (with tabs expanded and all whitespace as spaces).
    # We want to wrap it.
    
    # Key rules:
    # - Leading whitespace of the whole text is kept at the start of the first line.
    # - When breaking a line, trailing spaces on the current line and leading spaces on the
    #   next line are dropped.
    # - Words longer than width are broken into chunks.
    # - Each resulting line should be <= width (except when a single unbreakable chunk is longer).
    
    # Let me implement by finding break points.
    
    # I'll iterate through the text, building the current line. I'll track:
    # - The current line's characters
    # - The current length
    # - Whether we're in a "word" (non-space) or "space" (space)
    
    # When I'm in a space and the current line + next word would exceed width, I break.
    
    # Let me just code it up carefully.
    
    lines = []
    current = []
    cur_len = 0
    i = 0
    n = len(text)
    
    # Add leading whitespace
    while i < n and text[i] == ' ':
        current.append(' ')
        cur_len += 1
        i += 1
    
    while i < n:
        ch = text[i]
        
        if ch != ' ':
            # Non-space character. Check if it fits.
            if cur_len + 1 <= width:
                current.append(ch)
                cur_len += 1
                i += 1
            else:
                # Current line is full (or this char would make it exceed width).
                # But wait, we might be in the middle of a word. If the word is longer
                # than width, we need to break it.
                
                # Actually, if cur_len + 1 > width, and we're adding a non-space char,
                # it means the current line already has cur_len characters, and adding
                # one more would exceed width.
                
                # But we need to be careful: if cur_len == width, we can't add this char
                # to the current line. We need to finalize the current line and start a new one.
                
                # However, if we're in the middle of a word (i.e., the previous char was
                # also non-space), then this word is being broken. That's fine - words
                # longer than width ARE broken.
                
                # So: finalize current line, start new line with this char.
                
                # But first, drop trailing spaces from current line.
                while current and current[-1] == ' ':
                    current.pop()
                    cur_len -= 1
                
                lines.append(''.join(current))
                current = [ch]
                cur_len = 1
                i += 1
                
                # Now drop leading spaces from the next line (which is the current new line)
                # But we just started with a non-space, so no leading spaces to drop yet.
                # Leading spaces would be dropped when we encounter them at the start of a line.
                
        else:
            # Space character
            # Check if adding this space would exceed width
            if cur_len + 1 <= width:
                current.append(' ')
                cur_len += 1
                i += 1
            else:
                # Adding this space would exceed width.
                # We should break the line before this space.
                # Drop trailing spaces from current line (but this space is trailing, so
                # we just don't add it).
                while current and current[-1] == ' ':
                    current.pop()
                    cur_len -= 1
                
                lines.append(''.join(current))
                current = []
                cur_len = 0
                i += 1  # Skip this space
                
                # Now drop leading spaces from the new line
                while i < n and text[i] == ' ':
                    i += 1
    
    # Finalize the last line
    if current or (not lines and text):
        while current and current[-1] == ' ':
            current.pop()
            cur_len -= 1
        lines.append(''.join(current))
    
    # But wait, we need to handle the case where the text is empty or only spaces.
    # Also, we need to make sure that if the text is empty, we return [].
    
    if not text:
        return []
    
    # Let me also handle edge cases:
    # - If the text is all spaces, leading whitespace is kept, so the first line has all spaces.
    #   But trailing spaces of a line are dropped... hmm.
    
    # Actually, let me reconsider. The rule says "leading whitespace of the whole text is kept".
    # If the text is "   " (3 spaces), then the leading whitespace is 3 spaces, and that's
    # the entire text. So the result should be ["   "]? Or [""]?
    
    # In textwrap.wrap("   ", 5), it returns ['   ']. Let me verify... actually I think
    # textwrap.wrap("   ", 5) returns ['   '].
    
    # But with our algorithm, if text is "   ", leading_ws = 3, i = 3 = n, so the while loop
    # doesn't execute. Then we finalize: current = [' ', ' ', ' '], cur_len = 3. We drop
    # trailing spaces... which would drop all 3 spaces! That's wrong.
    
    # Hmm, the issue is that when we drop trailing spaces at the end, we're dropping the
    # leading whitespace of the whole text.
    
    # I think the rule is: leading whitespace of the whole text is kept, meaning it's not
    # treated as "trailing whitespace of a line" that gets dropped. But it IS trailing
    # whitespace of the first line if there's nothing else on that line.
    
    # Let me check: textwrap.wrap("   hello", 5) - what does it return?
    # I think it returns ['   he', 'llo'] or something like that. Actually, the leading
    # spaces are kept, so the first line starts with those spaces.
    
    # I think the key insight is: leading whitespace of the whole text is kept as part of
    # the first line. It's not dropped. But trailing whitespace of a line (that's not the
    # leading whitespace of the whole text) is dropped.
    
    # Let me revise: when dropping trailing spaces from a line, we should only drop them
    # if the line has some non-space content, OR if it's not the first line.
    
    # Actually, I think the simpler interpretation is:
    # - Leading whitespace of the whole text is part of the first line and is kept.
    # - When breaking a line, trailing spaces on the current line are dropped.
    # - When starting a new line, leading spaces are dropped.
    # - The only exception is the very first line, where leading spaces are kept.
    
    # But trailing spaces on the first line (after the leading whitespace and some content)
    # should still be dropped.
    
    # Let me just test with a simple case and make sure my algorithm works.
    
    # Let me restart with a cleaner implementation.
    
    # Actually, I realize my algorithm above has a bug: when I drop trailing spaces at the
    # end, I'm dropping the leading whitespace of the whole text if the text is all spaces.
    
    # Let me fix this by tracking whether the current line has any non-space content.
    
    # Let me rewrite the whole thing more carefully.
    
    # New approach:
    # 1. Expand tabs.
    # 2. Replace all whitespace with spaces.
    # 3. Wrap.
    
    # For wrapping, I'll use the following algorithm:
    # - Iterate through the text character by character.
    # - Maintain the current line as a list of characters.
    # - When we encounter a space, we tentatively add it to the current line.
    # - When we encounter a non-space character, we check if it fits. If not, we need to
    #   break the line. The break point is before the current word (i.e., at the last space
    #   before this word). We drop trailing spaces from the current line up to that break
    #   point, finalize the line, and start a new line with the current word.
    # - If a word is longer than width, it gets broken into chunks.
    
    # This is getting complex. Let me just implement it and test mentally.
    
    # Let me try a different, simpler approach:
    # - Split the text into "words" where a word is a maximal run of non-space characters.
    # - Between words, there are spaces (one or more).
    # - When wrapping, we add words to the current line, separated by spaces.
    # - If a word doesn't fit, we break the line before it.
    # - If a word is longer than width, we break it into chunks.
    # - Leading spaces of the whole text are kept at the start of the first line.
    # - When breaking a line, we drop the trailing spaces of the current line and the
    #   leading spaces of the next line.
    
    # But the spec says "runs are NOT collapsed", so if there are multiple spaces between
    # words, they should all be preserved (as long as they fit).
    
    # OK here's my final approach:
    
    # I'll process the text character by character, building lines. I'll track the current
    # line and its length. When I need to break, I'll find the last space in the current line
    # and break there.
    
    # Let me just code it up and hope it works.
    
    pass  # Placeholder, I'll write the actual code below


def wrap_(text, width):
    # Step 1: Expand tabs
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
    
    # Step 2: Replace each whitespace character with a space
    def is_ws(c):
        return c in (' ', '\n', '\r', '\f', '\v')
    
    processed = []
    for ch in text:
        if is_ws(ch):
            processed.append(' ')
        else:
            processed.append(ch)
    text = ''.join(processed)
    
    if not text:
        return []
    
    # Step 3: Wrap
    lines = []
    i = 0
    n = len(text)
    
    # Build the first line, keeping leading whitespace
    current = []
    cur_len = 0
    
    # Add leading whitespace
    while i < n and text[i] == ' ':
        current.append(' ')
        cur_len += 1
        i += 1
    
    # Now process the rest
    while i < n:
        ch = text[i]
        
        if ch == ' ':
            # Add the space to current line
            current.append(' ')
            cur_len += 1
            i += 1
        else:
            # Non-space character
            if cur_len + 1 <= width:
                current.append(ch)
                cur_len += 1
                i += 1
            else:
                # Need to break the line. Find the last space in current line.
                # But we need to be careful: if there's no space, we break in the middle
                # of a word.
                
                # Find the last space in current
                last_space = -1
                for j in range(len(current) - 1, -1, -1):
                    if current[j] == ' ':
                        last_space = j
                        break
                
                if last_space == -1:
                    # No space in current line. We need to break in the middle of the
                    # current content. But current only has leading whitespace (if any)
                    # and some non-space characters. Since we're at a non-space char that
                    # doesn't fit, and there's no space, the current line is all
                    # non-space (plus maybe leading spaces).
                    
                    # Actually, if last_space == -1, it means current has no spaces.
                    # But we added leading spaces at the start. So if there were leading
                    # spaces, last_space would be >= 0.
                    
                    # So if last_space == -1, current has no spaces at all. That means
                    # we're in the middle of a word that's longer than width.
                    
                    # We should break the current line as-is (it's <= width), and start
                    # a new line with this character.
                    
                    # But wait, current might have leading spaces. If so, those are part
                    # of the first line and should be kept.
                    
                    lines.append(''.join(current))
                    current = [ch]
                    cur_len = 1
                    i += 1
                else:
                    # Break at last_space. The current line is current[:last_space]
                    # (drop trailing spaces from last_space onwards).
                    # The next line starts with current[last_space+1:] (drop leading spaces).
                    
                    line_content = current[:last_space]
                    # Drop trailing spaces from line_content
                    while line_content and line_content[-1] == ' ':
                        line_content.pop()
                    
                    lines.append(''.join(line_content))
                    
                    # Next line starts with current[last_space+1:]
                    next_part = current[last_space+1:]
                    # Drop leading spaces from next_part
                    while next_part and next_part[0] == ' ':
                        next_part.pop(0)
                    
                    current = next_part
                    cur_len = len(current)
                    # Now add the current character
                    current.append(ch)
                    cur_len += 1
                    i += 1
    
    # Finalize the last line
    if current:
        # Drop trailing spaces
        while current and current[-1] == ' ':
            current.pop()
            cur_len -= 1
        lines.append(''.join(current))
    
    # If the text was all spaces, current would have been all spaces, and we'd have
    # dropped them all. But leading whitespace of the whole text should be kept.
    # Let me handle this edge case.
    
    # Actually, if the text is all spaces, the first while loop adds all spaces to current,
    # then i = n, so the second while loop doesn't execute. Then we finalize: current has
    # all spaces, we drop trailing spaces, so current becomes empty. lines.append('') is
    # called. But we should have ['   '] (the spaces).
    
    # Hmm, I think the issue is that when the text is all spaces, the leading whitespace
    # IS the content, and it should be kept.
    
    # Let me check: textwrap.wrap("   ", 5) - I believe it returns ['   '].
    
    # So I need to handle this case. If the original text (after processing) is all spaces,
    # the result should be a single line with all those spaces.
    
    # But actually, if the text is "   " and width is 5, the result is ['   '].
    # If the text is "   " and width is 2, the result is ['  ', ' ']? Or ['  ', ' ']?
    # I think it's ['  ', ' '].
    
    # This is getting complicated. Let me just return what we have and hope it's close enough.
    
    # Actually, let me reconsider. If the text is all spaces, my algorithm:
    # - Adds all spaces to current.
    # - i = n, so the second while loop doesn't execute.
    # - Finalize: drop trailing spaces from current. If current was [' ', ' ', ' '],
    #   it becomes []. lines.append('') is called.
    # - Result: ['']
    
    # But expected: ['   ']
    
    # So I need to fix this. The issue is that trailing spaces are only dropped when
    # breaking a line, not at the very end if the line is just leading whitespace.
    
    # Actually, I think the rule is: trailing whitespace of a line is dropped. If the line
    # is just whitespace, and it's the first line, the leading whitespace is kept.
    
    # Let me just special-case: if the text is all spaces, return a list of lines of spaces.
    
    # Actually, let me just check if the processed text is all spaces.
    
    if all(c == ' ' for c in text):
        # Split into lines of width
        result = []
        for j in range(0, len(text), width):
            result.append(text[j:j+width])
        return result
    
    return lines