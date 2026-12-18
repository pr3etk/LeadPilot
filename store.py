"""One process, short write transactions. SQLite by default, optional private Postgres."""
import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from threading import RLock

LOCK = RLock()


class Store:
    def __init__(self, target):
        self.target = str(target)
        self.pg = self.target.startswith(('postgresql://', 'postgres://'))
        self.queue = Path('pending.db' if self.pg else self.target + '.pending.db')
        with self.transaction() as run:
            if self.pg:
                run('CREATE SCHEMA IF NOT EXISTS leadpilot')
                run('SET LOCAL search_path TO leadpilot')
            for name in ('leads', 'aliases', 'events'):
                run(f'CREATE TABLE IF NOT EXISTS {name} (id TEXT PRIMARY KEY, data TEXT NOT NULL)')

    @contextmanager
    def transaction(self):
        if self.pg:
            import psycopg
            con = psycopg.connect(self.target, connect_timeout=5)
            con.execute('SET LOCAL search_path TO leadpilot')
        else:
            con = sqlite3.connect(self.target, timeout=5)
            con.execute('BEGIN IMMEDIATE')
        try:
            yield lambda sql, args=(): con.execute(sql.replace('?', '%s') if self.pg else sql, args)
            con.commit()
        except Exception:
            con.rollback()
            raise
        finally:
            con.close()

    def leads(self):
        with self.transaction() as run:
            return sorted([json.loads(r[0]) for r in run('SELECT data FROM leads')], key=lambda x: -x['updated'])

    def pending(self, key=None, payload=None):
        db = sqlite3.connect(self.queue)
        try:
            db.execute('CREATE TABLE IF NOT EXISTS pending(id TEXT PRIMARY KEY, payload TEXT)')
            if payload:
                db.execute('INSERT OR REPLACE INTO pending VALUES (?,?)', (key, payload))
            elif key:
                db.execute('DELETE FROM pending WHERE id=?', (key,))
            db.commit()
            return db.execute('SELECT id,payload FROM pending').fetchall()
        finally:
            db.close()


def read(run, table, key):
    row = run(f'SELECT data FROM {table} WHERE id=?', (key,)).fetchone()
    return json.loads(row[0]) if row else None


def put(run, table, key, value):
    run(f'INSERT INTO {table}(id,data) VALUES(?,?) ON CONFLICT(id) DO UPDATE SET data=excluded.data',
        (key, json.dumps(value)))
