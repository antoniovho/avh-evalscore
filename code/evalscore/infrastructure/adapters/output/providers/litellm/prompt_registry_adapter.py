"""Read prompts live from the prompt registry of a LiteLLM Gateway."""

import re
from collections.abc import Mapping
from datetime import datetime
from urllib.parse import quote

import httpx

from evalscore.application.ports.output.providers.remote_prompt_registry_port import (
    RemotePromptRegistryPort,
)
from evalscore.application.services.availability import AvailabilityStatus
from evalscore.application.services.prompts import (
    ProfilePrompts,
    RemotePrompt,
    RemotePromptDescriptor,
)
from evalscore.config import LiteLLMProfile, ProviderProfilesSettings
from evalscore.domain.model.evaluations.evaluation import TargetKind
from evalscore.domain.model.exceptions.entity_not_found_error import EntityNotFoundError
from evalscore.domain.model.exceptions.evaluation_configuration_unavailable_error import (
    EvaluationConfigurationUnavailableError,
)
from evalscore.domain.model.exceptions.validation_error import ValidationError
from evalscore.domain.model.prompts.prompt_reference import MAX_PROMPT_TEMPLATE_LENGTH

_TIMEOUT_SECONDS = 10.0
_GATEWAY = "the LiteLLM Gateway"
_NO_GATEWAY = "the profile does not define a LiteLLM Gateway URL"
_MAX_LISTED_PROMPTS = 1000
_MAX_LABEL_LENGTH = 100
_REMOTE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,254}")
_VERSION_SUFFIX = re.compile(r"\.v(\d+)$")
_NOT_FOUND_STATUSES = frozenset({400, 404})


class LiteLLMPromptRegistryAdapter(RemotePromptRegistryPort):
    """Expose the gateway prompt registry of LITELLM target profiles, read-only."""

    def __init__(self, profiles: ProviderProfilesSettings) -> None:
        self._profiles = profiles

    async def list_prompts(self, kind: TargetKind, profile: str) -> ProfilePrompts | None:
        if kind is not TargetKind.LITELLM:
            if not self._is_configured(kind, profile):
                return None
            return _unknown(profile, f"{kind.value} targets do not expose prompts")
        litellm = self._profiles.litellm_profiles.get(profile)
        if litellm is None:
            return None
        if litellm.api_base is None:
            return _unknown(profile, _NO_GATEWAY)
        try:
            response = await _get(litellm, "/prompts/list")
        except httpx.HTTPError:
            return _unavailable(profile, f"{_GATEWAY} did not respond")
        if response.status_code != 200:
            return _unavailable(profile, f"{_GATEWAY} returned HTTP {response.status_code}")
        payload = _json_object(response)
        entries = payload.get("prompts") if payload is not None else None
        if not isinstance(entries, list):
            return _unavailable(profile, f"{_GATEWAY} returned an invalid prompt list")
        descriptors = [
            descriptor
            for entry in entries
            if isinstance(entry, Mapping)
            for descriptor in (_descriptor(entry),)
            if descriptor is not None
        ]
        descriptors.sort(key=lambda descriptor: descriptor.identifier)
        return ProfilePrompts(
            profile=profile,
            status=AvailabilityStatus.AVAILABLE,
            prompts=tuple(descriptors[:_MAX_LISTED_PROMPTS]),
        )

    async def get_prompt(self, kind: TargetKind, profile: str, prompt_id: str) -> RemotePrompt:
        litellm = self._require_gateway_profile(kind, profile)
        if not _REMOTE_ID.fullmatch(prompt_id):
            raise ValidationError("the prompt identifier is invalid")
        try:
            response = await _get(litellm, f"/prompts/{quote(prompt_id, safe='')}/info")
        except httpx.HTTPError as error:
            raise EvaluationConfigurationUnavailableError(f"{_GATEWAY} did not respond") from error
        if response.status_code in _NOT_FOUND_STATUSES:
            raise EntityNotFoundError("prompt", prompt_id, scope=f"target profile '{profile}'")
        if response.status_code != 200:
            raise EvaluationConfigurationUnavailableError(
                f"{_GATEWAY} returned HTTP {response.status_code}"
            )
        payload = _json_object(response)
        spec = payload.get("prompt_spec") if payload is not None else None
        if payload is None or not isinstance(spec, Mapping):
            raise EvaluationConfigurationUnavailableError(f"{_GATEWAY} returned an invalid prompt")
        environment = _label(spec.get("environment"))
        return RemotePrompt(
            profile=profile,
            identifier=prompt_id,
            version=_version(spec, prompt_id) or 1,
            prompt_type=_prompt_type(spec),
            template=_template(payload.get("raw_prompt_template")),
            environments=(environment,) if environment is not None else (),
        )

    def _require_gateway_profile(self, kind: TargetKind, profile: str) -> LiteLLMProfile:
        if kind is not TargetKind.LITELLM:
            if not self._is_configured(kind, profile):
                raise EntityNotFoundError("target profile", profile, scope=f"{kind.value} targets")
            raise ValidationError(f"{kind.value} targets do not expose prompts")
        litellm = self._profiles.litellm_profiles.get(profile)
        if litellm is None:
            raise EntityNotFoundError("target profile", profile, scope=f"{kind.value} targets")
        if litellm.api_base is None:
            raise ValidationError(f"target profile '{profile}': {_NO_GATEWAY}")
        return litellm

    def _is_configured(self, kind: TargetKind, profile: str) -> bool:
        profiles_by_kind: Mapping[TargetKind, Mapping[str, object]] = {
            TargetKind.LITELLM: self._profiles.litellm_profiles,
            TargetKind.HTTP: self._profiles.http_target_profiles,
            TargetKind.AILLM_RUNTIME: self._profiles.aillm_runtime_profiles,
        }
        return profile in profiles_by_kind[kind]


