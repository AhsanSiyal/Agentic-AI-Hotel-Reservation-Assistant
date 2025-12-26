from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    APP_ENV: str = "dev"
    LOG_LEVEL: str = "INFO"

    DATABASE_URL: str
    CHECKPOINT_DSN: str

    # JWT
    JWT_SECRET_KEY: str = Field(default="change-me-in-prod")
    JWT_ALGORITHM: str = Field(default="HS256")
    JWT_ACCESS_TOKEN_EXPIRES_MIN: int = Field(default=60)

    # Rate limiting
    RATE_LIMIT_DEFAULT: str = Field(default="30/minute")
    RATE_LIMIT_CHAT: str = Field(default="10/minute")
    RATE_LIMIT_STORAGE_URL: str = Field(default="redis://localhost:6379/0")

    # OpenAI
    OPENAI_API_KEY: str | None = None
    OPENAI_MODEL: str = "gpt-4o-mini"

    # Azure OpenAI
    AZURE_OPENAI_API_KEY: str | None = None
    AZURE_OPENAI_ENDPOINT: str | None = None
    AZURE_OPENAI_API_VERSION: str | None = None
    AZURE_OPENAI_DEPLOYMENT: str | None = None

    def using_azure(self) -> bool:
        return all([
            self.AZURE_OPENAI_API_KEY,
            self.AZURE_OPENAI_ENDPOINT,
            self.AZURE_OPENAI_API_VERSION,
            self.AZURE_OPENAI_DEPLOYMENT,
        ])

settings = Settings()
