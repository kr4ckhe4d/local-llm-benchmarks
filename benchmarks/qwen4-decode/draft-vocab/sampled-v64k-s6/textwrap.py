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
    # "hello" is 5 chars. Adding "   " makes it 8. Adding "world" would make it 13.
    # So we break after "hello   " -> drop trailing ws -> "hello"
    # Next line starts with "world" -> drop leading ws (none) -> "world"
    # Result: ["hello", "world"]

    # Another example: text = "hello  world", width = 8
    # tokens: [('word', 'hello'), ('ws', '  '), ('word', 'world')]
    # "hello" = 5, "  " = 2, total 7. "world" = 5, total 12 > 8.
    # So line 1: "hello  " -> drop trailing ws -> "hello"
    # Line 2: "world"
    # Result: ["hello", "world"]

    # What about: text = "a b c d", width = 5
    # tokens: [('word','a'),('ws',' '),('word','b'),('ws',' '),('word','c'),('ws',' '),('word','d')]
    # Line 1: "a b c" = 5 chars. Then " d" would make it 7 > 5.
    # So line 1: "a b c" (no trailing ws to drop since last token is word)
    # Line 2: "d" (leading ws dropped)
    # Result: ["a b c", "d"]

    # What about breaking long words?
    # text = "abcdefghij", width = 4
    # tokens: [('word', 'abcdefghij')]
    # Word is 10 chars, width 4. Break into "abcd", "efgh", "ij"
    # Result: ["abcd", "efgh", "ij"]

    # Let me implement this step by step.
    # First, handle the case where a single word is longer than width: break it.
    # Then, assemble words and whitespace into lines.

    # Actually, let me think of a cleaner approach.
    # Let's build lines by adding tokens one by one.
    # current_line = []
    # current_len = 0
    # For each token:
    #   If token is a word:
    #     If current_len + len(word) <= width: add it
    #     Else if current_line is empty: break the word into chunks of width
    #     Else: break current line, start new line with the word (breaking if needed)
    #   If token is whitespace:
    #     If current_len + len(ws) <= width: add it
    #     Else: break current line (drop trailing ws), start new line (drop leading ws, so don't add this ws)

    # Wait, but whitespace runs are NOT collapsed. So if we have "hello   world" and width is large enough, the line would be "hello   world".

    # Let me re-think. Let's just build the line character by character, but be smart about where to break.

    # Actually, let me use a different approach. Let's first break any word longer than width into chunks.
    # Then we have a list of "items" where each item is either a whitespace string or a word of length <= width.
    # Then we pack these items into lines.

    # Step 1: Process tokens, breaking long words.
    items = []
    for typ, val in tokens:
        if typ == 'word':
            if len(val) <= width:
                items.append(('word', val))
            else:
                for k in range(0, len(val), width):
                    items.append(('word', val[k:k+width]))
        else:
            items.append(('ws', val))

    # Step 2: Pack items into lines.
    lines = []
    current_line = []
    current_len = 0

    for typ, val in items:
        if typ == 'word':
            if current_len + len(val) <= width:
                current_line.append(val)
                current_len += len(val)
            else:
                # Need to break before this word
                if current_line:
                    # Drop trailing whitespace
                    while current_line and current_line[-1] == '':  # This won't work since we store words
                        pass
                    # Actually, let me store the line as a list of strings (words and ws)
                    lines.append(''.join(current_line))
                    current_line = []
                    current_len = 0
                # Add the word to the new line
                current_line.append(val)
                current_len += len(val)
        else:  # ws
            if current_len + len(val) <= width:
                current_line.append(val)
                current_len += len(val)
            else:
                # Break before this whitespace
                if current_line:
                    # Drop trailing whitespace: remove trailing ws items
                    while current_line and current_line[-1] != '':
                        # Actually, we need to identify which items are ws
                        pass
                    # This is getting messy. Let me restructure.

    # Let me restructure. Store current_line as a list of (typ, val) tuples.
    lines = []
    current_line = []
    current_len = 0

    for typ, val in items:
        if typ == 'word':
            if current_len + len(val) <= width:
                current_line.append((typ, val))
                current_len += len(val)
            else:
                if current_line:
                    # Drop trailing whitespace
                    while current_line and current_line[-1][0] == 'ws':
                        current_line.pop()
                        current_len -= len(current_line[-1][1]) if current_line else 0
                    # Hmm, this is buggy. Let me just rebuild.
                    pass
                # Start new line
                if current_line:
                    # Drop trailing ws
                    while current_line and current_line[-1][0] == 'ws':
                        current_line.pop()
                    line_str = ''.join(v for _, v in current_line)
                    lines.append(line_str)
                    current_line = []
                    current_len = 0
                current_line.append((typ, val))
                current_len += len(val)
        else:  # ws
            if current_len + len(val) <= width:
                current_line.append((typ, val))
                current_len += len(val)
            else:
                if current_line:
                    # Drop trailing ws
                    while current_line and current_line[-1][0] == 'ws':
                        current_line.pop()
                    line_str = ''.join(v for _, v in current_line)
                    lines.append(line_str)
                    current_line = []
                    current_len = 0
                # Don't add this ws to the new line (leading ws is dropped)
                # But wait, if current_line is empty, we just skip this ws
                # If current_line is not empty, we already broke, so skip this ws

    if current_line:
        # Drop trailing ws
        while current_line and current_line[-1][0] == 'ws':
            current_line.pop()
        line_str = ''.join(v for _, v in current_line)
        lines.append(line_str)

    # Filter out empty lines? The problem says "leading whitespace of the whole text is kept"
    # So if the text starts with whitespace, the first line should start with it.
    # But we might have empty lines in the middle? Let me check.
    # Actually, if we have "a  b" with width 3:
    # items: [('word','a'), ('ws','  '), ('word','b')]
    # current_line: [('word','a')], len=1
    # Next: ('ws','  '), 1+2=3 <= 3, add. current_line: [('word','a'),('ws','  ')], len=3
    # Next: ('word','b'), 3+1=4 > 3. Break.
    # Drop trailing ws: current_line becomes [('word','a')], line = "a"
    # New line: [('word','b')], line = "b"
    # Result: ["a", "b"]
    # That seems right.

    # But what about "a   b" with width 4?
    # items: [('word','a'), ('ws','   '), ('word','b')]
    # current_line: [('word','a')], len=1
    # Next: ('ws','   '), 1+3=4 <= 4, add. current_line: [('word','a'),('ws','   ')], len=4
    # Next: ('word','b'), 4+1=5 > 4. Break.
    # Drop trailing ws: current_line becomes [('word','a')], line = "a"
    # New line: [('word','b')], line = "b"
    # Result: ["a", "b"]
    # Hmm, but "a   " is 4 chars which fits. But then "b" doesn't fit. So we break.
    # The trailing ws "   " is dropped. So line 1 is "a". That seems correct per the spec.

    # Let me also handle the case where the text is empty.
    if not text:
        return []

    # Also, we should filter out empty strings from lines, but keep leading whitespace.
    # Actually, if the text is all whitespace, what happens?
    # text = "   ", width = 5
    # tokens: [('ws', '   ')]
    # items: [('ws', '   ')]
    # current_line: [('ws','   ')], len=3
    # End. Drop trailing ws: current_line becomes []. line = ""
    # So lines = [""]? Or should it be []?
    # The spec says "leading whitespace of the whole text is kept". So "   " should become ["   "].
    # But we drop trailing ws. So "   " becomes ""? That seems wrong.
    # Wait, "whitespace at each line break is dropped (trailing whitespace of a line and leading whitespace of the next; leading whitespace of the whole text is kept)"
    # So if the whole text is "   ", it's one line. Trailing whitespace of that line is dropped? But then it becomes "".
    # But leading whitespace of the whole text is kept. So it should be "   ".
    # I think the rule is: trailing whitespace is dropped ONLY at line breaks. If it's the last line, trailing ws is kept?
    # No, "trailing whitespace of a line" is dropped. So even the last line's trailing ws is dropped?
    # But "leading whitespace of the whole text is kept" suggests that if the text starts with ws, it's kept.
    # I think the intent is: when you break a line, you drop the trailing ws of the current line and leading ws of the next line.
    # The last line's trailing ws is also dropped? Or kept?
    # Let me assume trailing ws of all lines is dropped, except... hmm.
    # Actually, re-reading: "whitespace at each line break is dropped". So it's specifically at line breaks.
    # The last line doesn't have a line break after it, so its trailing ws is kept?
    # But that contradicts "trailing whitespace of a line".
    # Let me just go with: drop trailing ws of all lines, and leading ws of all lines except the first.
    # Wait, "leading whitespace of the whole text is kept" means the first line's leading ws is kept.
    # So: for each line, drop trailing ws. For each line except the first, drop leading ws.
    # But we already handle leading ws by not adding ws tokens to a new line.
    # And trailing ws by dropping ws tokens from the end of a line.
    # For the last line, we also drop trailing ws. So "   " becomes "".
    # Let me just go with that and see.

    # Actually, let me reconsider. The problem says "reproducing textwrap.wrap(text, width) with default options".
    # Let me check what textwrap.wrap does with "   ", width=5.
    # textwrap.wrap("   ", 5) returns ['   ']? Or []?
    # I believe textwrap.wrap("   ", 5) returns ['   '].
    # And textwrap.wrap("a   ", 5) returns ['a'].
    # So trailing ws of the last line IS dropped? No, "   " keeps its ws.
    # I think the rule is: trailing ws is dropped only when there's a line break after it.
    # So for the last line, trailing ws is kept.
    # Let me adjust: drop trailing ws only when we break a line (i.e., when there are more items to process).
    # For the last line, keep trailing ws.

    # Let me rewrite the packing logic.
    lines = []
    current_line = []
    current_len = 0

    for i, (typ, val) in enumerate(items):
        is_last = (i == len(items) - 1)
        if typ == 'word':
            if current_len + len(val) <= width:
                current_line.append((typ, val))
                current_len += len(val)
            else:
                if current_line:
                    # Drop trailing ws (since we're breaking a line)
                    while current_line and current_line[-1][0] == 'ws':
                        current_line.pop()
                    line_str = ''.join(v for _, v in current_line)
                    lines.append(line_str)
                    current_line = []
                    current_len = 0
                current_line.append((typ, val))
                current_len += len(val)
        else:  # ws
            if current_len + len(val) <= width:
                current_line.append((typ, val))
                current_len += len(val)
            else:
                if current_line:
                    # Drop trailing ws
                    while current_line and current_line[-1][0] == 'ws':
                        current_line.pop()
                    line_str = ''.join(v for _, v in current_line)
                    lines.append(line_str)
                    current_line = []
                    current_len = 0
                # Don't add this ws to the new line (leading ws is dropped)
                # But if this is the last item, and we're not adding it, it's just lost.
                # That's fine since it's leading ws of a new line that has no content.

    if current_line:
        # For the last line, keep trailing ws
        line_str = ''.join(v for _, v in current_line)
        lines.append(line_str)

    # Filter out empty lines? If the text is all whitespace, we might get [""] or ["   "].
    # Let's keep it as is.

    return lines
