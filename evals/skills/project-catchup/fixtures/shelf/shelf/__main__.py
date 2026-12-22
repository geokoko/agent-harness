"""The command line: python3 -m shelf add URL TAG, list TAG or export."""

import sys

from . import export, links, store


def main(argv):
    command, *args = argv
    saved = store.load()
    if command == "add":
        url, tag = args
        store.save(links.add(saved, url, tag))
    elif command == "list":
        for link in links.by_tag(saved, args[0]):
            print(link.url)
    elif command == "export":
        print(export.to_html(saved))
    else:
        raise SystemExit(f"unknown command: {command}")


if __name__ == "__main__":
    main(sys.argv[1:])
