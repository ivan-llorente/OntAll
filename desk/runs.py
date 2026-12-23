"""The long runs with the real model: one at a time in this server, whatever they test, because they share the key and its limits."""
import threading

from .errors import Mistake

_starting, _now = threading.Lock(), None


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
