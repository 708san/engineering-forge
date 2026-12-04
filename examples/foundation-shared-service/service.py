"""Synthetic local persistence contract; not an authenticated service."""
import sqlite3


def create_v1(db):
    with db:
        db.execute("CREATE TABLE items (owner TEXT NOT NULL, item TEXT NOT NULL, "
                   "body TEXT NOT NULL, PRIMARY KEY(owner,item))")
        db.execute("PRAGMA user_version=1")


def version(db):
    return db.execute("PRAGMA user_version").fetchone()[0]


def v1_write(db, owner, item, body):
    # owner comes from a trusted caller; not from untrusted request parameters.
    with db:
        db.execute("INSERT INTO items(owner,item,body) VALUES(?,?,?) "
                   "ON CONFLICT(owner,item) DO UPDATE SET body=excluded.body",
                   (owner,item,body))


def v1_read(db, owner, item):
    row = db.execute("SELECT body FROM items WHERE owner=? AND item=?", (owner,item)).fetchone()
    return None if row is None else row[0]


def migrate(db, fail_after_ddl=False):
    if db.in_transaction:
        raise ValueError("migration requires an idle connection")
    db.execute("BEGIN IMMEDIATE")
    try:
        v = version(db)
        if v == 1:
            db.execute("ALTER TABLE items ADD COLUMN label TEXT NOT NULL DEFAULT ''")
            if fail_after_ddl:
                raise RuntimeError("injected failure after DDL")
            db.execute("PRAGMA user_version=2")
        elif v != 2:
            raise ValueError("unknown schema version")
        db.commit()
    except BaseException:
        db.rollback()
        raise


def v2_read(db, owner, item):
    return db.execute("SELECT body,label FROM items WHERE owner=? AND item=?",
                      (owner,item)).fetchone()


def v2_write(db, owner, item, body, label):
    with db:
        db.execute("INSERT INTO items(owner,item,body,label) VALUES(?,?,?,?) "
                   "ON CONFLICT(owner,item) DO UPDATE SET body=excluded.body,label=excluded.label",
                   (owner,item,body,label))
