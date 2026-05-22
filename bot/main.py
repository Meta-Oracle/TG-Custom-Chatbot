"""Entry point — builds and runs the Telegram bot."""
import logging

from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    filters,
)

import config
from bot.handlers import (
    handle_analyze,
    handle_clear,
    handle_help,
    handle_message,
    handle_mode,
    handle_positions,
    handle_start,
)
from bot.tools.bot_messenger import set_app

logging.basicConfig(
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)


def main() -> None:
    app = (
        Application.builder()
        .token(config.TELEGRAM_BOT_TOKEN)
        .build()
    )

    # Inject the app reference into the bot-messenger tool
    set_app(app)

    # Commands
    app.add_handler(CommandHandler("start", handle_start))
    app.add_handler(CommandHandler("help", handle_help))
    app.add_handler(CommandHandler("clear", handle_clear))
    app.add_handler(CommandHandler("positions", handle_positions))
    app.add_handler(CommandHandler("analyze", handle_analyze))
    app.add_handler(CommandHandler("mode", handle_mode))

    # All text messages — including those from other bots
    # filters.ALL includes bot messages; filters.TEXT excludes commands
    app.add_handler(
        MessageHandler(filters.TEXT & (~filters.COMMAND), handle_message)
    )

    logger.info("Starting %s with model %s", config.BOT_NAME, config.OLLAMA_MODEL)
    app.run_polling(
        allowed_updates=[
            "message",
            "edited_message",
        ],
        drop_pending_updates=True,
    )


if __name__ == "__main__":
    main()
