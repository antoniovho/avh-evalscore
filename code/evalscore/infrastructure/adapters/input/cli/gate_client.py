"""Bounded HTTP workflow for scheduling a run and checking its quality gate."""

import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from uuid import UUID

import httpx


class GateClientError(Exception):
    """The API did not provide a usable response; CI must not report success."""


class GateWaitTimeout(Exception):
    """The time budget expired; an accepted durable run is not cancelled."""


@dataclass(frozen=True)
class GateOutcome:
    exit_code: int
    payload: dict[str, Any]


class GateClient:
    """Use the REST gate verdict without reimplementing its policy rules."""

    def __init__(
        self,
        client: httpx.Client,
        *,
        monotonic: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._client = client
        self._monotonic = monotonic
        self._sleep = sleep

    def execute(
        self,
        evaluation_id: UUID,
        *,
        prompt_ref: dict[str, Any] | None = None,
        wait: bool = False,
        timeout: float = 600,
        poll_interval: float = 2,
    ) -> GateOutcome:
        deadline = self._monotonic() + timeout
        base = f"/v1/evaluations/{evaluation_id}"
        # Fail before paying for a run when no policy has been configured.
        self._request("GET", f"{base}/gate-policy", deadline)
        body = {"promptRef": prompt_ref} if prompt_ref is not None else None
        run = self._request("POST", f"{base}/runs", deadline, body)
        try:
            run_id = UUID(run["id"])
        except (KeyError, ValueError, TypeError, AttributeError) as error:
            raise GateClientError("API returned an invalid run identifier") from error
        if not wait:
            return GateOutcome(
                0, {"runId": str(run_id), "status": "SCHEDULED", "gateChecked": False}
            )
        try:
            return self._wait(run_id, deadline, poll_interval)
        except GateWaitTimeout as error:
            raise GateWaitTimeout(
                f"Timed out waiting for run {run_id}; the run continues"
            ) from error

    def _wait(self, run_id: UUID, deadline: float, poll_interval: float) -> GateOutcome:
        path = f"/v1/evaluation-runs/{run_id}"
        while True:
            run = self._request("GET", path, deadline)
            status = run.get("status")
            if not isinstance(status, str):
                raise GateClientError("API returned an invalid run status")
            if status == "COMPLETED":
                verdict = self._request("GET", f"{path}/gate", deadline)
                if verdict.get("verdict") not in ("PASS", "FAIL"):
                    raise GateClientError("API returned an invalid gate verdict")
                return GateOutcome(0 if verdict["verdict"] == "PASS" else 1, verdict)
            if status in {"FAILED", "CANCELLED"}:
                return GateOutcome(
                    1, {"runId": str(run_id), "status": status, "gateChecked": False}
                )
            if status not in {"CREATED", "RUNNING"}:
                raise GateClientError("API returned an invalid run status")
            self._sleep(min(poll_interval, self._remaining(deadline)))

    def _remaining(self, deadline: float) -> float:
        remaining = deadline - self._monotonic()
        if remaining <= 0:
            raise GateWaitTimeout("Timed out waiting for the API")
        return remaining

    def _request(
        self, method: str, path: str, deadline: float, body: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        try:
            response = self._client.request(
                method, path, json=body, timeout=min(30, self._remaining(deadline))
            )
            if not 200 <= response.status_code < 300:
                raise GateClientError(f"{method} {path} returned HTTP {response.status_code}")
            payload = response.json()
        except httpx.TimeoutException as error:
            raise GateWaitTimeout("API request timed out") from error
        except (httpx.RequestError, ValueError) as error:
            raise GateClientError("API request failed or returned invalid JSON") from error
        if not isinstance(payload, dict):
            raise GateClientError("API returned a non-object response")
        return payload
