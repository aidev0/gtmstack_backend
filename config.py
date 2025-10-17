from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    database_url: str
    clay_api_key: str
    salesforce_username: str
    salesforce_password: str
    salesforce_security_token: str
    anthropic_api_key: str
    secret_key: str

    class Config:
        env_file = ".env"


@lru_cache()
def get_settings():
    return Settings()
