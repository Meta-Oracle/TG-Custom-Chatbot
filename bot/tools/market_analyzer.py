"""
Market buy/sell signal analyzer tool.

Parses and tracks buy/sell signals posted in Telegram groups,
then provides analysis summaries (win rate, avg gain/loss, open positions).
"""
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from langchain_core.tools import tool

import config


def _load_data() -> dict:
    path = Path(config.MARKET_DATA_FILE)
    if path.exists():
        with open(path) as f:
            return json.load(f)
    return {"signals": [], "open_positions": {}}


def _save_data(data: dict) -> None:
    with open(config.MARKET_DATA_FILE, "w") as f:
        json.dump(data, f, indent=2, default=str)


# Patterns for common signal formats posted by signal bots in TG groups
_BUY_PATTERN = re.compile(
    r"(?:BUY|LONG)\s+(?P<ticker>[A-Z]{1,10}(?:/USDT|/BTC|/USD)?)"
    r".*?(?:@|at|entry[:\s]*)\s*\$?(?P<price>[\d.]+)"
    r"(?:.*?(?:TP|target)[:\s]*\$?(?P<tp>[\d.]+))?",
    re.IGNORECASE | re.DOTALL,
)
_SELL_PATTERN = re.compile(
    r"(?:SELL|SHORT|CLOSE)\s+(?P<ticker>[A-Z]{1,10}(?:/USDT|/BTC|/USD)?)"
    r".*?(?:@|at|exit[:\s]*)\s*\$?(?P<price>[\d.]+)",
    re.IGNORECASE | re.DOTALL,
)


@tool
def record_signal(message: str, source_bot: str = "unknown") -> str:
    """Parse a buy or sell signal from a message and record it for analysis.

    Args:
        message: The raw signal message text from a Telegram bot.
        source_bot: Username of the bot that sent the signal.

    Returns:
        Confirmation of what was recorded, or a note that no signal was found.
    """
    data = _load_data()
    now = datetime.now(timezone.utc).isoformat()

    buy_match = _BUY_PATTERN.search(message)
    sell_match = _SELL_PATTERN.search(message)

    if buy_match:
        ticker = buy_match.group("ticker").upper()
        price = float(buy_match.group("price"))
        tp = float(buy_match.group("tp")) if buy_match.group("tp") else None
        signal = {
            "type": "BUY",
            "ticker": ticker,
            "price": price,
            "tp": tp,
            "source": source_bot,
            "timestamp": now,
            "closed": False,
            "result_pct": None,
        }
        data["signals"].append(signal)
        data["open_positions"][ticker] = signal
        _save_data(data)
        return f"Recorded BUY signal: {ticker} @ {price}" + (f", TP: {tp}" if tp else "")

    if sell_match:
        ticker = sell_match.group("ticker").upper()
        price = float(sell_match.group("price"))
        result_msg = f"Recorded SELL/CLOSE for {ticker} @ {price}"

        if ticker in data["open_positions"]:
            entry = data["open_positions"].pop(ticker)
            entry_price = entry["price"]
            pct = round((price - entry_price) / entry_price * 100, 2)
            signal = {
                "type": "SELL",
                "ticker": ticker,
                "price": price,
                "source": source_bot,
                "timestamp": now,
                "closed": True,
                "result_pct": pct,
                "entry_ref": entry["timestamp"],
            }
            data["signals"].append(signal)
            # mark original buy as closed
            for s in data["signals"]:
                if s["timestamp"] == entry["timestamp"]:
                    s["closed"] = True
                    s["result_pct"] = pct
            result_msg += f" | Result: {'+' if pct >= 0 else ''}{pct}%"
        else:
            data["signals"].append({
                "type": "SELL",
                "ticker": ticker,
                "price": price,
                "source": source_bot,
                "timestamp": now,
                "closed": True,
                "result_pct": None,
            })

        _save_data(data)
        return result_msg

    return "No recognizable buy/sell signal found in the message."


@tool
def analyze_signals(ticker: Optional[str] = None, source_bot: Optional[str] = None) -> str:
    """Analyze recorded buy/sell signals and return performance statistics.

    Args:
        ticker: Filter by a specific ticker symbol (e.g. 'BTC/USDT'). Optional.
        source_bot: Filter by the source signal bot username. Optional.

    Returns:
        A summary with win rate, average gain/loss, and open positions.
    """
    data = _load_data()
    signals = data["signals"]

    if ticker:
        signals = [s for s in signals if s["ticker"] == ticker.upper()]
    if source_bot:
        signals = [s for s in signals if s["source"] == source_bot]

    closed = [s for s in signals if s["closed"] and s.get("result_pct") is not None]
    open_pos = data["open_positions"]

    if not closed and not open_pos:
        return "No signal data recorded yet. Use record_signal to add signals."

    wins = [s for s in closed if s["result_pct"] >= 0]
    losses = [s for s in closed if s["result_pct"] < 0]
    win_rate = len(wins) / len(closed) * 100 if closed else 0
    avg_gain = sum(s["result_pct"] for s in wins) / len(wins) if wins else 0
    avg_loss = sum(s["result_pct"] for s in losses) / len(losses) if losses else 0

    lines = [
        f"Signal Analysis {'for ' + ticker.upper() if ticker else '(all tickers)'}",
        f"Closed trades : {len(closed)} | Wins: {len(wins)} | Losses: {len(losses)}",
        f"Win rate      : {win_rate:.1f}%",
        f"Avg gain      : +{avg_gain:.2f}%",
        f"Avg loss      : {avg_loss:.2f}%",
        "",
        f"Open positions ({len(open_pos)}):",
    ]
    for sym, pos in open_pos.items():
        lines.append(f"  {sym} — BUY @ {pos['price']} | Source: {pos['source']}")

    if not open_pos:
        lines.append("  (none)")

    return "\n".join(lines)


@tool
def list_open_positions() -> str:
    """List all currently open buy positions being tracked.

    Returns:
        A formatted list of open positions with entry price and source bot.
    """
    data = _load_data()
    positions = data.get("open_positions", {})

    if not positions:
        return "No open positions currently tracked."

    lines = [f"Open positions ({len(positions)}):"]
    for ticker, pos in positions.items():
        lines.append(
            f"  {ticker} — entry: {pos['price']} | "
            f"source: {pos['source']} | "
            f"opened: {pos['timestamp'][:10]}"
        )
    return "\n".join(lines)
