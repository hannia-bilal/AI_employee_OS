from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central configuration, loaded from environment variables / .env file."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # LLM keys
    ANTHROPIC_API_KEY: str = ""
    OPENAI_API_KEY: str = ""

    # Storage
    CHROMA_DB_PATH: str = "./data/chroma"
    UPLOAD_DIR: str = "./data/uploads"
    MAX_FILE_SIZE_MB: int = 25

    # Transcription
    WHISPER_LOCAL_MODEL: str = "base"

    # Embeddings / chunking
    EMBEDDING_MODEL: str = "all-MiniLM-L6-v2"
    CHUNK_SIZE: int = 800
    CHUNK_OVERLAP: int = 150
    QA_TOP_K: int = 5

    # Claude model used for Q&A + summarization
    CLAUDE_MODEL: str = "claude-sonnet-5"


settings = Settings()
