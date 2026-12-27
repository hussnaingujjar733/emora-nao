import json
import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

from .affect import Emotion


def delivered_playback(metric: dict) -> bool:
    if metric["outcome"] != "completed":
        return False
    if metric["mode"] in {"webots", "visual"}:
        return metric.get("gesture_end_ms") is not None
    return metric.get("speech_end_ms") is not None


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
            db.execute("""
                CREATE TABLE IF NOT EXISTS playback (
                    session_id TEXT NOT NULL, run_id TEXT NOT NULL, result TEXT NOT NULL,
                    PRIMARY KEY (session_id, run_id)
                )
            """)

            db.execute("""
                CREATE TABLE IF NOT EXISTS expression_clips (
                    id TEXT PRIMARY KEY, result TEXT NOT NULL
                )
            """)

            db.execute("""
                CREATE TABLE IF NOT EXISTS evaluation_runs (
                    run_id TEXT PRIMARY KEY, mode TEXT NOT NULL, manifest TEXT NOT NULL, result TEXT NOT NULL
                )
            """)
            db.execute("CREATE INDEX IF NOT EXISTS evaluation_manifest ON evaluation_runs(mode, manifest)")
            db.execute("""
                CREATE TABLE IF NOT EXISTS evaluation_participants (
                    mode TEXT NOT NULL, manifest TEXT NOT NULL, code TEXT NOT NULL,
                    invite_digest TEXT NOT NULL, run_id TEXT UNIQUE,
                    withdrawn INTEGER NOT NULL DEFAULT 0,
                    PRIMARY KEY (mode, manifest, code)
                )
            """)
            db.execute("CREATE TABLE IF NOT EXISTS study_failures (session_id TEXT PRIMARY KEY, result TEXT NOT NULL)")

    def save_study_failure(self, session_id: UUID, failure: dict) -> None:
        with closing(self.connect()) as db, db:
            db.execute("INSERT INTO study_failures VALUES (?, ?)", (str(session_id), json.dumps(failure)))

    def study_failure(self, session_id: UUID) -> dict | None:
        with closing(self.connect()) as db:
            row = db.execute("SELECT result FROM study_failures WHERE session_id = ?", (str(session_id),)).fetchone()
        return json.loads(row[0]) if row else None

    def save_expression_clip(self, clip: dict) -> None:
        with closing(self.connect()) as db, db:
            db.execute("INSERT INTO expression_clips VALUES (?, ?)", (clip["id"], json.dumps(clip)))

    def expression_clip(self, clip_id: UUID) -> dict | None:
        with closing(self.connect()) as db:
            row = db.execute("SELECT result FROM expression_clips WHERE id = ?", (str(clip_id),)).fetchone()
        return json.loads(row[0]) if row else None

    def connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path, timeout=5)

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

    def latest(self, session_id: UUID) -> dict | None:
        with closing(self.connect()) as db:
            row = db.execute(
                "SELECT result FROM interactions WHERE session_id = ? ORDER BY id DESC LIMIT 1",
                (str(session_id),),
            ).fetchone()
        return json.loads(row[0]) if row else None

    def interaction(self, session_id: UUID, interaction_id: UUID) -> dict | None:
        with closing(self.connect()) as db:
            row = db.execute(
                "SELECT result FROM interactions WHERE session_id = ? AND json_extract(result, '$.interaction_id') = ?",
                (str(session_id), str(interaction_id)),
            ).fetchone()
        return json.loads(row[0]) if row else None

    def save_playback(self, session_id: UUID, metric: dict) -> str:
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            found = db.execute(
                """SELECT json_extract(result, '$.turn_started_at') FROM interactions
                   WHERE session_id = ? AND json_extract(result, '$.interaction_id') = ?""",
                (str(session_id), metric["interaction_id"]),
            ).fetchone()
            if not found:
                return "missing"
            row = db.execute("SELECT result FROM playback WHERE session_id = ? AND run_id = ?",
                             (str(session_id), metric["run_id"])).fetchone()
            if row:
                existing = json.loads(row[0])
                existing.pop("turn_to_playback_complete_ms", None)
                return "saved" if existing == metric else "conflict"
            if found[0] and delivered_playback(metric):
                # Server-to-server observation time, including manual wait. Never add simulator time.
                duration = (datetime.now(UTC) - datetime.fromisoformat(found[0])).total_seconds()
                if duration >= 0:
                    metric = {**metric, "turn_to_playback_complete_ms": round(duration * 1000, 2)}
            db.execute("INSERT INTO playback VALUES (?, ?, ?)",
                       (str(session_id), metric["run_id"], json.dumps(metric)))
            return "saved"

    def research(self, session_id: UUID) -> dict:
        with closing(self.connect()) as db:
            db.execute("BEGIN")
            interactions = db.execute("SELECT result FROM interactions WHERE session_id = ? ORDER BY id",
                                      (str(session_id),)).fetchall()
            playback = db.execute("SELECT result FROM playback WHERE session_id = ? ORDER BY rowid",
                                  (str(session_id),)).fetchall()
            failure = db.execute("SELECT result FROM study_failures WHERE session_id = ?", (str(session_id),)).fetchone()
        return {"session_id": str(session_id), "study_failure": json.loads(failure[0]) if failure else None,
                "interactions": [{"condition": "C", **json.loads(row[0])} for row in interactions],
                "playback": [json.loads(row[0]) for row in playback]}
