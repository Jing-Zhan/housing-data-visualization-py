"""对话历史仓储：会话与消息两张表，落在 ``instance/`` 下的 SQLite。

为什么不用 MySQL：应用账号 ``housing_app`` 只有 ``SELECT/INSERT/UPDATE/DELETE``，
没有 ``CREATE``，运行时建不了表；让每个开发者都去找管理员执行一次 DDL 不现实。
``instance/market_history.sqlite3`` 已经是这个项目里"本地副库"的先例，
对话历史同样只属于本机运行产物（已在 ``.gitignore`` 里），放这里最省事。

要改存 MySQL：把本文件换成 ``pymysql`` 实现，并先用管理员账号跑
``backend/models/schema.sql`` 里的 ``chat_*`` 建表语句。
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional

SCHEMA = (
    """
    CREATE TABLE IF NOT EXISTS chat_sessions (
      id          TEXT PRIMARY KEY,
      title       TEXT,
      created_at  TEXT NOT NULL DEFAULT (datetime('now','localtime')),
      updated_at  TEXT NOT NULL DEFAULT (datetime('now','localtime'))
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS chat_messages (
      id          INTEGER PRIMARY KEY AUTOINCREMENT,
      session_id  TEXT NOT NULL,
      role        TEXT NOT NULL,
      content     TEXT,
      meta_json   TEXT,
      created_at  TEXT NOT NULL DEFAULT (datetime('now','localtime'))
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_chat_messages ON chat_messages (session_id, id)",
)

TITLE_LIMIT = 40


class ChatRepository:
    """``chat_sessions`` / ``chat_messages`` 的读写。"""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            for statement in SCHEMA:
                conn.execute(statement)
            conn.execute("PRAGMA journal_mode=WAL")

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path, timeout=10)
        conn.row_factory = sqlite3.Row
        return conn

    # ------------------------------------------------------------------ 会话
    def list_sessions(self, limit: int = 20) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT s.id, s.title, s.created_at, s.updated_at, COUNT(m.id) AS message_count "
                "FROM chat_sessions s LEFT JOIN chat_messages m ON m.session_id = s.id "
                "GROUP BY s.id ORDER BY s.updated_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(row) for row in rows]

    def exists(self, session_id: str) -> bool:
        with self._connect() as conn:
            return conn.execute(
                "SELECT 1 FROM chat_sessions WHERE id = ?", (session_id,)
            ).fetchone() is not None

    def create(self, session_id: str, question: str) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO chat_sessions (id, title) VALUES (?, ?)",
                (session_id, question[:TITLE_LIMIT]),
            )

    def delete(self, session_id: str) -> bool:
        with self._connect() as conn:
            conn.execute("DELETE FROM chat_messages WHERE session_id = ?", (session_id,))
            cursor = conn.execute("DELETE FROM chat_sessions WHERE id = ?", (session_id,))
        return cursor.rowcount > 0

    # ------------------------------------------------------------------ 消息
    def messages(self, session_id: str, limit: int = 200) -> List[Dict[str, Any]]:
        """按时间正序返回最近 ``limit`` 条，够拼模型上下文也够还原页面。"""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT role, content, meta_json, created_at FROM chat_messages "
                "WHERE session_id = ? ORDER BY id DESC LIMIT ?",
                (session_id, limit),
            ).fetchall()
        items = [
            {
                "role": row["role"],
                "content": row["content"] or "",
                "meta": json.loads(row["meta_json"]) if row["meta_json"] else {},
                "created_at": row["created_at"],
            }
            for row in reversed(rows)
        ]
        return items

    def append(self, session_id: str, role: str, content: str, meta: Optional[dict] = None) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO chat_messages (session_id, role, content, meta_json) VALUES (?, ?, ?, ?)",
                (session_id, role, content, json.dumps(meta, ensure_ascii=False) if meta else None),
            )
            conn.execute(
                "UPDATE chat_sessions SET updated_at = datetime('now','localtime') WHERE id = ?",
                (session_id,),
            )

    def history(self, session_id: str, turns: int = 6) -> List[Dict[str, str]]:
        """只取 role/content，喂给模型的上下文格式。"""
        return [
            {"role": row["role"], "content": row["content"]}
            for row in self.messages(session_id, limit=turns * 2)
            if row["content"]
        ]
