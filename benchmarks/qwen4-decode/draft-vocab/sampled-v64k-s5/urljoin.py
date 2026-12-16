def urljoin_(base, url):
    """
    Reproduce urllib.parse.urljoin from scratch per RFC 3986.
    """
    # Handle empty reference: return base without fragment
    if url == '':
        # Remove fragment from base
        if '#' in base:
            return base.split('#', 1)[0]
        return base

    # Parse base URL into components
    def parse_url(u):
        scheme = None
        netloc = None
        path = ''
        query = None
        fragment = None

        # Check for scheme
        if ':' in u:
            idx = u.index(':')
            # Ensure scheme is at start and valid (letters, digits, +, -, .)
            potential_scheme = u[:idx]
            if potential_scheme and all(c.isalnum() or c in '+-.' for c in potential_scheme):
                scheme = potential_scheme
                rest = u[idx+1:]
            else:
                rest = u
        else:
            rest = u

        # Check for netloc (starts with //)
        if rest.startswith('//'):
            # Find end of netloc: next /, ?, or #
            end_idx = len(rest)
            for i, c in enumerate(rest[2:], 2):
                if c in '/?#':
                    end_idx = i
                    break
            netloc = rest[2:end_idx]
            rest = rest[end_idx:]
        else:
            netloc = None

        # Now parse path, query, fragment from rest
        # Fragment
        if '#' in rest:
            rest, fragment = rest.split('#', 1)
        
        # Query
        if '?' in rest:
            rest, query = rest.split('?', 1)
        
        # Path is the remainder
        path = rest

        return scheme, netloc, path, query, fragment

    base_scheme, base_netloc, base_path, base_query, base_fragment = parse_url(base)
    ref_scheme, ref_netloc, ref_path, ref_query, ref_fragment = parse_url(url)

    # RFC 3986 Section 5.2.2: If the reference URI has a scheme, use it entirely
    if ref_scheme is not None:
        # Reconstruct reference URI
        result = ref_scheme + ':'
        if ref_netloc is not None:
            result += '//' + ref_netloc
        result += ref_path
        if ref_query is not None:
            result += '?' + ref_query
        if ref_fragment is not None:
            result += '#' + ref_fragment
        return result

    # RFC 3986 Section 5.2.2: If the reference URI has a network location, use base scheme
    if ref_netloc is not None:
        # Merge path
        if ref_path:
            merged_path = ref_path
        else:
            merged_path = ''
        
        # Apply remove_dot_segments
        merged_path = remove_dot_segments(merged_path)
        
        result = base_scheme + ':'
        if ref_netloc:
            result += '//' + ref_netloc
        result += merged_path
        if ref_query is not None:
            result += '?' + ref_query
        elif base_query is not None and not ref_path:
            # If reference has no path and no query, use base query? 
            # Actually per RFC, if ref has no query, and we're using base scheme, 
            # the query comes from ref if present, else base query only if ref path is empty?
            # Let's follow: T.query = R.query if R.query is not None else (B.query if R.path is empty else None)
            # But typically for //host/path, query is from ref.
            # Standard behavior: if ref has no query, and ref has a path, query is None.
            # If ref has no path and no query, query is base's query? 
            # Actually, looking at Python's urljoin: 
            # If ref has netloc, path is ref path, query is ref query if present else base query if ref path is empty?
            # Let's keep it simple: use ref query if present, else base query only if ref path is empty.
            result += '?' + base_query
        if ref_fragment is not None:
            result += '#' + ref_fragment
        elif base_fragment is not None and not ref_path and ref_query is None:
            result += '#' + base_fragment
        return result

    # RFC 3986 Section 5.2.2: Otherwise, merge paths
    # If reference path starts with /
    if ref_path.startswith('/'):
        merged_path = ref_path
        merged_netloc = base_netloc
        merged_query = ref_query
    else:
        # Merge base path and reference path
        # If base has netloc, merge with base path's directory
        if base_netloc is not None:
            # Use base path up to last /
            last_slash = base_path.rfind('/')
            if last_slash == -1:
                merged_path = ref_path
            else:
                merged_path = base_path[:last_slash+1] + ref_path
        else:
            merged_path = base_path + ref_path
        
        merged_netloc = base_netloc
        merged_query = ref_query if ref_query is not None else base_query

    # Apply remove_dot_segments
    merged_path = remove_dot_segments(merged_path)

    result = base_scheme + ':'
    if merged_netloc is not None:
        result += '//' + merged_netloc
    result += merged_path
    if merged_query is not None:
        result += '?' + merged_query
    if ref_fragment is not None:
        result += '#' + ref_fragment
    elif base_fragment is not None and ref_path == '' and ref_query is None:
        result += '#' + base_fragment

    return result


def remove_dot_segments(path):
    """
    RFC 3986 Section 5.2.4: Remove Dot Segments
    """
    if not path:
        return path
    
    # If path doesn't contain dot segments, return as is
    if '.' not in path:
        return path
    
    # Algorithm:
    # Input Buffer = path
    # Output Buffer = empty
    # while Input Buffer not empty:
    #   if Input Buffer starts with "./" or "/.": remove those 2 chars
    #   elif Input Buffer starts with "/../" or "/..": remove those 3 chars, remove last segment from Output Buffer
    #   elif Input Buffer starts with "." or "..": remove entire Input Buffer
    #   else: move first path segment (including initial "/" if any) from Input to Output
    
    input_buf = path
    output_buf = []
    
    while input_buf:
        if input_buf.startswith('./'):
            input_buf = input_buf[2:]
        elif input_buf.startswith('/.'):
            if len(input_buf) == 2 or input_buf[2] in '/?#':
                input_buf = input_buf[2:]
                if output_buf and output_buf[-1] != '/':
                    # Remove last segment
                    if output_buf:
                        output_buf.pop()
            else:
                # This shouldn't happen in normal cases, but handle
                input_buf = input_buf[2:]
        elif input_buf.startswith('/../'):
            input_buf = input_buf[3:]
            if output_buf:
                output_buf.pop()
        elif input_buf.startswith('/..'):
            if len(input_buf) == 3 or input_buf[3] in '/?#':
                input_buf = input_buf[3:]
                if output_buf:
                    output_buf.pop()
            else:
                input_buf = input_buf[3:]
        elif input_buf.startswith('.'):
            if len(input_buf) == 1 or input_buf[1] in '/?#':
                input_buf = ''
            else:
                input_buf = ''
        elif input_buf.startswith('..'):
            if len(input_buf) == 2 or input_buf[2] in '/?#':
                input_buf = ''
            else:
                input_buf = ''
        else:
            # Move first path segment
            if input_buf.startswith('/'):
                # Find next / or end
                next_slash = input_buf.find('/', 1)
                if next_slash == -1:
                    segment = input_buf
                    input_buf = ''
                else:
                    segment = input_buf[:next_slash+1]
                    input_buf = input_buf[next_slash+1:]
            else:
                next_slash = input_buf.find('/')
                if next_slash == -1:
                    segment = input_buf
                    input_buf = ''
                else:
                    segment = input_buf[:next_slash+1]
                    input_buf = input_buf[next_slash+1:]
            output_buf.append(segment)
    
    return ''.join(output_buf)
