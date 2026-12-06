from evalscore.config import AillmRuntimeProfile, LiteLLMProfile, ProviderProfilesSettings
from evalscore.domain.model.evaluations.evaluation import (
    Evaluation,
)


def _get_litellm_profile(
    profiles: ProviderProfilesSettings,
    profile_name: str,
) -> LiteLLMProfile:
    try:
        return profiles.litellm_profiles[profile_name]
    except KeyError as error:
        raise RuntimeError(f"LiteLLM profile '{profile_name}' is not configured") from error


def _get_aillm_runtime_profile(
    profiles: ProviderProfilesSettings,
    profile_name: str,
) -> AillmRuntimeProfile:
    try:
        return profiles.aillm_runtime_profiles[profile_name]
    except KeyError as error:
        raise RuntimeError(f"AILLM Runtime profile '{profile_name}' is not configured") from error


def _required_target_model(evaluation: Evaluation) -> str:
    """Return the model configured for a model-backed evaluation target."""
    model = evaluation.target.model
    if model is None:
        raise RuntimeError("model-backed evaluation targets must define a model")
    return model
