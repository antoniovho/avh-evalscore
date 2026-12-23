from pathlib import Path

import pytest
from pydantic import ValidationError

from evalscore.config import (
    AillmRuntimeProfile,
    AuthSettings,
    CorsSettings,
    OllamaJudgeProfile,
    PostgresDatabaseSettings,
    ProviderProfilesSettings,
    WorkerSettings,
)


class TestPostgresDatabaseSettings:
    def test_when_values_are_configured_expect_asyncpg_url_without_password_in_repr(self) -> None:
        settings = PostgresDatabaseSettings(
            host="postgres.example",
            port=55435,
            name="evalscore",
            user="app",
            password="secret",
        )

        assert (
            str(settings.connection_url)
            == "postgresql+asyncpg://app:***@postgres.example:55435/evalscore"
        )


class TestAillmRuntimeProfile:
    def test_when_turn_limit_is_invalid_expect_configuration_error(self) -> None:
        with pytest.raises(ValidationError, match="max_agent_turns"):
            AillmRuntimeProfile(
                api_base="https://runtime.example",
                api_key="key",
                max_agent_turns=0,
            )


class TestEnvironmentConfiguration:
    def test_when_empty_settings_input_is_validated_expect_environment_loaded(
        self, configured_environment: None
    ) -> None:
        settings = AuthSettings.model_validate({})

        assert settings.issuer == "https://issuer.example"
        assert settings.audience == "evalscore"
        assert str(settings.jwks_url) == "https://issuer.example/jwks"

    def test_when_auth_mock_is_enabled_expect_oidc_settings_to_be_optional(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        monkeypatch.chdir(tmp_path)
        monkeypatch.setenv("AUTH_MOCK_ENABLED", "true")
        for key in ("AUTH_ISSUER", "AUTH_AUDIENCE", "AUTH_JWKS_URL"):
            monkeypatch.delenv(key, raising=False)

        settings = AuthSettings.model_validate({})

        assert settings.mock_enabled is True
        assert settings.mock_subject == "local-user"
        assert settings.jwks_url is None

    def test_when_auth_environment_is_missing_expect_required_settings_error(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        monkeypatch.chdir(tmp_path)
        for key in ("AUTH_ISSUER", "AUTH_AUDIENCE", "AUTH_JWKS_URL"):
            monkeypatch.delenv(key, raising=False)

        with pytest.raises(ValidationError) as raised:
            AuthSettings.model_validate({})

        assert "missing required OIDC settings" in str(raised.value)

    def test_when_provider_maps_are_loaded_expect_typed_profiles_and_redacted_credentials(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv(
            "PROVIDERS_LITELLM_PROFILES",
            '{"judge":{"api_key":"test-model-key","api_base":"https://model.example"}}',
        )
        monkeypatch.setenv(
            "PROVIDERS_HTTP_TARGET_PROFILES",
            '{"target":{"endpoint":"https://target.example",'
            '"authorization":"Bearer test-http-key"}}',
        )
        monkeypatch.setenv(
            "PROVIDERS_AILLM_RUNTIME_PROFILES",
            '{"agent":{"api_key":"test-runtime-key","api_base":"https://agent.example"}}',
        )

        profiles = ProviderProfilesSettings(_env_file=None)

        assert profiles.litellm_profiles["judge"].api_key.get_secret_value() == "test-model-key"
        assert profiles.http_target_profiles["target"].authorization.get_secret_value() == (
            "Bearer test-http-key"
        )
        assert profiles.aillm_runtime_profiles["agent"].max_agent_turns == 8
        assert all(
            credential not in repr(profiles)
            for credential in ("test-model-key", "test-http-key", "test-runtime-key")
        )

    @pytest.mark.parametrize(
        ("setting", "value", "field"),
        [
            ("WORKER_IDLE_POLL_SECONDS", "0", "idle_poll_seconds"),
            ("AUTH_JWKS_CACHE_SECONDS", "1", "jwks_cache_seconds"),
            ("AUTH_JWKS_URL", "not-a-url", "jwks_url"),
        ],
        ids=["invalid-worker-interval", "invalid-jwks-cache", "invalid-jwks-url"],
    )
    def test_when_environment_value_is_invalid_expect_configuration_error(
        self,
        configured_environment: None,
        monkeypatch: pytest.MonkeyPatch,
        setting: str,
        value: str,
        field: str,
    ) -> None:
        monkeypatch.setenv(setting, value)
        settings_class = WorkerSettings if setting.startswith("WORKER_") else AuthSettings

        with pytest.raises(ValidationError, match=field):
            settings_class(_env_file=None)


class TestJudgeProfiles:
    @pytest.mark.parametrize("max_tokens", [0, -1], ids=["zero", "negative"])
    def test_when_ollama_token_limit_is_not_positive_expect_validation_error(
        self, max_tokens: int
    ) -> None:
        with pytest.raises(ValidationError, match="max_tokens"):
            OllamaJudgeProfile(provider="OLLAMA", max_tokens=max_tokens)

    def test_when_profiles_use_providers_expect_discriminated_profiles_with_defaults(
        self,
    ) -> None:
        settings = ProviderProfilesSettings.model_validate(
            {
                "judge_profiles": {
                    "local": {"provider": "OLLAMA"},
                    "openai": {"provider": "OPENAI", "api_key": "sk"},
                }
            }
        )

        local = settings.judge_profiles["local"]
        assert isinstance(local, OllamaJudgeProfile)
        assert str(local.base_url) == "http://localhost:11434/"
        assert settings.judge_profiles["openai"].provider == "OPENAI"

    @pytest.mark.parametrize(
        "profile",
        [
            {"provider": "ANTHROPIC", "api_key": "k"},
            {"provider": "AZURE_OPENAI", "api_key": "k", "api_version": "2024-10-21"},
            {"api_key": "k"},
        ],
        ids=["unknown-provider", "azure-without-endpoint", "missing-provider"],
    )
    def test_when_judge_profile_is_invalid_expect_validation_error(self, profile) -> None:
        with pytest.raises(ValidationError):
            ProviderProfilesSettings.model_validate({"judge_profiles": {"judge": profile}})


class TestCorsSettings:
    def test_when_origins_are_configured_expect_json_list(self, monkeypatch) -> None:
        monkeypatch.setenv("CORS_ALLOWED_ORIGINS", '["http://localhost:5173"]')

        settings = CorsSettings(_env_file=None)

        assert settings.allowed_origins == ["http://localhost:5173"]
