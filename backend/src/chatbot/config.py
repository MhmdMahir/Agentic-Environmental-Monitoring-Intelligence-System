from pydantic_settings import BaseSettings, SettingsConfigDict


class ChatbotConfig(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    DATABASE_URL: str = "postgresql://admin:123123@localhost:5432/armstrong"
    GOOGLE_API_KEY: str = ""


chatbot_settings = ChatbotConfig()
