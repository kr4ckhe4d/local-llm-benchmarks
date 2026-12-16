def wrap_(text, width):
    # Expand tabs to spaces
    expanded = []
    col = 0
    for ch in text:
        if ch == '\t':
            next_tab = (col // 8 + 1) * 8
            expanded.append(' ' * (next_tab - col))
            col = next_tab
        else:
            expanded.append(ch)
            col += 1
    text = ''.join(expanded)

    # Identify "words" (chunks of non-whitespace) and whitespace runs
    # We need to track each character and whether it's whitespace
    # Strategy: split into tokens where each token is either a whitespace run or a non-whitespace chunk
    # But we need to handle the wrapping rules carefully.

    # Let's iterate through the text, building lines.
    # A "word" is a maximal run of non-whitespace characters.
    # Whitespace between words becomes a single space (but runs are NOT collapsed in the sense that
    # the problem says "each whitespace character becomes one space (runs are NOT collapsed)").
    # Wait, re-reading: "tabs are expanded and each whitespace character becomes one space (runs are NOT collapsed)"
    # This means if there are 3 spaces between words, they become 3 spaces? But then "whitespace at each line break is dropped (trailing whitespace of a line and leading whitespace of the next)".
    # So within a line, whitespace runs are preserved as spaces. But at line breaks, trailing/leading whitespace is dropped.

    # Let me re-read more carefully:
    # "tabs are expanded and each whitespace character becomes one space (runs are NOT collapsed)"
    # So \t becomes spaces, and each whitespace char (space, \n, \r, \f, \v) becomes one space.
    # "whitespace at each line break is dropped (trailing whitespace of a line and leading whitespace of the next; leading whitespace of the whole text is kept)"
    # "words longer than width ARE broken"
    # "the result is a list of lines none longer than width (except where a single unbreakable chunk forces it)"

    # So the algorithm:
    # 1. Expand tabs.
    # 2. Convert all whitespace characters to spaces.
    # 3. Now we have a string of spaces and non-space characters.
    # 4. We need to wrap this into lines of at most `width` characters.
    # 5. Words (non-space runs) longer than width are broken.
    # 6. When breaking, trailing whitespace of a line is dropped, and leading whitespace of the next line is dropped.
    # 7. Leading whitespace of the whole text is kept.

    # Let me think about this differently. Let's process character by character.
    # Actually, let me think of it as: we have a sequence of "words" (non-space chunks) separated by whitespace.
    # But whitespace runs are preserved within a line.

    # Let me parse the text into a list of tokens: each token is either a whitespace string or a non-whitespace string.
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

    # Now we need to wrap these tokens into lines.
    # Each line is a sequence of tokens.
    # The length of a line is the sum of lengths of all tokens in it.
    # But when we break a line, we drop trailing whitespace of the current line and leading whitespace of the next line.
    # Also, words longer than width are broken.

    # Let me think about this more carefully with an example.
    # text = "hello   world", width = 8
    # tokens: [('word', 'hello'), ('ws', '   '), ('word', 'world')]
    # Line 1: "hello   " -> but trailing whitespace is dropped at line break, so "hello"
    # Then we need to add "world" but it starts with leading whitespace which is dropped.
    # So line 1: "hello", line 2: "world"
    # But wait, "hello   world" has length 13, width 8.
    # "hello" is 5, then "   " is 3, total 8. Then "world" would make it 13.
    # So line 1: "hello   " -> drop trailing ws -> "hello"
    # Line 2: "world" -> but leading ws is dropped, so just "world"
    # Result: ["hello", "world"]

    # Another example: text = "a  b  c", width = 5
    # tokens: [('word','a'), ('ws','  '), ('word','b'), ('ws','  '), ('word','c')]
    # Line 1: "a  b" -> length 4, fits. Can we add "  "? "a  b  " -> length 6 > 5. So line 1: "a  b"
    # Drop trailing ws: "a  b" has no trailing ws.
    # Line 2: leading ws "  " is dropped, so start with "c". Line 2: "c"
    # Result: ["a  b", "c"]

    # What about: text = "a   b", width = 4
    # tokens: [('word','a'), ('ws','   '), ('word','b')]
    # Line 1: "a" -> length 1. Can we add "   "? "a   " -> length 4, fits. Can we add "b"? "a   b" -> length 5 > 4.
    # So line 1: "a   " -> drop trailing ws -> "a"
    # Line 2: "b" -> leading ws dropped, so "b"
    # Result: ["a", "b"]

    # What about: text = "aaaa bbbb", width = 5
    # tokens: [('word','aaaa'), ('ws',' '), ('word','bbbb')]
    # Line 1: "aaaa" -> length 4. Can we add " "? "aaaa " -> length 5, fits. Can we add "bbbb"? "aaaa bbbb" -> length 9 > 5.
    # So line 1: "aaaa " -> drop trailing ws -> "aaaa"
    # Line 2: "bbbb" -> leading ws dropped, so "bbbb"
    # Result: ["aaaa", "bbbb"]

    # What about a word longer than width? text = "abcdefghij", width = 5
    # tokens: [('word','abcdefghij')]
    # The word is 10 chars, width is 5. Break it: "abcde", "fghij"
    # Result: ["abcde", "fghij"]

    # What about: text = "abcde fghij", width = 5
    # tokens: [('word','abcde'), ('ws',' '), ('word','fghij')]
    # Line 1: "abcde" -> length 5, fits. Can we add " "? "abcde " -> length 6 > 5.
    # So line 1: "abcde"
    # Line 2: "fghij" -> leading ws dropped, so "fghij"
    # Result: ["abcde", "fghij"]

    # What about: text = "abcde  fghij", width = 6
    # tokens: [('word','abcde'), ('ws','  '), ('word','fghij')]
    # Line 1: "abcde" -> length 5. Can we add "  "? "abcde  " -> length 7 > 6.
    # So line 1: "abcde"
    # Line 2: "fghij" -> leading ws dropped, so "fghij"
    # Result: ["abcde", "fghij"]

    # What about: text = "abcde  fghij", width = 7
    # Line 1: "abcde  " -> length 7, fits. Can we add "fghij"? "abcde  fghij" -> length 12 > 7.
    # So line 1: "abcde  " -> drop trailing ws -> "abcde"
    # Line 2: "fghij"
    # Result: ["abcde", "fghij"]

    # Hmm, but what if the whitespace run itself is longer than what fits?
    # text = "a       b", width = 5
    # tokens: [('word','a'), ('ws','       '), ('word','b')]
    # Line 1: "a" -> length 1. Can we add "       "? "a       " -> length 8 > 5.
    # So we can't add the full whitespace run. But do we add a partial whitespace run?
    # The problem says "runs are NOT collapsed", so within a line, whitespace is preserved.
    # But if the whitespace run doesn't fit, we break at the whitespace.
    # So line 1: "a" (trailing ws dropped)
    # Line 2: "b" (leading ws dropped)
    # Result: ["a", "b"]

    # What if the whitespace run partially fits?
    # text = "a   b", width = 4
    # We already did this: ["a", "b"]

    # What about: text = "a  b", width = 4
    # tokens: [('word','a'), ('ws','  '), ('word','b')]
    # Line 1: "a" -> length 1. Can we add "  "? "a  " -> length 3, fits. Can we add "b"? "a  b" -> length 4, fits!
    # So line 1: "a  b"
    # Result: ["a  b"]

    # OK so the algorithm for building lines:
    # - We have a list of tokens.
    # - We iterate through tokens, building the current line.
    # - The current line length is the sum of lengths of tokens added so far.
    # - When adding a word token:
    #   - If the word fits in the remaining space (width - current_length), add it.
    #   - If the word is longer than the remaining space but current_length is 0, break the word.
    #   - If the word is longer than the remaining space and current_length > 0, we need to break the line before this word.
    # - When adding a whitespace token:
    #   - If the whitespace fits in the remaining space, add it.
    #   - If it doesn't fit, we might still be able to add a partial whitespace? No, I think we break at the whitespace.
    #   - Actually, if the whitespace doesn't fit, we break the line. The trailing whitespace is dropped.

    # Let me reconsider. The key insight is that we break at whitespace boundaries. A word is an atomic unit unless it's longer than width.

    # Let me implement this step by step:

    lines = []
    current_line = []  # list of tokens for the current line
    current_length = 0

    for token_type, token_value in tokens:
        if token_type == 'word':
            if len(token_value) <= width:
                # Word fits in a single line
                if current_length == 0:
                    # Start of a new line
                    current_line.append((token_type, token_value))
                    current_length += len(token_value)
                elif current_length + len(token_value) <= width:
                    # Word fits in remaining space
                    current_line.append((token_type, token_value))
                    current_length += len(token_value)
                else:
                    # Word doesn't fit, break line
                    # Drop trailing whitespace from current line
                    while current_line and current_line[-1][0] == 'ws':
                        current_line.pop()
                        current_length -= len(current_line[-1][1]) if current_line else 0
                    # Wait, I need to be careful with the length calculation
                    # Let me redo this

                    # Actually, let me just track the string directly
                    pass
            else:
                # Word is longer than width, break it
                pass
        else:
            # Whitespace token
            pass

    # This is getting complicated. Let me restart with a cleaner approach.

    # I'll build the lines as strings, processing tokens one by one.
    lines = []
    current = ""  # current line being built

    i = 0
    while i < len(tokens):
        token_type, token_value = tokens[i]

        if token_type == 'word':
            if len(token_value) <= width:
                # Word fits in one line
                if len(current) == 0:
                    current = token_value
                elif len(current) + len(token_value) <= width:
                    # Check if there's pending whitespace
                    # Actually, I need to track whitespace separately
                    pass
                else:
                    # Break line
                    pass
            else:
                # Word longer than width, break it
                pass
        else:
            # Whitespace
            pass

    # Let me try yet another approach. I'll process the text character by character,
    # but with the understanding that whitespace runs are preserved within a line.

    # Actually, let me think of it this way:
    # 1. Expand tabs and convert whitespace to spaces.
    # 2. Split into words (non-space runs) and whitespace runs.
    # 3. Build lines by adding tokens, breaking at whitespace boundaries when a word doesn't fit.
    # 4. If a word is longer than width, break it into chunks of width.

    # Let me implement this properly:

    # First, expand tabs and normalize whitespace
    expanded = []
    col = 0
    for ch in text:
        if ch == '\t':
            next_tab = (col // 8 + 1) * 8
            expanded.append(' ' * (next_tab - col))
            col = next_tab
        elif ch in ' \n\r\f\v':
            expanded.append(' ')
            col += 1
        else:
            expanded.append(ch)
            col += 1
    text = ''.join(expanded)

    # Parse into tokens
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

    # Build lines
    lines = []
    current_tokens = []
    current_len = 0

    def flush_line():
        nonlocal current_tokens, current_len
        # Drop trailing whitespace
        while current_tokens and current_tokens[-1][0] == 'ws':
            current_len -= len(current_tokens[-1][1])
            current_tokens.pop()
        if current_tokens:
            line = ''.join(t[1] for t in current_tokens)
            lines.append(line)
        current_tokens = []
        current_len = 0

    for token_type, token_value in tokens:
        if token_type == 'word':
            if len(token_value) <= width:
                if current_len == 0:
                    current_tokens.append((token_type, token_value))
                    current_len += len(token_value)
                elif current_len + len(token_value) <= width:
                    current_tokens.append((token_type, token_value))
                    current_len += len(token_value)
                else:
                    # Need to break line before this word
                    flush_line()
                    current_tokens.append((token_type, token_value))
                    current_len += len(token_value)
            else:
                # Word is longer than width, break it
                # First, flush current line if there's anything
                if current_len > 0:
                    flush_line()
                # Break the word into chunks of width
                for k in range(0, len(token_value), width):
                    chunk = token_value[k:k+width]
                    current_tokens.append(('word', chunk))
                    current_len += len(chunk)
                    if current_len >= width:
                        flush_line()
        else:
            # Whitespace token
            if current_len == 0:
                # Leading whitespace of a line - keep it if it's the first line,
                # but for subsequent lines, leading whitespace is dropped.
                # Actually, the problem says "leading whitespace of the next" is dropped at line break.
                # So if we just started a new line (current_len == 0 and lines is not empty),
                # we should drop this whitespace.
                # But if it's the very first line, we keep it.
                if lines:
                    # Not the first line, drop leading whitespace
                    continue
                else:
                    # First line, keep leading whitespace
                    if len(token_value) <= width:
                        current_tokens.append((token_type, token_value))
                        current_len += len(token_value)
                    else:
                        # Whitespace longer than width, break it
                        for k in range(0, len(token_value), width):
                            chunk = token_value[k:k+width]
                            current_tokens.append(('ws', chunk))
                            current_len += len(chunk)
                            if current_len >= width:
                                flush_line()
            else:
                # Not at start of line
                if current_len + len(token_value) <= width:
                    current_tokens.append((token_type, token_value))
                    current_len += len(token_value)
                else:
                    # Whitespace doesn't fit, break line
                    flush_line()
                    # After flushing, this whitespace becomes leading whitespace of the new line
                    # which should be dropped (unless it's the first line, but we already flushed)
                    # So we skip it
                    # But wait, what if the whitespace is very long? We might need to keep some of it?
                    # No, at a line break, leading whitespace is dropped. So we skip it.
                    # But if the whitespace run is longer than width, we might need to handle it.
                    # Actually, since we're dropping it, we just skip.
                    pass

    # Flush the last line
    if current_tokens:
        # Drop trailing whitespace
        while current_tokens and current_tokens[-1][0] == 'ws':
            current_len -= len(current_tokens[-1][1])
            current_tokens.pop()
        if current_tokens:
            line = ''.join(t[1] for t in current_tokens)
            lines.append(line)

    return lines
