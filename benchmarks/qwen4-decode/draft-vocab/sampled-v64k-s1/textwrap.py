def wrap_(text, width):
    # Expand tabs to spaces (replace each tab with spaces to reach next multiple of 8)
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
    
    # Now text has no tabs. Each whitespace char is a space (except newlines which we handle).
    # Actually, textwrap.wrap by default uses whitespace=" \t\n\r\x0b\x0c" and expands tabs.
    # The default behavior: 
    # - Tabs are expanded (done above)
    # - Each whitespace character (space, newline, etc.) becomes one space? 
    #   Wait, let me re-read: "each whitespace character becomes one space (runs are NOT collapsed)"
    #   So we need to replace all whitespace chars with spaces, but keep track of line breaks.
    #   Actually, textwrap.wrap treats newlines as word boundaries. Let me think about this more carefully.
    
    # Let me reconsider. The default textwrap.wrap behavior:
    # 1. Expand tabs
    # 2. Treat whitespace as word boundaries
    # 3. Words longer than width are broken
    # 4. Leading whitespace of the whole text is kept
    # 5. Whitespace at line breaks is dropped (trailing of current line, leading of next)
    # 6. Runs of whitespace are NOT collapsed - each whitespace char becomes one space
    
    # Actually, I think the key insight is: after tab expansion, we need to process the text
    # where whitespace characters define word boundaries. But "runs are NOT collapsed" means
    # if there are multiple spaces, they all count.
    
    # Let me look at this differently. I'll tokenize the text into words and whitespace.
    # A "word" is a sequence of non-whitespace characters.
    # Whitespace between words determines how they're joined.
    
    # But the requirement says "each whitespace character becomes one space" and "runs are NOT collapsed"
    # This means if we have "a  b" (two spaces), that's preserved as two spaces in the output.
    
    # Let me parse the text into tokens: alternating words and whitespace runs.
    # But actually, I think the simplest approach is:
    # - Split into words and the whitespace between them
    # - Greedily pack words into lines
    
    # Let me re-examine: "whitespace at each line break is dropped (trailing whitespace of a line and leading whitespace of the next; leading whitespace of the whole text is kept)"
    
    # So the algorithm is:
    # 1. Expand tabs
    # 2. Identify words (non-whitespace sequences) and the whitespace between/around them
    # 3. Greedily fit words into lines of max width
    # 4. When breaking a line, drop the trailing whitespace of the current line and leading whitespace of the next
    # 5. Leading whitespace of the whole text is kept (i.e., if text starts with spaces, they stay)
    
    # Let me tokenize: find all words and the whitespace between them.
    # I'll create a list of (word, preceding_whitespace) pairs, where the first element's preceding_whitespace is the leading whitespace of the text.
    
    import re
    
    # Find all words and whitespace
    # A word is a maximal sequence of non-whitespace characters
    # Whitespace is any character that is a space, tab, newline, etc.
    
    # After tab expansion, whitespace chars are: ' ', '\n', '\r', '\x0b', '\x0c'
    # Let's define whitespace as any char in ' \n\r\x0b\x0c'
    
    tokens = []  # list of (type, value) where type is 'word' or 'ws'
    i = 0
    n = len(text)
    while i < n:
        if text[i] in ' \n\r\x0b\x0c':
            j = i
            while j < n and text[j] in ' \n\r\x0b\x0c':
                j += 1
            tokens.append(('ws', text[i:j]))
            i = j
        else:
            j = i
            while j < n and text[j] not in ' \n\r\x0b\x0c':
                j += 1
            tokens.append(('word', text[i:j]))
            i = j
    
    # Now build a list of words with their preceding whitespace
    # The first token might be whitespace (leading whitespace) or a word
    # We want: leading_ws, then (word1, ws1), (word2, ws2), ...
    # where ws_i is the whitespace between word_i and word_{i+1}
    
    # Actually, let me structure it as:
    # leading_ws = whitespace before first word (or empty)
    # words = list of words
    # between_ws[i] = whitespace between word i and word i+1
    
    leading_ws = ''
    words = []
    between_ws = []
    
    if not tokens:
        # Empty text
        if text == '':
            return [''] if width >= 0 else []
        # Shouldn't happen if text is non-empty
    
    idx = 0
    # Skip leading whitespace
    while idx < len(tokens) and tokens[idx][0] == 'ws':
        leading_ws += tokens[idx][1]
        idx += 1
    
    while idx < len(tokens):
        # Should be a word
        words.append(tokens[idx][1])
        idx += 1
        # Collect following whitespace
        ws = ''
        while idx < len(tokens) and tokens[idx][0] == 'ws':
            ws += tokens[idx][1]
            idx += 1
        if idx < len(tokens):
            # There's another word after this whitespace
            between_ws.append(ws)
        # else: trailing whitespace, which will be dropped
    
    # Now we have:
    # leading_ws: string of whitespace at start
    # words: list of word strings
    # between_ws: list of whitespace strings between consecutive words (len = len(words)-1)
    
    if not words:
        # Only whitespace
        if leading_ws:
            # The text is all whitespace. We need to fit it into lines.
            # Each whitespace char is one space. So leading_ws is a string of spaces.
            # We break it into lines of max width.
            result = []
            current = ''
            for ch in leading_ws:
                if len(current) + 1 > width and current:
                    result.append(current)
                    current = ch
                else:
                    current += ch
            if current:
                result.append(current)
            return result if result else ['']
        else:
            return ['']
    
    # Now greedily pack words into lines
    # The first line starts with leading_ws
    # For subsequent lines, there's no leading whitespace (it's dropped at line breaks)
    
    result = []
    current_line = leading_ws
    current_len = len(leading_ws)
    
    for i, word in enumerate(words):
        if i < len(between_ws):
            ws_after = between_ws[i]
        else:
            ws_after = ''
        
        # Try to add this word to current line
        # The word plus any preceding whitespace (if not the first word on this line)
        
        if current_len == 0 or current_line == '':
            # This is the first word on this line (or empty line)
            # But wait, current_line might have leading_ws for the first line
            pass
        
        # Determine what to add: the word, and if it's not the first token on the line, the whitespace before it
        # Actually, the whitespace before a word is the between_ws from the previous word.
        
        # Let me restructure: I'll track what's on the current line.
        
        # For word i, the whitespace before it is:
        # - If i == 0: leading_ws (already in current_line for the first line)
        # - If i > 0: between_ws[i-1]
        
        if i == 0:
            # leading_ws is already in current_line
            ws_before = ''
            word_to_add = word
        else:
            ws_before = between_ws[i-1]
            word_to_add = word
        
        # What we'd add to current_line: ws_before + word_to_add
        # But if current_line is empty (no leading_ws for first line, or it's a new line), ws_before is the whitespace
        # Actually for i > 0, ws_before is the whitespace between word i-1 and word i.
        
        # The new line content would be: current_line + ws_before + word_to_add
        # Length: current_len + len(ws_before) + len(word_to_add)
        
        new_len = current_len + len(ws_before) + len(word_to_add)
        
        if new_len <= width:
            # Fits
            current_line += ws_before + word_to_add
            current_len = new_len
        else:
            # Doesn't fit. Need to break.
            # If current_line is empty (or only whitespace that would be dropped), we might need to break the word
            if current_line == '':
                # No content yet on this line. We need to put this word (and possibly break it)
                # The word might be longer than width
                if len(word_to_add) <= width:
                    current_line = word_to_add
                    current_len = len(word_to_add)
                else:
                    # Break the word
                    # Take as much as fits
                    chunk = word_to_add[:width]
                    current_line = chunk
                    current_len = width
                    # Remaining word
                    remaining = word_to_add[width:]
                    # We need to handle the remaining word. 
                    # The ws_after comes after the full word, so it should come after the remaining part.
                    # Let's adjust: we'll insert the remaining word before processing ws_after.
                    # Actually, let me restructure to handle word breaking more carefully.
                    
                    # I'll use a different approach: maintain a list of "pieces" to add
                    # Each piece is either a word fragment or whitespace
                    pass
            else:
                # Current line has content. Break here.
                result.append(current_line)
                current_line = ''
                current_len = 0
                # Now try to add ws_before + word_to_add to the new line
                # But ws_before is dropped at line break? 
                # "whitespace at each line break is dropped (trailing whitespace of a line and leading whitespace of the next)"
                # So ws_before (which is leading whitespace of the next line) is dropped.
                # But wait, ws_before is the whitespace between word i-1 and word i. 
                # If we break before word i, then ws_before is trailing whitespace of the previous line? 
                # No, word i-1 is on the previous line, and ws_before comes after it. 
                # So ws_before is trailing whitespace of the previous line, which is dropped.
                # And word i starts the new line with no leading whitespace.
                
                # So we just add word_to_add to the new line
                if len(word_to_add) <= width:
                    current_line = word_to_add
                    current_len = len(word_to_add)
                else:
                    # Break the word
                    chunk = word_to_add[:width]
                    current_line = chunk
                    current_len = width
                    remaining = word_to_add[width:]
                    # Need to handle remaining
                    # This is getting complex. Let me use a cleaner approach.
                    pass
    
    # This is getting messy. Let me use a cleaner approach with a queue of items.
    
    # Restart with a cleaner algorithm.
    
    # After tab expansion and tokenization, we have:
    # leading_ws, words, between_ws
    
    # I'll create a list of "atoms" to place on lines:
    # Each atom is either a whitespace string or a word string.
    # The sequence is: [leading_ws, word0, between_ws[0], word1, between_ws[1], word2, ...]
    # But leading_ws is special: it's kept at the start.
    # Whitespace between words is dropped when a line break occurs before it.
    
    # Actually, let me think of it as: we have a sequence of words, and between consecutive words there's whitespace.
    # When we break a line, we break between words, and the whitespace at the break point is dropped.
    
    # Clean algorithm:
    # 1. Start with current_line = leading_ws
    # 2. For each word i (0-indexed):
    #    a. The whitespace before word i is:
    #       - If i == 0: '' (leading_ws is already in current_line)
    #       - If i > 0: between_ws[i-1]
    #    b. Try to add ws_before + word_i to current_line
    #    c. If it fits, add it
    #    d. If not:
    #       - If current_line has non-whitespace content, break the line (append to result), start new line with word_i (broken if needed)
    #       - If current_line is only whitespace (or empty), the whitespace is dropped, start with word_i (broken if needed)
    
    # For word breaking: if a word is longer than width, we break it into chunks of width.
    
    # Let me implement this properly.
    
    result = []
    current_line = leading_ws
    current_len = len(leading_ws)
    
    def add_word(word, current_line, current_len, width, result):
        """Add a word to the current line, breaking if necessary. Returns (new_current_line, new_current_len, updated_result)."""
        # This is a helper, but let me just inline it.
        pass
    
    # I'll process each word, and handle word breaking inline.
    
    for i, word in enumerate(words):
        if i == 0:
            ws_before = ''
        else:
            ws_before = between_ws[i-1]
        
        # We need to place ws_before + word on the current line
        # But ws_before might be dropped if we break the line
        
        # Try to fit ws_before + word
        combined = ws_before + word
        if current_len + len(combined) <= width:
            current_line += combined
            current_len += len(combined)
        else:
            # Doesn't fit
            # If current_line has any non-whitespace content, we break the line
            # Check if current_line has non-whitespace
            has_content = any(c not in ' \n\r\x0b\x0c' for c in current_line)
            
            if has_content:
                result.append(current_line)
                current_line = ''
                current_len = 0
                # ws_before is dropped (it was trailing whitespace of previous line)
                # Now try to place word on new line
                if len(word) <= width:
                    current_line = word
                    current_len = len(word)
                else:
                    # Break word
                    chunk = word[:width]
                    current_line = chunk
                    current_len = width
                    remaining = word[width:]
                    # Process remaining word
                    # We need to continue with the remaining word
                    # This is tricky because we're in a loop over words
                    # Let me use a different approach: expand words into fragments first
                    
                    # Actually, let me pre-expand all words into fragments of max length width
                    pass
            else:
                # current_line is only whitespace (or empty). Drop it.
                current_line = ''
                current_len = 0
                if len(word) <= width:
                    current_line = word
                    current_len = len(word)
                else:
                    chunk = word[:width]
                    current_line = chunk
                    current_len = width
                    remaining = word[width:]
                    pass
    
    # This is still messy with word breaking. Let me pre-expand words into fragments.
    
    # New approach: 
    # 1. Expand tabs
    # 2. Tokenize into words and whitespace
    # 3. Pre-expand each word into fragments of max length `width`
    # 4. Greedily pack fragments and whitespace into lines
    
    # When we break a line, whitespace at the break is dropped.
    # Fragments of the same word are joined without whitespace.
    
    # Let me redo this cleanly.
    
    # Re-expand tabs (already done in text)
    # Tokenize
    # Pre-expand words
    
    # Actually, I already have `text` with tabs expanded. Let me just redo the whole thing cleanly.
    
    # Let me restart the function body from scratch with a clean approach.
    pass

