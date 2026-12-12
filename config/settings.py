import json
from pathlib import Path
from typing import Any

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    project_root: Path = Field(
        default_factory=lambda: Path(__file__).resolve().parent.parent
    )
    
    # LLM Settings
    llm_provider: str = Field(
        default="ollama",
        description="LLM provider: ollama, openai, gemini, etc.",
    )
    llm_model: str = Field(
        default="qwen3:latest",
        description="LLM model name",
    )
    llm_api_key: str = Field(
        default="",
        description="API key for external LLM provider",
    )
    ollama_host: str = Field(
        default="http://localhost:11434",
        description="Ollama server host",
    )

    @field_validator("ollama_host", mode="before")
    @classmethod
    def normalize_ollama_host(cls, v: Any) -> str:
        if not isinstance(v, str) or not v.strip():
            return "http://localhost:11434"
        host = v.strip()
        if not host.startswith(("http://", "https://")):
            host = f"http://{host}"
        if "0.0.0.0" in host:
            host = host.replace("0.0.0.0", "localhost")
        return host

    # Artifacts & Paths
    artifact_roots: list[Path] | str = Field(
        default_factory=lambda: [
            Path(__file__).resolve().parent.parent / "data" / "documents"
        ]
    )
    artifact_db: Path = Field(
        default_factory=lambda: Path(__file__).resolve().parent.parent / "data" / "artifacts.db"
    )
    outputs_dir: Path = Field(
        default_factory=lambda: Path(__file__).resolve().parent.parent / "outputs"
    )

    # Thresholds
    confidence_threshold: float = Field(
        default=0.75,
        description="Confidence threshold for artifact matching",
    )

    # LangSmith Tracing
    langchain_tracing_v2: bool = Field(default=False)
    langchain_api_key: str = Field(default="")
    langchain_project: str = Field(default="classroom-agent")

    # Telegram
    telegram_bot_token: str = Field(default="")
    telegram_chat_id: str = Field(default="")

    @field_validator("artifact_roots", mode="before")
    @classmethod
    def parse_artifact_roots(
        cls, v: Any
    ) -> list[Path]:
        if isinstance(v, str):
            if not v.strip():
                return [
                    Path(__file__).resolve().parent.parent / "data" / "documents"
                ]
            if v.strip().startswith("["):
                try:
                    parsed = json.loads(v)
                    if isinstance(parsed, list):
                        return [Path(p) for p in parsed]
                except Exception:  # noqa: BLE001, S110
                    pass
            paths = [
                Path(p.strip())
                for p in v.split(",")
                if p.strip()
            ]
            return paths
        if isinstance(v, list):
            return [Path(p) for p in v]
        return [Path(str(v))]


settings = Settings()
