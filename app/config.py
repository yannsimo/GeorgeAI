"""
Configuration de l'application
"""

from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import List


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True
    )

    # Base de données
    DATABASE_URL: str

    # Anthropic
    ANTHROPIC_API_KEY: str

    # Twilio
    TWILIO_ACCOUNT_SID: str
    TWILIO_AUTH_TOKEN: str
    TWILIO_WHATSAPP_NUMBER: str

    # SendGrid (optionnel)
    SENDGRID_API_KEY: str | None = None
    SENDGRID_FROM_EMAIL: str = "noreply@loyerbot.com"

    # SMTP Gmail (optionnel)
    SMTP_USER: str | None = None
    SMTP_PASSWORD: str | None = None

    # Bridge API (optionnel)
    BRIDGE_CLIENT_ID: str | None = None
    BRIDGE_CLIENT_SECRET: str | None = None
    BRIDGE_API_URL: str = "https://api.bridgeapi.io/v2"
    BRIDGE_WEBHOOK_SECRET: str | None = None

    # Redis (optionnel)
    REDIS_URL: str = "redis://localhost:6379/0"

    # Application
    SECRET_KEY: str
    DEBUG: bool = False
    ALLOWED_ORIGINS: str = "http://localhost:3000"
    APP_BASE_URL: str = "http://localhost:8001"

    # Admin
    ADMIN_PHONE: str | None = None
    ADMIN_EMAIL: str | None = None
    ADMIN_NAME: str | None = None
    @property
    def allowed_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.ALLOWED_ORIGINS.split(",")]


settings = Settings()