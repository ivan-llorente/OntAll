"""What is signed for a day and has to wait for it. It is published when that day begins in the time zone of the company, in all its countries at once.
Somebody has to look at the clock, and here it is the server: when it starts, and every five minutes while it is open."""
import threading
import traceback

from . import drafts, people, publishing, signing, suggestions
from .errors import Mistake

EVERY = 300      # seconds


def due(db, now=None):
    """Publishes the drafts whose day has come. What does not fit any more is not published: it goes back, and its owner finds it in the inbox. Returns the releases."""
    made = []
    for row in db.all("select id, company, publish_on from draft where state = 'scheduled' order by publish_on, id"):
        if publishing.waits(row, now):
            continue
        program = people.Person(row["company"], publishing.PROGRAM, publishing.PROGRAM, True, None, None, ())
        try:
            with db.tx() as c:
                draft = c.execute("select * from draft where id = %s and state = 'scheduled' for update skip locked", (row["id"],)).fetchone()
                if not draft:      # another server has it
                    continue
                request, at = signing._request(db, draft["id"]), signing._now(db, draft)
                needed = [r["keys"] for r in c.execute("select keys from signature_needed where request = %s order by position", (request["id"],)).fetchall()]
                signed = signing._valid(db, request, signing._able(at["staff"], at["authors"], needed, at["touched"]), c)
                if len(signed) < len(needed):
                    raise Mistake("Somebody who signed it could not sign it today, so it needs another signature.")
                made.append(publishing.publish(c, db, draft, request, program, [s["person"] for s in signed.values()]))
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
            try:
                due(db)
            except Exception:      # the database may be down for a moment
                traceback.print_exc()
            if stop.wait(EVERY):
                return
    threading.Thread(target=go, daemon=True, name="scheduled").start()
    return stop
