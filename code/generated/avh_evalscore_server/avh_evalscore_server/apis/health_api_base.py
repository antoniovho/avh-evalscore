# coding: utf-8

from typing import ClassVar, Dict, List, Tuple  # noqa: F401
from typing import Optional
from typing_extensions import Annotated
from pydantic import Field

from avh_evalscore_server.models.health import Health


class BaseHealthApi:
    subclasses: ClassVar[Tuple] = ()

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        BaseHealthApi.subclasses = BaseHealthApi.subclasses + (cls,)
    async def get_liveness(
        self,
    ) -> Health:
        """Reports that the process is running. It does not check dependencies."""
        ...


    async def get_readiness(
        self,
    ) -> Health:
        """Reports whether the service can serve requests. It checks the database and returns 503 when a dependency is down. Check details never include connection data or secrets."""
        ...
