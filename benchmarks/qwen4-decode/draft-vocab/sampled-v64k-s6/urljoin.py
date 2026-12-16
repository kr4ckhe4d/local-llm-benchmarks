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
        if url.startswith('http://') or url.startswith('https://') or url.startswith('ftp://') or url.startswith('file://'):
            # Handle common schemes explicitly for simplicity, but let's do it more generally
            pass
        
        # General parsing
        # Fragment
        if '#' in url:
            url, fragment = url.split('#', 1)
        
        # Query
        if '?' in url:
            # Find the first '?' that is not part of the path before netloc? 
            # Actually, query comes after path. But if no path, it's right after netloc.
            # We need to be careful. Let's split on '?' but only the first one that's after the path part.
            # Simpler: split on '?' once, but we need to know where the path ends.
            # For now, let's assume standard structure.
            # Actually, if there's a netloc, the path starts after the first '/' after netloc.
            # Let's do a more robust split.
            q_idx = url.find('?')
            if q_idx != -1:
                url, query = url[:q_idx], url[q_idx+1:]
        
        # Scheme
        if ':' in url:
            # Find the first ':' that is before any '/'
            colon_idx = url.find(':')
            slash_idx = url.find('/')
            if slash_idx == -1 or colon_idx < slash_idx:
                scheme = url[:colon_idx].lower()
                url = url[colon_idx+1:]
        
        # Netloc
        if url.startswith('//'):
            url = url[2:]
            # Find the end of netloc (first '/' or end)
            slash_idx = url.find('/')
            if slash_idx != -1:
                netloc = url[:slash_idx]
                path = url[slash_idx:]
            else:
                netloc = url
                path = ''
        else:
            netloc = None
            path = url
        
        return scheme, netloc, path, query, fragment
    
    # Remove dot segments from a path per RFC 3986 section 5.2.4
    def remove_dot_segments(path):
        if not path:
            return path
        
        input_list = path.split('/')
        output_list = []
        
        # Process input
        while input_list:
            segment = input_list.pop(0)
            
            if segment == '.':
                # Remove the dot segment
                continue
            elif segment == '..':
                # Remove the last segment from output if it exists
                if output_list:
                    output_list.pop()
            else:
                output_list.append(segment)
        
        # Reconstruct
        result = '/'.join(output_list)
        
        # Preserve leading slash if original had one
        if path.startswith('/'):
            if result:
                result = '/' + result
            else:
                result = '/'
        
        # Preserve trailing slash if original had one and we removed segments
        # Actually, the algorithm above handles it naturally if we're careful.
        # Let's check: if path ends with '/', the last element in split is ''
        # If we pop '' it's not '.' or '..', so it gets appended.
        # So "a/b/" -> ['a','b',''] -> output ['a','b',''] -> 'a/b/'
        # "a/b/.." -> ['a','b','..'] -> pop '..' removes 'b' -> ['a'] -> 'a'
        # "a/b/./" -> ['a','b','.',''] -> pop '.' skip, pop '' append -> ['a','b',''] -> 'a/b/'
        
        return result
    
    # Parse base and url
    base_scheme, base_netloc, base_path, base_query, base_fragment = parse_url(base)
    url_scheme, url_netloc, url_path, url_query, url_fragment = parse_url(url)
    
    # If url has a scheme, it's an absolute URL
    if url_scheme is not None:
        # Replace base entirely
        # Reconstruct url
        result = ''
        if url_scheme:
            result += url_scheme + ':'
        if url_netloc is not None:
            result += '//' + url_netloc
        if url_path:
            result += url_path
        if url_query is not None:
            result += '?' + url_query
        if url_fragment is not None:
            result += '#' + url_fragment
        return result
    
    # If url is empty, return base without fragment
    if url == '':
        result = ''
        if base_scheme:
            result += base_scheme + ':'
        if base_netloc is not None:
            result += '//' + base_netloc
        if base_path:
            result += base_path
        if base_query is not None:
            result += '?' + base_query
        # No fragment
        return result
    
    # If url starts with '//', it's scheme-relative
    if url.startswith('//'):
        result = ''
        if base_scheme:
            result += base_scheme + ':'
        # url_netloc and url_path are already parsed
        if url_netloc is not None:
            result += '//' + url_netloc
        if url_path:
            result += url_path
        if url_query is not None:
            result += '?' + url_query
        if url_fragment is not None:
            result += '#' + url_fragment
        return result
    
    # If url starts with '/', it's an absolute path
    if url.startswith('/'):
        result = ''
        if base_scheme:
            result += base_scheme + ':'
        if base_netloc is not None:
            result += '//' + base_netloc
        # Normalize the path
        normalized_path = remove_dot_segments(url_path)
        result += normalized_path
        if url_query is not None:
            result += '?' + url_query
        if url_fragment is not None:
            result += '#' + url_fragment
        return result
    
    # If url starts with '?' or '#', it's a query or fragment reference
    if url.startswith('?'):
        result = ''
        if base_scheme:
            result += base_scheme + ':'
        if base_netloc is not None:
            result += '//' + base_netloc
        if base_path:
            result += base_path
        if url_query is not None:
            result += '?' + url_query
        if url_fragment is not None:
            result += '#' + url_fragment
        return result
    
    if url.startswith('#'):
        result = ''
        if base_scheme:
            result += base_scheme + ':'
        if base_netloc is not None:
            result += '//' + base_netloc
        if base_path:
            result += base_path
        if base_query is not None:
            result += '?' + base_query
        if url_fragment is not None:
            result += '#' + url_fragment
        return result
    
    # Relative path reference
    # Remove last segment from base path and append url path
    if base_path:
        # Find the last '/'
        last_slash = base_path.rfind('/')
        if last_slash != -1:
            base_dir = base_path[:last_slash+1]
        else:
            base_dir = ''
    else:
        base_dir = ''
    
    # Combine base_dir and url_path
    combined_path = base_dir + url_path
    
    # Normalize the combined path
    normalized_path = remove_dot_segments(combined_path)
    
    result = ''
    if base_scheme:
        result += base_scheme + ':'
    if base_netloc is not None:
        result += '//' + base_netloc
    result += normalized_path
    if url_query is not None:
        result += '?' + url_query
    if url_fragment is not None:
        result += '#' + url_fragment
    
    return result
