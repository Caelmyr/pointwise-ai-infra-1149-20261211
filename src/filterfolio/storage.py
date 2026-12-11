"""Local database and wire formats for the calibration and press rooms."""
from contextlib import contextmanager
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3


class Hold(ValueError):
    pass


def token(value):
    if not isinstance(value,str) or re.fullmatch('[a-z][a-z0-9-]{0,47}',value) is None:
        raise Hold('expected a stable workshop name')
    return value


def count(value, lower=0, upper=10**18):
    if type(value) is not int or not lower<=value<=upper:
        raise Hold(f'expected integer {lower}..{upper}')
    return value


def shape(raw,*required):
    if not isinstance(raw,dict) or set(raw)!=set(required):
        raise Hold('expected fields: '+', '.join(required))
    return raw


def array(rows,limit):
    if not isinstance(rows,list) or len(rows)>limit:
        raise Hold('expected a bounded array')
    return rows


def open_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def dump(data):
    return json.dumps(data,ensure_ascii=False,separators=(',',':'),sort_keys=True)


def fingerprint(data):
    return sha256(dump(data).encode()).hexdigest()


SCHEMA = (
    'CREATE TABLE exhibitions(id TEXT PRIMARY KEY, plan TEXT NOT NULL)',
    'CREATE TABLE deliveries(exhibit TEXT, page TEXT, body TEXT NOT NULL, PRIMARY KEY(exhibit,page))',
    'CREATE TABLE permits(exhibit TEXT PRIMARY KEY, card TEXT NOT NULL)',
    'CREATE TABLE racks(exhibit TEXT PRIMARY KEY, pass INTEGER, colors INTEGER, charge INTEGER, spent TEXT NOT NULL)',
    'CREATE TABLE panels(exhibit TEXT, panel TEXT, origin INTEGER, used TEXT, PRIMARY KEY(exhibit,panel))',
    'CREATE TABLE receipts(idx INTEGER PRIMARY KEY, exhibit TEXT, ref TEXT, action TEXT NOT NULL, body TEXT, UNIQUE(exhibit,ref))',
)


class Store:
    def __init__(self,room):
        parent = Path(room)
        parent.mkdir(parents=True,exist_ok=True)
        self.file = parent/'folio.sqlite'

    @contextmanager
    def deal(self,write=False):
        connection = sqlite3.connect(self.file,isolation_level=None,timeout=5)
        try:
            existing = connection.execute('PRAGMA user_version').fetchone()[0]
            if not existing:
                connection.execute('BEGIN IMMEDIATE')
                if not connection.execute('PRAGMA user_version').fetchone()[0]:
                    for declaration in SCHEMA:
                        connection.execute(declaration)
                    connection.execute('PRAGMA user_version=1')
                connection.commit()
            connection.execute('BEGIN IMMEDIATE' if write else 'BEGIN')
            yield connection
            connection.commit()
        except BaseException:
            connection.rollback()
            raise
        finally:
            connection.close()
