"""Settings, read from environment variables or a .env file in the project folder."""

import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    # MySQL: the agent uses the read-only user; db/load_data.py uses the admin user.
    mysql_host: str = os.getenv("MYSQL_HOST", "localhost")
    mysql_port: int = int(os.getenv("MYSQL_PORT", "3306"))
    mysql_database: str = os.getenv("MYSQL_DATABASE", "olist")
    mysql_user: str = os.getenv("MYSQL_USER", "agent_readonly")
    mysql_password: str = os.getenv("MYSQL_PASSWORD", "change_me")
    mysql_admin_user: str = os.getenv("MYSQL_ADMIN_USER", "root")
    mysql_admin_password: str = os.getenv("MYSQL_ADMIN_PASSWORD", "")

    # LLM provider. Any OpenAI-compatible API works: the code uses the OpenAI
    # Python library and only the base URL changes. Defaults are Google
    # Gemini's free tier; for OpenAI itself, set LLM_BASE_URL to empty and use
    # e.g. gpt-4o-mini and text-embedding-3-small.
    llm_api_key: str = os.getenv("LLM_API_KEY", "")
    llm_base_url: str = os.getenv("LLM_BASE_URL",
                                  "https://generativelanguage.googleapis.com/v1beta/openai/")
    chat_model: str = os.getenv("LLM_CHAT_MODEL", "gemini-3.5-flash-lite")
    embedding_model: str = os.getenv("LLM_EMBEDDING_MODEL", "gemini-embedding-001")

    # Agent limits
    max_steps: int = int(os.getenv("AGENT_MAX_STEPS", "8"))
    max_sql_retries: int = int(os.getenv("AGENT_MAX_SQL_RETRIES", "3"))
    max_rows: int = int(os.getenv("AGENT_MAX_ROWS", "200"))
    query_timeout_ms: int = int(os.getenv("AGENT_QUERY_TIMEOUT_MS", "5000"))
    # A query plan that would examine more rows than this is treated as slow.
    slow_query_rows: int = int(os.getenv("AGENT_SLOW_QUERY_ROWS", "10000000"))


settings = Settings()
