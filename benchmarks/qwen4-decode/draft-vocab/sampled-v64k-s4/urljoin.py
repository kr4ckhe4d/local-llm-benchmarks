def urljoin_(base, url):
    """
    Reproduce urllib.parse.urljoin behavior from scratch, implementing
    RFC 3986 reference resolution.
    """
    if not url:
        # Empty reference: return base without its fragment
        if '#' in base:
            return base.split('#', 1)[0]
        return base

    # Parse base into components
    base_scheme = ''
    base_netloc = ''
    base_path = ''
    base_query = ''
    base_fragment = ''

    # Extract scheme
    if '://' in base:
        idx = base.index('://')
        base_scheme = base[:idx].lower()
        rest = base[idx + 3:]
    else:
        rest = base

    # Extract netloc
    if rest.startswith('//'):
        rest = rest[2:]
        if '/' in rest:
            idx = rest.index('/')
            base_netloc = rest[:idx]
            rest = rest[idx:]
        elif '?' in rest:
            idx = rest.index('?')
            base_netloc = rest[:idx]
            rest = rest[idx:]
        elif '#' in rest:
            idx = rest.index('#')
            base_netloc = rest[:idx]
            rest = rest[idx:]
        else:
            base_netloc = rest
            rest = ''
    else:
        base_netloc = ''

    # Extract path, query, fragment from rest
    # Fragment comes first in parsing order but is last in string
    if '#' in rest:
        idx = rest.index('#')
        base_fragment = rest[idx + 1:]
        rest = rest[:idx]
    else:
        base_fragment = ''

    if '?' in rest:
        idx = rest.index('?')
        base_query = rest[idx + 1:]
        rest = rest[:idx]
    else:
        base_query = ''

    base_path = rest

    # Parse reference (url) into components
    ref_scheme = ''
    ref_netloc = ''
    ref_path = ''
    ref_query = ''
    ref_fragment = ''

    # Extract scheme
    if '://' in url:
        idx = url.index('://')
        ref_scheme = url[:idx].lower()
        rest = url[idx + 3:]
    else:
        rest = url

    # Extract netloc
    if rest.startswith('//'):
        rest = rest[2:]
        if '/' in rest:
            idx = rest.index('/')
            ref_netloc = rest[:idx]
            rest = rest[idx:]
        elif '?' in rest:
            idx = rest.index('?')
            ref_netloc = rest[:idx]
            rest = rest[idx:]
        elif '#' in rest:
            idx = rest.index('#')
            ref_netloc = rest[:idx]
            rest = rest[idx:]
        else:
            ref_netloc = rest
            rest = ''
    else:
        ref_netloc = ''

    # Extract path, query, fragment from rest
    if '#' in rest:
        idx = rest.index('#')
        ref_fragment = rest[idx + 1:]
        rest = rest[:idx]
    else:
        ref_fragment = ''

    if '?' in rest:
        idx = rest.index('?')
        ref_query = rest[idx + 1:]
        rest = rest[:idx]
    else:
        ref_query = ''

    ref_path = rest

    # Now apply RFC 3986 Section 5.2.2 resolution algorithm

    if ref_scheme and ref_scheme == base_scheme:
        # Same scheme: remove scheme from reference
        ref_scheme = ''

    if ref_scheme:
        # Different scheme: use reference's components
        target_scheme = ref_scheme
        target_netloc = ref_netloc
        target_path = ref_path
        target_query = ref_query
        target_fragment = ref_fragment
    else:
        target_scheme = base_scheme
        if ref_netloc:
            # Reference has netloc
            target_netloc = ref_netloc
            target_path = ref_path
            target_query = ref_query
            target_fragment = ref_fragment
        else:
            # No netloc in reference
            target_netloc = base_netloc
            if ref_path == '':
                target_path = base_path
                if ref_query != '':
                    target_query = ref_query
                else:
                    target_query = base_query
            else:
                if ref_path.startswith('/'):
                    # Absolute path
                    target_path = ref_path
                else:
                    # Merge base path with reference path
                    # Take base path up to last slash
                    if base_netloc and not base_path:
                        merged = '/' + ref_path
                    else:
                        # Remove last segment from base path
                        if base_path.endswith('/'):
                            merged = base_path + ref_path
                        else:
                            last_slash = base_path.rfind('/')
                            if last_slash == -1:
                                merged = ref_path
                            else:
                                merged = base_path[:last_slash + 1] + ref_path
                    target_path = merged
                target_query = ref_query
            target_fragment = ref_fragment

    # Normalize the path (remove dot segments)
    target_path = _remove_dot_segments(target_path)

    # Assemble the result
    result = ''
    if target_scheme:
        result += target_scheme + '://'
    else:
        # Check if we need a scheme
        # If base had a scheme, we should include it
        if base_scheme:
            result += base_scheme + '://'
    if target_netloc:
        result += target_netloc
    if target_path:
        result += target_path
    elif target_netloc:
        # If there's a netloc but no path, we might need a slash? 
        # Actually, RFC 3986 says if path is empty and netloc is present, 
        # the path is empty. But for serialization, we don't add a slash unless needed.
        # However, urllib.parse.urljoin typically doesn't add a trailing slash if path is empty.
        pass
    if target_query != '':
        result += '?' + target_query
    if target_fragment != '':
        result += '#' + target_fragment

    return result


