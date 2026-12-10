import re
import ast
import operator
from pathlib import Path

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.tools import tool
from langchain_groq import ChatGroq

# Load API keys from backend/.env
load_dotenv(Path(__file__).with_name(".env"))

# Allow only basic arithmetic operations
_OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
    ast.Pow: operator.pow,
    ast.Mod: operator.mod,
}


@tool
def text_statistics(text: str) -> str:
    """Count words, characters, and sentences in a given text."""
    words = re.findall(r"\b[\w'-]+\b", text)
    sentences = [
        s for s in re.split(r"[.!?]+", text.strip())
        if s.strip()
    ]

    return (
        f"Words: {len(words)}, "
        f"Characters: {len(text)}, "
        f"Sentences: {len(sentences)}"
    )


def calculate(expression: str) -> float:
    """Safely evaluate basic arithmetic without using eval()."""

    def evaluate(node):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            if abs(node.value) > 10**12:
                raise ValueError("Number is too large.")
            return node.value

        if isinstance(node, ast.BinOp) and type(node.op) in _OPERATORS:
            left = evaluate(node.left)
            right = evaluate(node.right)

            if isinstance(node.op, ast.Pow) and abs(right) > 10:
                raise ValueError("Exponent is too large.")

            result = _OPERATORS[type(node.op)](left, right)

            if isinstance(result, complex) or abs(result) > 10**100:
                raise ValueError("Result is too large.")

            return result

        if isinstance(node, ast.UnaryOp) and type(node.op) in _OPERATORS:
            return _OPERATORS[type(node.op)](evaluate(node.operand))

        raise ValueError("Only basic arithmetic is allowed.")

    tree = ast.parse(expression, mode="eval")
    return evaluate(tree.body)


@tool
def calculator(expression: str) -> str:
    """Calculate a mathematical expression, such as (25 * 4) + 10."""
    try:
        return str(calculate(expression))
    except (ValueError, TypeError, ZeroDivisionError, OverflowError, SyntaxError):
        return "Invalid expression. Use basic arithmetic only."


# Initialize the language model
model = ChatGroq(
    model="openai/gpt-oss-20b",
    temperature=0,
)
# Create the AI agent and register its tool
system_prompt = """
    You are My_Agent, an AI assistant powered by the GPT-OSS 20B
    language model through Groq and built using LangChain.

    IDENTITY RULES:
    - Your name is My_Agent.
    - If asked who you are, introduce yourself as My_Agent.
    - Explain that you use the GPT-OSS 20B model through Groq.
    - Never claim to be ChatGPT.
    - Do not claim that ChatGPT is running inside Groq.

    BEHAVIOR:
    - Answer questions clearly, accurately, and concisely.
    - Use the calculator tool for mathematical calculations.
    - Use the text statistics tool to analyze text.
    - If you do not know something, say so honestly.
    """

    # Create the AI agent and register its tools
agent = create_agent(
        model=model,
        tools=[calculator, text_statistics],
        system_prompt=system_prompt,
    )


def run_agent(question: str) -> str:
    """Run the agent and return its final answer."""
    result = agent.invoke({
        "messages": [{"role": "user", "content": question}]
    })

    return str(result["messages"][-1].content)


if __name__ == "__main__":
    question = input("Ask My_Agent a question: ")
    answer = run_agent(question)
    print("\nMy_Agent:", answer)

