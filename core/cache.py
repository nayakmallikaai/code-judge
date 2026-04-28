"""SQLite-backed result cache."""

import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from core.models import EvaluationReport, Submission


class ResultCache:
    """SQLite-backed cache for evaluation results."""

    def __init__(self, db_path: Path):
        """
        Initialize cache with SQLite database.

        Args:
            db_path: Path to SQLite database file
        """
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _init_db(self) -> None:
        """Initialize database schema."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS results (
                    key TEXT PRIMARY KEY,
                    report_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.commit()

    @staticmethod
    def make_key(submission: Submission) -> str:
        """
        Create cache key from submission.

        Key is SHA256(problem_id + code + language) to ensure deduplication.

        Args:
            submission: Code submission

        Returns:
            Hex string cache key
        """
        content = f"{submission.problem_id}:{submission.code}:{submission.language}"
        return hashlib.sha256(content.encode()).hexdigest()

    def get(self, key: str) -> EvaluationReport | None:
        """
        Retrieve cached evaluation result.

        Args:
            key: Cache key (from make_key)

        Returns:
            EvaluationReport if found, None otherwise
        """
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.execute("SELECT report_json FROM results WHERE key = ?", (key,))
                row = cursor.fetchone()

                if row:
                    report_dict = json.loads(row[0])
                    return EvaluationReport(**report_dict)
                return None
        except Exception:
            return None

    def store(self, key: str, report: EvaluationReport) -> None:
        """
        Store evaluation result in cache.

        Args:
            key: Cache key (from make_key)
            report: EvaluationReport to cache
        """
        try:
            with sqlite3.connect(self.db_path) as conn:
                report_json = report.model_dump_json()
                now = datetime.now(timezone.utc).isoformat()

                conn.execute(
                    "INSERT OR REPLACE INTO results (key, report_json, created_at) VALUES (?, ?, ?)",
                    (key, report_json, now),
                )
                conn.commit()
        except Exception:
            pass  # Silently fail cache writes

    def clear(self) -> None:
        """Clear all cached results."""
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.execute("DELETE FROM results")
                conn.commit()
        except Exception:
            pass
