# config.py
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    """Parses environment variables from the .env file."""
    SUPABASE_URL: str
    SUPABASE_KEY: str
    STORAGE_BUCKET_NAME: str
    REDIS_URL: str
    
    class Config:
        env_file = ".env"

settings = Settings()