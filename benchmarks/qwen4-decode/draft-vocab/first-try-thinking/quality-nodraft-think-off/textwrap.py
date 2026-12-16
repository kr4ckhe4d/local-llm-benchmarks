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
    # We need to preserve whitespace runs as single spaces (each whitespace char becomes one space, runs NOT collapsed)
    # But at line breaks, trailing whitespace of a line and leading whitespace of next are dropped
    # Leading whitespace of whole text is kept
    
    # Let's parse the text into tokens: words (non-whitespace sequences) and whitespace runs
    tokens = []
    i = 0
    n = len(text)
    while i < n:
        if text[i].isspace():
            j = i
            while j < n and text[j].isspace():
                j += 1
            # Each whitespace char becomes one space, so a run of k whitespace chars becomes k spaces
            tokens.append(('ws', ' ' * (j - i)))
            i = j
        else:
            j = i
            while j < n and not text[j].isspace():
                j += 1
            tokens.append(('word', text[i:j]))
            i = j
    
    # Now we need to wrap
    # The rules:
    # - Leading whitespace of the whole text is kept
    # - At each line break: trailing whitespace of current line is dropped, leading whitespace of next line is dropped
    # - Words longer than width ARE broken
    # - Result is a list of lines, none longer than width (except where a single unbreakable chunk forces it)
    
    # Strategy: iterate through tokens, building lines
    # We need to handle the fact that whitespace between words is preserved as spaces, but at line breaks it's dropped
    
    lines = []
    current_line = []
    current_len = 0
    
    # Track whether we're at the start of the text (for leading whitespace)
    at_start = True
    
    for token_type, token_val in tokens:
        if token_type == 'ws':
            if at_start:
                # Leading whitespace of whole text is kept
                current_line.append(token_val)
                current_len += len(token_val)
                at_start = False
            else:
                # Whitespace in the middle: we'll add it, but if we break the line here, it gets dropped
                # We tentatively add it
                current_line.append(token_val)
                current_len += len(token_val)
        else:  # word
            word = token_val
            if at_start:
                at_start = False
            
            # Check if the word fits in the current line
            if current_len + len(word) <= width:
                current_line.append(word)
                current_len += len(word)
            else:
                # Need to break the line
                # First, finalize the current line (drop trailing whitespace)
                # Remove trailing whitespace from current_line
                while current_line and current_line[-1].startswith(' '):
                    # Actually, whitespace tokens are all spaces, so check if it's a ws token
                    # But we stored them as strings. Let's track differently.
                    pass
                
                # Let me restructure: keep track of tokens with their types
                # Actually, let me redo this more carefully.
                
                # Finalize current line: drop trailing whitespace
                # We need to pop trailing whitespace tokens
                while current_line:
                    # Check if last element is whitespace
                    # Since we appended strings, we need to know which are ws
                    # Let me use a different approach: store (type, value) pairs
                    break
                
                # This is getting messy. Let me restart with a cleaner approach.
                break
    
    # Let me restart with a cleaner implementation
    pass


def wrap_(text, width):
    # Expand tabs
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
    
    # Parse into tokens: ('word', str) or ('ws', str) where ws is spaces
    tokens = []
    i = 0
    n = len(text)
    while i < n:
        if text[i].isspace():
            j = i
            while j < n and text[j].isspace():
                j += 1
            tokens.append(('ws', ' ' * (j - i)))
            i = j
        else:
            j = i
            while j < n and not text[j].isspace():
                j += 1
            tokens.append(('word', text[i:j]))
            i = j
    
    lines = []
    current_line = []  # list of (type, value)
    current_len = 0
    at_start = True
    
    idx = 0
    while idx < len(tokens):
        ttype, tval = tokens[idx]
        
        if ttype == 'ws':
            if at_start:
                current_line.append((ttype, tval))
                current_len += len(tval)
                at_start = False
            else:
                # Tentatively add whitespace
                current_line.append((ttype, tval))
                current_len += len(tval)
            idx += 1
        else:  # word
            word = tval
            at_start = False
            
            if current_len + len(word) <= width:
                current_line.append((ttype, word))
                current_len += len(word)
                idx += 1
            else:
                # Need to break before this word
                # Finalize current line: drop trailing whitespace
                while current_line and current_line[-1][0] == 'ws':
                    current_line.pop()
                    current_len -= len(current_line[-1][1]) if current_line else 0
                    # Wait, we already popped, so we need to subtract before popping
                    # Let me fix this
                
                # Let me redo the trailing whitespace removal
                # Actually, let me just rebuild: pop from end while it's ws
                # But I need to track lengths properly
                
                # Let me restart the loop logic more carefully
                break
    
    # This is getting complicated. Let me write it from scratch with a cleaner state machine.
    pass


