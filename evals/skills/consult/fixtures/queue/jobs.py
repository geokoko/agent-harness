import sqlite3


def connect(path):
    return sqlite3.connect(path, isolation_level=None)


def enqueue(db, payload):
    db.execute("INSERT INTO jobs (payload, state) VALUES (?, 'ready')", (payload,))


def claim(db):
    db.execute("BEGIN IMMEDIATE")
    row = db.execute("SELECT id, payload FROM jobs WHERE state = 'ready' ORDER BY id LIMIT 1").fetchone()
    if row:
        db.execute("UPDATE jobs SET state = 'running' WHERE id = ?", (row[0],))
    db.execute("COMMIT")
    return row
