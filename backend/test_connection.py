import os
from pathlib import Path

from dotenv import load_dotenv
from langchain_groq import ChatGroq
from langsmith import Client

# Load the .env file located beside this script
env_path = Path(__file__).with_name(".env")
load_dotenv(dotenv_path=env_path, override=True)

print("Tracing enabled:", os.getenv("LANGSMITH_TRACING"))
print("Project:", os.getenv("LANGSMITH_PROJECT"))
print("LangSmith key loaded:", bool(os.getenv("LANGSMITH_API_KEY")))
print("Groq key loaded:", bool(os.getenv("GROQ_API_KEY")))

model = ChatGroq(
    model="openai/gpt-oss-20b",
    temperature=0,
)

try:
    response = model.invoke(
        "Say hello in one short sentence."
    )
    print("AI response:", response.content)
finally:
    # Wait for queued traces to be sent before exiting
    Client().flush()
