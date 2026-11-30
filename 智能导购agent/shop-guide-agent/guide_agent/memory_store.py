"""会话隔离的长期记忆：用 SQLite 按 session_id 隔离对话历史。

设计原则：
- 每个 session 独立存，互不干扰
- 只保留最近 K 轮，超过的自动截断（和 Phase 1 的 Memory k=5 对齐）
- SQLite 是文件型数据库，进程重启后记忆依然存在
"""

import sqlite3
from datetime import datetime
from pathlib import Path
from typing import List, Tuple

from langchain_core.messages import AIMessage, HumanMessage, BaseMessage

# 数据库放在项目根目录下的 data/ 里，和 products.db 同目录
DB_PATH = Path(__file__).parent.parent / "data" / "chat_sessions.db"


class MemoryStore:
    """SQLite 会话存储：按 session_id 读写对话历史。"""

    def __init__(self, db_path: str | Path = DB_PATH):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _init_db(self):
        """建表，只在第一次运行时执行。"""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS chat_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    role TEXT NOT NULL CHECK (role IN ('user', 'ai')),
                    content TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_session_id ON chat_history(session_id)"
            )

    # ---------- 读 ----------

    def read_recent(self, session_id: str, n_rounds: int = 5) -> List[BaseMessage]:
        """读取最近 n_rounds 轮对话，转换成 LangChain 的 Message 对象列表。

        每轮 = 一条 user + 一条 ai，所以 n_rounds 对应最多 2*n_rounds 条消息。
        不足则返回实际存在的。
        """
        with sqlite3.connect(self.db_path) as conn:
            rows = conn.execute(
                """
                SELECT role, content FROM chat_history
                WHERE session_id = ?
                ORDER BY id DESC
                LIMIT ?
                """,
                (session_id, n_rounds * 2),
            ).fetchall()

        # 倒序翻正（因为 ORDER BY DESC）
        rows.reverse()

        messages: List[BaseMessage] = []
        for role, content in rows:
            if role == "user":
                messages.append(HumanMessage(content=content))
            elif role == "ai":
                messages.append(AIMessage(content=content))
        return messages

    def count_rounds(self, session_id: str) -> int:
        """统计该 session 已有多少轮（按 user 消息数算）。"""
        with sqlite3.connect(self.db_path) as conn:
            row = conn.execute(
                "SELECT COUNT(*) FROM chat_history WHERE session_id = ? AND role = 'user'",
                (session_id,),
            ).fetchone()
        return row[0]

    # ---------- 写 ----------

    def append(self, session_id: str, role: str, content: str):
        """追加一条消息到该 session。"""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "INSERT INTO chat_history (session_id, role, content) VALUES (?, ?, ?)",
                (session_id, role, content),
            )

    def append_round(self, session_id: str, user_msg: str, ai_msg: str):
        """一次性追加一整轮（user + ai）。"""
        with sqlite3.connect(self.db_path) as conn:
            conn.executemany(
                "INSERT INTO chat_history (session_id, role, content) VALUES (?, ?, ?)",
                [
                    (session_id, "user", user_msg),
                    (session_id, "ai", ai_msg),
                ],
            )

    def clear(self, session_id: str):
        """清空某个 session 的全部历史。"""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "DELETE FROM chat_history WHERE session_id = ?", (session_id,)
            )
