def urljoin_(base, url):
    """
    Reproduce urllib.parse.urljoin from scratch, implementing RFC 3986 reference resolution.
    """
    # Helper to parse a URL into components
    def parse_url(url):
        # Split scheme
        scheme = ''
        rest = url
        if '://' in url:
            scheme, rest = url.split('://', 1)
            scheme = scheme.lower()
        
        # Split fragment
        fragment = ''
        if '#' in rest:
            rest, fragment = rest.split('#', 1)
        
        # Split query
        query = ''
        if '?' in rest:
            rest, query = rest.split('?', 1)
        
        # Now rest is path (+ maybe authority if scheme-relative or absolute)
        # Check if it starts with //
        authority = ''
        path = rest
        if rest.startswith('//'):
            # Find the end of authority: next / or end
            idx = rest.find('/', 2)
            if idx == -1:
                authority = rest[2:]
                path = ''
            else:
                authority = rest[2:idx]
                path = rest[idx:]
        
        # Normalize path: remove dot segments
        path = remove_dot_segments(path)
        
        return scheme, authority, path, query, fragment
    
    def remove_dot_segments(path):
        """
        RFC 3986 Section 5.2.4: Remove Dot Segments
        """
        if not path:
            return path
        
        input_buf = path
        output_buf = []
        
        while input_buf:
            # A. If the input buffer begins with a prefix of "../" or "./", then remove that prefix from the input buffer; otherwise,
            if input_buf.startswith('../'):
                input_buf = input_buf[3:]
            elif input_buf.startswith('./'):
                input_buf = input_buf[2:]
            # B. If the input buffer begins with a prefix of "/./" or if the input buffer is exactly a "/." followed by a "/",
            # then replace that prefix with "/" in the input buffer; otherwise,
            elif input_buf.startswith('/./'):
                input_buf = '/' + input_buf[3:]
            elif input_buf == '/.':
                input_buf = '/'
            # C. If the input buffer begins with a prefix of "/../" or if the input buffer is exactly a "/.." followed by a "/",
            # then replace that prefix with "/" in the input buffer and remove the last segment and its preceding "/" (if any)
            # from the output buffer; otherwise,
            elif input_buf.startswith('/../'):
                input_buf = '/' + input_buf[4:]
                if output_buf:
                    output_buf.pop()
            elif input_buf == '/..':
                input_buf = '/'
                if output_buf:
                    output_buf.pop()
            # D. If the input buffer consists only of "." or "..", then remove that from the input buffer; otherwise,
            elif input_buf in ('.', '..'):
                input_buf = ''
            # E. move the first path segment in the input buffer to the end of the output buffer. That segment includes
            # everything in the input buffer from, and including, the first "/" character up to (but not including)
            # the next "/" character or the end of the input buffer.
            else:
                # Find next /
                idx = input_buf.find('/')
                if idx == -1:
                    output_buf.append(input_buf)
                    input_buf = ''
                else:
                    output_buf.append(input_buf[:idx])
                    input_buf = input_buf[idx:]
        
        return ''.join(output_buf)
    
    # Parse base and url
    base_scheme, base_authority, base_path, base_query, base_fragment = parse_url(base)
    url_scheme, url_authority, url_path, url_query, url_fragment = parse_url(url)
    
    # If url has a scheme, it's absolute
    if url_scheme:
        return f"{url_scheme}://{url_authority}{url_path}" + (f"?{url_query}" if url_query else "") + (f"#{url_fragment}" if url_fragment else "")
    
    # Determine if url is scheme-relative, absolute path, or relative
    if url.startswith('//'):
        # Scheme-relative: use base scheme
        scheme = base_scheme
        authority = url_authority
        path = url_path
        query = url_query
        fragment = url_fragment
        result = f"{scheme}://{authority}{path}" + (f"?{query}" if query else "") + (f"#{fragment}" if fragment else "")
        return result
    
    if url.startswith('/'):
        # Absolute path: use base scheme and authority
        scheme = base_scheme
        authority = base_authority
        path = url_path
        query = url_query
        fragment = url_fragment
        result = f"{scheme}://{authority}{path}" + (f"?{query}" if query else "") + (f"#{fragment}" if fragment else "")
        return result
    
    if url.startswith('?'):
        # Query-only: use base path, new query
        scheme = base_scheme
        authority = base_authority
        path = base_path
        query = url_query
        fragment = url_fragment
        result = f"{scheme}://{authority}{path}" + (f"?{query}" if query else "") + (f"#{fragment}" if fragment else "")
        return result
    
    if url.startswith('#'):
        # Fragment-only: use base path and query, new fragment
        scheme = base_scheme
        authority = base_authority
        path = base_path
        query = base_query
        fragment = url_fragment
        result = f"{scheme}://{authority}{path}" + (f"?{query}" if query else "") + (f"#{fragment}" if fragment else "")
        return result
    
    if url == '':
        # Empty: return base without fragment
        scheme = base_scheme
        authority = base_authority
        path = base_path
        query = base_query
        result = f"{scheme}://{authority}{path}" + (f"?{query}" if query else "")
        return result
    
    # Relative path: need to merge with base path
    # Remove the last segment of base path
    if base_path.endswith('/'):
        merged_path = base_path + url_path
    else:
        # Find last / in base_path
        last_slash = base_path.rfind('/')
        if last_slash == -1:
            merged_path = url_path
        else:
            merged_path = base_path[:last_slash + 1] + url_path
    
    merged_path = remove_dot_segments(merged_path)
    
    scheme = base_scheme
    authority = base_authority
    path = merged_path
    query = url_query
    fragment = url_fragment
    
    result = f"{scheme}://{authority}{path}" + (f"?{query}" if query else "") + (f"#{fragment}" if fragment else "")
    return result
