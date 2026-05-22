"""Telegram update handlers."""
import logging

from telegram import Update
from telegram.ext import ContextTypes

import config
from bot.agent import run_agent

logger = logging.getLogger(__name__)

_HELP_TEXT = (
    "Commands:\n"
    "/start — welcome message\n"
    "/help  — show this message\n"
    "/clear — reset your conversation memory\n"
    "/positions — list open tracked positions\n"
    "/analyze [TICKER] — signal performance stats\n"
    "/mode — toggle group response mode (mention-only / all messages)"
)

# Per-chat group response mode: True = respond to everyone, False = mention/reply only
_group_mode_all: dict[int, bool] = {}


def _session_id(update: Update) -> str:
    user_id = update.effective_user.id if update.effective_user else 0
    chat_id = update.effective_chat.id if update.effective_chat else 0
    return f"{chat_id}:{user_id}"


def _is_allowed_chat(update: Update) -> bool:
    if not config.ALLOWED_CHAT_IDS:
        return True
    return update.effective_chat.id in config.ALLOWED_CHAT_IDS


def _display_name(update: Update) -> str:
    user = update.effective_user
    if not user:
        return "Unknown"
    if user.username:
        return f"@{user.username}"
    return user.full_name or str(user.id)


async def handle_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    name = _display_name(update)
    await update.message.reply_text(
        f"Hey {name}! I'm {config.BOT_NAME}, powered by {config.OLLAMA_MODEL} via Ollama.\n\n"
        "I can help you with:\n"
        "• Chatting — just talk to me like a normal AI assistant\n"
        "• Trade signals — I record BUY/SELL signals from bots in this chat\n"
        "• Position tracking — open positions, win rates, P&L stats\n"
        "• Relaying signals to other bots or channels\n"
        "• Remembering our conversation history\n\n"
        + _HELP_TEXT
    )


async def handle_help(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(_HELP_TEXT)


async def handle_clear(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    from bot.tools.memory_tool import clear_history
    clear_history(_session_id(update))
    await update.message.reply_text("Conversation memory cleared.")


async def handle_positions(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    from bot.tools.market_analyzer import list_open_positions
    result = list_open_positions.invoke({})
    await update.message.reply_text(result)


async def handle_analyze(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    from bot.tools.market_analyzer import analyze_signals
    args = context.args
    ticker = args[0].upper() if args else None
    result = analyze_signals.invoke({"ticker": ticker} if ticker else {})
    await update.message.reply_text(result)


async def handle_mode(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat_id = update.effective_chat.id
    current = _group_mode_all.get(chat_id, False)
    _group_mode_all[chat_id] = not current
    new_mode = "all messages" if not current else "mention/reply only"
    await update.message.reply_text(f"Group response mode set to: {new_mode}")


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.message.text:
        return

    if not _is_allowed_chat(update):
        return

    sender = update.effective_user
    if not sender:
        return

    # Ignore our own messages
    if sender.id == context.bot.id:
        return

    is_bot_sender = sender.is_bot
    text = update.message.text.strip()
    chat_id = update.effective_chat.id
    chat_type = update.effective_chat.type
    is_group = chat_type in ("group", "supergroup")
    bot_username = context.bot.username

    if is_group and not is_bot_sender:
        respond_to_all = _group_mode_all.get(chat_id, False)
        if not respond_to_all:
            mentioned = f"@{bot_username}" in text
            replied_to_us = (
                update.message.reply_to_message is not None
                and update.message.reply_to_message.from_user is not None
                and update.message.reply_to_message.from_user.id == context.bot.id
            )
            if not mentioned and not replied_to_us:
                return

    source_label = _display_name(update)
    session = _session_id(update)

    # Tag bot messages so the agent knows they're signals, not user queries
    if is_bot_sender:
        input_text = f"[Signal from bot {source_label}]: {text}"
    else:
        input_text = text

    logger.info("Message from %s (bot=%s) in chat %s: %s", source_label, is_bot_sender, chat_id, text[:80])

    try:
        await context.bot.send_chat_action(chat_id=chat_id, action="typing")
        response = await run_agent(session, input_text)
        await update.message.reply_text(response)
    except Exception as exc:
        logger.exception("Agent error for %s: %s", source_label, exc)
        await update.message.reply_text(f"Something went wrong: {exc}")
