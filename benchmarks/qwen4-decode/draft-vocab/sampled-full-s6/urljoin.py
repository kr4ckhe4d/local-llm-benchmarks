def urljoin_(base, url):
    """
    Reproduce urllib.parse.urljoin from scratch, implementing RFC 3986 reference resolution.
    
    Args:
        base: The base URL string.
        url: The reference URL string.
    
    Returns:
        The resolved URL string.
    """
    # Parse a URL into components: scheme, netloc, path, query, fragment
    def parse_url(url):
        scheme = None
        netloc = None
        path = None
        query = None
        fragment = None
        
        # Check for scheme
        if url.startswith('http://') or url.startswith('https://') or url.startswith('ftp://') or url.startswith('mailto:') or url.startswith('file://'):
            # Find the scheme
            colon_pos = url.find(':')
            if colon_pos != -1:
                scheme = url[:colon_pos].lower()
                rest = url[colon_pos+1:]
                
                # Check for netloc
                if rest.startswith('//'):
                    rest = rest[2:]
                    # Find the end of netloc
                    slash_pos = rest.find('/')
                    if slash_pos == -1:
                        if '?' in rest:
                            q_pos = rest.find('?')
                            netloc = rest[:q_pos]
                            rest = rest[q_pos:]
                        elif '#' in rest:
                            f_pos = rest.find('#')
                            netloc = rest[:f_pos]
                            rest = rest[f_pos:]
                        else:
                            netloc = rest
                            rest = ''
                    else:
                        netloc = rest[:slash_pos]
                        rest = rest[slash_pos:]
                else:
                    netloc = None
            else:
                rest = url
        else:
            # No scheme, so it's a relative reference or has a scheme that doesn't match common ones
            # Actually, we should handle any scheme. Let's be more general.
            colon_pos = url.find(':')
            if colon_pos != -1:
                # Check if it's a valid scheme (alphanumeric, +, -, .)
                potential_scheme = url[:colon_pos]
                if potential_scheme and all(c.isalnum() or c in '+-.' for c in potential_scheme):
                    scheme = potential_scheme.lower()
                    rest = url[colon_pos+1:]
                    if rest.startswith('//'):
                        rest = rest[2:]
                        slash_pos = rest.find('/')
                        if slash_pos == -1:
                            if '?' in rest:
                                q_pos = rest.find('?')
                                netloc = rest[:q_pos]
                                rest = rest[q_pos:]
                            elif '#' in rest:
                                f_pos = rest.find('#')
                                netloc = rest[:f_pos]
                                rest = rest[f_pos:]
                            else:
                                netloc = rest
                                rest = ''
                        else:
                            netloc = rest[:slash_pos]
                            rest = rest[slash_pos:]
                    else:
                        netloc = None
                else:
                    rest = url
            else:
                rest = url
        
        # Now parse rest into path, query, fragment
        # Fragment
        if '#' in rest:
            frag_pos = rest.find('#')
            fragment = rest[frag_pos+1:]
            rest = rest[:frag_pos]
        
        # Query
        if '?' in rest:
            q_pos = rest.find('?')
            query = rest[q_pos+1:]
            rest = rest[:q_pos]
        
        # Path
        path = rest
        
        return scheme, netloc, path, query, fragment
    
    # Merge base and relative paths
    def merge_paths(base_path, rel_path):
        # If base has netloc and empty path, use '/'
        # Otherwise, use the directory of base_path
        if '/' in base_path:
            # Get everything up to and including the last slash
            last_slash = base_path.rfind('/')
            base_dir = base_path[:last_slash+1]
        else:
            base_dir = ''
        
        return base_dir + rel_path
    
    # Remove dot segments from a path
    def remove_dot_segments(path):
        # RFC 3986 5.2.4
        output = []
        input_list = path.split('/')
        
        for segment in input_list:
            if segment == '.':
                continue
            elif segment == '..':
                if output:
                    output.pop()
            else:
                output.append(segment)
        
        # Reconstruct path
        result = '/'.join(output)
        
        # Preserve leading slash if original had one
        if path.startswith('/'):
            if result:
                result = '/' + result
            else:
                result = '/'
        
        # Preserve trailing slash if original had one and result is not empty
        if path.endswith('/') and not path.endswith('//'):
            if result and not result.endswith('/'):
                result += '/'
        
        return result
    
    # Parse base and url
    base_scheme, base_netloc, base_path, base_query, base_fragment = parse_url(base)
    url_scheme, url_netloc, url_path, url_query, url_fragment = parse_url(url)
    
    # Case 1: url has a scheme
    if url_scheme is not None:
        # Use url's components
        scheme = url_scheme
        netloc = url_netloc
        path = url_path
        query = url_query
        fragment = url_fragment
    else:
        # url has no scheme
        if url_netloc is not None:
            # Scheme-relative reference: //host/path
            scheme = base_scheme
            netloc = url_netloc
            path = url_path
            query = url_query
            fragment = url_fragment
        else:
            # Relative reference
            scheme = base_scheme
            
            if url_path is None or url_path == '':
                # Empty path: use base path
                path = base_path
                if url_query is not None:
                    query = url_query
                else:
                    query = base_query
                if url_fragment is not None:
                    fragment = url_fragment
                else:
                    fragment = None  # Empty string means clear fragment
            elif url_path.startswith('/'):
                # Absolute path
                netloc = base_netloc
                path = url_path
                query = url_query
                fragment = url_fragment
            else:
                # Relative path
                netloc = base_netloc
                # Merge paths
                if base_netloc is not None and (base_path is None or base_path == ''):
                    merged_path = '/' + url_path
                else:
                    merged_path = merge_paths(base_path if base_path else '', url_path)
                path = remove_dot_segments(merged_path)
                query = url_query
                fragment = url_fragment
    
    # Build the result
    result = ''
    if scheme:
        result += scheme + ':'
    if netloc:
        result += '//' + netloc
    result += path
    if query is not None:
        result += '?' + query
    if fragment is not None:
        result += '#' + fragment
    
    return result
