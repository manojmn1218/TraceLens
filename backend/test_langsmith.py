from dotenv import load_dotenv
from langsmith import traceable

load_dotenv(override=True)

@traceable(name="My_Agent_Connection_Test")
def test_trace():
    return {
        "status": "success",
        "message": "LangSmith tracing is working!"
    }

result = test_trace()
print(result)
