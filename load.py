"""Loads the companies in knowledge/ into the database.
python load.py                      loads every company, and the invented customers if there are none
python load.py banco-alisio         loads one, for example after changing its cards
python load.py --list               shows what is loaded
python load.py banco-alisio --use 3 goes back to release 3"""
import argparse

from assistant.db import Database
from assistant.loading import activate, companies, load, seed


def main():
    options = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    options.add_argument("company", nargs="?", choices=companies())
    options.add_argument("--note", default="", help="why this release")
    options.add_argument("--use", type=int, metavar="RELEASE")
    options.add_argument("--list", action="store_true")
    options = options.parse_args()
    if options.use and not options.company:
        raise SystemExit("--use needs the company")
    db = Database()
    db.prepare()
    for company in [] if options.list else [options.company] if options.company else companies():
        if options.use:
            with db.tx() as c:
                activate(c, company, options.use)
            continue
        load(db, company, options.note)
        if not db.one("select 1 from thing where space = %s limit 1", company):
            seed(db, company)
    for r in db.all("""select r.*, (select count(*) from source_card where release = r.id and kind = 'article') as articles
                       from release r order by company, id"""):
        print(f"{'*' if r['active'] else ' '} {r['company']} release {r['id']}, {r['loaded']:%Y-%m-%d %H:%M}, {r['articles']} articles {r['note']}")
    db.close()


if __name__ == "__main__":
    main()
