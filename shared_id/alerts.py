"""Persist state transitions independently of PostgreSQL and Redis."""
import os
import re
import smtplib
import sqlite3
from contextlib import closing
from email.message import EmailMessage
from pathlib import Path


def send(recipient, event, component, timestamp):
    if not re.fullmatch(r"[A-Za-z0-9_.+-]+@[A-Za-z0-9.-]+", recipient):
        raise ValueError("Invalid alert recipient")
    message = EmailMessage()
    message["From"] = "kaskader@localhost"
    message["To"] = recipient
    message["Subject"] = f"Kaskader ID | {event} | {component}"
    message.set_content(f"{component} — {event} — {timestamp} UTC")
    with smtplib.SMTP("127.0.0.1", 25, timeout=3) as relay:
        relay.send_message(message)


def notify(failed):
    recipient = os.getenv("KASKADER_ALERT_TO")
    path = Path(os.environ["STATE_DIRECTORY"]) / "alerts.sqlite3"
    with closing(sqlite3.connect(path)) as db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS incidents (name TEXT PRIMARY KEY);
            CREATE TABLE IF NOT EXISTS pending (
                id INTEGER PRIMARY KEY, event TEXT, component TEXT,
                created TEXT DEFAULT CURRENT_TIMESTAMP
            );
            BEGIN IMMEDIATE;
        """)
        previous = {row[0] for row in db.execute("SELECT name FROM incidents")}
        with db:
            for name in sorted(previous ^ failed):
                if name in failed:
                    event = "DOWN"
                    db.execute("INSERT INTO incidents VALUES (?)", (name,))
                else:
                    event = "RECOVERED"
                    db.execute("DELETE FROM incidents WHERE name = ?", (name,))
                print(f"Kaskader alert {event} {name}", flush=True)
                if recipient:
                    db.execute("INSERT INTO pending(event, component) VALUES (?, ?)", (event, name))
        if recipient:
            rows = db.execute("SELECT id, event, component, created FROM pending ORDER BY id LIMIT 4").fetchall()
            for key, event, name, timestamp in rows:
                send(recipient, event, name, timestamp)
                with db:
                    db.execute("DELETE FROM pending WHERE id = ?", (key,))
