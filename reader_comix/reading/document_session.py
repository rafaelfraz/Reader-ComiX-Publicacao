"""Session state is owned by one Reader on the Qt thread."""
import os


class Sessions:
    def __init__(self):
        self.last = 0
        self.active = self.pending = None
        self.paused = False

    def begin(self):
        if self.pending is not None:
            raise RuntimeError("busy")
        if self.last >= 2**64 - 1:
            raise RuntimeError("generation overflow")
        self.last += 1
        self.pending = self.last
        return self.last

    def commit(self, token):
        if self.pending is None or token != self.pending:
            return False
        self.active, self.pending, self.paused = token, None, False
        return True

    def abort(self, token):
        if self.pending is None or token != self.pending:
            return False
        self.pending = None
        return True

    def pause(self, value):
        self.paused = value

    def current(self, token):
        return self.active is not None and self.active == token

    def runnable(self, token):
        return self.current(token) and not self.paused and self.pending is None

    def close(self):
        self.active = self.pending = None
        self.paused = False


def create():
    if os.environ.get('CMX_SESSION_BACKEND') == 'rust':
        try:
            import _cmx_sessions as native
            if native.API == 1:
                return native.Sessions(), 'rust'
        except (ImportError, OSError, AttributeError, RuntimeError):
            pass
        return Sessions(), 'python-fallback'
    return Sessions(), 'python'