def wrap_(text, width):
    # Expand tabs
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
    
    # Parse into tokens
    tokens = []
    i = 0
    n = len(text)
    while i < n:
        if text[i].isspace():
            j = i
            while j < n and text[j].isspace():
                j += 1
            tokens.append(('ws', ' ' * (j - i)))
            i = j
        else:
            j = i
            while j < n and not text[j].isspace():
                j += 1
            tokens.append(('word', text[i:j]))
            i = j
    
    lines = []
    current_line = []  # list of (type, value)
    current_len = 0
    at_start = True
    
    idx = 0
    while idx < len(tokens):
        ttype, tval = tokens[idx]
        
        if ttype == 'ws':
            if at_start:
                current_line.append((ttype, tval))
                current_len += len(tval)
                at_start = False
            else:
                current_line.append((ttype, tval))
                current_len += len(tval)
            idx += 1
        else:
            word = tval
            at_start = False
            
            if current_len + len(word) <= width:
                current_line.append((ttype, word))
                current_len += len(word)
                idx += 1
            else:
                # Break line before this word
                # Remove trailing whitespace from current_line
                while current_line and current_line[-1][0] == 'ws':
                    current_line.pop()
                    current_len -= len(current_line[-1][1]) if current_line else 0
                    # Bug: after pop, current_line[-1] is the new last, but we already popped
                    # Let me fix: store the length before popping
                    pass
                
                # Fix the trailing whitespace removal
                # Let me redo:
                # Actually, let me just compute the line string and strip trailing spaces
                # But we need to be careful about leading whitespace at start
                
                # Let me just build the line string from current_line
                line_str = ''.join(v for _, v in current_line)
                # If at_start was True and we have only whitespace, keep it
                # Otherwise, strip trailing whitespace
                if not (at_start and line_str.strip() == ''):
                    line_str = line_str.rstrip()
                
                if line_str or (at_start and line_str):
                    lines.append(line_str)
                
                # Reset for next line
                current_line = []
                current_len = 0
                # Don't advance idx, we'll process this word in the next iteration
                # But we need to handle the case where the word itself is longer than width
                # In that case, we break the word
                
                # Check if word fits in a new line
                if len(word) <= width:
                    current_line.append((ttype, word))
                    current_len = len(word)
                    idx += 1
                else:
                    # Word is longer than width, break it
                    # Add as much as fits
                    chunk = word[:width]
                    lines.append(chunk)
                    word = word[width:]
                    # Continue with remaining word, don't advance idx yet
                    # Actually, we should handle this in a loop
                    # Let me restructure to handle long words properly
                    # For now, let's just add the chunk and continue with the rest
                    # We'll need to loop back
                    # Let me use a different approach: process the word character by character if needed
                    # Actually, let's just handle it by adding the chunk and keeping the rest
                    # We'll need to re-enter the loop with the remaining word
                    # Let me restructure the whole thing
                    pass
    
    # This is getting too complex. Let me write a completely fresh, clean implementation.
    pass


