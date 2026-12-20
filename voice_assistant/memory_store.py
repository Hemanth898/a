import sqlite3
from pathlib import Path
from datetime import datetime


DB_PATH = Path(__file__).resolve().parent / "aishu_memory.db"


class MemoryStore:
    def __init__(self, db_path=DB_PATH):
        self.db_path = str(db_path)
        self._initialize()

    def _connect(self):
        return sqlite3.connect(self.db_path)

    def _initialize(self):
        with self._connect() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS memories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    content TEXT NOT NULL UNIQUE,
                    created_at TEXT NOT NULL
                )
            """)

    def remember(self, content):
        content = content.strip()

        if not content:
            return False

        try:
            with self._connect() as conn:
                conn.execute(
                    "INSERT INTO memories (content, created_at) VALUES (?, ?)",
                    (content, datetime.now().isoformat(timespec="seconds"))
                )
            return True
        except sqlite3.IntegrityError:
            return False

    def get_all(self):
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT id, content, created_at FROM memories ORDER BY id DESC"
            ).fetchall()

        return [
            {"id": row[0], "content": row[1], "created_at": row[2]}
            for row in rows
        ]

    def search(self, keyword):
        keyword = keyword.strip()

        if not keyword:
            return []

        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, content, created_at
                FROM memories
                WHERE content LIKE ?
                ORDER BY id DESC
                LIMIT 10
                """,
                (f"%{keyword}%",)
            ).fetchall()

        return [
            {"id": row[0], "content": row[1], "created_at": row[2]}
            for row in rows
        ]

    def forget(self, memory_id):
        with self._connect() as conn:
            cursor = conn.execute(
                "DELETE FROM memories WHERE id = ?",
                (memory_id,)
            )
            return cursor.rowcount > 0

    def clear(self):
        with self._connect() as conn:
            conn.execute("DELETE FROM memories")


memory = MemoryStore()