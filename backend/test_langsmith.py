from pathlib import Path

from dotenv import load_dotenv
from langsmith import Client, traceable

load_dotenv(dotenv_path=Path(__file__).with_name(".env"), override=True)


@traceable(name="My_Agent_Connection_Test")
def test_trace():
    return {
        "status": "success",
        "message": "LangSmith tracing is working!",
    }


if __name__ == "__main__":
    try:
        result = test_trace()
        print(result)
    finally:
        Client().flush()
