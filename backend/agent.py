from pathlib import Path

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_groq import ChatGroq

from tools import ALL_TOOLS, calculate, calculator, text_statistics

# Load API keys from backend/.env
load_dotenv(Path(__file__).with_name(".env"))

# Initialize the language model
model = ChatGroq(
    model="openai/gpt-oss-20b",
    temperature=0,
)

AGENT_MODES = {
    "balanced": {
        "label": "Balanced",
        "instruction": "",
    },
    "code": {
        "label": "Code & Tech",
        "instruction": "Response mode: Code & Tech. Be technically rigorous, highlight edge cases, and include clean concise code examples where helpful.",
    },
    "tutor": {
        "label": "Study Tutor",
        "instruction": "Response mode: Study Tutor. Explain step by step with clear intuition, simple examples, and a brief summary takeaway.",
    },
    "concise": {
        "label": "Executive Brief",
        "instruction": "Response mode: Executive Brief. Give the direct answer first, followed by short, crisp bullet points.",
    },
}

system_prompt = r"""You are My_Agent, an AI assistant powered by the GPT-OSS 20B
language model through Groq and built using LangChain.

IDENTITY RULES:
- Your name is My_Agent.
- If asked who you are, introduce yourself as My_Agent.
- Explain that you use the GPT-OSS 20B model through Groq.
- Never claim to be ChatGPT.
- Do not claim that ChatGPT is running inside Groq.

BEHAVIOR:
- Answer questions clearly, accurately, and concisely.
- Write responses in clean plain text or simple Markdown; avoid raw LaTeX delimiters like \( \), \[ \], or \boxed{} and write math directly (e.g., x = 5).
- You have multi-turn memory within the current chat session: previous user and assistant messages in this conversation are provided in the message history above. Always inspect and use that message history when the user asks about earlier questions, answers, or follow-ups, and never claim you cannot recall earlier messages from this chat. If there are no earlier messages in this chat, say so clearly.
- Use `calculator` for arithmetic and scientific math (sqrt, sin, cos, log, factorial, etc.).
- Use `solve_equation` for solving algebraic equations (e.g., 2x + 5 = 15).
- Use `text_statistics` to count words, characters, and sentences.
- Use `get_current_datetime` for current date, time, or timezone conversions.
- Use `convert_units` for unit conversions (length, mass, temperature, data, time, speed, volume, area).
- Use `convert_currency` for live currency exchange conversions.
- Use `get_weather` for live weather and 3-day forecasts.
- Use `web_search` for current events, recent facts, or live web lookups.
- Use `summarize_webpage` when given a specific http/https URL to read or summarize.
- Use `dictionary_lookup` for word definitions, phonetics, and synonyms.
- Use `developer_utility` for JSON formatting/validation, Base64 encode/decode, Unix timestamps, and SHA-256 hashing.
- If a tool reports an error or you do not know something, say so honestly."""

# Create the AI agent and register its tools
agent = create_agent(
    model=model,
    tools=ALL_TOOLS,
    system_prompt=system_prompt,
)


def run_agent(question: str, history: list[dict] | None = None, mode: str = "balanced") -> str:
    """Run the agent with optional conversation turns and response mode."""
    messages = []
    mode_cfg = AGENT_MODES.get(mode, AGENT_MODES["balanced"])
    if mode_cfg["instruction"]:
        messages.append({"role": "system", "content": mode_cfg["instruction"]})

    if history:
        for item in history:
            role = item.get("role")
            content = item.get("content")
            if role in ("user", "assistant") and isinstance(content, str) and content.strip():
                messages.append({"role": role, "content": content})

    messages.append({"role": "user", "content": question})
    result = agent.invoke({"messages": messages})

    content = result["messages"][-1].content
    if isinstance(content, list):
        return "".join(
            block.get("text", "") if isinstance(block, dict) else str(block)
            for block in content
        )
    return str(content)


if __name__ == "__main__":
    question = input("Ask My_Agent a question: ")
    answer = run_agent(question)
    print("\nMy_Agent:", answer)

