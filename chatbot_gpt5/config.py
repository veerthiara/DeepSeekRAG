from pydantic_settings import BaseSettings
from pathlib import Path

class Settings(BaseSettings):
    # Postgres with your Northwind data
    DATABASE_URL: str = "postgresql+psycopg2://postgres:postgres@localhost:5432/northwind"
    # Embeddings/index
    EMBED_MODEL: str = "sentence-transformers/all-MiniLM-L6-v2"
    VECTOR_DIR: str = "./var/index"
    TOP_K: int = 5

settings = Settings()
Path(settings.VECTOR_DIR).mkdir(parents=True, exist_ok=True)