def _remove_dot_segments(path):
    """
    Remove dot segments from a path per RFC 3986 Section 5.2.4.
    """
    if not path:
        return path

    # Split into segments
    # We need to preserve the leading slash and trailing slash if present
    leading_slash = path.startswith('/')
    trailing_slash = path.endswith('/') and len(path) > 1

    # Split by '/'
    segments = path.split('/')
    # The first element will be '' if leading slash
    if leading_slash:
        # segments[0] is ''
        input_segments = segments[1:]
    else:
        input_segments = segments

    output = []
    for seg in input_segments:
        if seg == '.':
            continue
        elif seg == '..':
            if output:
                output.pop()
            # If no segment to pop, ignore (for relative paths)
            # For absolute paths, if we try to go above root, ignore
        else:
            output.append(seg)

    if leading_slash:
        result = '/' + '/'.join(output)
    else:
        result = '/'.join(output)

    # Handle trailing slash
    # If the original path ended with a slash, and we have segments, ensure trailing slash
    # But if the last segment was '.' or '..', the trailing slash behavior is nuanced.
    # Simplified: if trailing_slash and output is not empty, add trailing slash
    # Actually, the standard algorithm handles this naturally. Let's refine.
    
    # Re-implement more carefully following the RFC algorithm
    return _remove_dot_segments_rfc(path)


def _remove_dot_segments_rfc(path):
    """
    RFC 3986 Section 5.2.4: Remove Dot Segments
    """
    if not path:
        return path

    input_buf = path
    output_buf = ''

    while input_buf:
        # A. If the input buffer begins with a prefix of "../" or "./", then remove that prefix from the input buffer; otherwise,
        if input_buf.startswith('../'):
            input_buf = input_buf[3:]
        elif input_buf.startswith('./'):
            input_buf = input_buf[2:]
        # B. If the input buffer begins with a prefix of "/./" or ends with a suffix of "/.", then replace that prefix or suffix with "/"
        elif input_buf.startswith('/./'):
            input_buf = '/' + input_buf[3:]
        elif input_buf.endswith('/.'):
            input_buf = input_buf[:-1]
        # C. If the input buffer begins with a prefix of "/../" or ends with a suffix of "/..", then replace that prefix or suffix with
        #    "/" and remove the last segment and its preceding "/" (if any) from the output buffer; if the output buffer is empty,
        #    then remove that prefix or suffix from the input buffer.
        elif input_buf.startswith('/../'):
            input_buf = '/' + input_buf[4:]
            if output_buf.endswith('/'):
                # Find the last '/' before the end
                last_slash = output_buf.rfind('/', 0, len(output_buf) - 1)
                if last_slash == -1:
                    output_buf = ''
                else:
                    output_buf = output_buf[:last_slash + 1]
            else:
                # This shouldn't happen for well-formed paths, but handle it
                pass
        elif input_buf.endswith('/..'):
            input_buf = input_buf[:-3]
            if output_buf.endswith('/'):
                last_slash = output_buf.rfind('/', 0, len(output_buf) - 1)
                if last_slash == -1:
                    output_buf = ''
                else:
                    output_buf = output_buf[:last_slash + 1]
            else:
                pass
        # D. If the input buffer consists only of "." or "..", then remove that from the input buffer.
        elif input_buf in ('.', '..'):
            input_buf = ''
        # E. Move the first path segment in the input buffer to the end of the output buffer. That is, move the characters up to,
        #    and including, the next "/" character or the end of the input buffer to the end of the output buffer.
        else:
            if '/' in input_buf:
                idx = input_buf.index('/')
                output_buf += input_buf[:idx + 1]
                input_buf = input_buf[idx + 1:]
            else:
                output_buf += input_buf
                input_buf = ''

    return output_buf
