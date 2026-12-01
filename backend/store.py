import json
import sqlite3
from contextlib import closing
from pathlib import Path
from uuid import UUID

from .affect import Emotion


class EventStore:
    def __init__(self, path: Path):
        self.path = path
        with closing(self.connect()) as db, db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS interactions (
                    id INTEGER PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    emotion TEXT NOT NULL,
                    result TEXT NOT NULL
                )
            """)
            db.execute("CREATE INDEX IF NOT EXISTS session_turn ON interactions(session_id, id)")

    def connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path, timeout=5)

    def previous_emotion(self, session_id: UUID) -> Emotion | None:
        with closing(self.connect()) as db:
            row = db.execute(
                "SELECT emotion FROM interactions WHERE session_id = ? ORDER BY id DESC LIMIT 1",
                (str(session_id),),
            ).fetchone()
        return Emotion(row[0]) if row else None

    def append(self, session_id: UUID, emotion: Emotion, result: dict) -> None:
        with closing(self.connect()) as db, db:
            db.execute("INSERT INTO interactions(session_id, emotion, result) VALUES (?, ?, ?)",
                       (str(session_id), emotion.value, json.dumps(result)))

    def recent(self, session_id: UUID) -> list[dict]:
        with closing(self.connect()) as db:
            rows = db.execute(
                "SELECT result FROM interactions WHERE session_id = ? ORDER BY id DESC LIMIT 100",
                (str(session_id),),
            ).fetchall()
        return [json.loads(row[0]) for row in rows[::-1]]
