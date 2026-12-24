"""What is signed for a day and has to wait for it. It is published when that day begins in the time zone of the company, in all its countries at once.
What had to be reviewed before today expires then too (desk/expiry.py).
Somebody has to look at the clock, and here it is the server: when it starts, and every five minutes while it is open."""
import threading
import traceback

from . import drafts, expiry, people, publishing, signing, suggestions
from .errors import Mistake

EVERY = 300      # seconds


def due(db, now=None):
    """Publishes the signed drafts whose day has come and that wait for no other one. What does not fit any more is not published: it goes back, and its owner finds it in the inbox. Returns the releases."""
    made = []
    for row in db.all("select id, company from draft where state = 'scheduled' and with_draft is null order by publish_on, id"):      # a country is published with its original
        program = people.Person(row["company"], publishing.PROGRAM, publishing.PROGRAM, True, None, None, ())
        try:
            with db.tx() as c:
                if not c.execute("select 1 from draft where id = %s and state = 'scheduled' for update skip locked", (row["id"],)).fetchone():      # another server has it
                    continue
                all_ = publishing.locked(c, row["id"])
                if any(publishing.waits(d, now) or d["state"] != "scheduled" for d in all_):
                    continue
                made.append(publishing.publish(c, db, program, [(d, *signing.signed(c, db, d)) for d in all_]))
            suggestions.later(db, row["company"])
        except Exception as error:
            if not isinstance(error, Mistake):
                traceback.print_exc()
            why = str(error) if isinstance(error, Mistake) else "It could not be published: something failed while it was being built. Nothing has changed for customers."
            with db.tx() as c:
                if c.execute("update draft set state = 'returned', updated = now() where id = %s and state = 'scheduled'", (row["id"],)).rowcount:
                    c.execute("update signature_request set stuck = %s where draft = %s and ended is null", (why, row["id"]))
                    drafts.end_request(c, row["id"], program, "returned")
                    people.note(c, row["company"], program, "could not publish a change on its day", "draft", row["id"], {"why": why})
    return made


def begin(db, stop=None):
    """In the background, while the server is open. The first time, at once: its day may have come while no server was open."""
    stop = stop or threading.Event()

    def go():
        while True:
            for work in (due, expiry.due):
                try:
                    work(db)
                except Exception:      # the database may be down for a moment
                    traceback.print_exc()
            if stop.wait(EVERY):
                return
    threading.Thread(target=go, daemon=True, name="scheduled").start()
    return stop