async def _get(profile: LiteLLMProfile, path: str) -> httpx.Response:
    url = f"{str(profile.api_base).rstrip('/')}{path}"
    headers = {"Authorization": f"Bearer {profile.api_key.get_secret_value()}"}
    async with httpx.AsyncClient(follow_redirects=False, timeout=_TIMEOUT_SECONDS) as client:
        return await client.get(url, headers=headers)


def _json_object(response: httpx.Response) -> Mapping[str, object] | None:
    try:
        payload = response.json()
    except ValueError:
        return None
    return payload if isinstance(payload, Mapping) else None


def _descriptor(entry: Mapping[str, object]) -> RemotePromptDescriptor | None:
    identifier = entry.get("prompt_id")
    if not isinstance(identifier, str) or not _REMOTE_ID.fullmatch(identifier):
        return None
    return RemotePromptDescriptor(
        identifier=identifier,
        version=_version(entry, identifier),
        prompt_type=_prompt_type(entry),
        environment=_label(entry.get("environment")),
        updated_at=_datetime(entry.get("updated_at")),
    )


def _version(spec: Mapping[str, object], identifier: str) -> int | None:
    version = spec.get("version")
    if isinstance(version, int) and not isinstance(version, bool) and version >= 1:
        return version
    suffix = _VERSION_SUFFIX.search(identifier)
    return int(suffix.group(1)) if suffix is not None and int(suffix.group(1)) >= 1 else None


def _prompt_type(spec: Mapping[str, object]) -> str | None:
    info = spec.get("prompt_info")
    return _label(info.get("prompt_type")) if isinstance(info, Mapping) else None


def _template(raw: object) -> str | None:
    if not isinstance(raw, Mapping):
        return None
    content = raw.get("content")
    if not isinstance(content, str) or len(content) > MAX_PROMPT_TEMPLATE_LENGTH:
        return None
    return content


def _label(value: object) -> str | None:
    if not isinstance(value, str) or not value or len(value) > _MAX_LABEL_LENGTH:
        return None
    return value


def _datetime(value: object) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def _unknown(profile: str, detail: str) -> ProfilePrompts:
    return ProfilePrompts(profile=profile, status=AvailabilityStatus.UNKNOWN, detail=detail)


def _unavailable(profile: str, detail: str) -> ProfilePrompts:
    return ProfilePrompts(profile=profile, status=AvailabilityStatus.UNAVAILABLE, detail=detail)
