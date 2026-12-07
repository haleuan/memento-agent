"""Runtime configuration for external service integrations."""

import os

from pydantic import (
    AnyHttpUrl,
    BaseModel,
    ConfigDict,
    Field,
    PositiveInt,
    SecretStr,
    field_validator,
)
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_MINERU_API_BASE_URL = "https://mineru.net/api/v4"
MINERU_API_BASE_URL_ENV = "MINERU__API_BASE_URL"
DEFAULT_OPENAI_BASE_URL = "https://api.openai.com/v1"


class OpenAISettings(BaseModel):
    """OpenAI credentials and endpoint."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)

    api_key: SecretStr = Field(min_length=1)
    model: str = Field(min_length=1)
    base_url: AnyHttpUrl = Field(default=AnyHttpUrl(DEFAULT_OPENAI_BASE_URL))

    @field_validator("base_url", mode="before")
    @classmethod
    def default_openai_endpoint(cls, value: object) -> object:
        """Use the default endpoint when the override is blank."""
        return DEFAULT_OPENAI_BASE_URL if value == "" else value


class MineruSettings(BaseModel):
    """MinerU credentials and endpoint."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)

    api_key: SecretStr = Field(min_length=1)
    api_base_url: AnyHttpUrl = Field(default=AnyHttpUrl(DEFAULT_MINERU_API_BASE_URL))


class MementoSettings(BaseModel):
    """Memento runtime limits."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)

    max_model_calls: PositiveInt = 24


class ChatSettings(BaseSettings):
    """Load chat credentials, endpoints, and the root Agent's request limit."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        dotenv_filtering="only_existing",
        env_nested_delimiter="__",
        case_sensitive=False,
        extra="forbid",
        hide_input_in_errors=True,
    )

    openai: OpenAISettings
    mineru: MineruSettings
    memento: MementoSettings = Field(default_factory=MementoSettings)


def resolve_mineru_api_base_url(explicit: str | None = None) -> str:
    """Resolve the MinerU API base URL from runtime configuration.

    Args:
        explicit: Optional URL supplied directly by the caller.

    Returns:
        A base URL without a trailing slash.

    Raises:
        ValueError: If an explicitly supplied or environment URL is empty.
    """
    value = explicit if explicit is not None else os.getenv(MINERU_API_BASE_URL_ENV)
    if value is None:
        value = DEFAULT_MINERU_API_BASE_URL
    value = value.strip()
    if not value:
        raise ValueError("MinerU API base URL must not be empty")
    return value.rstrip("/")
