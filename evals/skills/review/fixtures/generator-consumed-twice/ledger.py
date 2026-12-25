import csv


def load_rows(path):
    with open(path, newline="") as handle:
        return [row for row in csv.DictReader(handle)]
