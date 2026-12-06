from datetime import UTC
from uuid import UUID

from evalscore.infrastructure.adapters.output.system.system import (
    SystemClock,
    UUID4IdentifierGenerator,
)


class TestSystemClock:
    def test_when_now_is_requested_expect_utc_aware_timestamp(self) -> None:
        value = SystemClock().now()

        assert value.tzinfo is UTC


class TestUuid4IdentifierGenerator:
    def test_when_new_is_requested_expect_uuid4(self) -> None:
        value = UUID4IdentifierGenerator().new()

        assert isinstance(value, UUID)
        assert value.version == 4
