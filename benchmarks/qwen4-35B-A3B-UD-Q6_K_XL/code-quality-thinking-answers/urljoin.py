def urljoin_(base, url):
    """Resolve *url* against *base* following RFC 3986 section 5.

    A dependency-free re-implementation of ``urllib.parse.urljoin``.

    >>> urljoin_('http://a/b/c/d;p?q', 'g')
    'http://a/b/c/g'
    >>> urljoin_('http://a/b/c/', '../d')
    'http://a/b/d'
    >>> urljoin_('http://a/b/c/', '//other/x')
    'http://other/x'
    >>> urljoin_('http://a/b/c#f', '')
    'http://a/b/c'
    >>> urljoin_('http://a/b/c', '?q')
    'http://a/b/c?q'
    >>> urljoin_('http://a/b/c', '#f')
    'http://a/b/c#f'
    """

    # Characters permitted in a scheme (RFC 3986, section 3.1).
    _SCHEME_FIRST = frozenset("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ")
    _SCHEME_REST = _SCHEME_FIRST | frozenset("0123456789+-.")

    def _split(uri):
        """Split *uri* into (scheme, authority, path, query, fragment).

        Absent components are ``None`` while present-but-empty ones are
        ``''``; keeping that distinction is what lets ``?``, ``#`` and
        ``//`` references round-trip correctly.
        """
        scheme = authority = query = fragment = None

        # 3.5  fragment -- everything after the first '#'
        i = uri.find('#')
        if i >= 0:
            fragment, uri = uri[i + 1:], uri[:i]

        # 3.4  query -- everything after the first '?'
        i = uri.find('?')
        if i >= 0:
            query, uri = uri[i + 1:], uri[:i]

        # 3.1  scheme -- ALPHA *( ALPHA / DIGIT / "+" / "-" / "." ) ":"
        i = uri.find(':')
        if i > 0:
            head = uri[:i]
            if head[0] in _SCHEME_FIRST and all(c in _SCHEME_REST for c in head):
                scheme, uri = head, uri[i + 1:]

        # 3.2  authority -- "//" up to the next '/', '?' or '#'
        if uri.startswith('//'):
            end = len(uri)
            for j in range(2, end):
                if uri[j] in '/?#':
                    end = j
                    break
            authority, uri = uri[2:end], uri[end:]

        # 3.3  path -- whatever is left, possibly empty
        return scheme, authority, uri, query, fragment

    def _remove_dot_segments(path):
        """RFC 3986, section 5.2.4 -- collapse '.' and '..' segments."""
        src, out = path, ''
        while src:
            if src.startswith('../'):                    # 2/A
                src = src[3:]
            elif src.startswith('./'):                   # 2/A
                src = src[2:]
            elif src.startswith('/./'):                  # 2/B
                src = '/' + src[3:]
            elif src == '/.':                            # 2/B
                src = '/'
            elif src.startswith('/../'):                 # 2/C
                src = '/' + src[4:]
                out = out[:out.rfind('/')] if '/' in out else ''
            elif src == '/..':                           # 2/C
                src = '/'
                out = out[:out.rfind('/')] if '/' in out else ''
            elif src in ('.', '..'):                     # 2/D
                src = ''
            else:                                        # 2/E
                cut = src.find('/', 1) if src[0] == '/' else src.find('/')
                if cut < 0:
                    out, src = out + src, ''
                else:
                    out, src = out + src[:cut], src[cut:]
        return out

    def _merge(base_path, base_authority, ref_path):
        """RFC 3986, section 5.3 -- join a relative path onto the base."""
        if not base_path:
            return '/' + ref_path if base_authority is not None else ref_path
        cut = base_path.rfind('/')
        return base_path[:cut + 1] + ref_path if cut >= 0 else ref_path

    if not base:
        return url

    b_scheme, b_authority, b_path, b_query, _ = _split(base)
    r_scheme, r_authority, r_path, r_query, r_fragment = _split(url)

    if r_scheme is not None:
        # "http://other/x" -- a complete URI, the base is irrelevant.
        scheme, authority = r_scheme, r_authority
        path, query = _remove_dot_segments(r_path), r_query
    elif r_authority is not None:
        # "//host/p" -- scheme-relative, inherits the base scheme.
        scheme, authority = b_scheme, r_authority
        path, query = _remove_dot_segments(r_path), r_query
    else:
        scheme, authority = b_scheme, b_authority
        if r_path.startswith('/'):
            # "/p" -- absolute path, replaces the base path entirely.
            path, query = _remove_dot_segments(r_path), r_query
        elif not r_path:
            # "", "?q" or "#f" -- keep the base path (and its query).
            path = b_path
            query = b_query if r_query is None else r_query
        else:
            # "p", "./p", "../p" -- relative to the base directory.
            path = _remove_dot_segments(_merge(b_path, b_authority, r_path))
            query = r_query

    # 5.3  component recomposition
    out = ''
    if scheme is not None:
        out += scheme + ':'
    if authority is not None:
        out += '//' + authority
    out += path
    if query is not None:
        out += '?' + query
    if r_fragment is not None:
        out += '#' + r_fragment
    return out
