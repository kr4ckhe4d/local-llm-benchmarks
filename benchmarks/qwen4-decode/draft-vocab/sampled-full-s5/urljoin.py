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
        
        # Path is the rest
        path = rest

        return scheme, netloc, path, query, fragment

    base_scheme, base_netloc, base_path, base_query, base_fragment = parse_url(base)
    ref_scheme, ref_netloc, ref_path, ref_query, ref_fragment = parse_url(url)

    # RFC 3986 Section 5.2.2: If the reference URI has a scheme, remove base's scheme, authority, path, query
    if ref_scheme is not None:
        # Absolute URL with scheme
        # Merge: use ref's scheme, netloc, path, query, fragment
        scheme = ref_scheme
        netloc = ref_netloc
        path = ref_path
        query = ref_query
        fragment = ref_fragment
    else:
        # No scheme in reference
        # 5.2.3: If the reference URI has an authority component
        if ref_netloc is not None:
            # Use ref's netloc, path, query; base's scheme
            scheme = base_scheme
            netloc = ref_netloc
            path = ref_path
            query = ref_query
            fragment = ref_fragment
        else:
            # 5.2.4: No scheme, no authority
            scheme = base_scheme
            netloc = base_netloc
            
            # 5.2.4.1: If the reference path is empty
            if ref_path == '':
                # 5.2.4.1: Use base path
                path = base_path
                # 5.2.4.1: If reference query is present, use it; else use base query
                if ref_query is not None:
                    query = ref_query
                else:
                    query = base_query
                fragment = ref_fragment
            else:
                # 5.2.4.2: If the reference path begins with '/'
                if ref_path.startswith('/'):
                    # 5.2.4.2: Use reference path, query
                    path = ref_path
                    query = ref_query
                    fragment = ref_fragment
                else:
                    # 5.2.4.3: Merge base path and reference path
                    # Remove last segment of base path, append reference path
                    if base_path:
                        # Find last '/'
                        last_slash = base_path.rfind('/')
                        if last_slash != -1:
                            merged_path = base_path[:last_slash+1] + ref_path
                        else:
                            merged_path = ref_path
                    else:
                        merged_path = ref_path
                    
                    # Remove dot segments
                    path = remove_dot_segments(merged_path)
                    query = ref_query
                    fragment = ref_fragment

    # Remove dot segments from path if we haven't already
    # Actually, dot segments should be removed in all cases per RFC
    # But careful: for absolute paths and netloc paths, we should also normalize
    if path:
        path = remove_dot_segments(path)

    # Reconstruct URL
    result = ''
    if scheme is not None:
        result += scheme + ':'
    if netloc is not None:
        result += '//' + netloc
    result += path
    if query is not None:
        result += '?' + query
    if fragment is not None:
        result += '#' + fragment

    return result


def remove_dot_segments(path):
    """
    Remove dot segments from a URL path per RFC 3986 Section 5.2.4.
    """
    if not path:
        return path
    
    # Split path into segments, preserving leading and trailing slashes
    # We'll process the path character by character using the RFC algorithm
    
    input_buf = path
    output_buf = []
    
    while input_buf:
        # A. If the input buffer begins with a prefix of "../" or "./", then remove that prefix from the input buffer; otherwise,
        if input_buf.startswith('../'):
            input_buf = input_buf[3:]
        elif input_buf.startswith('./'):
            input_buf = input_buf[2:]
        # B. If the input buffer begins with a prefix of "/./" or if the input buffer is exactly a "/." , then, as in
        #    the above case, remove that prefix from the input buffer; otherwise,
        elif input_buf.startswith('/./'):
            input_buf = '/' + input_buf[3:]
        elif input_buf == '/.':
            input_buf = '/'
        # C. If the input buffer begins with a prefix of "/../" or if the input buffer is exactly a "/.." , then, as in
        #    the above case, remove that prefix from the input buffer and remove the last segment and its preceding "/"
        #    (if any) from the output buffer.  If there is no prefix to remove,
        elif input_buf.startswith('/../'):
            input_buf = '/' + input_buf[4:]
            # Remove last segment from output
            if output_buf:
                # Find last '/' in output_buf
                last_slash = -1
                for i in range(len(output_buf)-1, -1, -1):
                    if output_buf[i] == '/':
                        last_slash = i
                        break
                if last_slash != -1:
                    output_buf = output_buf[:last_slash]
                else:
                    output_buf = []
        elif input_buf == '/..':
            input_buf = '/'
            if output_buf:
                last_slash = -1
                for i in range(len(output_buf)-1, -1, -1):
                    if output_buf[i] == '/':
                        last_slash = i
                        break
                if last_slash != -1:
                    output_buf = output_buf[:last_slash]
                else:
                    output_buf = []
        # D. If the input buffer consists only of "." or "..", then remove that from the input buffer; otherwise,
        elif input_buf in ('.', '..'):
            input_buf = ''
        # E. move the first path segment in the input buffer to the end of the output buffer, including the initial "/"
        #    character (if any) and any subsequent characters up to, but not including, the next "/" character or the end
        #    of the input buffer.  If the segment moved is an absolute path, the output buffer must be empty first.
        else:
            # Find next '/' or end
            next_slash = input_buf.find('/')
            if next_slash == -1:
                segment = input_buf
                input_buf = ''
            else:
                segment = input_buf[:next_slash+1]
                input_buf = input_buf[next_slash+1:]
            
            # Check if segment is absolute (starts with /)
            if segment.startswith('/'):
                output_buf = []
            output_buf.append(segment)
    
    return ''.join(output_buf)
