import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(__file__), 'content_studio.db')

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS saved_scripts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        post_id TEXT,
        title TEXT,
        subreddit TEXT,
        script TEXT,
        created_at REAL
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS calendar_entries (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        date TEXT,
        day_label TEXT,
        post_id TEXT,
        title TEXT,
        subreddit TEXT,
        score INTEGER,
        num_comments INTEGER,
        virality_score REAL,
        url TEXT,
        preview TEXT,
        niche TEXT,
        created_at REAL
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS settings (
        key TEXT PRIMARY KEY,
        value TEXT
    )''')
    conn.commit()
    conn.close()


def get_setting(key, default=None):
    conn = get_db()
    row = conn.execute('SELECT value FROM settings WHERE key = ?', (key,)).fetchone()
    conn.close()
    return row['value'] if row else default


def set_setting(key, value):
    conn = get_db()
    conn.execute('INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)', (key, value))
    conn.commit()
    conn.close()
