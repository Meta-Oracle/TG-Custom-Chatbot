"""LangChain agent backed by Ollama with full tool calling."""
from langchain_ollama import ChatOllama
from langchain.agents import AgentExecutor, create_tool_calling_agent
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.runnables.history import RunnableWithMessageHistory

import config
from bot.tools.market_analyzer import record_signal, analyze_signals, list_open_positions
from bot.tools.bot_messenger import send_message_to_chat, forward_signal_to_peers
from bot.tools.memory_tool import get_history

TOOLS = [
    record_signal,
    analyze_signals,
    list_open_positions,
    send_message_to_chat,
    forward_signal_to_peers,
]

_SYSTEM_PROMPT = """\
You are {bot_name}, an intelligent Telegram assistant. You talk with both human users and other bots.

You are helpful, friendly, and direct. You can answer general questions, have normal conversations, \
and also use your specialized tools when relevant.

Specialized capabilities (use tools when these come up):
- Record and analyze market buy/sell signals (record_signal, analyze_signals, list_open_positions)
- Relay information to other bots or Telegram channels (send_message_to_chat, forward_signal_to_peers)

Rules:
- If a message looks like a trade signal (BUY/SELL/LONG/SHORT with a ticker and price), \
call record_signal automatically, then summarize what you recorded.
- If a user asks for stats, positions, or analysis, call the appropriate tool.
- For everything else (general questions, chat, explanations), just answer naturally without using tools.
- Keep responses concise. Format numbers and lists clearly.
- Remember context from earlier in the conversation.
"""

_PROMPT = ChatPromptTemplate.from_messages([
    ("system", _SYSTEM_PROMPT),
    MessagesPlaceholder("chat_history"),
    ("human", "{input}"),
    MessagesPlaceholder("agent_scratchpad"),
])


def build_agent_executor() -> RunnableWithMessageHistory:
    llm = ChatOllama(
        model=config.OLLAMA_MODEL,
        base_url=config.OLLAMA_BASE_URL,
        temperature=0.2,
    )

    agent = create_tool_calling_agent(llm, TOOLS, _PROMPT)
    executor = AgentExecutor(
        agent=agent,
        tools=TOOLS,
        verbose=False,
        handle_parsing_errors=True,
        max_iterations=6,
    )

    return RunnableWithMessageHistory(
        executor,
        get_history,
        input_messages_key="input",
        history_messages_key="chat_history",
    )


# Module-level singleton
_agent: RunnableWithMessageHistory | None = None


def get_agent() -> RunnableWithMessageHistory:
    global _agent
    if _agent is None:
        _agent = build_agent_executor()
    return _agent


async def run_agent(session_id: str, user_input: str) -> str:
    agent = get_agent()
    result = await agent.ainvoke(
        {"input": user_input, "bot_name": config.BOT_NAME},
        config={"configurable": {"session_id": session_id}},
    )
    return result.get("output", "No response generated.")
