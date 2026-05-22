# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Running the Bot

```bash
# Install dependencies
pip install -r requirements.txt

# Pull the default Ollama model (must be running locally first)
ollama pull llama3.2

# Start the bot (reads .env automatically)
python -m bot.main
```

The bot requires a `.env` file — copy `.env.example` and fill in `TELEGRAM_BOT_TOKEN` at minimum. All other values have working defaults.

To switch models without editing `.env`:
```bash
OLLAMA_MODEL=mistral python -m bot.main
```

## Architecture

### Request Flow

```
Telegram update
  → bot/handlers.py    (filter, session ID, tag bot messages)
  → bot/agent.py       (LangChain RunnableWithMessageHistory)
  → Ollama / llama3.2  (decides whether to call a tool or reply directly)
  → bot/tools/         (if a tool is called)
  → reply_text()
```

### Key Design Decisions

**Session ID** (`handlers._session_id`): keyed as `"{chat_id}:{user_id}"`. This gives each user their own memory per chat — a user in two different groups has separate histories.

**Bot-to-bot detection**: `sender.is_bot` is checked in `handle_message`. Bot messages are prefixed with `[Signal from bot @username]:` before being passed to the agent, so the LLM knows the source is a signal bot rather than a human query.

**Group response mode**: Per-chat state stored in `_group_mode_all: dict[int, bool]` in `handlers.py` (in-memory, resets on restart). Default is mention/reply-only; `/mode` toggles to respond to all messages. Bot messages in groups are always processed regardless of mode.

**Agent singleton**: `bot/agent.py` builds the `AgentExecutor` once on first call (`get_agent()`) and reuses it. The `RunnableWithMessageHistory` wrapper injects the correct SQLite history per session at invocation time via `configurable={"session_id": ...}`.

**Market data persistence**: Flat JSON file (`market_data.json` by default). Structure is `{"signals": [...], "open_positions": {"TICKER": {...}}}`. `open_positions` is the live index — a BUY adds to it, a SELL removes from it and calculates P&L.

**Outbound messaging**: `bot/tools/bot_messenger.py` holds a module-level reference to the `Application` object (`_telegram_app`), injected at startup via `set_app(app)` in `main.py`. Tools call `_telegram_app.bot.send_message()` directly.

### Adding a New Tool

1. Create the function in `bot/tools/` decorated with `@tool` from `langchain_core.tools`
2. Add it to the `TOOLS` list in `bot/agent.py`
3. Update `_SYSTEM_PROMPT` in `bot/agent.py` if the agent needs guidance on when to call it

Tools that need to send Telegram messages must import `_telegram_app` from `bot.tools.bot_messenger` (already initialized before any tool can be called).

### Configuration (`config.py`)

All values read from environment / `.env` at import time. `ALLOWED_CHAT_IDS` is empty-means-allow-all. `PEER_BOT_USERNAMES` is used by `forward_signal_to_peers` as the default relay targets when none are specified by the agent.

## Persistent State Files

| File | Purpose | Gitignored |
|---|---|---|
| `.env` | Secrets and config | Yes |
| `market_data.json` | Signal history and open positions | Yes |
| `conversation_memory.db` | SQLite chat histories | Yes |

## Telegram Bot API Notes

- Uses `python-telegram-bot` v21 (async, Bot API 7.x).
- `run_polling` is configured with `allowed_updates=["message", "edited_message"]` — add update types here if new handler types are needed (e.g. `callback_query` for inline buttons).
- To receive messages from other bots in a group, the bot does **not** need special permissions — the default `filters.TEXT` handler already accepts bot-authored messages. Telegram only blocks bot→bot DMs, not group messages.
