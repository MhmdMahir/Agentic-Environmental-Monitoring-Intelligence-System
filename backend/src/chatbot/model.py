from langchain_google_genai import ChatGoogleGenerativeAI

from src.chatbot.config import chatbot_settings
from src.chatbot.tools import get_database_schema

model = ChatGoogleGenerativeAI(
    model="gemini-3.7-flash",
    temperature=1.0,  # Gemini 3.0+ defaults to 1.0
    max_tokens=None,
    timeout=None,
    max_retries=2,
    api_key=chatbot_settings.GOOGLE_API_KEY,
)

model_with_tools = model.bind_tools([get_database_schema])
