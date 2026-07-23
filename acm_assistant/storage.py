"""SQLite persistence for user state and generated recommendations."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any


class Storage:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(path)
        self.connection.row_factory = sqlite3.Row
        self.connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                user_id TEXT PRIMARY KEY,
                umo TEXT NOT NULL,
                handle TEXT,
                profile_json TEXT,
                settings_json TEXT NOT NULL,
                private_llm_json TEXT,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS recommendations (
                user_id TEXT NOT NULL,
                day TEXT NOT NULL,
                problem_ids TEXT NOT NULL,
                feedback_json TEXT,
                PRIMARY KEY (user_id, day)
            );
            CREATE TABLE IF NOT EXISTS global_settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            """
        )
        self.connection.commit()

    def upsert_user(self, user_id: str, umo: str, **values: Any) -> None:
        current = self.get_user(user_id) or {}
        merged = {**current, **values, "user_id": user_id, "umo": umo}
        self.connection.execute(
            """INSERT INTO users(user_id, umo, handle, profile_json, settings_json, private_llm_json)
               VALUES (?, ?, ?, ?, ?, ?)
               ON CONFLICT(user_id) DO UPDATE SET umo=excluded.umo, handle=excluded.handle,
               profile_json=excluded.profile_json, settings_json=excluded.settings_json,
               private_llm_json=excluded.private_llm_json, updated_at=CURRENT_TIMESTAMP""",
            (merged["user_id"], merged["umo"], merged.get("handle"), json.dumps(merged.get("profile")),
             json.dumps(merged.get("settings", {})), json.dumps(merged.get("private_llm"))),
        )
        self.connection.commit()

    def get_user(self, user_id: str) -> dict[str, Any] | None:
        row = self.connection.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()
        if row is None:
            return None
        return {
            "user_id": row["user_id"], "umo": row["umo"], "handle": row["handle"],
            "profile": json.loads(row["profile_json"]) if row["profile_json"] else None,
            "settings": json.loads(row["settings_json"]),
            "private_llm": json.loads(row["private_llm_json"]) if row["private_llm_json"] else None,
        }

    def list_users(self) -> list[dict[str, Any]]:
        rows = self.connection.execute("SELECT user_id FROM users ORDER BY user_id").fetchall()
        return [self.get_user(row["user_id"]) for row in rows]

    def update_settings(self, user_id: str, settings: dict[str, Any]) -> None:
        self.connection.execute(
            "UPDATE users SET settings_json = ?, updated_at = CURRENT_TIMESTAMP WHERE user_id = ?",
            (json.dumps(settings, ensure_ascii=False), user_id),
        )
        self.connection.commit()

    def save_recommendation(self, user_id: str, day: str, problem_ids: list[str]) -> None:
        self.connection.execute(
            """INSERT INTO recommendations(user_id, day, problem_ids)
               VALUES (?, ?, ?)
               ON CONFLICT(user_id, day) DO UPDATE SET problem_ids=excluded.problem_ids""",
            (user_id, day, json.dumps(problem_ids)),
        )
        self.connection.commit()

    def recent_problem_ids(self, user_id: str, limit: int = 7) -> set[str]:
        rows = self.connection.execute(
            "SELECT problem_ids FROM recommendations WHERE user_id = ? ORDER BY day DESC LIMIT ?",
            (user_id, limit),
        ).fetchall()
        result: set[str] = set()
        for row in rows:
            result.update(json.loads(row["problem_ids"]))
        return result

    def save_feedback(self, user_id: str, day: str, feedback: str) -> None:
        self.connection.execute(
            "UPDATE recommendations SET feedback_json = ? WHERE user_id = ? AND day = ?",
            (json.dumps({"text": feedback}, ensure_ascii=False), user_id, day),
        )
        self.connection.commit()

    def delete_user(self, user_id: str) -> None:
        self.connection.execute("DELETE FROM recommendations WHERE user_id = ?", (user_id,))
        self.connection.execute("DELETE FROM users WHERE user_id = ?", (user_id,))
        self.connection.commit()

    def close(self) -> None:
        self.connection.close()
