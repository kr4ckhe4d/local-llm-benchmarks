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
    # Use base scheme and base netloc

    # Determine the path
    if url_path.startswith('/'):
        # Absolute path
        merged_path = url_path
    elif url_path == '':
        # Empty path
        merged_path = base_path
        # If base path is empty, we need to handle query/fragment
        # But actually, if url_path is empty, we use base path
        # And if base query is present and url query is not, we keep base query?
        # RFC 3986: If the reference path is empty, use the base path
        # And for query: if reference query is present, use it; else use base query
        # Let's handle this in the merge logic below
    else:
        # Relative path: merge with base path
        # RFC 3986 Section 5.2.4:
        # If the reference path begins with a slash character, then the result
        # path is equal to the reference path.
        # Otherwise, the result path is constructed from the base path (if any)
        # by removing any last path segment and appending the reference path.
        if base_path:
            # Remove last segment
            if base_path.endswith('/'):
                # Find the last '/' before the end
                # Actually, if it ends with '/', we remove everything after the second-to-last '/'
                # But wait: "removing any last path segment" means:
                # If base path is "/a/b/", last segment is "b", so result is "/a/"
                # If base path is "/a/b", last segment is "b", so result is "/a/"
                # Let's find the last '/'
                last_slash = base_path.rfind('/')
                if last_slash != -1:
                    merged_path = base_path[:last_slash+1] + url_path
                else:
                    merged_path = url_path
            else:
                last_slash = base_path.rfind('/')
                if last_slash != -1:
                    merged_path = base_path[:last_slash+1] + url_path
                else:
                    merged_path = url_path
        else:
            merged_path = url_path

    # Now handle query
    if url_query is not None:
        merged_query = url_query
    else:
        merged_query = base_query

    # Now handle fragment
    if url_fragment is not None:
        merged_fragment = url_fragment
    else:
        merged_fragment = base_fragment

    # Now normalize the path (remove . and ..)
    # RFC 3986 Section 5.2.4: The path is then normalized
    def normalize_path(path):
        if not path:
            return path
        # Split into segments
        segments = path.split('/')
        # First segment is empty if path starts with /
        # We'll process the segments
        # Actually, let's use a stack-based approach
        result = []
        for seg in segments:
            if seg == '.':
                continue
            elif seg == '..':
                if result and result[-1] != '':
                    # Pop last segment
                    result.pop()
                # If result is empty or last is '' (root), we keep the .. 
                # Actually, per RFC, leading .. in absolute paths are removed
                # But for relative paths, they stay
                # For simplicity, if we can pop, we pop; otherwise, if path is absolute, remove
                if not result or result[-1] == '':
                    # If we're at root, remove the .. (for absolute paths)
                    # But if path is relative, leading .. should stay
                    # Let's check: if original path starts with '/', it's absolute
                    pass
            else:
                result.append(seg)
        
        # Reconstruct
        normalized = '/'.join(result)
        
        # If original path started with '/', ensure result starts with /
        if path.startswith('/') and not normalized.startswith('/'):
            normalized = '/' + normalized
        
        # If original path ended with '/' and the last segment was not '.' or '..', 
        # we should preserve the trailing slash
        # Actually, let's be more careful
        return normalized

    # Let me rewrite normalize_path more carefully
    def normalize_path(path):
        if not path:
            return path
        
        # Determine if absolute
        is_absolute = path.startswith('/')
        
        # Split into segments
        segments = path.split('/')
        
        # Process segments
        result = []
        for seg in segments:
            if seg == '.':
                continue
            elif seg == '..':
                if result and result[-1] != '':
                    result.pop()
                elif is_absolute:
                    # At root, remove the ..
                    pass
                else:
                    # Relative path, keep the ..
                    result.append('..')
            else:
                result.append(seg)
        
        # Reconstruct
        normalized = '/'.join(result)
        
        # Ensure leading slash for absolute paths
        if is_absolute and not normalized.startswith('/'):
            normalized = '/' + normalized
        
        # Handle trailing slash
        # If the original path ended with a slash and the last processed segment
        # was not '.' or '..', we should add a trailing slash
        # Actually, if the last segment in the original was '.' or '..', the result
        # may or may not end with '/'
        # Let's check: if the original path ends with '/' and the last non-empty
        # segment in result is not empty, add '/'
        if path.endswith('/') and path != '/':
            # If result doesn't end with '/' and result is not empty
            if result and not normalized.endswith('/'):
                normalized += '/'
        
        # Special case: if normalized is empty and path was absolute, return '/'
        if is_absolute and normalized == '':
            normalized = '/'
        
        return normalized

    merged_path = normalize_path(merged_path)

    # Now construct the result
    result = ''
    if base_scheme is not None:
        result += base_scheme + ':'
    if base_netloc is not None:
        result += '//' + base_netloc
    result += merged_path
    if merged_query is not None:
        result += '?' + merged_query
    if merged_fragment is not None:
        result += '#' + merged_fragment

    return result
