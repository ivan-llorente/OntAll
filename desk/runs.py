"""The long runs with the real model: one at a time in this server, whatever they test, because they share the key and its limits."""
import threading
import traceback

from .errors import Mistake

_starting, _now = threading.Lock(), None
_line, _serving = [], None      # those that wait for their turn, and the one that has it


def begin(make):
    """Starts in a thread what `make` returns: something with run(), `finished` and `stopped`."""
    global _now
    with _starting:
        if _now and not _now.finished:
            raise Mistake("Some tests are already running. Wait until they finish, or stop them.")
        _now = make()
        threading.Thread(target=_now.run, daemon=True).start()
        return _now


def current(kind):
    """The run of that class that is going on, or nothing."""
    return _now if isinstance(_now, kind) and not _now.finished else None


def busy():
    return bool(_now and not _now.finished)


def stop():
    if _now:
        _now.stopped = True      # what has begun finishes


# ---- In line: what starts by itself. It does not take the place of what somebody starts by hand, and one that comes meanwhile waits instead of failing

def wait(run):
    """It runs when those before it have finished, one at a time. `run`: as in begin()."""
    global _serving
    with _starting:
        _line.append(run)
        if _serving is None:
            _serving = _line.pop(0)
            threading.Thread(target=_serve, daemon=True).start()
    return run


def _serve():
    global _serving
    while _serving:
        try:
            _serving.run()
        except Exception:
            traceback.print_exc()      # the next one has its turn all the same
        with _starting:
            _serving = _line.pop(0) if _line else None


def waiting(fits):
    """The one that has its turn or waits for it, and how many are before it, or nothing."""
    with _starting:
        return next(((r, n) for n, r in enumerate([_serving, *_line]) if r and fits(r)), None)
