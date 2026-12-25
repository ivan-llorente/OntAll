"""What can go wrong for whoever uses the console. The text is for them; the rest of the errors never reach the page."""


class Mistake(Exception):
    """Something that the person can correct. `field` says where, if it is in one."""
    status = 400

    def __init__(self, text, field=None):
        super().__init__(text)
        self.field = field


class Missing(Mistake):
    """An address names a piece that does not exist. `called` is how it names it: the page says that, and never that somebody lacks a permission."""
    def __init__(self, text, called, field=None):
        super().__init__(text, field)
        self.missing = str(called)


class NotSignedIn(Exception):
    """The web takes them to sign in."""
    status = 401


class NotAllowed(Exception):
    status = 403


class Changed(Exception):
    """Somebody else changed it meanwhile. `now` is what there is now, for the page to show both."""
    status = 409

    def __init__(self, text, now=None):
        super().__init__(text)
        self.now = now
