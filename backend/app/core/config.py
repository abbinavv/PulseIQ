from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
    jwt_secret_key: str
    redis_url: str
    jwt_access_token_expire_minutes: int = 15
    jwt_refresh_token_expire_hours: int = 24


settings = Settings()
