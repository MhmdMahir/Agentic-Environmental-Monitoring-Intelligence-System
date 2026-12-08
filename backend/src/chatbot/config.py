from pydantic_settings import BaseSettings, SettingsConfigDict


class ChatbotConfig(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    DATABASE_URL: str  # required: set in backend/.env
    OPENROUTER_API_KEY: str = ""
    OPENROUTER_MODEL: str = "z-ai/glm-5.3-flash"
    MLFLOW_TRACKING_URI: str = (
        ""  # set (dev: http://localhost:5001) to trace chatbot runs to the "chatbot" experiment
    )
    # Comma-separated providers to pin OPENROUTER_MODEL to; empty = OpenRouter's routing.
    OPENROUTER_PROVIDER: str = "open-inference/fp4,wafer/us"


chatbot_settings = ChatbotConfig()
