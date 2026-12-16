def parse_qsl_(qs):
    """
    Reproduce urllib.parse.parse_qsl(qs, keep_blank_values=True) from scratch.
    
    - Splits on '&' only
    - Decodes percent-escapes
    - Treats '+' as space
    - Keeps blank values
    - Components with no '=' yield (key, '')
    """
    result = []
    
    def unquote(s):
        """Decode percent-escapes and '+' as space."""
        # First, replace '+' with space
        s = s.replace('+', ' ')
        
        # Then decode percent-escapes
        i = 0
        n = len(s)
        out = []
        while i < n:
            if s[i] == '%' and i + 2 < n + 1:
                # Check if we have two hex digits
                hex_str = s[i+1:i+3]
                if len(hex_str) == 2:
                    try:
                        byte_val = int(hex_str, 16)
                        out.append(chr(byte_val))
                        i += 3
                        continue
                    except ValueError:
                        pass
            out.append(s[i])
            i += 1
        return ''.join(out)
    
    if not qs:
        return result
    
    # Split on '&'
    pairs = qs.split('&')
    
    for pair in pairs:
        if not pair:
            # Empty pair (e.g., trailing '&' or consecutive '&')
            # With keep_blank_values=True, an empty string before/after & 
            # actually doesn't produce a pair in standard behavior.
            # Let's check: "a=1&" -> [('a','1')] in standard parse_qsl
            # "a=1&&b=2" -> [('a','1'), ('b','2')]
            # So empty components are skipped.
            continue
        
        if '=' in pair:
            # Find the first '='
            idx = pair.index('=')
            key = pair[:idx]
            value = pair[idx+1:]
        else:
            key = pair
            value = ''
        
        key = unquote(key)
        value = unquote(value)
        
        result.append((key, value))
    
    return result
