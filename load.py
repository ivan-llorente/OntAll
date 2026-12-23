"""Loads the companies in knowledge/ into the database.
python load.py                         loads every company, its tests, and the invented customers and people of the console if there are none
python load.py banco-alisio            loads one, for example after changing its cards
python load.py banco-alisio --draft    builds a release to test: customers keep the one they have
python load.py --list                  shows what is loaded. * is what customers use, and test what they never had
python load.py banco-alisio --use 3    publishes release 3: one that was tested, or an earlier one
python load.py banco-alisio --delete 7 deletes a release that nobody uses"""
import argparse

import items
from assistant.db import Database
from assistant.loading import activate, build, companies, delete, from_files, load, seed
from assistant.settings import of_file
from desk import finding, people


def draft(db, company, note):
    release = build(db, company, *from_files(company), note=note)
    active = db.one("select id from release where company = %s and active", company)
    print(f"Release {release} is ready to test. " + (f"Customers still use release {active['id']}." if active else "Customers have none yet."))


def show(db):
    for r in db.all("""select r.*, (select count(*) from source_card where release = r.id and kind = 'article') as articles
                       from release r order by company, id"""):
        print(f"{'*' if r['active'] else ' '} {r['company']} release {r['id']}, {r['loaded']:%Y-%m-%d %H:%M}, {r['articles']} articles{'' if r['activated'] else ', test'} {r['note']}")


def main():
    options = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    options.add_argument("company", nargs="?", choices=companies())
    options.add_argument("--note", default="", help="why this release")
    what = options.add_mutually_exclusive_group()
    what.add_argument("--draft", action="store_true")
    what.add_argument("--use", type=int, metavar="RELEASE")
    what.add_argument("--delete", type=int, metavar="RELEASE")
    what.add_argument("--list", action="store_true")
    options = options.parse_args()
    if not options.company and (options.draft or options.use is not None or options.delete is not None):
        raise SystemExit("Say which company: --draft, --use and --delete need it")
    db = Database()
    db.prepare()
    try:
        if not (options.list or options.use is not None or options.delete is not None):
            for company in [options.company] if options.company else companies():
                of_file(company)      # a wrong setting stops everything before anything is loaded
                items.from_files(company)
        if options.draft:
            items.seed(db, options.company)
            return draft(db, options.company, options.note)
        if options.delete is not None:
            delete(db, options.company, options.delete)
            return print(f"Release {options.delete} is deleted.")
        if options.use is not None:
            with db.tx() as c:
                activate(c, options.company, options.use)
        elif not options.list:
            for company in [options.company] if options.company else companies():
                load(db, company, options.note)
                if not db.one("select 1 from thing where space = %s limit 1", company):
                    seed(db, company)
                people.seed(db, company)
                items.seed(db, company)
                finding.questions(db, company)
        show(db)
    except ValueError as error:
        raise SystemExit(str(error))
    finally:
        db.close()


if __name__ == "__main__":
    main()
