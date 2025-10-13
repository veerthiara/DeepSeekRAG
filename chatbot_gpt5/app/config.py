from pydantic_settings import BaseSettings
from pathlib import Path
import os

class Settings(BaseSettings):
    # Database components (automatically loaded from .env)
    DB_HOST: str = os.getenv("DB_HOST", "localhost")
    DB_PORT: int = int(os.getenv("DB_PORT", "5432"))
    DB_NAME: str = os.getenv("DB_NAME", "northwind")
    DB_USER: str = os.getenv("DB_USER", "postgres")
    DB_PASSWORD: str = os.getenv("DB_PASSWORD", "postgres")
    
    
    @property
    def DATABASE_URL(self) -> str:
        """Build DATABASE_URL from individual components"""
        return f"postgresql+psycopg2://{self.DB_USER}:{self.DB_PASSWORD}@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"
    # Embeddings/index
    EMBED_MODEL: str = "sentence-transformers/all-MiniLM-L6-v2"
    VECTOR_DIR: str = "./var/index"
    TOP_K: int = 5

    # --- NEW (Step 2) ---
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    CHAT_MODEL: str = "llama3:8b"     # or "llama2:13b"
    CLASSIFIER_MODEL: str = "llama3:8b"  # can be same as CHAT_MODEL
    TEMPERATURE_SQL: float = 0.1
    TEMPERATURE_CLASSIFY: float = 0.0

    # --- Step 3: SQL Execution Guardrails ---
    READONLY_ROLE: str | None = None   # optional: use a read-only DB user in DATABASE_URL instead
    STATEMENT_TIMEOUT_MS: int = 10000  # 10s
    MAX_ROWS: int = 1000               # hard cap returned rows
    ALLOW_TABLES: set[str] = {
        # keep tight; expand as needed
        "orders", "order_details", "customers", "employees",
        "products", "categories", "shippers", "suppliers",
        "customer_customer_demo", "us_states",
        "customer_demographics", "region", "territories", "employee_territories",
    }
    MAX_REPAIR_ATTEMPTS: int = 10


settings = Settings()
Path(settings.VECTOR_DIR).mkdir(parents=True, exist_ok=True)
