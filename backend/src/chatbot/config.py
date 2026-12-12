from pydantic_settings import BaseSettings, SettingsConfigDict


class ChatbotConfig(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    DATABASE_URL: str  # required: set in backend/.env
    CHAT_DATABASE_URL: str = ""
    GOOGLE_API_KEY: str = ""


chatbot_settings = ChatbotConfig()
