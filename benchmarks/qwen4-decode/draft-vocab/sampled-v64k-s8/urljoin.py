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
        
        # Now rest is authority/path
        # Check for scheme-relative (starts with //)
        if rest.startswith('//'):
            # Authority and path
            # Find end of authority
            if '/' in rest[2:]:
                # There's a path
                # Find the first / after the //
                idx = rest.find('/', 2)
                if idx != -1:
                    authority = rest[2:idx]
                    path = rest[idx:]
                else:
                    authority = rest[2:]
                    path = ''
            else:
                authority = rest[2:]
                path = ''
        elif scheme:
            # Absolute URL with scheme, no //
            # e.g., mailto:user@example.com
            # The rest is the path (or opaque part)
            path = rest
            authority = ''
        else:
            # Relative URL
            if rest.startswith('/'):
                path = rest
                authority = ''
            else:
                path = rest
                authority = ''
        
        return {
            'scheme': scheme,
            'authority': authority,
            'path': path,
            'query': query,
            'fragment': fragment
        }
    
    # Helper to remove dot segments from a path (RFC 3986 Section 5.2.4)
    def remove_dot_segments(path):
        output = []
        segments = path.split('/')
        # The last element might be empty if path ends with /
        # We process all segments
        for segment in segments:
            if segment == '.':
                pass
            elif segment == '..':
                if output and output[-1] != '':
                    output.pop()
                # If output is empty or last is '', we can't go up further
                # Actually, if output is empty, we just ignore
            else:
                output.append(segment)
        
        # Reconstruct path
        # If original path started with /, we need to handle it properly
        # The standard algorithm:
        # input buffer is the path
        # output buffer is empty
        # While input buffer not empty:
        #   if input starts with ../ or ./
        #     remove that prefix
        #   elif input starts with /../ or /./
        #     remove that prefix, and if output doesn't end with /, remove last segment
        #   elif input is /.. or /.
        #     remove it, and if output doesn't end with /, remove last segment
        #   elif input starts with /../ or /./
        #     ...
        
        # Let me implement the exact RFC algorithm
        def rfc3986_remove_dot_segments(path):
            output = []
            # Work on a copy
            s = path
            while s:
                if s.startswith('../'):
                    s = s[3:]
                elif s.startswith('./'):
                    s = s[2:]
                elif s.startswith('/../'):
                    s = s[4:]
                    if output:
                        output.pop()
                elif s.startswith('/./'):
                    s = s[3:]
                elif s == '/..':
                    s = ''
                    if output:
                        output.pop()
                elif s == '/.':
                    s = ''
                else:
                    # Move the first path segment (including initial "/" if any) to output
                    if s.startswith('/'):
                        # Find next / or end
                        next_slash = s.find('/', 1)
                        if next_slash == -1:
                            output.append(s)
                            s = ''
                        else:
                            output.append(s[:next_slash])
                            s = s[next_slash:]
                    else:
                        # No leading /, so this is the rest
                        output.append(s)
                        s = ''
            
            return ''.join(output)
        
        return rfc3986_remove_dot_segments(path)
    
    # Parse base and url
    base_parsed = parse_url(base)
    url_parsed = parse_url(url)
    
    # RFC 3986 Section 5.3
    if url_parsed['scheme']:
        # Absolute URL
        # Remove dot segments from path
        path = remove_dot_segments(url_parsed['path'])
        result = url_parsed['scheme'] + '://' + url_parsed['authority'] + path
        if url_parsed['query']:
            result += '?' + url_parsed['query']
        if url_parsed['fragment']:
            result += '#' + url_parsed['fragment']
        return result
    
    if url_parsed['authority']:
        # Scheme-relative or absolute path with authority
        # T = R.scheme, R.authority, R.path, R.query
        # Remove dot segments from R.path
        path = remove_dot_segments(url_parsed['path'])
        scheme = base_parsed['scheme']
        result = ''
        if scheme:
            result = scheme + '://'
        result += url_parsed['authority'] + path
        if url_parsed['query']:
            result += '?' + url_parsed['query']
        elif base_parsed['query'] and not url_parsed['path']:
            # Actually, per RFC: if R.query is defined, use it. Else if R.path is empty, use B.query
            # Wait, let me re-read RFC 3986 Section 5.3
            # If R has authority:
            #   T.scheme = R.scheme
            #   T.authority = R.authority
            #   T.path = remove_dot_segments(R.path)
            #   T.query = R.query
            # So query is always R.query
            pass
        if url_parsed['fragment']:
            result += '#' + url_parsed['fragment']
        return result
    
    if not url_parsed['path']:
        # Relative reference with no path
        # T.path = B.path
        # T.query = R.query (if R.query is defined), else B.query
        path = base_parsed['path']
        query = url_parsed['query'] if url_parsed['query'] else base_parsed['query']
        fragment = url_parsed['fragment']
        
        result = ''
        if base_parsed['scheme']:
            result = base_parsed['scheme'] + '://' + base_parsed['authority']
        result += path
        if query:
            result += '?' + query
        if fragment:
            result += '#' + fragment
        return result
    
    # R.path is non-empty
    if url_parsed['path'].startswith('/'):
        # Absolute path
        path = remove_dot_segments(url_parsed['path'])
        query = url_parsed['query']
        fragment = url_parsed['fragment']
        
        result = ''
        if base_parsed['scheme']:
            result = base_parsed['scheme'] + '://' + base_parsed['authority']
        result += path
        if query:
            result += '?' + query
        if fragment:
            result += '#' + fragment
        return result
    
    # Merge paths
    # If B has authority and B.path is empty:
    #   T.path = '/' + R.path
    # Else:
    #   T.path = dir(B.path) + R.path
    # Then remove dot segments
    
    b_path = base_parsed['path']
    r_path = url_parsed['path']
    
    if base_parsed['authority'] and not b_path:
        merged = '/' + r_path
    else:
        # dir(B.path) is B.path with the last segment removed
        # If B.path ends with /, dir is B.path without the trailing /
        # Else, dir is B.path up to and including the last /
        if b_path.endswith('/'):
            dir_b = b_path[:-1]
        else:
            last_slash = b_path.rfind('/')
            if last_slash == -1:
                dir_b = ''
            else:
                dir_b = b_path[:last_slash]
        merged = dir_b + '/' + r_path
    
    path = remove_dot_segments(merged)
    query = url_parsed['query']
    fragment = url_parsed['fragment']
    
    result = ''
    if base_parsed['scheme']:
        result = base_parsed['scheme'] + '://' + base_parsed['authority']
    result += path
    if query:
        result += '?' + query
    if fragment:
        result += '#' + fragment
    return result
