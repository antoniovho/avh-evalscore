# coding: utf-8

from typing import ClassVar, Dict, List, Tuple  # noqa: F401
from typing import Optional
from typing_extensions import Annotated
from pydantic import Field

from pydantic import Field
from typing import Optional
from typing_extensions import Annotated
from avh_evalscore_server.models.error_details import ErrorDetails
from avh_evalscore_server.models.judge_profile_catalog import JudgeProfileCatalog
from avh_evalscore_server.models.metric_catalog import MetricCatalog
from avh_evalscore_server.models.profile_models import ProfileModels
from avh_evalscore_server.models.profile_prompts import ProfilePrompts
from avh_evalscore_server.models.remote_prompt import RemotePrompt
from avh_evalscore_server.models.target_kind import TargetKind
from avh_evalscore_server.models.target_profile_catalog import TargetProfileCatalog
from avh_evalscore_server.security_api import get_token_bearerAuth

class BaseCatalogApi:
    subclasses: ClassVar[Tuple] = ()

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        BaseCatalogApi.subclasses = BaseCatalogApi.subclasses + (cls,)
    async def list_catalog_metrics(
        self,
    ) -> MetricCatalog:
        """Returns each supported metric with its family, case kinds, required case fields, configuration parameters and judge requirements."""
        ...


    async def list_judge_profiles(
        self,
    ) -> JudgeProfileCatalog:
        """Returns the judge profiles configured in the service environment and their provider. It does not contact any provider."""
        ...


    async def list_judge_profile_models(
        self,
        profileName: Annotated[Annotated[str, Field(strict=True, min_length=1, max_length=100)], Field(description="Name of a provider profile configured in the service environment.")]
,
    ) -> ProfileModels:
        """Reads the model catalogue visible to one judge profile live from its provider. An unreachable provider returns status UNAVAILABLE with a safe detail instead of an error."""
        ...


    async def list_target_profiles(
        self,
        kind: Annotated[Optional[TargetKind], Field(description="Return only target profiles of this kind.")],
    ) -> TargetProfileCatalog:
        """Returns the target profiles configured in the service environment and whether they require a model. It does not contact any provider."""
        ...


    async def list_target_profile_models(
        self,
        targetKind: Annotated[TargetKind, Field(description="Kind of target profile.")],
        profileName: Annotated[Annotated[str, Field(strict=True, min_length=1, max_length=100)], Field(description="Name of a provider profile configured in the service environment.")]
,
    ) -> ProfileModels:
        """Reads the model catalogue visible to one target profile live from its provider. HTTP target profiles return status UNKNOWN because their generic contract cannot expose a catalogue."""
        ...


    async def list_target_profile_prompts(
        self,
        targetKind: Annotated[TargetKind, Field(description="Kind of target profile.")],
        profileName: Annotated[Annotated[str, Field(strict=True, min_length=1, max_length=100)], Field(description="Name of a provider profile configured in the service environment.")]
,
    ) -> ProfilePrompts:
        """Reads the prompts visible to one target profile live from its provider registry. Only LITELLM profiles with a gateway expose prompts; other profiles return status UNKNOWN."""
        ...


    async def get_target_profile_prompt(
        self,
        targetKind: Annotated[TargetKind, Field(description="Kind of target profile.")],
        profileName: Annotated[Annotated[str, Field(strict=True, min_length=1, max_length=100)], Field(description="Name of a provider profile configured in the service environment.")]
,
        promptId: Annotated[Annotated[str, Field(strict=True, min_length=1, max_length=255)], Field(description="Identifier of a prompt in the provider of the target profile. A version suffix such as &#x60;.v2&#x60; selects that version. It must start with a letter or digit followed by letters, digits, &#x60;_&#x60;, &#x60;.&#x60;, &#x60;:&#x60; or &#x60;-&#x60;; other values are rejected with 422.")]
,
    ) -> RemotePrompt:
        """Reads one prompt live from the registry of a LITELLM target profile. Returns 404 when the profile or the prompt does not exist, 422 when the profile cannot expose prompts and 502 when the provider fails."""
        ...
