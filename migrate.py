"""Brings the database up to date with the files in migrations/, in order. Each one runs once, in a transaction.
uv run python migrate.py          runs what is missing. server.py, load.py and evaluate.py also do it when they start
uv run python migrate.py --list   only shows what has run and what has not"""
import argparse

from assistant.db import Database


def main():
    options = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    options.add_argument("--list", action="store_true")
    options = options.parse_args()
    db = Database()
    if not options.list:
        db.prepare()
    for name, done in db.migrations():
        print(f"{'done   ' if done else 'pending'} {name}")
    db.close()


if __name__ == "__main__":
    main()
