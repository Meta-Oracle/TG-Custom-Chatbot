"""Per-user/per-chat conversation memory backed by SQLite."""
from langchain_community.chat_message_histories import SQLChatMessageHistory
from langchain_core.chat_history import BaseChatMessageHistory


_histories: dict[str, SQLChatMessageHistory] = {}
_DB_URL = "sqlite:///conversation_memory.db"


def get_history(session_id: str) -> BaseChatMessageHistory:
    if session_id not in _histories:
        _histories[session_id] = SQLChatMessageHistory(
            session_id=session_id,
            connection=_DB_URL,
        )
    return _histories[session_id]


def clear_history(session_id: str) -> None:
    history = get_history(session_id)
    history.clear()
    _histories.pop(session_id, None)
