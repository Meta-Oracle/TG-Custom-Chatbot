"""Telegram update handlers."""
import logging

from telegram import Update
from telegram.ext import ContextTypes

import config
from bot.agent import run_agent

logger = logging.getLogger(__name__)


def _session_id(update: Update) -> str:
    """Unique session per user within a specific chat."""
    user_id = update.effective_user.id if update.effective_user else 0
    chat_id = update.effective_chat.id if update.effective_chat else 0
    return f"{chat_id}:{user_id}"


def _is_allowed_chat(update: Update) -> bool:
    if not config.ALLOWED_CHAT_IDS:
        return True
    return update.effective_chat.id in config.ALLOWED_CHAT_IDS


async def handle_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        f"Hi! I'm {config.BOT_NAME}, powered by {config.OLLAMA_MODEL} via Ollama.\n\n"
        "I can:\n"
        "• Record & analyze trade buy/sell signals\n"
        "• Track open positions and win rates\n"
        "• Relay signals to peer bots\n"
        "• Remember our conversation\n\n"
        "Commands:\n"
        "/start — this message\n"
        "/clear — reset your conversation memory\n"
        "/positions — list open tracked positions\n"
        "/analyze — show signal performance stats\n"
        "/help — show this message"
    )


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
    result = analyze_signals.invoke({})
    await update.message.reply_text(result)


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.message.text:
        return

    if not _is_allowed_chat(update):
        return

    sender = update.effective_user
    is_bot = sender.is_bot if sender else False
    text = update.message.text.strip()

    # Always process bot messages in groups (bot-to-bot interaction)
    # For human messages, require a direct reply or @mention in groups
    chat_type = update.effective_chat.type
    is_group = chat_type in ("group", "supergroup")
    bot_username = context.bot.username

    if is_group and not is_bot:
        # Only respond if mentioned or replied to
        mentioned = f"@{bot_username}" in text
        replied_to_us = (
            update.message.reply_to_message is not None
            and update.message.reply_to_message.from_user is not None
            and update.message.reply_to_message.from_user.username == bot_username
        )
        if not mentioned and not replied_to_us:
            return

    source_label = f"@{sender.username}" if (sender and sender.username) else str(sender.id if sender else "unknown")
    session = _session_id(update)

    # For bot signals, prepend context so the agent knows the source
    if is_bot:
        input_text = f"[Signal from bot {source_label}]: {text}"
    else:
        input_text = text

    logger.info("Processing message from %s (bot=%s): %s", source_label, is_bot, text[:80])

    try:
        await context.bot.send_chat_action(
            chat_id=update.effective_chat.id, action="typing"
        )
        response = await run_agent(session, input_text)
        await update.message.reply_text(response)
    except Exception as exc:
        logger.exception("Agent error: %s", exc)
        await update.message.reply_text(f"Error processing your request: {exc}")
