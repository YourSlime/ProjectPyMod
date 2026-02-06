from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    # Настройки приложения
    APP_NAME: str = "Chat Bot Support API"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    
    # Настройки базы данных
    DATABASE_URL: str = "sqlite:///./chat_bot.db"
    
    # Настройки JWT
    SECRET_KEY: str = "your-secret-key-change-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    
    # Настройки бота
    BOT_NAME: str = "MaxiHelper"
    BOT_DEFAULT_RESPONSE: str = "Привет! Я бот поддержки. Чем могу помочь?"
    
    class Config:
        env_file = ".env"


settings = Settings()