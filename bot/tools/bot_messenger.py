"""Tool that lets the LangChain agent send messages to peer Telegram bots/chats."""
from typing import Optional

from langchain_core.tools import tool

# Injected at startup by main.py
_telegram_app = None


def set_app(app) -> None:
    global _telegram_app
    _telegram_app = app


@tool
async def send_message_to_chat(chat_id: str, message: str) -> str:
    """Send a text message to a Telegram chat ID or username.

    Use this to relay information to another bot or group chat.

    Args:
        chat_id: The target Telegram chat ID (integer) or @username.
        message: The message text to send.

    Returns:
        Confirmation or error string.
    """
    if _telegram_app is None:
        return "Bot application not initialized — cannot send message."
    try:
        await _telegram_app.bot.send_message(chat_id=chat_id, text=message)
        return f"Message sent to {chat_id}."
    except Exception as exc:
        return f"Failed to send message to {chat_id}: {exc}"


@tool
async def forward_signal_to_peers(signal_summary: str, peer_usernames: Optional[list[str]] = None) -> str:
    """Forward a trade signal summary to one or more peer bots or channels.

    Args:
        signal_summary: The formatted signal/analysis text to relay.
        peer_usernames: List of @usernames or chat IDs. If omitted, uses PEER_BOT_USERNAMES from config.

    Returns:
        Summary of which peers were notified.
    """
    import config

    if _telegram_app is None:
        return "Bot application not initialized."

    targets = peer_usernames or config.PEER_BOT_USERNAMES
    if not targets:
        return "No peer bots configured. Add PEER_BOT_USERNAMES to .env."

    results = []
    for target in targets:
        try:
            await _telegram_app.bot.send_message(chat_id=target, text=signal_summary)
            results.append(f"  OK: {target}")
        except Exception as exc:
            results.append(f"  FAIL {target}: {exc}")

    return "Forward results:\n" + "\n".join(results)
