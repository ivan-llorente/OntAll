"""Loads the companies in knowledge/ into the database.
uv run python load.py                         loads every company, its tests, and the invented customers and people of the console if there are none
uv run python load.py banco-alisio            loads one, for example after changing its cards
uv run python load.py banco-alisio --draft    builds a release to test: customers keep the one they have
uv run python load.py banco-alisio --replace  loads its files although somebody has changed the published content in the console, and undoes those changes
uv run python load.py banco-alisio --export FOLDER  writes the published cards and texts as files, also what was changed in the console
uv run python load.py banco-alisio --sources  loads the invented documents of knowledge-raw/ in Sources, without a weight
uv run python load.py banco-alisio --reserved FILE  loads questions that whoever writes the content does not see, from a file outside this folder
uv run python load.py --list                  shows what is loaded. * is what customers use, and test what they never had
uv run python load.py banco-alisio --use 3    publishes release 3: one that was tested, or an earlier one
uv run python load.py banco-alisio --delete 7 deletes a release that nobody uses"""
import argparse
import pathlib

import yaml

import items
from assistant.db import Database
from assistant.loading import FOLDER, Edited, activate, build, check, companies, delete, export, from_files, load, seed
from assistant.settings import of_file
from backends.store import seed as seed_backends
from desk import finding, people, sources, suggestions
from flows.seeding import seed as seed_flows


def draft(db, company, note):
    release = build(db, company, *from_files(company), note=note)
    active = db.one("select id from release where company = %s and active", company)
    print(f"Release {release} is ready to test. " + (f"Customers still use release {active['id']}." if active else "Customers have none yet."))


def write(db, company, folder):
    names = export(db, company, folder)
    old = sorted(p.name for p in (FOLDER / company).glob("*.yaml") if p.name not in check.NOT_CARDS or p.name in names)
    print(f"The published cards and texts of {company} are in {folder}: {', '.join(names)}.\nThe comments and the layout of the original files are not in them."
          f"\nTo load them, put them in {pathlib.Path('knowledge', company)} in the place of these files: {', '.join(old)}.")


def reserve(db, company, file):
    """This folder is public, so they are not read from it. Their texts are not shown here either."""
    path = pathlib.Path(file).resolve()
    if any(path.is_relative_to(x.resolve()) for x in (pathlib.Path(__file__).parent, FOLDER)):
        raise ValueError("The reserved questions cannot be inside this folder, because it is published with the rest. Move the file to another place.")
    if not path.is_file():
        raise ValueError(f"There is no file {file}")
    try:
        tests = check.read(path)
    except yaml.YAMLError:
        raise ValueError(f"{file} is not written as YAML") from None
    if not isinstance(tests, list) or not all(isinstance(x, dict) and isinstance(x.get("id"), str) for x in tests):
        raise ValueError(f"{file} has to be a list of questions, each one with its id")
    items.seed(db, company)
    n = items.bring_reserved(db, company, tests)
    finding.questions(db, company)
    print(f"{n} reserved questions are new or have changed, of {len(tests)} in the file. Whoever writes the content does not see them.")


def show(db):
    for r in db.all("""select r.*, (select count(*) from source_card where release = r.id and kind = 'article') as articles
                       from release r where company not like '%%~check' order by company, id"""):
        print(f"{'*' if r['active'] else ' '} {r['company']} release {r['id']}, {r['loaded']:%Y-%m-%d %H:%M}, {r['articles']} articles{'' if r['activated'] else ', test'} {r['note']}")


def bring(db, company, note="", replace=False):
    """Publishes a company from its files and brings in, if they are not there, its invented customers and people and its tests. Returns why its cards were not published, if they were not."""
    stopped = None
    try:
        load(db, company, note, replace)
    except Edited as error:      # it keeps what it has
        stopped = str(error)
    if not db.one("select 1 from thing where space = %s limit 1", company):
        seed(db, company)
    people.seed(db, company)
    seed_flows(db, company)
    seed_backends(db, company)
    items.seed(db, company)
    finding.questions(db, company)
    suggestions.compute(db, company)
    return stopped


def main():
    options = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    options.add_argument("company", nargs="?", choices=companies())
    options.add_argument("--note", default="", help="why this release")
    what = options.add_mutually_exclusive_group()
    what.add_argument("--draft", action="store_true")
    what.add_argument("--use", type=int, metavar="RELEASE")
    what.add_argument("--delete", type=int, metavar="RELEASE")
    what.add_argument("--sources", action="store_true")
    what.add_argument("--list", action="store_true")
    what.add_argument("--replace", action="store_true")
    what.add_argument("--export", metavar="FOLDER")
    what.add_argument("--reserved", metavar="FILE", help="a list of questions, as in knowledge/<company>/questions.yaml. Each one may also say critical: scam, life, money or tax")
    options = options.parse_args()
    if not options.company and (options.draft or options.sources or options.replace or options.export or options.reserved or options.use is not None or options.delete is not None):
        raise SystemExit("Say which company: --draft, --sources, --use, --delete, --replace, --export and --reserved need it")
    db = Database()
    db.prepare()
    stopped = []
    try:
        if options.export:
            return write(db, options.company, options.export)
        if options.reserved:
            return reserve(db, options.company, options.reserved)
        if not (options.list or options.use is not None or options.delete is not None):
            for company in [options.company] if options.company else companies():
                of_file(company)      # a wrong setting stops everything before anything is loaded
                items.from_files(company)
                people.of_file(company)
        if options.sources:
            return print(f"{sources.examples(db, options.company)} documents loaded in Sources. Each one waits for somebody of its department to say how much it weighs.")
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
                stopped += filter(None, [bring(db, company, options.note, options.replace)])      # the others go on
        show(db)
        if stopped:
            raise SystemExit("\n" + "\n\n".join(stopped))
    except ValueError as error:
        raise SystemExit(str(error))
    finally:
        db.close()


if __name__ == "__main__":
    main()
