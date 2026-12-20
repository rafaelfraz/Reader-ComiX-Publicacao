"""Select a single page from the current viewport on every dispatch."""
import os


def python_next(first, last, count, blocked, prefetch):
    if not 0 <= first <= last < count:
        return None
    excluded = set(blocked)
    for page in range(first, last + 1):
        if page not in excluded:
            return page
    if prefetch:
        for page in (last + 1, first - 1):
            if 0 <= page < count and page not in excluded:
                return page
    return None


def planner():
    if os.environ.get('CMX_SESSION_BACKEND') == 'rust':
        try:
            import _cmx_sessions as native
            if native.API == 1:
                return native.next_page
        except (ImportError, OSError, AttributeError, RuntimeError):
            pass
    return python_next
