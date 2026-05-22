from dotenv import load_dotenv
import os

load_dotenv(override=True)

TELEGRAM_BOT_TOKEN: str = os.environ["TELEGRAM_BOT_TOKEN"]
OLLAMA_BASE_URL: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_MODEL: str = os.getenv("OLLAMA_MODEL", "llama3.2")
BOT_NAME: str = os.getenv("BOT_NAME", "MainBot")
MARKET_DATA_FILE: str = os.getenv("MARKET_DATA_FILE", "market_data.json")

ALLOWED_CHAT_IDS: list[int] = [
    int(cid.strip())
    for cid in os.getenv("ALLOWED_CHAT_IDS", "").split(",")
    if cid.strip()
]

PEER_BOT_USERNAMES: list[str] = [
    u.strip()
    for u in os.getenv("PEER_BOT_USERNAMES", "").split(",")
    if u.strip()
]