# Let me rewrite the whole function cleanly.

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
    
    # Step 2: Tokenize into words and whitespace
    # Whitespace chars: ' ', '\n', '\r', '\x0b', '\x0c'
    ws_chars = ' \n\r\x0b\x0c'
    
    tokens = []
    i = 0
    n = len(text)
    while i < n:
        if text[i] in ws_chars:
            j = i
            while j < n and text[j] in ws_chars:
                j += 1
            tokens.append(('ws', text[i:j]))
            i = j
        else:
            j = i
            while j < n and text[j] not in ws_chars:
                j += 1
            tokens.append(('word', text[i:j]))
            i = j
    
    # Step 3: Extract leading whitespace, words, and between-word whitespace
    leading_ws = ''
    words = []
    between_ws = []
    
    idx = 0
    while idx < len(tokens) and tokens[idx][0] == 'ws':
        leading_ws += tokens[idx][1]
        idx += 1
    
    while idx < len(tokens):
        words.append(tokens[idx][1])
        idx += 1
        ws = ''
        while idx < len(tokens) and tokens[idx][0] == 'ws':
            ws += tokens[idx][1]
            idx += 1
        if idx < len(tokens):
            between_ws.append(ws)
    
    # Step 4: Pre-expand words into fragments of max length width
    # Each word becomes a list of fragments
    word_fragments = []
    for word in words:
        if len(word) <= width:
            word_fragments.append([word])
        else:
            frags = []
            for k in range(0, len(word), width):
                frags.append(word[k:k+width])
            word_fragments.append(frags)
    
    # Step 5: Greedily pack into lines
    # We have:
    # - leading_ws: kept at start of first line
    # - word_fragments: list of lists of fragments
    # - between_ws: whitespace between consecutive words
    
    # The sequence of items to place:
    # For word i, we have fragments word_fragments[i]
    # Between word i and word i+1, we have between_ws[i]
    
    # When breaking a line:
    # - Trailing whitespace of current line is dropped
    # - Leading whitespace of next line is dropped
    # - Fragments of the same word are joined without whitespace
    
    result = []
    current_line = leading_ws
    current_len = len(leading_ws)
    
    for i in range(len(words)):
        frags = word_fragments[i]
        
        # Place each fragment of this word
        for j, frag in enumerate(frags):
            # The whitespace before this fragment:
            # - If j == 0 and i == 0: no additional whitespace (leading_ws already there)
            # - If j == 0 and i > 0: between_ws[i-1] (whitespace before this word)
            # - If j > 0: no whitespace (continuation of same word)
            
            if j == 0:
                if i == 0:
                    ws_before = ''
                else:
                    ws_before = between_ws[i-1]
            else:
                ws_before = ''
            
            # Try to add ws_before + frag
            combined = ws_before + frag
            if current_len + len(combined) <= width:
                current_line += combined
                current_len += len(combined)
            else:
                # Doesn't fit
                # Check if current_line has non-whitespace content
                has_content = any(c not in ws_chars for c in current_line)
                
                if has_content:
                    result.append(current_line)
                    current_line = ''
                    current_len = 0
                    # ws_before is dropped
                    # Now try to place frag on new line
                    if len(frag) <= width:
                        current_line = frag
                        current_len = len(frag)
                    else:
                        # Shouldn't happen since frag is at most width
                        current_line = frag[:width]
                        current_len = width
                        # Remaining frag - but frag is at most width, so this shouldn't happen
                else:
                    # current_line is only whitespace. Drop it.
                    current_line = ''
                    current_len = 0
                    if len(frag) <= width:
                        current_line = frag
                        current_len = len(frag)
                    else:
                        current_line = frag[:width]
                        current_len = width
        
        # After placing all fragments of word i, if i < len(words)-1, the next word will have between_ws[i] before it
    
    # Add the last line
    if current_line or not result:
        result.append(current_line)
    
    # Handle case where text is empty
    if not text and not result:
        return ['']
    
    return result