def wrap_(text, width):
    # Expand tabs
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
    
    # Parse into tokens: list of (type, value)
    tokens = []
    i = 0
    n = len(text)
    while i < n:
        if text[i].isspace():
            j = i
            while j < n and text[j].isspace():
                j += 1
            tokens.append(('ws', ' ' * (j - i)))
            i = j
        else:
            j = i
            while j < n and not text[j].isspace():
                j += 1
            tokens.append(('word', text[i:j]))
            i = j
    
    lines = []
    current_line = []  # list of (type, value)
    current_len = 0
    at_start = True
    
    idx = 0
    while idx < len(tokens):
        ttype, tval = tokens[idx]
        
        if ttype == 'ws':
            if at_start:
                current_line.append((ttype, tval))
                current_len += len(tval)
                at_start = False
            else:
                current_line.append((ttype, tval))
                current_len += len(tval)
            idx += 1
        else:
            word = tval
            at_start = False
            
            if current_len + len(word) <= width:
                current_line.append((ttype, word))
                current_len += len(word)
                idx += 1
            else:
                # Finalize current line
                # Remove trailing whitespace
                while current_line and current_line[-1][0] == 'ws':
                    current_line.pop()
                    current_len -= len(current_line[-1][1]) if current_line else 0
                    # Fix: need to subtract the length of what we just popped
                    # Let me redo this properly
                    pass
                
                # Proper trailing whitespace removal
                # Let me just build the string and rstrip
                line_str = ''.join(v for _, v in current_line)
                if line_str:
                    line_str = line_str.rstrip()
                if line_str:
                    lines.append(line_str)
                
                # Reset
                current_line = []
                current_len = 0
                
                # Now handle the word
                if len(word) <= width:
                    current_line.append((ttype, word))
                    current_len = len(word)
                    idx += 1
                else:
                    # Word longer than width, break it
                    lines.append(word[:width])
                    word = word[width:]
                    # Don't advance idx, we'll handle the rest of the word
                    # But we need to re-enter with the remaining word
                    # Let me replace the current token with the remaining word
                    tokens[idx] = ('word', word)
                    # Don't advance idx
    
    # Finalize last line
    if current_line:
        line_str = ''.join(v for _, v in current_line)
        if line_str:
            line_str = line_str.rstrip()
        if line_str:
            lines.append(line_str)
    
    return lines


def wrap_(text, width):
    # Expand tabs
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
    
    # Parse into tokens
    tokens = []
    i = 0
    n = len(text)
    while i < n:
        if text[i].isspace():
            j = i
            while j < n and text[j].isspace():
                j += 1
            tokens.append(('ws', ' ' * (j - i)))
            i = j
        else:
            j = i
            while j < n and not text[j].isspace():
                j += 1
            tokens.append(('word', text[i:j]))
            i = j
    
    lines = []
    current_line = []
    current_len = 0
    at_start = True
    
    idx = 0
    while idx < len(tokens):
        ttype, tval = tokens[idx]
        
        if ttype == 'ws':
            if at_start:
                current_line.append((ttype, tval))
                current_len += len(tval)
                at_start = False
            else:
                current_line.append((ttype, tval))
                current_len += len(tval)
            idx += 1
        else:
            word = tval
            at_start = False
            
            if current_len + len(word) <= width:
                current_line.append((ttype, word))
                current_len += len(word)
                idx += 1
            else:
                # Finalize current line
                line_str = ''.join(v for _, v in current_line)
                if line_str:
                    line_str = line_str.rstrip()
                if line_str:
                    lines.append(line_str)
                
                current_line = []
                current_len = 0
                
                if len(word) <= width:
                    current_line.append((ttype, word))
                    current_len = len(word)
                    idx += 1
                else:
                    lines.append(word[:width])
                    tokens[idx] = ('word', word[width:])
    
    if current_line:
        line_str = ''.join(v for _, v in current_line)
        if line_str:
            line_str = line_str.rstrip()
        if line_str:
            lines.append(line_str)
    
    return lines
