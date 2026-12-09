from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")

    app_env: str = "dev"
    jwt_secret: str = Field(min_length=16)
    jwt_expire_minutes: int = 720
    database_url: str = "postgresql+psycopg://msi:msi@localhost:5432/msi"
    data_dir: Path = ROOT / "data"
    max_upload_mb: int = 200
    rate_limit: str = "120/minute"
    cors_origins: str = "http://localhost:5173"
    retention_days: int = 30

    hf_token: str = ""
    pinecone_api_key: str = ""
    sarvam_api_key: str = ""
    llm_base_url: str = "http://localhost:8000/v1"
    llm_model: str = "RedHatAI/gemma-3-4b-it-quantized.w4a16"

    allowed_audio_ext: tuple[str, ...] = (".wav", ".mp3", ".m4a", ".flac")
    allowed_video_ext: tuple[str, ...] = (".mp4", ".mkv", ".webm", ".mov")

    @property
    def recordings_dir(self) -> Path:
        d = (ROOT / self.data_dir if not self.data_dir.is_absolute() else self.data_dir) / "recordings"
        d.mkdir(parents=True, exist_ok=True)
        return d


@lru_cache
def get_settings() -> Settings:
    return Settings()
