"""Environment-driven configuration for Evalscore."""

from typing import Annotated, Literal

from pydantic import AnyHttpUrl, BaseModel, Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL


class PostgresDatabaseSettings(BaseSettings):
    """PostgreSQL connection settings loaded from the runtime environment."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_prefix="DATABASE_",
        extra="ignore",
    )

    host: str
    port: int = 5432
    name: str
    user: str
    password: SecretStr
    pool_size: int = 5
    max_overflow: int = 10

    @property
    def connection_url(self) -> URL:
        """Build the async database URL without exposing its password in logs."""
        return URL.create(
            "postgresql+asyncpg",
            username=self.user,
            password=self.password.get_secret_value(),
            host=self.host,
            port=self.port,
            database=self.name,
        )


class LiteLLMProfile(BaseSettings):
    """Credential and endpoint values for a LiteLLM target."""

    api_key: SecretStr
    api_base: AnyHttpUrl | None = None


class HttpTargetProfile(BaseSettings):
    """Fixed HTTP target endpoint that a persisted profile may invoke."""

    endpoint: AnyHttpUrl
    authorization: SecretStr | None = None
    timeout_seconds: float = Field(default=30.0, gt=0, le=300)


class AillmRuntimeProfile(BaseSettings):
    """One AILLM Runtime profile whose virtual key remains in the environment."""

    api_base: AnyHttpUrl
    api_key: SecretStr
    timeout_seconds: float = Field(default=120.0, gt=0, le=300)
    max_agent_turns: int = Field(default=8, ge=1, le=20)


class LiteLLMJudgeProfile(BaseModel):
    """LLM-as-a-judge reached through LiteLLM (a gateway or a provider SDK route)."""

    provider: Literal["LITELLM"]
    api_key: SecretStr
    api_base: AnyHttpUrl | None = None


class OpenAIJudgeProfile(BaseModel):
    """LLM-as-a-judge reached through the OpenAI API or an OpenAI-compatible endpoint."""

    provider: Literal["OPENAI"]
    api_key: SecretStr
    base_url: AnyHttpUrl | None = None


class AzureOpenAIJudgeProfile(BaseModel):
    """LLM-as-a-judge reached through Azure OpenAI deployments."""

    provider: Literal["AZURE_OPENAI"]
    api_key: SecretStr
    endpoint: AnyHttpUrl
    api_version: str = Field(min_length=1)
    deployments: list[str] = Field(default_factory=list)


class OllamaJudgeProfile(BaseModel):
    """LLM-as-a-judge served by a local or remote Ollama instance."""

    provider: Literal["OLLAMA"]
    base_url: AnyHttpUrl = AnyHttpUrl("http://localhost:11434")
    max_tokens: int | None = Field(default=None, gt=0)


JudgeProfile = Annotated[
    LiteLLMJudgeProfile | OpenAIJudgeProfile | AzureOpenAIJudgeProfile | OllamaJudgeProfile,
    Field(discriminator="provider"),
]


class ProviderProfilesSettings(BaseSettings):
    """Named model and target profiles loaded from environment, never persisted in resources."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_prefix="PROVIDERS_",
        extra="ignore",
    )

    litellm_profiles: dict[str, LiteLLMProfile] = Field(default_factory=dict)
    judge_profiles: dict[str, JudgeProfile] = Field(default_factory=dict)
    http_target_profiles: dict[str, HttpTargetProfile] = Field(default_factory=dict)
    aillm_runtime_profiles: dict[str, AillmRuntimeProfile] = Field(default_factory=dict)


class AuthSettings(BaseSettings):
    """OpenID Connect token validation settings loaded from the runtime environment."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_prefix="AUTH_",
        extra="ignore",
    )

    mock_enabled: bool = False
    ingestion_api_key: SecretStr | None = None
    ingestion_header: str = Field(default="X-Evalscore-Ingestion-Key", pattern=r"^[A-Za-z0-9-]+$")
    mock_subject: str = Field(default="local-user", min_length=1)
    issuer: str | None = None
    audience: str | None = None
    jwks_url: AnyHttpUrl | None = None
    jwks_cache_seconds: int = Field(default=300, ge=30, le=3600)

    @model_validator(mode="after")
    def require_oidc_settings_when_not_mocked(self) -> "AuthSettings":
        """Allow local mock identity while requiring OIDC configuration elsewhere."""
        if self.mock_enabled:
            return self
        missing = [
            name
            for name, value in {
                "AUTH_ISSUER": self.issuer,
                "AUTH_AUDIENCE": self.audience,
                "AUTH_JWKS_URL": self.jwks_url,
            }.items()
            if value is None
        ]
        if missing:
            raise ValueError(f"missing required OIDC settings: {', '.join(missing)}")
        return self


class WorkerSettings(BaseSettings):
    """Polling behavior for the in-process asynchronous evaluation worker."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_prefix="WORKER_",
        extra="ignore",
    )

    idle_poll_seconds: float = Field(default=1.0, gt=0, le=60)


class TraceSettings(BaseSettings):
    """Storage safety limits for persisted target outputs and traces."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_prefix="TRACE_",
        extra="ignore",
    )

    max_field_chars: int = Field(default=1_000_000, ge=10_000, le=50_000_000)


class CorsSettings(BaseSettings):
    """Browser origins allowed to call the API (for example the web UI)."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_prefix="CORS_",
        extra="ignore",
    )

    allowed_origins: list[str] = Field(default_factory=list)
