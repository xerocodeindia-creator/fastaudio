import sqlite3, json, os, threading, time

DATA = os.environ.get("DATA_DIR", "/data")
os.makedirs(DATA, exist_ok=True)
_lock = threading.Lock()
_conn = sqlite3.connect(os.path.join(DATA, "studio.db"), check_same_thread=False)
_conn.row_factory = sqlite3.Row

SCHEMA = """
create table if not exists settings(k text primary key, v text);
create table if not exists channels(slug text primary key, name text, voice_id text, speed real default 1.25,
  bgm integer default 1, rules text default '', per_day integer default 3, active integer default 1);
create table if not exists scripts(id integer primary key autoincrement, channel text, title text, created real,
  day text, status text default 'new', data text);
create table if not exists jobs(id integer primary key autoincrement, script_id integer, kind text, status text,
  stage text, progress real default 0, error text, created real, finished real, video text, voice_mp3 text, zip text);
create table if not exists topic_requests(id integer primary key autoincrement, channel text default 'finance', text text,
  created real, status text default 'pending', script_id integer);
"""
with _lock:
    _conn.executescript(SCHEMA); _conn.commit()
    for tbl, col, typ in (("channels", "auto_videos", "integer default 0"), ("jobs", "auto", "integer default 0"), ("jobs", "model", "text"), ("jobs", "tg", "integer default 0")):
        if col not in [r[1] for r in _conn.execute(f"pragma table_info({tbl})")]:
            _conn.execute(f"alter table {tbl} add column {col} {typ}")
    _conn.commit()


def q(sql, args=(), one=False):
    with _lock:
        cur = _conn.execute(sql, args); rows = cur.fetchall(); _conn.commit()
        return (rows[0] if rows else None) if one else rows


def ex(sql, args=()):
    with _lock:
        cur = _conn.execute(sql, args); _conn.commit(); return cur.lastrowid


def get_setting(k, default=None):
    r = q("select v from settings where k=?", (k,), one=True)
    return r["v"] if r else default


def set_setting(k, v):
    ex("insert into settings(k,v) values(?,?) on conflict(k) do update set v=excluded.v", (k, v))


def now():
    return time.time()
