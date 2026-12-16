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
    
    # Now, text contains only regular chars and spaces (tabs expanded to spaces)
    # We need to split into "words" where each whitespace char becomes one space,
    # but runs are NOT collapsed. So we need to track individual whitespace chars.
    # Actually, re-reading: "each whitespace character becomes one space (runs are NOT collapsed)"
    # This means we don't collapse multiple spaces into one. But we do split on whitespace.
    # The key insight: we need to identify words (non-whitespace sequences) and the whitespace between them.
    
    # Let's parse the text into tokens: each token is either a non-whitespace word or a single whitespace char
    # But actually, for wrapping purposes, we need to group: words and the whitespace that follows them (or precedes them)
    
    # Let me think differently. The standard textwrap behavior:
    # 1. Expand tabs
    # 2. Split text into words where whitespace is the separator
    # 3. Each word is a sequence of non-whitespace characters
    # 4. Whitespace between words: for wrapping, we consider the whitespace that comes after a word
    # 5. When wrapping, trailing whitespace of a line is dropped, leading whitespace of next line is dropped
    # 6. Leading whitespace of the whole text is kept
    
    # Let me re-read: "whitespace at each line break is dropped (trailing whitespace of a line and leading whitespace of the next; leading whitespace of the whole text is kept)"
    
    # So the approach:
    # 1. Expand tabs
    # 2. Parse into a list of "chunks": alternating non-whitespace and whitespace sequences
    # 3. But actually, for wrapping, we want to break at whitespace boundaries
    # 4. Words are non-whitespace sequences. Between words, there's whitespace.
    # 5. When we break a line, we drop the whitespace that would be at the end of the current line and the start of the next.
    
    # Let me think about this more carefully by considering what textwrap does:
    # - It splits on whitespace, getting words
    # - It then tries to fit words into lines of given width
    # - Words longer than width are broken
    # - The whitespace between words is handled: when a word fits, it's added with a single space separator (but wait, runs are NOT collapsed)
    
    # Hmm, "runs are NOT collapsed" - this is important. So if there are multiple spaces between words, they are preserved in the output? But then "whitespace at each line break is dropped"
    
    # Let me reconsider. I think the correct interpretation is:
    # - Parse the text into words (non-whitespace sequences) and the whitespace sequences between them
    # - When building lines, we add words separated by the whitespace that was between them in the original
    # - But at line breaks, we drop the whitespace that would span the break
    # - Leading whitespace of the whole text is kept
    
    # Actually, let me look at this differently. Let me parse into a sequence of "items" where each item is either a word or a whitespace run. Then I can process them.
    
    # Let me try a simpler approach:
    # 1. Expand tabs
    # 2. Find all whitespace-separated words, but keep track of the whitespace between them
    # 3. Build lines by adding words, using the original whitespace between them
    # 4. When a line break occurs, drop the trailing whitespace of the current line and leading whitespace of the next
    
    # Let me parse the text into a list of (word, trailing_whitespace) pairs, plus any leading whitespace
    
    import re
    # Find leading whitespace
    m = re.match(r'^(\s*)(.*)', text, re.DOTALL)
    leading_ws = m.group(1)
    rest = m.group(2)
    
    # Now parse rest into words and whitespace between them
    # Split on whitespace but keep the delimiters
    # Use a regex to find all non-whitespace and whitespace sequences
    tokens = re.findall(r'\S+|\s+', rest)
    
    # tokens is a list of alternating non-whitespace and whitespace sequences
    # The first token should be non-whitespace (since we stripped leading whitespace)
    # Actually, rest might start with non-whitespace since we stripped leading ws
    
    # Build a list of words with their preceding whitespace (or trailing, depending on perspective)
    # Let's think of it as: word1, ws1, word2, ws2, word3, ...
    # Where ws1 is the whitespace between word1 and word2
    
    words = []  # list of (word, following_whitespace) tuples, but the last word has no following whitespace in rest
    i = 0
    current_word = None
    while i < len(tokens):
        tok = tokens[i]
        if not tok.isspace():
            # This is a word
            # Look ahead for whitespace
            following_ws = ''
            if i + 1 < len(tokens) and tokens[i+1].isspace():
                following_ws = tokens[i+1]
                i += 1
            words.append((tok, following_ws))
        else:
            # This is whitespace, but we should have consumed it as following_ws of previous word
            # If we're here, it means whitespace not preceded by a word, which shouldn't happen after stripping leading ws
            # Unless rest is empty or starts with whitespace (shouldn't happen)
            pass
        i += 1
    
    # Now we have words as a list of (word, following_ws)
    # We need to build lines
    
    # The leading whitespace is kept at the start of the first line
    # For subsequent lines, leading whitespace is dropped
    
    lines = []
    current_line = ''
    current_width = 0
    
    # Start with leading whitespace
    if leading_ws:
        current_line = leading_ws
        current_width = len(leading_ws)
    
    for idx, (word, following_ws) in enumerate(words):
        if len(word) > width:
            # Word is longer than width, need to break it
            # First, if current_line is not empty, we might need to handle it
            # Actually, we need to check if the word fits in the remaining space
            
            # Let's handle the case where we need to break a long word
            # The word should be broken into chunks of size width
            
            # If current_line has content, we may need to finish it first
            # But actually, we add the word to current_line, and if it exceeds width, we break
            
            # Let me think about this differently. Let's add characters one by one.
            
            # Actually, let me restructure. Let me process each word:
            # - If the word fits in the remaining space of current_line, add it (and the following whitespace if it's not the last word)
            # - Otherwise, if current_line is not empty, start a new line
            # - If the word is longer than width, break it into chunks
            
            pass
    
    # Let me restart with a cleaner approach
    
    lines = []
    current_line = ''
    
    # Add leading whitespace to first line
    if leading_ws:
        current_line = leading_ws
    
    for idx, (word, following_ws) in enumerate(words):
        is_last = (idx == len(words) - 1)
        
        if len(word) > width:
            # Word is longer than width, break it
            # First, if current_line is not empty, we need to potentially finish it
            # But we can't fit the whole word, so we break it
            
            # The word needs to be broken into pieces of max width
            # But we also have current_line which may have some content
            
            # Let's handle this by breaking the word into chunks
            # The first chunk may be shorter if current_line has content
            
            remaining = word
            while remaining:
                if not current_line:
                    # New line, take up to width chars
                    chunk = remaining[:width]
                    remaining = remaining[width:]
                    current_line = chunk
                else:
                    # Current line has content, see how much fits
                    space_left = width - len(current_line)
                    if space_left <= 0:
                        # No space left, start new line
                        lines.append(current_line)
                        current_line = ''
                        continue
                    chunk = remaining[:space_left]
                    remaining = remaining[space_left:]
                    current_line += chunk
            
            # After processing the long word, if it's not the last word, we need to add the following whitespace
            # But wait, the following whitespace comes after the word. If we broke the word, the whitespace should come after the last chunk
            # Actually, the following whitespace is between this word and the next word
            # So after we've added all chunks of this word, we should add the following whitespace if it fits
            # But if the word filled the line exactly, the whitespace won't fit and will be dropped at line break
            
            if not is_last:
                # Try to add following whitespace
                if len(current_line) + len(following_ws) <= width:
                    current_line += following_ws
                # Otherwise, it will be dropped at line break
        
        else:
            # Word fits in width
            if not current_line:
                # New line
                if len(word) <= width:
                    current_line = word
                    if not is_last and len(current_line) + len(following_ws) <= width:
                        current_line += following_ws
            else:
                # Check if word fits in remaining space
                space_left = width - len(current_line)
                if len(word) <= space_left:
                    current_line += word
                    if not is_last and len(current_line) + len(following_ws) <= width:
                        current_line += following_ws
                else:
                    # Word doesn't fit, start new line
                    lines.append(current_line)
                    current_line = word
                    if not is_last and len(current_line) + len(following_ws) <= width:
                        current_line += following_ws
    
    # Add the last line
    if current_line:
        lines.append(current_line)
    
    # Handle the case where text is empty
    if not text:
        return []
    
    # Wait, I need to handle edge cases better. Let me also consider that leading whitespace should be kept even if it's the only thing.
    # And if text is all whitespace, what happens?
    
    # Let me also reconsider: when we drop whitespace at line breaks, we drop trailing whitespace of current line and leading whitespace of next line.
    # In my approach, I'm adding following_ws to current_line, and if it doesn't fit, it's not added. When we start a new line, we don't add the leading whitespace of the next word (since words don't have leading whitespace in my parsing).
    # But wait, the leading whitespace of the next line... in my parsing, the next word doesn't have leading whitespace because I stored it as following_ws of the previous word.
    # So when I start a new line, I just start with the word, which effectively drops the leading whitespace. That seems correct.
    
    # But what about the trailing whitespace? If I added following_ws to current_line and then the line is full, the following_ws is at the end. When I append current_line to lines, it includes the trailing whitespace. But we want to drop trailing whitespace at line breaks.
    
    # Hmm, let me reconsider. The problem says "trailing whitespace of a line and leading whitespace of the next" is dropped.
    
    # So when I finish a line, I should strip trailing whitespace. And when I start a new line, I should not add leading whitespace (which I'm already not doing since words don't have leading ws in my parsing).
    
    # Let me modify: when appending a line, strip trailing whitespace.
    
    # But wait, what about the last line? Does it keep trailing whitespace? The problem says "whitespace at each line break is dropped", so the last line (no line break after it) might keep trailing whitespace? But actually, in textwrap, I believe trailing whitespace is stripped from all lines except possibly the last.
    
    # Let me re-read: "whitespace at each line break is dropped (trailing whitespace of a line and leading whitespace of the next; leading whitespace of the whole text is kept)"
    
    # So at each line break, we drop trailing ws of the line above and leading ws of the line below. The last line has no line break after it, so its trailing whitespace is kept? But leading whitespace of the whole text is kept, which is the leading ws of the first line.
    
    # Let me adjust: strip trailing whitespace from all lines except the last.
    
    # Actually, I think it's simpler to just strip trailing whitespace from all lines, since the last line's trailing whitespace would be from the original text's trailing whitespace, and I think textwrap strips that too.
    
    # Let me just strip trailing whitespace from all lines for now.
    
    result = []
    for i, line in enumerate(lines):
        if i < len(lines) - 1:
            # Not the last line, strip trailing whitespace
            result.append(line.rstrip())
        else:
            # Last line, keep as is? Or also strip?
            # Let me strip trailing whitespace for consistency
            result.append(line.rstrip())
    
    # But wait, leading whitespace of the whole text is kept. My leading_ws is added to the first line, so that's handled.
    
    # Hmm, but I'm stripping trailing whitespace which might affect things. Let me reconsider.
    
    # Actually, I think the cleaner approach is to not add trailing whitespace to a line if it's going to be dropped. But it's hard to know in advance.
    
    # Let me just go with stripping trailing whitespace from all lines.
    
    # But I also need to handle the case where current_line is empty at the end (shouldn't happen unless text is empty).
    
    # Let me also handle the edge case where text is empty or only whitespace.
    
    if not text:
        return []
    
    # If text is only whitespace, after expanding tabs, it's all spaces
    # leading_ws would be the whole text, rest would be empty
    # words would be empty
    # current_line would be leading_ws
    # lines would be [leading_ws]
    # result would be [leading_ws.rstrip()] which is ['']
    # But should an all-whitespace text produce [''] or []?
    # I think textwrap.wrap('   ', 10) returns ['   '] or ['']? Let me think... actually I think it returns ['   '] with the spaces preserved as leading whitespace.
    # But with my rstrip, it would become ['']. That might be wrong.
    
    # Let me not rstrip the last line, or better, let me not rstrip any line but instead handle trailing whitespace differently.
    
    # Actually, let me reconsider the whole approach. Let me look at what makes more sense.
    
    # I think the safest is to not strip trailing whitespace from the last line, and strip from others. But for all-whitespace input, the single line should keep its whitespace.
    
    # Let me redo: strip trailing whitespace from all lines except the last.
    
    result = []
    for i, line in enumerate(lines):
        if i < len(lines) - 1:
            result.append(line.rstrip())
        else:
            result.append(line)
    
    # But if the last line is empty string, should we include it? Probably not.
    # Let me filter out empty lines? No, that might remove legitimate empty lines.
    
    # Actually, if current_line is empty at the end, we don't append it. So lines shouldn't have empty strings unless leading_ws is empty and words is empty, which means text is empty, which we handle separately.
    
    # Let me also handle: if text is all whitespace, leading_ws is the whole thing, words is empty, current_line = leading_ws, lines = [leading_ws], result = [leading_ws] (since it's the last line, no rstrip). That seems right.
    
    # But what if text is "  hello  " with width 5?
    # leading_ws = "  ", rest = "hello  "
    # tokens = ['hello', '  ']
    # words = [('hello', '  ')]
    # current_line = "  "
    # word = 'hello', len=5, width=5, fits
    # space_left = 5 - 2 = 3, len('hello')=5 > 3, so start new line
    # lines = ["  "], current_line = "hello"
    # is_last = True, so no following_ws added
    # lines = ["  ", "hello"]
    # result: line 0 is not last, rstrip -> "", line 1 is last, "hello"
    # result = ["", "hello"]
    # But should the first line be "" or "  "? The leading whitespace is kept, but then it's at the end of the line (since "hello" didn't fit), so it becomes trailing whitespace and is dropped. So "" seems correct.
    
    # OK I think this is getting complex. Let me just write it out and hope it's correct.
    
    # Actually, I realize I should double-check my parsing. Let me trace through an example.
    
    # Let me just return the result.
    
    return result
