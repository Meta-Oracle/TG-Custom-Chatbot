"""Run this to diagnose why the bot isn't responding."""
import asyncio
import sys

async def main():
    errors = []

    # 1. Check .env / config
    print("1. Checking config...")
    try:
        import config
        print(f"   Token  : {config.TELEGRAM_BOT_TOKEN[:10]}...")
        print(f"   Ollama : {config.OLLAMA_BASE_URL}")
        print(f"   Model  : {config.OLLAMA_MODEL}")
    except KeyError as e:
        errors.append(f"Missing env var: {e}. Copy .env.example to .env and fill it in.")

    # 2. Check Telegram token is valid
    print("\n2. Checking Telegram token...")
    try:
        from telegram import Bot
        bot = Bot(token=config.TELEGRAM_BOT_TOKEN)
        me = await bot.get_me()
        print(f"   Bot username : @{me.username}")
        print(f"   Bot name     : {me.first_name}")
    except Exception as e:
        errors.append(f"Telegram token invalid or network error: {e}")

    # 3. Check Ollama is running
    print("\n3. Checking Ollama...")
    try:
        import aiohttp
        async with aiohttp.ClientSession() as session:
            async with session.get(f"{config.OLLAMA_BASE_URL}/api/tags", timeout=aiohttp.ClientTimeout(total=5)) as resp:
                data = await resp.json()
                models = [m["name"] for m in data.get("models", [])]
                print(f"   Ollama is running. Available models: {models}")
                if not any(config.OLLAMA_MODEL in m for m in models):
                    errors.append(f"Model '{config.OLLAMA_MODEL}' not found. Run: ollama pull {config.OLLAMA_MODEL}")
                else:
                    print(f"   Model '{config.OLLAMA_MODEL}' is available.")
    except Exception as e:
        errors.append(f"Ollama not reachable at {config.OLLAMA_BASE_URL}: {e}\n   Fix: run 'ollama serve' in a separate terminal.")

    # 4. Quick agent smoke test
    print("\n4. Testing LangChain agent (quick)...")
    try:
        from bot.agent import run_agent
        result = await run_agent("diagnose:0", "Say hello in one word.")
        print(f"   Agent responded: {result[:80]}")
    except Exception as e:
        errors.append(f"Agent failed: {e}")

    # Summary
    print("\n" + "="*50)
    if errors:
        print("ISSUES FOUND:")
        for i, err in enumerate(errors, 1):
            print(f"  {i}. {err}")
        sys.exit(1)
    else:
        print("All checks passed. The bot should work.")
        print("Make sure you start it with: python -m bot.main")

asyncio.run(main())
