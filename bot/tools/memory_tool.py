"""Per-user/per-chat conversation memory (in-memory, keyed by session ID)."""
from langchain_core.chat_history import BaseChatMessageHistory
from langchain_core.messages import BaseMessage


class _SimpleHistory(BaseChatMessageHistory):
    def __init__(self) -> None:
        self.messages: list[BaseMessage] = []

    def add_messages(self, messages: list[BaseMessage]) -> None:
        self.messages.extend(messages)

    def clear(self) -> None:
        self.messages = []


_histories: dict[str, _SimpleHistory] = {}


def get_history(session_id: str) -> BaseChatMessageHistory:
    if session_id not in _histories:
        _histories[session_id] = _SimpleHistory()
    return _histories[session_id]


def clear_history(session_id: str) -> None:
    _histories.pop(session_id, None)
