def urljoin_(base, url):
    """
    Reproduce urllib.parse.urljoin from scratch following RFC 3986.
    """
    if not url:
        # Empty reference: return base without fragment
        if '#' in base:
            return base.split('#', 1)[0]
        return base

    # Parse base into components
    # We need to handle: scheme, netloc, path, query, fragment
    def parse_url(u):
        scheme = None
        netloc = None
        path = ''
        query = None
        fragment = None

        s = u
        # Check for scheme
        # Scheme is a non-empty string of alphanumerics, '+', '-', '.'
        # followed by ':'
        i = 0
        n = len(s)
        if n > 0 and (s[0].isalpha()):
            j = 1
            while j < n:
                c = s[j]
                if c.isalnum() or c in '+-.':
                    j += 1
                else:
                    break
            if j < n and s[j] == ':':
                scheme = s[:j]
                s = s[j+1:]
                i = j + 1
            else:
                # No scheme found; the whole thing is a relative reference
                # But we still need to check if it looks like it has a scheme
                # Actually, if no colon after valid scheme chars, no scheme
                pass

        # Now check for netloc (starts with //)
        if s.startswith('//'):
            # Find end of netloc
            k = 2
            while k < len(s) and s[k] not in '/?#':
                k += 1
            netloc = s[2:k]
            s = s[k:]
        else:
            netloc = None

        # Now parse path, query, fragment
        # Find fragment
        if '#' in s:
            fragment = s.split('#', 1)[1]
            s = s.split('#', 1)[0]

        # Find query
        if '?' in s:
            query = s.split('?', 1)[1]
            s = s.split('?', 1)[0]

        # Remaining is path
        path = s

        return scheme, netloc, path, query, fragment

    # Parse base
    base_scheme, base_netloc, base_path, base_query, base_fragment = parse_url(base)

    # Parse url
    url_scheme, url_netloc, url_path, url_query, url_fragment = parse_url(url)

    # RFC 3986 Section 5.2.2: If the reference has a scheme, use it entirely
    if url_scheme is not None:
        # Reconstruct the url
        result = url_scheme + ':'
        if url_netloc is not None:
            result += '//' + url_netloc
        result += url_path
        if url_query is not None:
            result += '?' + url_query
        if url_fragment is not None:
            result += '#' + url_fragment
        return result

    # Section 5.2.3: If the reference has no scheme but has netloc (starts with //)
    if url_netloc is not None:
        # Use base scheme, url netloc, url path, url query, url fragment
        result = ''
        if base_scheme is not None:
            result += base_scheme + ':'
        result += '//' + url_netloc
        result += url_path
        if url_query is not None:
            result += '?' + url_query
        if url_fragment is not None:
            result += '#' + url_fragment
        return result

    # Section 5.2.4: If the reference has no scheme and no netloc
    # Merge base and reference

    # If url_path is empty:
    if url_path == '':
        # Use base path
        merged_path = base_path
        # If url_query is present, use it; else use base_query
        merged_query = url_query if url_query is not None else base_query
    else:
        if url_path.startswith('/'):
            # Absolute path: replace base path
            merged_path = url_path
            merged_query = url_query if url_query is not None else None
        else:
            # Relative path: merge with base path
            # Remove the last segment from base_path
            if base_path.endswith('/'):
                base_dir = base_path
            else:
                # Find last '/'
                last_slash = base_path.rfind('/')
                if last_slash == -1:
                    base_dir = ''
                else:
                    base_dir = base_path[:last_slash + 1]
            merged_path = base_dir + url_path
            merged_query = url_query if url_query is not None else None

    # Remove dot segments from merged_path
    def remove_dot_segments(path):
        # RFC 3986 Section 5.2.4
        output = []
        # Split path by '/'
        # But we need to handle leading '/'
        # Let's use the algorithm from RFC
        input_buf = path
        while input_buf:
            if input_buf.startswith('../'):
                input_buf = input_buf[3:]
                if output:
                    output.pop()
            elif input_buf.startswith('./'):
                input_buf = input_buf[2:]
            elif input_buf.startswith('/./'):
                input_buf = '/' + input_buf[3:]
            elif input_buf == '/.':
                input_buf = '/'
            elif input_buf.startswith('/../'):
                input_buf = '/' + input_buf[4:]
                if output:
                    output.pop()
            elif input_buf == '/..':
                input_buf = '/'
                if output:
                    output.pop()
            elif input_buf in ('.', '..'):
                input_buf = ''
            else:
                # Move the first path segment (including initial "/" if any)
                # to the end of the output buffer
                if input_buf.startswith('/'):
                    next_slash = input_buf.find('/', 1)
                    if next_slash == -1:
                        segment = input_buf
                        input_buf = ''
                    else:
                        segment = input_buf[:next_slash]
                        input_buf = input_buf[next_slash:]
                else:
                    next_slash = input_buf.find('/')
                    if next_slash == -1:
                        segment = input_buf
                        input_buf = ''
                    else:
                        segment = input_buf[:next_slash]
                        input_buf = input_buf[next_slash:]
                output.append(segment)
        return ''.join(output)

    merged_path = remove_dot_segments(merged_path)

    # Build result
    result = ''
    if base_scheme is not None:
        result += base_scheme + ':'
    if base_netloc is not None:
        result += '//' + base_netloc
    result += merged_path
    if merged_query is not None:
        result += '?' + merged_query
    if url_fragment is not None:
        result += '#' + url_fragment

    return result
